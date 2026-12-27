import subprocess
from pathlib import Path

import imageio_ffmpeg

FPS = 30
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"


def ffmpeg(*arguments, cwd: Path | None = None) -> None:
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-nostdin",
        "-y",
        "-loglevel",
        "error",
        *map(str, arguments),
    ]
    subprocess.run(command, check=True, cwd=cwd)


def ffmpeg_log(*arguments) -> str:
    """What ffmpeg's filters report, without writing a file."""
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", *map(str, arguments)]
    run = subprocess.run([*command, "-f", "null", "-"], check=True, capture_output=True)
    return run.stderr.decode(errors="replace")


def size(file: Path) -> tuple[int, int]:
    return _describe(file)["size"]


def duration(file: Path) -> float:
    return _describe(file)["duration"]


def _describe(file: Path) -> dict:
    reader = imageio_ffmpeg.read_frames(str(file))
    description = next(reader)
    reader.close()
    return description
