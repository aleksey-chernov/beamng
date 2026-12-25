"""Films the takes of a trailer. Every cut in a take is the same continuous jump."""

from stunts.ramp_jump import flight
from stunts.ramp_jump.cars import load_cars
from stunts.ramp_jump.flight import line_of
from stunts.ramp_jump.landing import describe, landed
from stunts.ramp_jump.takes import is_title, must_land, recording_path
from stunts.studio import frames, game, graphics, paths
from stunts.studio.errors import StuntError
from stunts.studio.takes import choose

TRIES = 3
TIMEOUT = 250
# simulated seconds: the last cut should end a take, not the time limit
SHORTEST_LIMIT, SPARE_TIME = 12, 3
CATCH_UP = 2  # the game runs this much faster between pictures, to make up for the stops


def film(stunt: str, takes: list[str], draft: bool) -> None:
    trailer = paths.load(stunt, "trailer.json")
    chosen = choose(trailer["takes"], takes)
    if draft:
        trailer["superSampling"] = 1
    plan = paths.load(stunt, "stunt.json")
    plan["duration"] = max(SHORTEST_LIMIT, plan["duration"] + SPARE_TIME)

    game.load_extension(flight.EXTENSION)
    with graphics.filming(draft):
        missed = [
            take["name"] for take in chosen if not _film_until_good(stunt, plan, trailer, take)
        ]
    if missed:
        raise StuntError(f"No good landing in {TRIES} tries: {', '.join(missed)}")


def _film_until_good(stunt: str, plan: dict, trailer: dict, take: dict) -> bool:
    for _ in range(TRIES):
        recording = _film_once(stunt, plan, trailer, take)
        if not must_land(take) or landed(recording):
            return True
    return False


def _film_once(stunt: str, plan: dict, trailer: dict, take: dict) -> dict:
    name, car = take["name"], take["car"]
    recording_path(stunt, take).unlink(missing_ok=True)
    frames.clear(stunt, name)
    recording = flight.fly(
        plan,
        load_cars()[car],
        take["speed"] if "speed" in take else plan["speeds"][car],
        timeout=TIMEOUT,
        **({"offsetX": take["offsetX"]} if "offsetX" in take else line_of(plan, car)),
        capture=_capture(stunt, trailer, take),
    )
    paths.save(recording_path(stunt, take), recording)
    count = recording["frames"]
    frames.wait_until_saved(stunt, name, count)
    frames.check_shape(stunt, name)
    frames.contact_sheet(stunt, name, count)
    description = "" if is_title(take) else describe(recording)
    print(f"{name}: {count} frames", description, flush=True)
    return recording


def _capture(stunt: str, trailer: dict, take: dict) -> dict:
    return {
        "name": f"{stunt}/{take['name']}",
        "fps": trailer["fps"],
        "rate": trailer["rate"],
        "catchUp": CATCH_UP,
        "superSampling": trailer["superSampling"],
        "shots": [_shot(trailer["cameras"], camera, options) for camera, options in take["cuts"]],
    }


def _shot(cameras: dict, camera: str, options: dict) -> dict:
    if camera == "skip":
        return {"skip": True, **options}
    return {"cam": cameras[camera], "slow": 1, **options}
