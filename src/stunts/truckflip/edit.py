"""Grades the filmed shots, joins them and lays the sound under them."""

from pathlib import Path

from stunts.studio import frames, paths, sound, video
from stunts.studio.errors import StuntError
from stunts.studio.takes import choose
from stunts.truckflip.score import score

GRADE = (
    "crop='min(iw,ih*16/9)':ih,scale=1920:1080:flags=lanczos,"
    "eq=gamma=1.65:contrast=1.1:saturation=1.1,"
    "colorbalance=rs=0.03:gs=-0.03:bs=0.05:rm=0.03:bm=0.01:rh=0.05:gh=-0.01:bh=-0.04,"
    "vignette=PI/9,noise=alls=5:allf=t,unsharp=5:5:0.4,setsar=1,format=yuv420p"
)


def edit(stunt: str, takes: list[str]) -> Path:
    shots = choose(paths.load(stunt, "shots.json"), takes)
    check_filmed(stunt, shots)
    folder = paths.work_dir(stunt)
    soundtrack = folder / "score.wav"
    write_soundtrack(stunt, shots, soundtrack)
    movie = folder / "joined.mp4"
    join(stunt, shots, soundtrack, movie)
    if takes:
        return movie.replace(paths.out_dir(stunt) / "test.mp4")
    return paths.publish(movie, stunt)


def check_filmed(stunt: str, shots: list[dict]) -> None:
    unfilmed = [
        shot["name"] for shot in shots if frames.missing(stunt, shot["name"], len(shot["frames"]))
    ]
    if unfilmed:
        raise StuntError(f"Not filmed yet. Run: stunts film {stunt} {' '.join(unfilmed)}")


def running_time(shots: list[dict]) -> float:
    return sum(len(shot["frames"]) for shot in shots) / video.FPS


def write_soundtrack(stunt: str, shots: list[dict], path: Path) -> None:
    marks = paths.load(stunt, "marks.json")
    start = shots[0]["film"][0]
    mix = score(running_time(shots), marks["lift"] - start, marks["crashSound"] - start)
    sound.write_wav(path, mix)


def join(stunt: str, shots: list[dict], soundtrack: Path, movie: Path) -> None:
    pictures = []
    for shot in shots:
        pictures += ["-framerate", video.FPS, "-i", frames.pattern(stunt, shot["name"])]
    count = len(shots)
    graded = "".join(f"[{i}]{GRADE}[shot{i}];" for i in range(count))
    joined = "".join(f"[shot{i}]" for i in range(count)) + f"concat=n={count}[v]"
    video.ffmpeg(
        *pictures,
        *("-i", soundtrack),
        *("-filter_complex", graded + joined),
        *("-map", "[v]", "-map", f"{count}:a"),
        *("-c:v", "libx264", "-crf", 20, "-preset", "medium"),
        *("-c:a", "aac", "-b:a", "192k"),
        *("-movflags", "+faststart"),
        movie,
    )
