"""The takes listed in a stunt's trailer.json and the recordings of their flights."""

from pathlib import Path

from stunts.studio import paths


def list_takes(stunt: str) -> list[dict]:
    return paths.load(stunt, "trailer.json")["takes"]


def is_title(take: dict) -> bool:
    return take.get("speed") == 0


def must_land(take: dict) -> bool:
    return not is_title(take) and not take.get("crash")


def recording_path(stunt: str, take: dict) -> Path:
    return paths.work_dir(stunt) / f"{take['name']}.json"


def frame_at(take: dict, recording: dict, moment: float, fps: int) -> float:
    """The video frame that shows a moment of simulated time, allowing for slow motion."""
    index = max(i for i, cut in enumerate(recording["cuts"]) if cut["t"] <= moment + 1e-6)
    cut = recording["cuts"][index]
    _camera, options = take["cuts"][index]
    return cut["frame"] + (moment - cut["t"]) * fps / options.get("slow", 1)
