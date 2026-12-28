"""Joins the filmed takes in the film's order, with the sound of your own clip under them if you have it."""

from pathlib import Path

from stunts.choreography.film import list_takes, picture_times
from stunts.studio import frames, paths, reference, titles, video
from stunts.studio.errors import StuntError
from stunts.studio.takes import choose

WIDTH, HEIGHT = 2560, 1088  # the shape of the clip's picture inside its border
GRADE = (
    f"crop=iw:trunc(iw*{HEIGHT}/{WIDTH}/2)*2,scale={WIDTH}:{HEIGHT}:flags=lanczos,"
    "eq=saturation=1.08:contrast=1.05,scale=out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p"
)
HD_COLOR = [
    "-color_range",
    "tv",
    "-colorspace",
    "bt709",
    "-color_primaries",
    "bt709",
    "-color_trc",
    "bt709",
]
SPARE = 5  # pictures; a take is rounded to whole ones and may end a little short of its cut
FADE = 1.0  # seconds; the last take ends in black and silence, before the end card


def edit(stunt: str, takes: list[str]) -> Path:
    scenes = paths.load(stunt, "scenes.json")
    chosen = in_film_order(choose(list_takes(stunt), takes))
    check_filmed(stunt, scenes, chosen)
    fps = scenes["fps"]

    inputs, graph = [], ""
    counts = picture_counts(chosen, fps)
    for i, (take, count) in enumerate(zip(chosen, counts, strict=True)):
        inputs += ["-framerate", fps, "-i", frames.pattern(stunt, take["name"])]
        graph += (
            f"[{i}:v]{GRADE},tpad=stop_mode=clone:stop={SPARE},trim=end_frame={count},"
            f"setpts=PTS-STARTPTS[take{i}];"
        )
    graph += "".join(f"[take{i}]" for i in range(len(chosen))) + f"concat=n={len(chosen)}"
    if takes:
        graph += "[v]"
    else:
        card = titles.end_card(scenes["end"], WIDTH, HEIGHT, fps)
        graph += (
            f",fade=t=out:st={sum(counts) / fps - FADE:.3f}:d={FADE}[film];"
            f"{card},scale=out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p[end];"
            "[film][end]concat=n=2[v]"
        )
    sound = []
    if not takes and (paths.REFS / f"{stunt}.mp4").exists():
        start, end = chosen[0]["film"][0], chosen[-1]["film"][1]
        inputs += ["-ss", start, "-t", end - start, "-i", reference.clip(stunt)]
        graph += f";[{len(chosen)}:a]afade=t=out:st={end - start - FADE:.2f}:d={FADE},apad=pad_dur={titles.END_CARD_SECONDS}[a]"
        sound = ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    movie = paths.work_dir(stunt) / "joined.mp4"
    video.ffmpeg(
        *inputs,
        *("-filter_complex", graph, "-map", "[v]", *sound),
        *("-c:v", "libx264", "-crf", 17, "-preset", "medium", *HD_COLOR, "-movflags", "+faststart"),
        movie,
    )
    if takes:
        return movie.replace(paths.out_dir(stunt) / "test.mp4")
    return paths.publish(movie, stunt)


def in_film_order(takes: list[dict]) -> list[dict]:
    return sorted(takes, key=lambda take: take["film"][0])


def picture_counts(takes: list[dict], fps: int) -> list[int]:
    """How long each take lasts. Rounding the cuts and not the lengths keeps the last take on the music."""
    start = takes[0]["film"][0]
    cuts = [[round((moment - start) * fps) for moment in take["film"]] for take in takes]
    return [until - since for since, until in cuts]


def check_filmed(stunt: str, scenes: dict, takes: list[dict]) -> None:
    unfilmed = [
        take["name"]
        for take in takes
        if frames.missing(stunt, take["name"], len(picture_times(scenes, take)))
    ]
    if unfilmed:
        raise StuntError(f"Not filmed yet. Run: stunts film {stunt} {' '.join(unfilmed)}")
