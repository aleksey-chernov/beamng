"""Sends cars over the ramp without filming, to find the speed at which each one lands."""

from stunts.ramp_jump import flight
from stunts.ramp_jump.cars import check_known, load_cars
from stunts.ramp_jump.film import CATCH_UP
from stunts.ramp_jump.landing import describe, landed
from stunts.studio import game, paths
from stunts.studio.errors import StuntError


def tune(stunt: str, requests: list[str], live: bool) -> None:
    """Each request is a car, for its tuned speed, or car=speed."""
    plan = paths.load(stunt, "stunt.json")
    tuned = plan["speeds"]
    requests = requests or list(tuned)
    flights = [_parse_request(request, tuned) for request in requests]
    # flights differ slightly at normal speed, so they are judged at the speed used for filming
    time_scale = 1 if live else filming_time_scale(paths.load(stunt, "trailer.json"))

    game.load_extension(flight.EXTENSION)
    cars, missed = load_cars(), []
    for request, (car, speed) in zip(requests, flights, strict=True):
        flown_speed = tuned[car] if speed is None else speed
        recording = flight.fly(plan, cars[car], flown_speed, timeScale=time_scale)
        print(f"{request:14}", describe(recording), flush=True)
        if speed is None and not landed(recording):
            missed.append(car)
    if missed:
        raise StuntError(f"Missed the landing at the tuned speed: {', '.join(missed)}")


def filming_time_scale(trailer: dict) -> float:
    return trailer["rate"] * CATCH_UP / trailer["fps"]


def _parse_request(request: str, tuned: dict) -> tuple[str, float | None]:
    car, _, speed = request.partition("=")
    check_known([car])
    if speed:
        try:
            return car, float(speed)
        except ValueError:
            raise StuntError(f"{request}: the speed must be a number in m/s") from None
    if car not in tuned:
        raise StuntError(f"{car} has no tuned speed for this stunt. Try one, such as {car}=25")
    return car, None
