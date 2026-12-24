"""Run stunt lanes in the game and summarise each flight."""
import json, os, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from bng import lua

USER = pathlib.Path(os.environ["LOCALAPPDATA"]) / "BeamNG/BeamNG.drive/current"
WORK = USER / "moviestunts"
EXT = "extensions.moviestunts_corkscrew"

def run(cfg, timeout=60, reload=True):
    WORK.mkdir(exist_ok=True)
    result = WORK / "result.json"
    result.unlink(missing_ok=True)
    (WORK / "config.json").write_text(json.dumps(cfg))
    if reload:
        lua(f'if {EXT} then {EXT}.clear() end extensions.unload("moviestunts_corkscrew") extensions.load("moviestunts_corkscrew")')
    out = lua(f'return {EXT}.startFile("moviestunts/config.json")')
    if out != str(len(cfg["lanes"])):
        raise RuntimeError(f"start failed: {out}")
    end = time.time() + timeout
    while time.time() < end:
        if lua(f"return {EXT}.status()").startswith("done"):
            return json.loads(result.read_text())
        time.sleep(0.4)
    raise TimeoutError(lua(f"return {EXT}.status()"))

def at_y(s, y):
    return next((p for p in s if p["y"] >= y), None)

def summary(lane):
    s, lip = lane["samples"], lane["lip"]["y"]
    off = at_y(s, lip + 1.6)
    if not off:
        return {"error": "never left the ramp", "end": s[-1]}
    after = [p for p in s if p["t"] > off["t"] + 0.15]
    if len(after) < 3:
        return {"error": "run too short", "off": off}
    i = next((k for k in range(1, len(after)) if after[k]["vz"] - after[k-1]["vz"] > 0.15), len(after) - 1)
    hit = after[max(i - 1, 0)]
    dt = hit["t"] - off["t"]
    r = lambda p: {k: round(p[k], 2) for k in ("t", "x", "y", "z", "vx", "vy", "vz", "roll", "pitch", "yaw")}
    return {"off": r(off), "hit": r(hit), "air": round(dt, 2),
            "rate": round((hit["roll"] - off["roll"]) / dt, 1) if dt else 0,
            "end": r(s[-1]), "damage": round(s[-1]["damage"])}
