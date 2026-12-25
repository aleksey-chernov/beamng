"""Sends one car over the ramp and returns the recording of its flight."""

from stunts.studio import game

EXTENSION = "rampjump"


def fly(plan: dict, car: dict, speed: float, timeout: float = 120, **extra) -> dict:
    config = {key: plan[key] for key in ("site", "ramp", "runUp", "duration")}
    config["car"] = car
    config["speed"] = speed
    if "launch" in plan and speed:
        config["launch"] = [
            [fraction * speed, acceleration] for fraction, acceleration in plan["launch"]
        ]
    return game.run(EXTENSION, config | extra, timeout)
