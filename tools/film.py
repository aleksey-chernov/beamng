"""Film shots of the corkscrew. Usage: film.py [side front chase ...]   Output: out/<shot>.mp4
Each shot is its own take, played in slow motion while frames are saved."""
import json, pathlib, subprocess, sys
from bng import call, lua
from run_stunt import WORK, run
ROOT = pathlib.Path(__file__).parent.parent
cfg = json.loads((ROOT / "stunts/corkscrew/stunt.json").read_text())
shots = cfg.pop("shots")
frames = WORK / "frames"
frames.mkdir(parents=True, exist_ok=True)
(ROOT / "out").mkdir(exist_ok=True)
cfg["removeVehicles"] = [v["id"] for v in json.loads(call("get_vehicles"))]
call("toggle_ui", show=False)
try:
    for name in sys.argv[1:] or shots:
        for f in frames.glob(f"{name}_*.jpg"):
            f.unlink()
        res = run({**cfg, "capture": {"name": name, "fps": 30, "timeScale": 0.15, **shots[name]}}, timeout=90)
        e = res["lanes"][0]["samples"][-1]
        got = len(list(frames.glob(f"{name}_*.jpg")))
        print(f"{name}: {got} frames, end roll={e['roll']:.0f} pitch={e['pitch']:.0f} speed={e['vy']:.1f} damage={e['damage']:.0f}", flush=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", str(frames / f"{name}_%04d.jpg"),
                        "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                        str(ROOT / f"out/{name}.mp4")], check=True)
finally:
    call("toggle_ui", show=True)
