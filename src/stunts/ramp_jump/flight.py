"""Sends one car over the ramp and returns the recording of its flight."""

from stunts.studio import game

EXTENSION = "rampjump"


def line_of(plan: dict, car: str) -> dict:
    """How a car takes the ramp: metres right of the centreline, and how far it steers left on the twist."""
    offset_x, steer_left = plan.get("lines", {}).get(car, [0, 0])
    return {"offsetX": offset_x, "steerLeft": steer_left}


def fly(plan: dict, car: dict, speed: float, timeout: float = 120, **extra) -> dict:
    config = {key: plan[key] for key in ("site", "ramp", "runUp", "duration")}
    config["car"] = car
    config["speed"] = speed
    if "launch" in plan and speed:
        config["launch"] = [
            [fraction * speed, acceleration] for fraction, acceleration in plan["launch"]
        ]
    return game.run(EXTENSION, config | extra, timeout)
