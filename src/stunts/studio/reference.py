"""Your own clip of the film. It stays on this machine; only numbers measured from it go into the repo."""

import re
from pathlib import Path

from stunts.studio import paths, video
from stunts.studio.errors import StuntError

MARKS_WIDTH = 1000
CUT = 0.2  # share of the picture that changes at once


def clip(stunt: str) -> Path:
    file = paths.REFS / f"{stunt}.mp4"
    if not file.exists():
        raise StuntError(f"This needs your clip of the film. Save it as {file}")
    return file


def stills(stunt: str, times: list[float]) -> list[Path]:
    """Pictures to measure marks in. Without times, one from just after each cut."""
    source = clip(stunt)
    folder = paths.work_dir(stunt) / "stills"
    folder.mkdir(exist_ok=True)
    pictures = []
    for time in times or [0.0, *find_cuts(source)]:
        picture = folder / f"{time:08.3f}.png"
        video.ffmpeg(
            *("-ss", time, "-i", source),
            *("-frames:v", 1, "-vf", f"scale={MARKS_WIDTH}:-1:flags=lanczos"),
            picture,
        )
        pictures.append(picture)
    return pictures


def find_cuts(source: Path) -> list[float]:
    log = video.ffmpeg_log("-i", source, "-vf", f"select='gt(scene,{CUT})',showinfo", "-an")
    return [float(time) for time in re.findall(r"pts_time:([\d.]+)", log)]
