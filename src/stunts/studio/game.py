"""Starts BeamNG.drive and drives it through the MCP server built into the game."""

import contextlib
import json
import os
import subprocess
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

from stunts.studio import paths
from stunts.studio.errors import GameNotAnswering, LostRun, StuntError

MCP_URL = "http://127.0.0.1:29292/mcp"
APP_DATA = Path(os.environ.get("LOCALAPPDATA", "")) / "BeamNG"
LAUNCHER, PROCESS = "BeamNG.drive.exe", "BeamNG.drive.x64.exe"
ANSWER_TIMEOUT = 60
START_TIMEOUT = 300

STATUS = """
return jsonEncode({
  level = getCurrentLevelIdentifier() or '',
  -- -1 with a level open means that Lua was reloaded since
  ready = worldReadyState == 2 or (worldReadyState == -1 and scenetree.MissionGroup ~= nil),
  career = career_career ~= nil and career_career.isActive() == true,
  userFolder = FS:getUserPath(),
})
"""

# extensions.reload keeps modules that were loaded with require, so they are dropped by hand
RELOAD = """
for _, name in ipairs(extensions.getLoadedExtensionsNames(true)) do
  if name:find('^moviestunts_') then
    if extensions[name].clear then extensions[name].clear() end
    extensions.unload(name)
  end
end
for path in pairs(package.loaded) do
  if path:find('^moviestunts/') then package.loaded[path] = nil end
end
extensions.load('moviestunts_%s')
"""


def call(tool: str, **arguments) -> str:
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool, "arguments": arguments},
    }
    http = urllib.request.Request(
        MCP_URL, json.dumps(request).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(http, timeout=20) as response:
            reply = json.load(response)
    except (OSError, HTTPException) as problem:
        raise GameNotAnswering from problem
    if "error" in reply:
        raise StuntError(f"BeamNG refused {tool}: {reply['error']}")
    text = "\n".join(part.get("text", "<image>") for part in reply["result"]["content"])
    if reply["result"].get("isError"):
        raise StuntError(f"{tool} failed in BeamNG: {text}")
    return text


def lua(code: str) -> str:
    return call("run_lua", code=code)


def status() -> dict | None:
    """None while the game is closed, still starting or busy."""
    try:
        return json.loads(lua(STATUS))
    except (StuntError, json.JSONDecodeError):
        return None


def install_folder() -> Path:
    home = os.environ.get("BNG_HOME") or _last_started_from()
    if not home or not (Path(home) / LAUNCHER).exists():
        raise StuntError("BeamNG.drive not found. Start it once, or set BNG_HOME to its folder.")
    return Path(home)


def _last_started_from() -> str | None:
    ini = APP_DATA / "BeamNG.drive.ini"
    if ini.exists():
        for line in ini.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "installPath":
                return value.strip()
    return None


def user_folder() -> Path:
    return Path(os.environ.get("BNG_USER") or APP_DATA / "BeamNG.drive/current")


def work_folder() -> Path:
    """Where the mod and these scripts exchange files."""
    folder = user_folder() / "moviestunts"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def link_mod() -> Path:
    """Edits in mod/ are live in the game, because its mods folder points here."""
    link = user_folder() / "mods/unpacked/movie_stunts"
    if link.is_junction() or link.exists():
        if link.resolve() != paths.MOD.resolve():
            raise StuntError(
                f"{link} belongs to another copy of this repo, {link.resolve()}. Remove it first."
            )
        return link
    link.parent.mkdir(parents=True, exist_ok=True)
    import _winapi  # exists only on Windows, and the tests should run anywhere

    _winapi.CreateJunction(str(paths.MOD), str(link))
    return link


def open_level(level: str, may_switch: bool = False) -> None:
    """Bring the game to a level, starting it if it is closed. A session in progress is left alone."""
    link_mod()
    if not _is_running():
        _launch(level)
    else:
        now = _wait_for_answer()
        if now["career"]:
            raise StuntError("BeamNG is in a career session. Leave it or close the game first.")
        if now["level"] and now["level"] != level and not may_switch:
            raise StuntError(
                f"BeamNG has {now['level']} open and this stunt needs {level}. "
                "Close the game, or add --switch-level."
            )
        if now["level"] != level:
            _load(level)
    _wait_until_ready(level)


def _is_running() -> bool:
    query = ["tasklist", "/FI", f"IMAGENAME eq {PROCESS}", "/NH"]
    return PROCESS in subprocess.run(query, capture_output=True, text=True).stdout


def _launch(level: str) -> None:
    home = install_folder()
    print(f"starting BeamNG on {level}")
    command = [str(home / LAUNCHER), "-enablemcp", "-level", f"{level}/info.json"]
    subprocess.Popen(command, cwd=home, creationflags=subprocess.DETACHED_PROCESS)


def _load(level: str) -> None:
    lua(
        f"freeroam_freeroam.startFreeroam(path.getPathLevelMain('{level}'), nil, nil, false) return 1"
    )


def _wait_for_answer() -> dict:
    deadline = time.time() + ANSWER_TIMEOUT
    while time.time() < deadline:
        if now := status():
            return now
        time.sleep(1)
    raise GameNotAnswering


def _wait_until_ready(level: str) -> None:
    deadline, seen = time.time() + START_TIMEOUT, 0
    while time.time() < deadline:
        now = status()
        seen = seen + 1 if now and now["ready"] and now["level"] == level else 0
        if seen == 3:  # the flag of the previous level can linger for a moment
            if Path(now["userFolder"]).resolve() != user_folder().resolve():
                raise StuntError(f"Set BNG_USER to the game's user folder: {now['userFolder']}")
            return
        time.sleep(1)
    raise StuntError(f"BeamNG did not open {level} within {START_TIMEOUT} s")


def set_time_of_day(time_of_day: float) -> None:
    """0 is noon and 0.5 is midnight. The clock is stopped."""
    lua(f"core_environment.setTimeOfDay({{time = {time_of_day}, play = false}}) return 1")


def load_extension(name: str) -> None:
    """Load the current code of mod/lua/ge/extensions/moviestunts/<name>.lua."""
    lua(RELOAD % name + "return 1")


def run(extension: str, config: dict, timeout: float) -> dict:
    """Start a stunt in the game and wait for its recording."""
    folder, stunt = work_folder(), f"extensions.moviestunts_{extension}"
    result = folder / "result.json"
    result.unlink(missing_ok=True)
    paths.save(folder / "config.json", config)
    lua(f"{stunt}.start(jsonReadFile('moviestunts/config.json')) return 1")
    deadline = time.time() + timeout
    while time.time() < deadline:
        state = json.loads(lua(f"return {stunt}.status()"))
        if state["phase"] == "idle":
            raise LostRun(f"{extension}: the game lost the run. Was the level or Lua reloaded?")
        if state["phase"] == "failed":
            raise StuntError(f"{extension}: {state['error']}")
        if state["phase"] == "done":
            return json.loads(result.read_text(encoding="utf-8"))
        time.sleep(0.3)
    raise StuntError(f"{extension} did not finish within {timeout:.0f} s: {state}")


def disable_mcp() -> None:
    """While the MCP server is on, any program on this PC can run code in the game."""
    if not status():
        raise StuntError(
            "The MCP server can only be turned off while BeamNG is open, and it stays on in the "
            "game's settings until then. Start the game and run this again."
        )
    with contextlib.suppress(GameNotAnswering):  # the server closes before it can answer
        lua("settings.setState({enableMcp = false})")
