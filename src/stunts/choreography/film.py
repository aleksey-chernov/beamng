"""Films the takes, and checks that every car kept to its path and time without touching anything."""

import numpy as np

from stunts.choreography import route
from stunts.studio import frames, game, graphics, paths
from stunts.studio.errors import LostRun, StuntError
from stunts.studio.takes import choose

EXTENSION = "choreography"
FILMING_TIMEOUT = 290
SLOWEST = 0.6  # seconds for each full-quality exposure; the usual is 0.3
MAX_TRIES = 3
MOST_DAMAGE = 50  # the game's own measure; a scraped bumper is some hundreds
FARTHEST_OFF = 5  # metres from its place in the plan; a car that really slides runs up to 4 m late


class BadTake(StuntError):
    """A car crashed or missed its cue, so it is worth another try."""


def list_takes(stunt: str) -> list[dict]:
    takes = paths.load(stunt, "scenes.json")["takes"]
    cars = {take["name"]: take["cars"] for take in takes if "cars" in take}
    return [
        {"cars": cars[take["carsFrom"]], **take} if "carsFrom" in take else take for take in takes
    ]


def film(stunt: str, names: list[str], draft: bool) -> None:
    scenes = paths.load(stunt, "scenes.json")
    if draft:
        scenes["superSampling"] = 1
        scenes["exposures"] = 1
    takes = choose(list_takes(stunt), names)
    game.load_extension(EXTENSION)
    with graphics.filming(draft):
        failed = [take["name"] for take in takes if not _film_until_good(stunt, scenes, take)]
    if failed:
        raise StuntError(f"{', '.join(failed)} failed {MAX_TRIES} times; see the verdicts above.")


def show(stunt: str, names: list[str]) -> None:
    """Plays the takes in the game itself, in the film's order, through the film's cameras."""
    scenes = paths.load(stunt, "scenes.json")
    takes = sorted(choose(list_takes(stunt), names), key=lambda take: take["film"])
    game.load_extension(EXTENSION)
    try:
        with graphics.filming(draft=True):
            for take in takes:
                print(take["name"], flush=True)
                config = config_for(paths.load(stunt, "stunt.json"), take)
                step = take.get("speedUp", scenes["speedUp"]) / scenes["fps"]
                config["capture"] = {"cam": take["camera"], "live": {"step": step}}
                if "mount" in take:
                    config["capture"]["mount"] = take["mount"]
                game.run(EXTENSION, config, FILMING_TIMEOUT)
    finally:
        game.lua(f"extensions.moviestunts_{EXTENSION}.clear() return 1")


def picture_times(scenes: dict, take: dict) -> list[float]:
    """Simulated seconds. The film was sped up, so its pictures lie further apart than 1/fps."""
    step = take.get("speedUp", scenes["speedUp"]) / scenes["fps"]
    return [round(i * step, 5) for i in range(round(take["seconds"] / step))]


def exposures(scenes: dict, take: dict) -> tuple[list[float], list[float]]:
    """When each exposure is taken, and at which picture the camera then is. Several exposures make one blurred picture."""
    step = take.get("speedUp", scenes["speedUp"]) / scenes["fps"]
    count, shutter = scenes["exposures"], scenes["shutter"]
    pictures = [
        i + shutter * n / count
        for i in range(len(picture_times(scenes, take)))
        for n in range(count)
    ]
    return [round(picture * step, 5) for picture in pictures], [round(p, 3) for p in pictures]


def _film_until_good(stunt: str, scenes: dict, take: dict) -> bool:
    for attempt in range(1, MAX_TRIES + 1):
        try:
            print(f"{take['name']}: {_film_once(stunt, scenes, take)}", flush=True)
            return True
        except (BadTake, LostRun) as problem:
            print(f"{take['name']}: try {attempt} FAILED, {problem}", flush=True)
    return False


def _film_once(stunt: str, scenes: dict, take: dict) -> str:
    name, count = take["name"], len(picture_times(scenes, take))
    times, camera_pictures = exposures(scenes, take)
    config = config_for(paths.load(stunt, "stunt.json"), take)
    config["capture"] = {
        "name": f"{stunt}/{name}",
        "cam": take["camera"],
        "frames": times,
        "camAt": camera_pictures,
        "rate": scenes["rate"],
        "superSampling": scenes["superSampling"],
        **({"mount": take["mount"]} if "mount" in take else {}),
    }
    frames.clear(stunt, name)
    timeout = max(FILMING_TIMEOUT, len(times) * SLOWEST)
    recording = game.run(EXTENSION, config, timeout)
    paths.save(paths.work_dir(stunt) / f"{name}.json", recording)
    frames.wait_until_saved(stunt, name, len(times))
    frames.check_shape(stunt, name)
    frames.blend(stunt, name, scenes["exposures"])
    frames.contact_sheet(stunt, name, count)
    return judge(recording, {name: config["cars"][name] for name in take["cars"]})


def config_for(settings: dict, take: dict) -> dict:
    cars = {
        name: {
            **settings["cars"][name],
            "path": route.timed(car),
            "handbrake": car.get("handbrake", []),
            "driver": car.get("driver", {}),
        }
        for name, car in take["cars"].items()
    }
    for name, (x, y, heading) in take.get("parked", {}).items():
        ahead = {"t": 1, "x": x + np.sin(np.radians(heading)), "y": y + np.cos(np.radians(heading))}
        path = [{"t": 0, "x": x, "y": y}, ahead]
        cars[name] = {**settings["cars"][name], "path": path, "handbrake": [], "isParked": True}
    scenery = settings["scenery"]
    scenery = {**scenery, "props": scenery.get("props", []) + take.get("props", [])}
    return {
        "site": settings["site"],
        "driverSeat": settings["driverSeat"],
        "driverOutfit": settings["driverOutfit"],
        "colonnade": settings["colonnade"],
        "scenery": scenery,
        "plateDesign": settings["plateDesign"],
        "kickers": take.get("kickers", []),
        **({"fireRing": take["fireRing"]} if "fireRing" in take else {}),
        "cars": cars,
        "duration": take["seconds"],
    }


def judge(recording: dict, cars: dict) -> str:
    """The verdict on a good take; raises BadTake for a bad one."""
    faults, verdicts = [], []
    for name, car in cars.items():
        until = route.on_path_until(car)
        driven = [sample for sample in recording["samples"] if sample["t"] <= until]
        off = distance_off(driven, name, car["path"])
        damage = damage_taken(recording["samples"], name)
        verdicts.append(f"{name} {off:.1f} m off")
        if off > FARTHEST_OFF:
            faults.append(f"{name} was {off:.1f} m off its cue")
        if damage > MOST_DAMAGE:
            faults.append(f"{name} hit something (damage {damage:.0f})")
    if faults:
        raise BadTake(", ".join(faults))
    return ", ".join(verdicts)


def damage_taken(samples: list[dict], name: str) -> float:
    """The Moskvich already counts as damaged when it appears, so only the rise matters."""
    return samples[-1]["cars"][name]["damage"] - samples[0]["cars"][name]["damage"]


def distance_off(samples: list[dict], name: str, path: list[dict]) -> float:
    """The farthest that a car was from its place in the plan while the camera ran."""
    filmed = [s for s in samples if 0 <= s["t"] <= path[-1]["t"]]
    if not filmed:  # it was already spinning when the shot began
        return 0.0
    clock, times = [s["t"] for s in filmed], [p["t"] for p in path]
    planned = [np.interp(clock, times, [p[axis] for p in path]) for axis in ("x", "y")]
    actual = [np.array([s["cars"][name][axis] for s in filmed]) for axis in ("x", "y")]
    return float(np.hypot(actual[0] - planned[0], actual[1] - planned[1]).max())
