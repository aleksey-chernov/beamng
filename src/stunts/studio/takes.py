from stunts.studio.errors import StuntError


def choose(takes: list[dict], names: list[str]) -> list[dict]:
    """The named takes in the order they are filmed; all of them if none is named."""
    known = [take["name"] for take in takes]
    if unknown := [name for name in names if name not in known]:
        raise StuntError(f"Unknown take {', '.join(unknown)}. There are: {', '.join(known)}")
    return [take for take in takes if not names or take["name"] in names]
