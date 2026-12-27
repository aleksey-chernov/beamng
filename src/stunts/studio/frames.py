"""The pictures the mod saves while filming: <user folder>/moviestunts/frames/<stunt>/<take>_0000.jpg"""

import time
from pathlib import Path

from stunts.studio import game, paths, video
from stunts.studio.errors import StuntError

MIN_ASPECT = 16 / 9


def folder(stunt: str) -> Path:
    path = game.work_folder() / "frames" / stunt
    path.mkdir(parents=True, exist_ok=True)
    return path


def pattern(stunt: str, take: str) -> Path:
    """For ffmpeg."""
    return folder(stunt) / f"{take}_%04d.jpg"


def picture(stunt: str, take: str, number: int) -> Path:
    return folder(stunt) / f"{take}_{number:04d}.jpg"


def clear(stunt: str, take: str) -> None:
    for old in folder(stunt).glob(f"{take}_*.jpg"):
        old.unlink()


def missing(stunt: str, take: str, count: int) -> int:
    """ffmpeg stops at the first missing picture without an error, so every one must be there."""
    return sum(not picture(stunt, take, number).exists() for number in range(count))


def wait_until_saved(stunt: str, take: str, count: int) -> None:
    """The game is still writing the last pictures when a take ends."""
    for _ in range(20):
        if not missing(stunt, take, count):
            return
        time.sleep(0.5)
    raise StuntError(
        f"{take}: {missing(stunt, take, count)} of {count} pictures are missing. "
        "If the game refused them for lack of GPU memory, lower superSampling."
    )


def blend(stunt: str, take: str, exposures: int) -> None:
    """Motion blur: every run of this many pictures becomes one, their average."""
    if exposures == 1:
        return
    single = sorted(folder(stunt).glob(f"{take}_*.jpg"))
    last = f"select='eq(mod(n,{exposures}),{exposures - 1})'"
    blended = folder(stunt) / f"blended_{take}_%04d.jpg"
    video.ffmpeg(
        *("-i", pattern(stunt, take), "-vf", f"tmix=frames={exposures},{last}"),
        *("-fps_mode", "passthrough", "-q:v", 1, "-start_number", 0, blended),
    )
    for old in single:
        old.unlink()
    for new in folder(stunt).glob(f"blended_{take}_*.jpg"):
        new.rename(new.with_name(new.name.removeprefix("blended_")))


def check_shape(stunt: str, take: str) -> None:
    width, height = video.size(picture(stunt, take, 0))
    if width / height < MIN_ASPECT - 0.01:
        raise StuntError(f"The game window is {width}x{height}; make it 16:9 or wider.")


def contact_sheet(stunt: str, take: str, count: int) -> Path:
    """Twenty evenly spaced pictures on one sheet, for a quick look."""
    sheet = paths.work_dir(stunt) / f"{take}.png"
    every = max(1, count // 20)
    tiles = f"select='not(mod(n,{every}))',scale=384:-1,tile=5x4"
    video.ffmpeg("-i", pattern(stunt, take), "-vf", tiles, "-frames:v", 1, sheet)
    return sheet
