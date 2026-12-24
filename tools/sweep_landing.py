"""Stage 2: vary the landing ramp of stunt.json, one lane per argument.
Usage: sweep_landing.py base "y=47,z=3" none ...   (keys: speed or any landing field)"""
import copy, json, pathlib, sys
from run_stunt import run
cfg = json.loads((pathlib.Path(__file__).parent.parent / "stunts/corkscrew/stunt.json").read_text())
base = cfg["lanes"][0]
cfg["lanes"] = []
for a in sys.argv[1:]:
    lane = copy.deepcopy(base)
    if a == "none":
        del lane["landing"]
    for kv in ([] if a in ("base", "none") else a.split(",")):
        k, v = kv.split("=")
        (lane if k == "speed" else lane["landing"])[k] = float(v)
    cfg["lanes"].append(lane)
res = run(cfg)
for a, l in zip(sys.argv[1:], res["lanes"]):
    s, e = l["samples"], l["samples"][-1]
    hit = next((p for p in s if p["y"] > 40 and p["damage"] > 200), e)
    near = min(s, key=lambda p: abs(p["y"] - 49))
    ok = abs(e["roll"] - 360) < 15 and abs(e["pitch"]) < 15 and e["vy"] > 5 and e["damage"] < 30000
    print(f"{'LANDED' if ok else 'failed'} {a:26} @y49 z={near['z']:.2f} x={near['x']:.2f} roll={near['roll']:.0f} pitch={near['pitch']:.0f}"
          f" | first damage y={hit['y']:.1f} roll={hit['roll']:.0f}"
          f" | END y={e['y']:.0f} x={e['x']:.1f} roll={e['roll']:.0f} pitch={e['pitch']:.0f} yaw={e['yaw']:.0f} v={e['vy']:.1f} dmg={e['damage']:.0f}")
