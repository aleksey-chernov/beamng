"""Film stunts in BeamNG.drive. Start with: stunts setup, then: stunts make corkscrew"""

import argparse
import shutil
import subprocess
import sys

from stunts import choreography, ramp_jump, truckflip
from stunts.studio import game, graphics, paths, reference, scout, window
from stunts.studio.errors import StuntError
from stunts.studio.playground import build
from stunts.studio.takes import choose

STUNTS = {"corkscrew": ramp_jump, "bus": ramp_jump, "truckflip": truckflip, "eralash": choreography}
PLAYGROUNDS = [name for name, crew in STUNTS.items() if hasattr(crew, "playground")]
RAMP_JUMPS = [name for name, crew in STUNTS.items() if crew is ramp_jump]


def setup(_args) -> None:
    print(f"game:       {game.install_folder()}")
    print(f"mod linked: {game.link_mod()}")
    driver = any((game.user_folder() / "mods").rglob("hotw*.zip"))
    print(
        f"driver mod: {'found' if driver else 'missing, so the cars will drive empty (see README)'}"
    )
    print(f"uvx:        {shutil.which('uvx') or 'missing, needed to format Lua'}")
    if (paths.REPO / ".git").exists():
        subprocess.run([sys.executable, "-m", "prek", "install"], cwd=paths.REPO, check=True)


def on_set(name: str, may_switch: bool) -> None:
    stunt = paths.load(name, "stunt.json")
    game.open_level(stunt["level"], may_switch)
    game.set_time_of_day(stunt["timeOfDay"])


def make(args) -> None:
    for position, name in enumerate(args.stunts):
        on_set(name, args.switch_level or position > 0)
        STUNTS[name].film(name, [], args.draft)
        print(STUNTS[name].edit(name, takes=[]))


def film(args) -> None:
    choose(
        STUNTS[args.stunt].list_takes(args.stunt), args.takes
    )  # a typo should not start the game
    on_set(args.stunt, args.switch_level)
    STUNTS[args.stunt].film(args.stunt, args.takes, args.draft)


def show(args) -> None:
    on_set(args.stunt, args.switch_level)
    STUNTS[args.stunt].show(args.stunt, args.takes)


def playground(args) -> None:
    plan = STUNTS[args.stunt].playground(args.stunt, args.car)  # first, as for film
    on_set(args.stunt, args.switch_level)
    build(plan)
    print(plan.tip)


def edit(args) -> None:
    print(STUNTS[args.stunt].edit(args.stunt, args.takes))


def tune(args) -> None:
    on_set(args.stunt, args.switch_level)
    ramp_jump.tune(args.stunt, args.cars, args.live)


def measure(args) -> None:
    on_set("corkscrew", args.switch_level)
    ramp_jump.measure(args.cars)


def solve(args) -> None:
    if not args.reuse_flights:
        on_set("truckflip", args.switch_level)
        truckflip.fly("truckflip")
    truckflip.solve("truckflip")


def restore(_args) -> None:
    window.restore()
    graphics.restore()


def stills(args) -> None:
    for picture in reference.stills(args.stunt, args.times):
        print(picture)


def compare(args) -> None:
    print(STUNTS[args.stunt].compare(args.stunt))


def main() -> None:
    parser = argparse.ArgumentParser(prog="stunts", description=__doc__)
    commands = parser.add_subparsers(required=True, metavar="command")

    def command(run, description: str, name: str | None = None, uses_game: bool = False):
        sub = commands.add_parser(name or run.__name__, help=description, description=description)
        sub.set_defaults(run=run)
        if uses_game:
            sub.add_argument(
                "--switch-level", action="store_true", help="leave the level that is open"
            )
        return sub

    command(setup, "check this PC, link the mod into the game and install the git hook")

    sub = command(make, "film and edit whole videos, starting the game if needed", uses_game=True)
    sub.add_argument("stunts", nargs="+", choices=STUNTS, metavar="stunt", help=", ".join(STUNTS))
    sub.add_argument("--draft", action="store_true", help="quick: your graphics, no anti-aliasing")

    sub = command(film, "film all takes of a stunt, or only some", uses_game=True)
    sub.add_argument("stunt", choices=STUNTS)
    sub.add_argument("takes", nargs="*")
    sub.add_argument("--draft", action="store_true", help="quick: your graphics, no anti-aliasing")

    sub = command(show, "play a stunt live in the game, without filming", uses_game=True)
    sub.add_argument("stunt", choices=["eralash"])
    sub.add_argument("takes", nargs="*")

    sub = command(playground, "build a stunt's set and drive there yourself", uses_game=True)
    sub.add_argument("stunt", choices=PLAYGROUNDS)
    sub.add_argument(
        "car", nargs="?", help="one of the stunt's cars; the game's menu has all others"
    )

    sub = command(edit, "cut the filmed takes into a video; naming takes gives a short test cut")
    sub.add_argument("stunt", choices=STUNTS)
    sub.add_argument("takes", nargs="*")

    sub = command(
        tune, "send cars over a ramp without filming and judge each landing", uses_game=True
    )
    sub.add_argument("stunt", choices=RAMP_JUMPS)
    sub.add_argument("cars", nargs="*", metavar="car[=speed]", help="speed in m/s")
    sub.add_argument("--live", action="store_true", help="at normal speed, to watch")

    sub = command(measure, "measure cars newly added to ramp_jump/cars.json", uses_game=True)
    sub.add_argument("cars", nargs="+", metavar="car")

    sub = command(solve, "work out the truck flip's cameras from the film's marks", uses_game=True)
    sub.add_argument("--reuse-flights", action="store_true", help="skip the test flights")

    sub = command(stills, "take pictures from your clip in refs/ to measure marks in")
    sub.add_argument("stunt", help="names the clip: refs/<stunt>.mp4")
    sub.add_argument("times", nargs="*", type=float, help="seconds; without any, one per cut")

    sub = command(compare, "put a stunt next to your clip of the film, refs/<stunt>.mp4")
    sub.add_argument("stunt", nargs="?", choices=["truckflip", "eralash"], default="truckflip")

    sub = command(
        lambda a: print(scout.scout(a.kind)), "list roads or streets on the open level", "scout"
    )
    sub.add_argument("kind", choices=scout.SEARCHES)

    sub = command(
        lambda a: print(game.lua(a.code)), "run Lua in the game and print what it returns", "lua"
    )
    sub.add_argument("code")

    command(
        restore, "undo Ultra and the window size after an interrupted shoot", "restore-graphics"
    )
    command(
        lambda _: game.disable_mcp(),
        "turn the game's MCP server off when you are done",
        "disconnect",
    )

    args = parser.parse_args()
    try:
        args.run(args)
    except StuntError as problem:
        sys.exit(f"stunts: {problem}")


if __name__ == "__main__":
    main()
