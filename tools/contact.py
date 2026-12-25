"""Contact sheet of filmed takes, for a quick check. Usage: contact.py take ...  -> out/sheet_<take>.png"""

import subprocess
import sys

from run_stunt import ROOT, WORK

jobs = [
    subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-framerate",
            "30",
            "-i",
            str(WORK / "frames" / f"{n}_%04d.jpg"),
            "-vf",
            "select='not(mod(n-4,14))',scale=384:-1,tile=5x4",
            "-frames:v",
            "1",
            str(ROOT / "out" / f"sheet_{n}.png"),
        ]
    )
    for n in sys.argv[1:]
]
sys.exit(any(j.wait() for j in jobs))
