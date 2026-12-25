"""Shared helpers: load settings, run one car over the ramp, judge the landing."""

import json
import os
import pathlib
import time

from bng import call, lua

ROOT = pathlib.Path(__file__).parent.parent
CARS = ROOT / "stunts/cars.json"
NAME = os.environ.get("STUNT", "corkscrew")  # a folder in stunts/
STUNT = ROOT / "stunts" / NAME / "stunt.json"
WORK = pathlib.Path(os.environ["LOCALAPPDATA"]) / "BeamNG/BeamNG.drive/current/moviestunts"
EXT = "extensions.moviestunts_corkscrew"


def load_cars():
    return json.loads(CARS.read_text())


def load_stunt():
    return json.loads(STUNT.read_text())


def prepare(reload=True):
    """Check the level and load the current version of the mod. Call once per session."""
    want, here = load_stunt()["level"], json.loads(call("get_status"))["level"]
    if f"/{want}/" not in here:
        raise SystemExit(f"This stunt needs level {want}; the game has {here}")
    WORK.mkdir(exist_ok=True)
    if reload:
        lua(
            f'if {EXT} then {EXT}.clear() end extensions.unload("moviestunts_corkscrew") extensions.load("moviestunts_corkscrew")'
        )


def run_car(car, stunt, speed=None, timeout=120, **extra):
    result = WORK / "result.json"
    result.unlink(missing_ok=True)
    cfg = {k: stunt[k] for k in ("site", "ramp", "runUp", "time")}
    cfg.update(
        car=load_cars()[car], speed=stunt["speeds"][car] if speed is None else speed, **extra
    )
    if "launch" in stunt and cfg["speed"]:  # stages given as fractions of the final speed
        cfg.setdefault("launch", [[f * cfg["speed"], accel] for f, accel in stunt["launch"]])
    (WORK / "config.json").write_text(json.dumps(cfg))
    out = lua(f'return {EXT}.startFile("moviestunts/config.json")')
    if out != "started":
        raise RuntimeError(f"start failed: {out}")
    end = time.time() + timeout
    while time.time() < end:
        if lua(f"return {EXT}.status()").startswith("done"):
            return json.loads(result.read_text())
        time.sleep(0.3)
    raise TimeoutError(lua(f"return {EXT}.status()"))


def verdict(samples):
    e = samples[-1]
    turns = round(e["roll"] / 360)
    ok = turns >= 1 and abs(e["roll"] - 360 * turns) < 15 and abs(e["pitch"]) < 15
    return ("LANDED" if ok else "failed"), turns


def describe(res):
    s, e = res["samples"], res["samples"][-1]
    word, turns = verdict(s)
    off = next((p for p in s if p["y"] > res["lip"]["y"] + 1.6), e)
    hit = next((p for p in s if p["t"] > off["t"] + 0.2 and p["damage"] > off["damage"] + 50), e)
    foot = next((p for p in s if p["y"] > -3), e)
    return (
        f"{word} x{turns} RAMP v={foot['vy']:.1f} x={foot['x']:.2f} OFF v={off['vy']:.1f} vz={off['vz']:.1f} roll={off['roll']:.0f} dmg={off['damage']:.0f}"
        f" | HIT y={hit['y']:.1f} x={hit['x']:.1f} z={hit['z']:.2f} roll={hit['roll']:.0f} pitch={hit['pitch']:.0f}"
        f" | END y={e['y']:.0f} x={e['x']:.1f} roll={e['roll']:.0f} pitch={e['pitch']:.0f} v={e['vy']:.1f} dmg={e['damage']:.0f}"
    )
