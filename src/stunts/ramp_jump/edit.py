"""Grades, titles, scores and joins the filmed takes."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from stunts.ramp_jump import soundtrack
from stunts.ramp_jump.landing import landed
from stunts.ramp_jump.takes import is_title, must_land, recording_path
from stunts.studio import frames, paths, video
from stunts.studio.errors import StuntError
from stunts.studio.takes import choose

WIDTH, HEIGHT = 1920, 804
JOINED = "joined.mp4"
END_CARD_SECONDS = 3.0
KMH = 3.6
FRAMES_PER_SPEED = 3
AMBER = "0xFFB347"
SHADOW = "shadowx=2:shadowy=2:shadowcolor=black@0.5"
GRADE = (
    f"crop=iw:trunc(iw*{HEIGHT}/{WIDTH}/2)*2,scale={WIDTH}:{HEIGHT}:flags=lanczos,"
    "eq=contrast=1.10:saturation=1.10:brightness=-0.015,"
    "colorbalance=rs=-0.05:bs=0.07:rh=0.06:bh=-0.07,"
    "vignette=PI/5,noise=alls=4:allf=t,unsharp=5:5:0.5,format=yuv420p"
)


def edit(stunt: str, takes: list[str]) -> Path:
    trailer = paths.load(stunt, "trailer.json")
    fps = trailer["fps"]
    chosen = choose(trailer["takes"], takes)
    recordings = _load_recordings(stunt, chosen)
    folder = paths.work_dir(stunt)

    with ThreadPoolExecutor(3) as pool:
        jobs = [
            pool.submit(_render_take, stunt, trailer, take, recording)
            for take, recording in zip(chosen, recordings, strict=True)
        ]
        for job in jobs:
            job.result()
    _render_end_card(folder, trailer["end"], fps)

    clips, start = [], 0.0
    for take, recording in zip(chosen, recordings, strict=True):
        clips.append((start, take, recording))
        start += recording["frames"] / fps
    soundtrack.write(folder / "score.wav", clips, start + END_CARD_SECONDS, fps)

    _join(folder, [take["name"] for take in chosen], JOINED)
    if takes:
        return (folder / JOINED).replace(paths.out_dir(stunt) / "test.mp4")
    return paths.publish(folder / JOINED, stunt)


def _load_recordings(stunt: str, chosen: list[dict]) -> list[dict]:
    recordings, unfilmed, unlanded = [], [], []
    for take in chosen:
        path = recording_path(stunt, take)
        recording = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if recording is None or frames.missing(stunt, take["name"], recording["frames"]):
            unfilmed.append(take["name"])
        elif must_land(take) and not landed(recording):
            unlanded.append(take["name"])
        recordings.append(recording)
    if unfilmed:
        raise StuntError(f"Not filmed yet. Run: stunts film {stunt} {' '.join(unfilmed)}")
    if unlanded:
        raise StuntError(f"Missed the landing. Run: stunts film {stunt} {' '.join(unlanded)}")
    return recordings


def _render_take(stunt: str, trailer: dict, take: dict, recording: dict) -> None:
    folder, name, fps = paths.work_dir(stunt), take["name"], trailer["fps"]
    if is_title(take):
        overlays = _title(trailer["title"], recording["frames"] / fps)
    elif trailer.get("speedometer"):
        _write_speed_commands(folder / f"{name}.speed", recording, fps)
        overlays = [_caption(take["label"], 46, "h-100", 0.25, 2.8, x="90"), _speedometer(name)]
    else:
        overlays = _label_and_top_speed(take["label"], recording)
    video.ffmpeg(
        *("-framerate", fps, "-i", frames.pattern(stunt, name)),
        *("-vf", ",".join([GRADE, *overlays]), "-frames:v", recording["frames"]),
        *("-c:v", "libx264", "-preset", "medium", "-threads", 4, "-crf", 21),
        f"{name}.mp4",
        cwd=folder,
    )


def _title(lines: list[str], seconds: float) -> list[str]:
    title, subtitle = lines
    return [
        _caption(title, 150, "h*0.34", 0.7, seconds - 0.2),
        _caption(subtitle, 38, "h*0.56", 1.3, seconds - 0.2),
        "fade=t=in:d=0.6",
    ]


def _label_and_top_speed(label: str, recording: dict) -> list[str]:
    top_speed = max(s["vy"] for s in recording["samples"] if s["y"] < 0)
    return [
        _caption(label, 46, "h-125", 0.25, 2.6, x="90"),
        _caption(f"{round(top_speed * KMH)} KM/H", 28, "h-70", 0.45, 2.6, x="92", color=AMBER),
    ]


def _caption(
    text: str,
    size: int,
    y: str,
    start: float,
    end: float,
    x: str = "(w-text_w)/2",
    color: str = "white",
) -> str:
    text = text.replace(":", "\\:").replace("'", "")
    alpha = f"clip(min((t-{start})/0.35\\,({end}-t)/0.35)\\,0\\,1)"
    return (
        f"drawtext=fontfile='{video.FONT}':text='{text}':fontsize={size}:fontcolor={color}"
        f":x={x}:y={y}:alpha='{alpha}':{SHADOW}"
    )


def _speedometer(name: str) -> str:
    return (
        f"sendcmd=f={name}.speed,drawtext@speed=fontfile='{video.FONT}':text='0 KM/H'"
        f":fontsize=40:fontcolor={AMBER}:x=w-text_w-90:y=h-95:{SHADOW}"
    )


def _write_speed_commands(path: Path, recording: dict, fps: int) -> None:
    samples = recording["samples"]
    times = [s["t"] for s in samples]
    speeds = [(s["vx"] ** 2 + s["vy"] ** 2 + s["vz"] ** 2) ** 0.5 * KMH for s in samples]
    shown = np.interp(recording["frameTimes"], times, speeds)
    lines = [
        f"{frame / fps:.3f} drawtext@speed reinit 'text={shown[frame]:.0f} KM/H';\n"
        for frame in range(0, len(shown), FRAMES_PER_SPEED)
    ]
    path.write_text("".join(lines), encoding="utf-8", newline="\n")


def _render_end_card(folder: Path, text: str, fps: int) -> None:
    caption = _caption(text, 44, "(h-text_h)/2", 0.3, END_CARD_SECONDS - 0.3)
    video.ffmpeg(
        *("-f", "lavfi", "-i", f"color=black:s={WIDTH}x{HEIGHT}:r={fps}:d={END_CARD_SECONDS}"),
        *("-vf", f"{caption},format=yuv420p", "-c:v", "libx264", "-crf", 17),
        "end.mp4",
        cwd=folder,
    )


def _join(folder: Path, names: list[str], video_name: str) -> None:
    clips = "".join(f"file '{name}.mp4'\n" for name in [*names, "end"])
    (folder / "list.txt").write_text(clips, encoding="utf-8", newline="\n")
    video.ffmpeg(
        *("-f", "concat", "-i", "list.txt", "-i", "score.wav"),
        *("-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart"),
        video_name,
        cwd=folder,
    )
