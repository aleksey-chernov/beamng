"""The Dark Knight truck flip. The game must be running west_coast_usa.

py -3.12 tools/flip.py fly [shot...]     test flight of each shot without filming (for match_film.py)
py -3.12 tools/flip.py shoot [shot...]   film each shot with the solved cameras, quickly
py -3.12 tools/flip.py final [shot...]   the same on Ultra graphics; then run tools/flip_edit.py
"""

import json
import os
import pathlib
import sys
import time

from bng import call, lua

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = pathlib.Path(os.path.expandvars(r"%LOCALAPPDATA%/BeamNG/BeamNG.drive/current/moviestunts"))
EXT = "extensions.moviestunts_truckflip"


def run(cfg, timeout):
    (USER / "flip.json").unlink(missing_ok=True)
    (USER / "flip_config.json").write_text(json.dumps(cfg))
    lua(f"return {EXT}.start(jsonReadFile('moviestunts/flip_config.json'))")
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(0.5)
        s = json.loads(lua(f"return {EXT}.status()"))
        if s["phase"] == "done":
            if s.get("error"):
                raise SystemExit(s["error"])
            return json.loads((USER / "flip.json").read_text())
    raise SystemExit(f"timed out: {s}")


def verdict(r):
    if r.get("times") and r["samples"][-1]["t"] < 3.5:
        return f"cut while vertical, trailer uz {r['samples'][-1]['trailer']['uz']:.2f}"
    e, side = r["samples"][-1], max(abs(p["truck"]["x"]) for p in r["samples"])
    ok = e["truck"]["uz"] < -0.8 and e["trailer"]["uz"] < -0.8 and e.get("coupled") and side < 3
    return f"{'ON ITS ROOF' if ok else 'FAILED'} truck uz {e['truck']['uz']:.2f} trailer uz {e['trailer']['uz']:.2f} coupled {e.get('coupled')} sideways {side:.1f} m"


def main(mode, names, stunt):
    lua('extensions.reload("moviestunts_truckflip") return 1')
    for name, site in stunt["sites"].items():
        if names and name not in names:
            continue
        cfg = {
            **stunt,
            "site": site,
            "lights": stunt["lights"].get(name),
            "scenery": stunt.get("scenery", {}).get(name),
        }
        if mode == "shoot":
            shot = next(
                s
                for s in json.loads((ROOT / "stunts/truckflip/shots.json").read_text())
                if s["name"] == name
            )
            for f in (USER / "frames").glob(f"{name}_*.jpg"):
                f.unlink()
            cfg["capture"] = {**shot, "rate": 6, "superSampling": int(os.environ.get("SS", "1"))}
            call("toggle_ui", show=False)
        try:
            r = run(cfg, 290 if mode == "shoot" else 25)
        finally:
            call("toggle_ui", show=True)
        if mode == "fly":
            (ROOT / f"out/flight_{name}.json").write_text(json.dumps(r))
        if mode == "shoot":
            time.sleep(2)  # the last pictures are still being written
            lost = len(shot["frames"]) - len(list((USER / "frames").glob(f"{name}_*.jpg")))
            if lost:
                print(f"warning: {name} lost {lost} pictures; use a lower SS")
        print(name, verdict(r), "pictures", len(r.get("times") or []), flush=True)


if __name__ == "__main__":
    mode, names = sys.argv[1], sys.argv[2:]
    stunt = json.loads((ROOT / "stunts/truckflip/stunt.json").read_text())
    final = mode == "final"
    if (
        final
    ):  # Ultra graphics and anti-aliased pictures; the player's settings are restored afterwards
        from trailer import film_quality

        film_quality(True)
        mode = "shoot"
        os.environ.setdefault("SS", "4")
    try:
        main(mode, names, stunt)
    finally:
        if final:
            film_quality(False)
