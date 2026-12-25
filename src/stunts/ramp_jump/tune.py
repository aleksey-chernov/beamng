"""Sends cars over the ramp without filming, to find the speed at which each one lands."""

from typing import NamedTuple

from stunts.ramp_jump import flight
from stunts.ramp_jump.cars import check_known, load_cars
from stunts.ramp_jump.film import CATCH_UP
from stunts.ramp_jump.landing import describe, landed
from stunts.studio import game, paths
from stunts.studio.errors import StuntError


class Request(NamedTuple):
    car: str
    speed: float
    line: dict
    is_tuned: bool


def tune(stunt: str, requests: list[str], live: bool) -> None:
    """Each request is a car, for its tuned speed and steering, or car=speed, or car=speed@offsetX,steerLeft."""
    plan = paths.load(stunt, "stunt.json")
    requests = requests or list(plan["speeds"])
    flights = [parse_request(request, plan) for request in requests]
    # flights differ slightly at normal speed, so they are judged at the speed used for filming
    time_scale = 1 if live else filming_time_scale(paths.load(stunt, "trailer.json"))

    game.load_extension(flight.EXTENSION)
    cars, missed = load_cars(), []
    for text, request in zip(requests, flights, strict=True):
        recording = flight.fly(
            plan,
            cars[request.car],
            request.speed,
            **request.line,
            timeScale=time_scale,
        )
        print(f"{text:20}", describe(recording), flush=True)
        if request.is_tuned and not landed(recording):
            missed.append(request.car)
    if missed:
        raise StuntError(f"Missed the landing at the tuned speed: {', '.join(missed)}")


def filming_time_scale(trailer: dict) -> float:
    return trailer["rate"] * CATCH_UP / trailer["fps"]


def parse_request(text: str, plan: dict) -> Request:
    car, _, values = text.partition("=")
    check_known([car])
    line = flight.line_of(plan, car)
    if values:
        speed, _, tried = values.partition("@")
        try:
            if tried:
                line = dict(zip(line, map(float, tried.split(",")), strict=True))
            return Request(car, float(speed), line, is_tuned=False)
        except ValueError:
            raise StuntError(f"{text}: write it as {car}=25 or {car}=25@-0.6,0.1") from None
    if car not in plan["speeds"]:
        raise StuntError(f"{car} has no tuned speed for this stunt. Try one, such as {car}=25")
    return Request(car, plan["speeds"][car], line, is_tuned=True)
