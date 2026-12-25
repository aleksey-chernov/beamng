"""The cars that can jump, listed in cars.json."""

import json
from pathlib import Path

from stunts.ramp_jump import flight
from stunts.studio import game, paths
from stunts.studio.errors import StuntError

CARS = Path(__file__).with_name("cars.json")
SHORTEST_RUN = 0.1  # seconds; the car is measured before it is let go


def load_cars() -> dict:
    return json.loads(CARS.read_text(encoding="utf-8"))


def save_cars(cars: dict) -> None:
    lines = [f'  "{name}": {json.dumps(car)}' for name, car in cars.items()]
    CARS.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")


def check_known(names: list[str]) -> None:
    known = load_cars()
    if unknown := [name for name in names if name not in known]:
        raise StuntError(f"{', '.join(unknown)} not in {CARS}. It has: {', '.join(known)}")


def measure(names: list[str]) -> None:
    """Store how far each car's reference point sits from its centreline."""
    check_known(names)
    cars = load_cars()
    plan = paths.load("corkscrew", "stunt.json") | {"duration": SHORTEST_RUN}
    game.load_extension(flight.EXTENSION)
    for name in names:
        recording = flight.fly(plan, cars[name], speed=0)
        cars[name]["refOffsetX"] = round(-recording["cg"]["r"], 3)
        height = round(recording["cgHeight"], 3)
        print(name, cars[name]["refOffsetX"], "cg height", height, flush=True)
    save_cars(cars)
