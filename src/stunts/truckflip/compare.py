"""Puts the game next to your own clip of the film. The results hold film footage, so they stay in out/."""

from pathlib import Path

from stunts.studio import frames, paths, reference, video
from stunts.studio.errors import StuntError
from stunts.truckflip.edit import check_filmed, running_time


def compare(stunt: str) -> Path:
    marks = paths.load(stunt, "marks.json")
    shots = paths.load(stunt, "shots.json")
    clip = reference.clip(stunt)
    check_clip(clip, marks)
    check_filmed(stunt, shots)
    movie = edited_movie(stunt, shots)
    left, top, width, height = marks["clip"]["border"]
    crop = f"crop={width}:{height}:{left}:{top}"
    print(compare_stills(stunt, clip, crop, marks))
    return compare_videos(stunt, clip, crop, movie, shots)


def check_clip(clip: Path, marks: dict) -> None:
    """The marks are pixels and seconds of one recording, so another one has to match it."""
    needed_size, needed_seconds = tuple(marks["clip"]["size"]), marks["shots"][-1]["to"]
    size, seconds = video.size(clip), video.duration(clip)
    if size != needed_size or seconds < needed_seconds:
        raise StuntError(
            f"{clip} is {size[0]}x{size[1]} and {seconds:.1f} s long. The marks need a clip of "
            f"{needed_size[0]}x{needed_size[1]}, at least {needed_seconds} s long: "
            f"{marks['clip']['about']}."
        )


def edited_movie(stunt: str, shots: list[dict]) -> Path:
    movie = paths.out_dir(stunt) / f"{stunt}.mp4"
    first_pictures = [frames.picture(stunt, shot["name"], 0) for shot in shots]
    if not movie.exists() or any(newer(picture, movie) for picture in first_pictures):
        raise StuntError(f"Not edited since it was filmed. Run: stunts edit {stunt}")
    return movie


def newer(file: Path, other: Path) -> bool:
    return file.stat().st_mtime > other.stat().st_mtime


def compare_videos(stunt: str, clip: Path, crop: str, movie: Path, shots: list[dict]) -> Path:
    """Film above, game below."""
    comparison = paths.out_dir(stunt) / f"{stunt}_compare.mp4"
    stacked = (
        f"[0]{crop},scale=1280:720,setsar=1,fps={video.FPS}[film];"
        "[1]scale=1280:720,setsar=1[game];"
        "[film][game]vstack=shortest=1[v]"
    )
    video.ffmpeg(
        *("-ss", shots[0]["film"][0], "-t", running_time(shots), "-i", clip),
        *("-i", movie),
        *("-filter_complex", stacked),
        *("-map", "[v]", "-map", "1:a"),
        *("-c:v", "libx264", "-crf", 19, "-c:a", "copy"),
        *("-movflags", "+faststart"),
        comparison,
    )
    return comparison


def compare_stills(stunt: str, clip: Path, crop: str, marks: dict) -> Path:
    """Film, game and a 50% overlay of both, one column for each marked moment."""
    sheet = paths.out_dir(stunt) / "compare.png"
    moments = [(shot, mark["at"]) for shot in marks["shots"] for mark in shot["marks"]]
    pictures = []
    columns = ""
    for i, (shot, time) in enumerate(moments):
        number = round((time - shot["from"]) * video.FPS)
        pictures += ["-ss", time, "-i", clip, "-i", frames.picture(stunt, shot["name"], number)]
        columns += (
            f"[{2 * i}]trim=end_frame=1,{crop},scale=640:360,setsar=1,split[film{i}][under{i}];"
            f"[{2 * i + 1}]crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale=640:360,setsar=1,"
            f"eq=gamma=1.5,split[game{i}][over{i}];"
            f"[under{i}][over{i}]blend=all_mode=average[both{i}];"
            f"[film{i}][game{i}][both{i}]vstack=inputs=3[column{i}];"
        )
    joined = "".join(f"[column{i}]" for i in range(len(moments)))
    layout = f"{columns}{joined}hstack=inputs={len(moments)}"
    video.ffmpeg(*pictures, "-filter_complex", layout, "-frames:v", 1, sheet)
    return sheet
