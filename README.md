# Movie stunts in BeamNG.drive

Famous film car stunts, rebuilt as code on BeamNG's soft-body physics. One command starts the game, performs the
stunt, films it from several cameras and edits the video.

| Stunt | Film | What happens |
|---|---|---|
| `corkscrew` | The Man with the Golden Gun (1974) | Five cars each do a full 360° roll off one wooden ramp. A sixth run is too fast |
| `bus` | our own | A 12 m city bus fails twice, then does the same roll at 131 km/h |
| `truckflip` | The Dark Knight (2008) | A semi goes end over end, seen from the film's own two camera angles |
| `eralash` | Yeralash (Ералаш), the AZLK stunt team | Ten painted Moskviches weave through a stadium's columns, drive on two wheels and jump a ring of fire |

## Set up

You need Windows, [BeamNG.drive](https://www.beamng.com) 0.41 or later (start it once) and
[uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`). uv brings Python, ffmpeg and the formatters.

```powershell
uv sync
uv run stunts setup
```

The cars drive empty unless you install the driver mod
[HOTW (Hands on the Wheel)](https://www.beamng.com/resources/hotw-hands-on-the-wheel.40655/) by 1Matzh, tested with 1.0.2.
Its author asks that it not be re-uploaded, so it is not in this repo.

`eralash` needs the [Moskvich-2140 2.0](https://www.worldofmods.com/beamng/cars/82930-moskvich-2140-v20.html) mod, which was
made for a 2021 game and is not in this repo either. Download it, then repair, tune and paint it into your mods folder:

```powershell
uv run python tools/repair_moskvich.py <downloaded.zip> <mods folder>\moskvich2140.zip
```

Pages disappear, so keep the downloaded zips of both mods in `mods/`. Git ignores that folder, because the mods are not ours to
share.

## Make a video

```powershell
uv run stunts make corkscrew            # or: bus, truckflip, eralash, or several at once
```

The result is `out/corkscrew/corkscrew.mp4`; the previous video moves to `out/archive/`. Filming takes 5 to 15 minutes
per stunt, and about an hour for `eralash`, whose motion blur needs five exposures for every picture. The game looks jerky meanwhile, because time stops for every picture; leave it alone until it is done.

| To | Run |
|---|---|
| film one take quickly | `uv run stunts film corkscrew 2_covet --draft` |
| cut only some takes | `uv run stunts edit corkscrew 1_moonhawk 2_covet` |
| watch the Moskviches live, without filming | `uv run stunts show eralash` |
| drive on a stunt's set yourself | `uv run stunts playground eralash` |
| watch the jumps live, without filming | `uv run stunts tune corkscrew --live` |
| see the truck flip next to the film | save your clip as `refs/truckflip.mp4`, then `uv run stunts compare` |
| get your graphics settings back after an interrupted shoot | `uv run stunts restore-graphics` |
| finish for the day | `uv run stunts disconnect` |

`disconnect` matters: the scripts use the MCP server built into BeamNG, and while it is on, any program on the PC can
run code in the game.

If BeamNG is already open on another map, the commands stop and say so; `--switch-level` lets them change it.
A career session is never touched.

## Playground

```powershell
uv run stunts playground eralash          # or: corkscrew, bus
uv run stunts playground eralash white    # start in another of the stunt's cars
```

This starts the game if needed, builds the stunt's ramps and decorations, and puts you in a car in front of them. Nothing
is directed or filmed. Swap to any other car in the game's own vehicle menu; the set stays.

| Set | What to try |
|---|---|
| `eralash` | The ring of fire is straight ahead: hit its ramp at about 58 km/h. The narrow ramps tip a car onto two wheels: right wheels only, at about 23 km/h, then balance with the steering. |
| `corkscrew` | The twisted ramp after a 180 m run-up. The command prints the speeds that landed on film. |
| `bus` | The same with the big ramp. The bus is too slow for it, so holding the throttle on the run-up adds a hidden push. |

In `eralash`, the pillars and ramps are solid, but the umbrellas, tables and stands are only for show, and nothing helps you
balance on two wheels as it does in the film. `truckflip` has no playground.

## How it works

```text
src/stunts/
  corkscrew/  bus/     settings only: stunt.json (place, ramp, speeds), trailer.json (cameras, cuts, titles)
  eralash/             settings, the painted designs and the paths of every car
  choreography/        cars that keep time with each other, for eralash
  truckflip/           settings, the marks measured in the film, and the code that solves its cameras
  ramp_jump/           flying, judging, filming and editing jumps, for corkscrew and bus
  studio/              the game, graphics, frames, video and sound, for every stunt
mod/                   the BeamNG mod that performs and films the stunts; linked into the game by setup
```

Runs repeat closely but not exactly, because the physics depends a little on the frame rate. So every landing is judged
from recorded telemetry, each take gets up to three tries, and the command fails if none lands.
Editing is exact: the same pictures always give the same video.

### Film references

| Folder | Holds | In git |
|---|---|---|
| `refs/<stunt>.mp4` | your own clip of the film | no |
| `src/stunts/<stunt>/marks.json` | what was measured in it: times, pixel positions, angles | yes |
| `src/stunts/<stunt>/shots.json` | the camera moves worked out from those marks | yes |
| `out/` | videos, stills and comparisons | no |

The numbers are all a video needs, so `make` works without the clip. Only `stunts compare` and measuring new marks need
it. The marks belong to one recording: `compare` checks the size and length of yours and says what it expects.

### What is real and what is staged

- **Corkscrew and bus:** the roll comes only from the ramp. The Burnside and the pickup take it left of the centre and
  steer slightly left on the twist. Until 5 m before it, the vehicle is held at its
  speed and on the centreline, as if by a tow cable. The bus pulls away from a standstill with its engine running, but the
  tow does most of the work.
- **Deliberate failures:** the corkscrew's last car is too fast. The first bus is too slow, the second 1.3 m off centre.
- **Truck flip:** the film used a piston under the trailer. Here a 0.12 s push swings the whole rig around its front bumper,
  which lifts the nose higher than in the film. The street, truck and tower are lookalikes that ship with the game, and the
  two shots are filmed at different spots.
- **Moskviches:** nothing pushes them on four wheels. They have a stronger engine, more steering, a locked rear axle and
  sport tyres, their tyres smoke earlier than the game's, and some shots play up to 1.5 times faster than they were driven.
  - **On two wheels:** a ramp tips each car. Once it leans, steering and a small hidden force keep the balance, and the drivers'
    hands are shown calmer than the steering really is.
  - **The film's people** are left out. Car stunts fill their scenes, cut at the same times.
  - **The stadium, the ramps and the ring** are stand-ins. The ring cannot be hit.
- **Bushes** in the driving path are removed until the level is loaded again.

## Working on it

VS Code offers the recommended extensions on first open; Python and Lua are then formatted on every save. A git hook
formats and tests again before each commit. AI agents (Claude Code, Codex, OpenCode) start from [AGENTS.md](AGENTS.md).
