"""Film above, game below, and a 50% overlay, at chosen moments: py -3.12 tools/compare_film.py shot1|shot2 out.png t t t..."""

import json
import subprocess
import sys

from flip import ROOT, USER

name, out, ts = sys.argv[1], sys.argv[2], [float(x) for x in sys.argv[3:]]
start = next(
    s for s in json.loads((ROOT / "stunts/truckflip/shots.json").read_text()) if s["name"] == name
)["film"][0]
clip = next((ROOT / "out/ref").glob("*.mp4"))
cmd, flt = ["ffmpeg", "-y", "-loglevel", "error"], ""
for i, t in enumerate(ts):
    cmd += [
        "-ss",
        str(t),
        "-i",
        str(clip),
        "-i",
        str(USER / "frames" / f"{name}_{round((t - start) * 30):04d}.jpg"),
    ]
    # the clip's picture sits inside a thin border
    flt += (
        f"[{2 * i}]trim=end_frame=1,crop=1600:900:28:16,scale=640:360,setsar=1,split[f{i}][g{i}];"
        f"[{2 * i + 1}]crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale=640:360,setsar=1,eq=gamma=1.5,split[a{i}][b{i}];"
        f"[g{i}][b{i}]blend=all_mode=average[o{i}];[f{i}][a{i}][o{i}]vstack=inputs=3[v{i}];"
    )
flt += "".join(f"[v{i}]" for i in range(len(ts))) + (
    f"hstack=inputs={len(ts)}" if len(ts) > 1 else "null"
)
subprocess.run(cmd + ["-filter_complex", flt, "-frames:v", "1", out], check=True)
