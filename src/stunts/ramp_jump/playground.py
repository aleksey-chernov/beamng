"""The ramp, and a car at the start of a long run-up."""

from stunts.ramp_jump.cars import check_known, load_cars
from stunts.ramp_jump.flight import EXTENSION
from stunts.studio import paths
from stunts.studio.playground import Playground

KMH = 3.6  # for each m/s


def playground(stunt: str, car: str | None = None) -> Playground:
    plan = paths.load(stunt, "stunt.json")
    place, speeds = plan["playground"], plan["speeds"]
    car = car or next(iter(speeds))
    check_known([car])
    config = {
        "site": plan["site"],
        "ramp": plan["ramp"],
        "runUp": place["runUp"],
        "car": load_cars()[car],
    }
    if "push" in place:
        fastest = speeds.get(car, max(speeds.values()))
        config["boost"] = {"speed": fastest, "acceleration": place["push"], "runUp": place["runUp"]}
    landed = ", ".join(f"{name} {speed * KMH:.0f}" for name, speed in speeds.items())
    tip = f"Drive straight at the ramp. Speeds that landed on film, in km/h: {landed}."
    return Playground(EXTENSION, config, tip)
