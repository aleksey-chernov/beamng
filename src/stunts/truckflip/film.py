"""Films the flip shot by shot with the solved cameras, and checks that each take matches the film."""

from stunts.studio import frames, game, graphics, paths, video
from stunts.studio.errors import LostRun, StuntError
from stunts.studio.takes import choose
from stunts.truckflip.recording import Flight

EXTENSION = "truckflip"
FILMING_TIMEOUT = 290
FLIGHT_TIMEOUT = 25
MAX_TRIES = 3
MAX_ANGLE_DIFFERENCE = 8  # degrees; the approved take stayed within about 3
MAX_SIDEWAYS = 3  # metres
RIGHT, UP = 0, 2  # in street coordinates
UPSIDE_DOWN = -0.8  # height of the vehicle's up vector; -1 is flat on the roof


class BadTake(StuntError):
    """The flip went wrong, so it is worth another try."""


def list_takes(stunt: str) -> list[dict]:
    return paths.load(stunt, "shots.json")


def film(stunt: str, names: list[str], draft: bool) -> None:
    shots = choose(list_takes(stunt), names)
    game.load_extension(EXTENSION)
    with graphics.filming(draft):
        failed = [shot["name"] for shot in shots if not film_until_good(stunt, shot, draft)]
    if failed:
        raise StuntError(f"{', '.join(failed)} failed {MAX_TRIES} times; see the verdicts above.")


def fly(stunt: str) -> None:
    """Fly each shot at its own place on the street without filming, for solve."""
    game.load_extension(EXTENSION)
    settings = paths.load(stunt, "stunt.json")
    for name in settings["sites"]:
        recording = game.run(EXTENSION, shot_config(settings, name), FLIGHT_TIMEOUT)
        paths.save(paths.work_dir(stunt) / f"flight_{name}.json", recording)
        check_on_roof(recording["samples"])
        print(f"{name}: test flight on its roof")


def film_until_good(stunt: str, shot: dict, draft: bool) -> bool:
    for attempt in range(1, MAX_TRIES + 1):
        try:
            print(f"{shot['name']}: {film_once(stunt, shot, draft)}", flush=True)
            return True
        except (BadTake, LostRun) as problem:
            print(f"{shot['name']}: try {attempt} FAILED, {problem}", flush=True)
    return False


def film_once(stunt: str, shot: dict, draft: bool) -> str:
    name, count = shot["name"], len(shot["frames"])
    settings = paths.load(stunt, "stunt.json")
    config = shot_config(settings, name)
    config["capture"] = {
        "name": f"{stunt}/{name}",
        "cam": shot["cam"],
        "frames": shot["frames"],
        "rate": settings["rate"],
        "superSampling": 1 if draft else settings["superSampling"],
    }
    frames.clear(stunt, name)
    recording = game.run(EXTENSION, config, FILMING_TIMEOUT)
    paths.save(paths.work_dir(stunt) / f"{name}.json", recording)
    frames.wait_until_saved(stunt, name, count)
    frames.check_shape(stunt, name)
    frames.contact_sheet(stunt, name, count)
    return judge(recording, shot, paths.load(stunt, "marks.json"))


def shot_config(settings: dict, name: str) -> dict:
    return {
        **settings,
        "site": settings["sites"][name],
        "lights": settings["lights"][name],
        "scenery": settings["scenery"][name],
    }


def judge(recording: dict, shot: dict, marks: dict) -> str:
    """The verdict on a good take; raises BadTake for a bad one."""
    film_start, film_end = shot["film"]
    if film_end > marks["landing"]:
        check_on_roof(recording["samples"])
        ending = "on its roof"
    else:
        ending = "cut while it stands on its nose"
    film_angles = next(s["trailerAngles"] for s in marks["shots"] if s["name"] == shot["name"])
    difference = largest_angle_difference(recording, film_start, film_angles)
    verdict = f"{ending}, trailer within {difference:.1f} degrees of the film"
    if difference > MAX_ANGLE_DIFFERENCE:
        raise BadTake(f"{verdict}, more than {MAX_ANGLE_DIFFERENCE}")
    return verdict


def check_on_roof(samples: list[dict]) -> None:
    faults = roof_faults(samples)
    if faults:
        raise BadTake(", ".join(faults))


def roof_faults(samples: list[dict]) -> list[str]:
    """Why the rig does not lie as in the film: on its roof, coupled, in line. Empty if it does."""
    last = samples[-1]
    sideways = max(abs(sample["truck"]["p"][RIGHT]) for sample in samples)
    faults = [
        f"{part} not on its roof (up is {last[part]['u'][UP]:.2f})"
        for part in ("truck", "trailer")
        if last[part]["u"][UP] >= UPSIDE_DOWN
    ]
    if not last.get("coupled"):
        faults.append("trailer came off")
    if sideways >= MAX_SIDEWAYS:
        faults.append(f"{sideways:.1f} m sideways")
    return faults


def largest_angle_difference(
    recording: dict, film_start: float, film_angles: list[list[float]]
) -> float:
    """At the pictures nearest to the film's measured angles, in degrees."""
    flight, picture_times = Flight(recording), recording["times"]
    differences = []
    for film_time, film_angle in film_angles:
        picture = min(round((film_time - film_start) * video.FPS), len(picture_times) - 1)
        differences.append(abs(flight.trailer_angle(picture_times[picture]) - film_angle))
    return max(differences)
