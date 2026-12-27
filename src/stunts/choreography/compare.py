"""Puts the takes under the same seconds of your own clip. The result holds film footage, so it stays in out/."""

from pathlib import Path

from stunts.choreography.edit import GRADE, SPARE, check_filmed, in_film_order
from stunts.choreography.film import list_takes
from stunts.studio import frames, paths, reference, video

WIDTH, HEIGHT = 1280, 544


def compare(stunt: str) -> Path:
    scenes, takes = paths.load(stunt, "scenes.json"), in_film_order(list_takes(stunt))
    check_filmed(stunt, scenes, takes)
    start, end = takes[0]["film"][0], takes[-1]["film"][1]
    inputs = ["-ss", start, "-t", end - start, "-i", reference.clip(stunt)]
    left, top, width, height = scenes["clipBorder"]
    size = f"scale={WIDTH}:{HEIGHT}:flags=lanczos,setsar=1,format=yuv420p"
    graph = (
        f"[0:v]crop={width}:{height}:{left}:{top},{size},fps={scenes['fps']}{_label('FILM')}[film];"
    )
    parts, clock = [], start
    for i, take in enumerate(takes, 1):
        since, until = take["film"]
        if since > clock:
            graph += _gap(f"gap{i}", since - clock, scenes["fps"])
            parts.append(f"[gap{i}]")
        inputs += ["-framerate", scenes["fps"], "-i", frames.pattern(stunt, take["name"])]
        graph += f"[{i}:v]{GRADE},{size},tpad=stop_mode=clone:stop={SPARE},trim=duration={until - since:.3f}{_label('GAME')}[take{i}];"
        parts.append(f"[take{i}]")
        clock = until
    graph += f"{''.join(parts)}concat=n={len(parts)}[game];[film][game]vstack=shortest=1[v]"
    comparison = paths.out_dir(stunt) / f"{stunt}_compare.mp4"
    video.ffmpeg(
        *inputs,
        *("-filter_complex", graph, "-map", "[v]", "-map", "0:a?"),
        *("-c:v", "libx264", "-crf", 20, "-c:a", "aac", "-movflags", "+faststart"),
        comparison,
    )
    return comparison


def _gap(name: str, seconds: float, fps: int) -> str:
    return (
        f"color=0x181818:s={WIDTH}x{HEIGHT}:r={fps}:d={seconds:.3f},setsar=1,format=yuv420p,"
        f"drawtext=fontfile='{video.FONT}':text='shot not made yet':fontsize=36:fontcolor=0x909090:"
        f"x=(w-tw)/2:y=(h-th)/2[{name}];"
    )


def _label(text: str) -> str:
    return (
        f",drawtext=fontfile='{video.FONT}':text='{text}':fontsize=28:fontcolor=white:"
        "box=1:boxcolor=black@0.5:boxborderw=8:x=16:y=16"
    )
