"""Stage 1: takeoff ramp only. Usage: sweep_takeoff.py speed:pitch:roll:twist[:power[:climb]] ..."""
import sys
from run_stunt import run, summary
lanes = []
for a in sys.argv[1:]:
    v = [float(n) for n in a.split(":")]
    lanes.append({"speed": v[0], "takeoff": {"climb": v[5] if len(v) > 5 else 14, "twist": v[3], "pitch": v[1], "roll": v[2],
                  "power": v[4] if len(v) > 4 else 2, "halfWidth": 1.3}})
res = run({"car": "moonhawk", "config": "vehicles/moonhawk/v8m.pc", "hcg": 0.55, "time": 3.2, "refOffsetX": 0.77, "lanes": lanes})
for a, l in zip(sys.argv[1:], res["lanes"]):
    r = summary(l)
    if "error" in r:
        print(a, r["error"]); continue
    o, h = r["off"], r["hit"]
    dmg = next(p["damage"] for p in l["samples"] if p["t"] >= o["t"])
    print(f"{a:20} OFF v={o['vy']} vz={o['vz']} roll={o['roll']} pitch={o['pitch']} dmg={dmg:.0f} | rate={r['rate']} air={r['air']}"
          f" | HIT y={h['y']} z={h['z']} x={h['x']} roll={h['roll']} pitch={h['pitch']} yaw={h['yaw']}")
