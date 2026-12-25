import json
from datetime import datetime
from pathlib import Path

STUNTS = Path(__file__).resolve().parents[1]
REPO = STUNTS.parents[1]
MOD = REPO / "mod"
OUT = REPO / "out"
REFS = REPO / "refs"


def load(stunt: str, file: str) -> dict:
    return json.loads((STUNTS / stunt / file).read_text(encoding="utf-8"))


def save(path: Path, data, indent: int | None = None) -> None:
    path.write_text(json.dumps(data, indent=indent) + "\n", encoding="utf-8", newline="\n")


def out_dir(stunt: str) -> Path:
    """Finished videos."""
    return _made(OUT / stunt)


def work_dir(stunt: str) -> Path:
    """Recordings and other files on the way to a video."""
    return _made(OUT / stunt / "work")


def publish(video: Path, stunt: str) -> Path:
    """Make this the stunt's video. The previous one moves to the archive."""
    current = out_dir(stunt) / f"{stunt}.mp4"
    if current.exists():
        made = datetime.fromtimestamp(current.stat().st_mtime)
        current.replace(_made(OUT / "archive" / stunt) / f"{made:%Y-%m-%d_%H-%M-%S}.mp4")
    return video.replace(current)


def _made(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder
