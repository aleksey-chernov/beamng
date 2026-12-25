"""Finds places for a stunt on the level that is open in the game."""

from pathlib import Path

from stunts.studio import game

SEARCHES = ("road", "street")


def scout(kind: str) -> str:
    """road: straight, level and clear. street: straight, between tall buildings, open to the sky."""
    return game.lua((Path(__file__).parent / f"scout_{kind}.lua").read_text(encoding="utf-8"))
