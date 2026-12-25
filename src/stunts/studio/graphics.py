"""Raises the game to Ultra while filming and gives the player's own settings back afterwards."""

import json
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

from stunts.studio import game, paths, window
from stunts.studio.errors import GameNotAnswering, StuntError

FILM_QUALITY = {
    "GraphicOverallQuality": "Ultra",
    "GraphicMeshQuality": "Ultra",
    "GraphicTextureQuality": "Normal",
    "GraphicShadowsQuality": "Ultra",
    "GraphicLightingQuality": "Ultra",
    "GraphicCloudsQuality": "High",
    "GraphicClusteredQuality": "Ultra",
    "GraphicTerrainQuality": "High",
    "GraphicDynReflectionQuality": "High",
    "GraphicDynMirrorsQuality": "Ultra",
    "GraphicAnisotropic": 16,
    "GraphicAntialiasType": "smaa",
    "GraphicGrassDensity": 1,
    "PostFXSSAOGeneralQuality": "High",
    "PostFXSSREnabled": True,
    "PostFXSSRQuality": "High",
}

# getValues() can be stale, so each value is read live
READ = """
local now = {}
for key, value in pairs(settings.impl.getValues()) do
  if key:find('^Graphic') or key:find('^PostFX') then
    local live = settings.getValue(key)
    if live == nil then live = value end
    now[key] = live
  end
end
return jsonEncode(now)
"""


@contextmanager
def film_quality():
    saved = _saved()
    if not saved.exists():
        paths.save(saved, _read(), indent=1)
    try:
        # this preset overwrites the others, so it goes first
        _apply({"GraphicOverallQuality": "Ultra"})
        _apply(FILM_QUALITY)
        yield
    finally:
        restore()


@contextmanager
def _hidden_ui():
    try:
        game.call("toggle_ui", show=False)
        yield
    finally:
        game.call("toggle_ui", show=True)


@contextmanager
def filming(draft: bool):
    """A draft keeps the player's graphics settings, which is much quicker."""
    quality = nullcontext() if draft else film_quality()
    with quality, window.filming_size(), _hidden_ui():  # applying settings also moves the window
        yield


def restore() -> None:
    saved = _saved()
    if not saved.exists():
        return
    before = json.loads(saved.read_text(encoding="utf-8"))
    _apply(before)
    for _ in range(10):  # the game applies them over a few seconds
        now = _read()
        wrong = [key for key in FILM_QUALITY if now.get(key) != before.get(key)]
        if not wrong:
            saved.unlink()
            return
        time.sleep(1.5)
    raise StuntError(f"Graphics not restored: {wrong}. The originals are kept in {saved}")


def _saved() -> Path:
    return game.work_folder() / "graphics_before_filming.json"


def _read() -> dict:
    return json.loads(game.lua(READ))


def _apply(values: dict) -> None:
    paths.save(game.work_folder() / "graphics.json", values)
    game.lua("settings.setState(jsonReadFile('moviestunts/graphics.json')) return 1")
    for _ in range(12):  # rebuilding textures can block the game for a minute
        time.sleep(3)
        try:
            game.lua("return 1")
            return
        except GameNotAnswering:
            pass
    raise StuntError("BeamNG did not come back after changing the graphics settings")
