"""Films in a window of one fixed size, because framing and GPU memory use both follow from it."""

import json
import time
from contextlib import contextmanager
from pathlib import Path

from stunts.studio import game, paths
from stunts.studio.errors import StuntError

SIZE = [1489, 696]  # wide enough for both crops, small enough to supersample 6 times in 8 GB
NORMAL = 1  # neither maximized nor minimized

READ = """
local canvas = scenetree.findObject('Canvas')
local size = canvas:getExtent()
return jsonEncode({
  mode = GFXDevice.getVideoMode().displayMode,
  placement = canvas:getPlacement(),
  size = {size.x, size.y},
})
"""


@contextmanager
def filming_size():
    now = _read()
    if now["mode"] != "Window":
        raise StuntError(f"BeamNG runs in {now['mode']} mode. Set its display mode to Window.")
    saved = _saved()
    if not saved.exists():
        paths.save(saved, now)
    try:
        _place(resized(now["placement"], now["size"], SIZE))
        _wait_for_size()
        yield
    finally:
        restore()


def restore() -> None:
    saved = _saved()
    if saved.exists():
        _place(json.loads(saved.read_text(encoding="utf-8"))["placement"])
        saved.unlink()


def resized(placement: str, size: list[int], wanted: list[int]) -> str:
    """A placement is flags, state, four unused numbers, then left, top, bottom and right."""
    flags, _state, *unused, left, top, bottom, right = map(int, placement.split())
    right += wanted[0] - size[0]
    bottom += wanted[1] - size[1]
    return " ".join(map(str, [flags, NORMAL, *unused, left, top, bottom, right]))


def _wait_for_size() -> None:
    for _ in range(20):
        size = _read()["size"]
        if size == SIZE:
            return
        time.sleep(0.5)
    raise StuntError(f"The game window is {size[0]}x{size[1]} instead of {SIZE[0]}x{SIZE[1]}")


def _place(placement: str) -> None:
    game.lua(f"scenetree.findObject('Canvas'):restorePlacement('{placement}') return 1")


def _read() -> dict:
    return json.loads(game.lua(READ))


def _saved() -> Path:
    return game.work_folder() / "window_before_filming.json"
