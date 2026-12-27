"""The whole set with its ramps, one of the stunt's cars to drive, and others parked beside the ring."""

from stunts.choreography.film import EXTENSION, list_takes
from stunts.studio import paths
from stunts.studio.errors import StuntError
from stunts.studio.playground import Playground


def playground(stunt: str, car: str | None = None) -> Playground:
    """The ramps and parked cars stand where the takes named in the settings had them."""
    settings = paths.load(stunt, "stunt.json")
    place = settings["playground"]
    car = car or place["car"]
    if car not in settings["cars"]:
        raise StuntError(f"No car named {car}. There are: {', '.join(settings['cars'])}")
    takes = [take for take in list_takes(stunt) if take["name"] in place["rampsFrom"]]
    parked = {name: spot for take in takes for name, spot in take.get("parked", {}).items()}
    parked.pop(car, None)
    places = {car: place["start"], **parked}
    config = {
        **{key: settings[key] for key in ("site", "colonnade", "scenery", "plateDesign")},
        "kickers": [kicker for take in takes for kicker in take["kickers"]],
        "fireRing": next(take["fireRing"] for take in takes if "fireRing" in take),
        "cars": [{**settings["cars"][name], "place": spot} for name, spot in places.items()],
    }
    return Playground(EXTENSION, config, place["tip"])
