"""The JSON settings and the Lua that reads them must use the same names."""

import re

import pytest

from stunts.ramp_jump.film import _capture
from stunts.studio import paths

LUA = paths.MOD / "lua/ge/extensions/moviestunts"
READ_BY_PYTHON = {"level", "timeOfDay", "superSampling", "rate", "sites"}


def names_in_lua(extension: str) -> set[str]:
    files = [LUA / f"{extension}.lua", *(LUA / extension).glob("*.lua"), *(LUA / "lib").glob("*")]
    code = "\n".join(file.read_text(encoding="utf-8") for file in files)
    return set(re.findall(r"\.(\w+)", re.sub(r"--.*", "", code)))


def test_truckflip_settings_are_read():
    settings = paths.load("truckflip", "stunt.json")
    assert {"pushAt", "pushSeconds", "spinRadPerSecond"} <= set(settings)
    assert set(settings) - READ_BY_PYTHON <= names_in_lua("truckflip")


def fields_read(file: str, variable: str) -> set[str]:
    code = (LUA / "rampjump" / file).read_text(encoding="utf-8")
    return set(re.findall(rf"\b{variable}\.(\w+)", code))


@pytest.mark.parametrize("stunt", ["corkscrew", "bus"])
def test_ramp_jump_settings_are_read(stunt):
    trailer = paths.load(stunt, "trailer.json")
    assert set(paths.load(stunt, "stunt.json")["ramp"]) <= fields_read("ramp.lua", "shape")
    for camera in trailer["cameras"].values():
        assert set(camera) <= fields_read("cameras.lua", "camera")
    assert set(_capture(stunt, trailer, trailer["takes"][0])) <= names_in_lua("rampjump")


def test_marks_describe_the_clip():
    marks = paths.load("truckflip", "marks.json")
    left, top, width, height = marks["clip"]["border"]
    clip_width, clip_height = marks["clip"]["size"]
    assert left + width <= clip_width and top + height <= clip_height

    scale = 1000 / clip_width
    assert marks["picture"] == [round(edge * scale) for edge in (left, top, width, height)]
