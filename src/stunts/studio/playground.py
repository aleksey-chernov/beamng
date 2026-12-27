"""A stunt's set for a person to drive on, with nothing directed or filmed."""

from typing import NamedTuple

from stunts.studio import game, paths


class Playground(NamedTuple):
    extension: str
    config: dict
    tip: str


def build(playground: Playground) -> None:
    game.load_extension(playground.extension)
    paths.save(game.work_folder() / "config.json", playground.config)
    game.lua(
        f"extensions.moviestunts_{playground.extension}"
        ".playground(jsonReadFile('moviestunts/config.json')) return 1"
    )
