# Movie stunts in BeamNG.drive

Famous film car stunts, rebuilt as scripts and run on BeamNG's soft-body physics.

## Stunts

| Stunt | Film | Status |
|---|---|---|
| Corkscrew jump | The Man with the Golden Gun (1974) | Five cars do a full 360° roll off a wooden ramp on a desert highway |
| Bus corkscrew | (our own) | A 12 m city bus does a full roll off a giant ramp at 131 km/h, after two staged failures |
| Truck flip | The Dark Knight (2008) | A semi goes end over end; both cameras solved from the film |

## Requirements

- BeamNG.drive 0.41 or later (it uses the MCP server built into the game)
- Python 3.12, plus `numpy` for the trailer soundtrack
- `ffmpeg` on the PATH, for filming
- [HOTW (Hands on the Wheel)](https://www.beamng.com/resources/hotw-hands-on-the-wheel.40655/) by 1Matzh,
  tested with 1.0.2: the driver seen in the cars. Install it from BeamNG's repository. Its author asks
  that it not be re-uploaded, so it is not part of this repo. Without it the cars drive empty.

## Run it

```powershell
# Once: link the mod folder into BeamNG's user folder
powershell -ExecutionPolicy Bypass -File tools/setup.ps1

# Start the game from its install folder, on the desert map
.\BeamNG.drive.exe -enablemcp -level johnson_valley/info.json

# Send all the cars over the ramp, one after another
py -3.12 tools/tune.py                 # tuned speeds
py -3.12 tools/tune.py van=26          # one car at 26 m/s
py -3.12 tools/tune.py --live          # at normal speed, to watch

# Shoot and edit the multi-camera trailer; the result is out/trailer.mp4
py -3.12 -m pip install numpy          # once, for the soundtrack
py -3.12 tools/trailer.py shoot        # or: shoot 2_covet
py -3.12 tools/trailer.py edit         # or: edit 1_moonhawk 2_covet, for a short out/test.mp4
py -3.12 tools/trailer.py restore      # only if a shoot was interrupted: puts your graphics settings back
```

For the bus, set `STUNT` first; the result is `out/bus.mp4`:

```powershell
$env:STUNT = "bus"
py -3.12 tools/trailer.py shoot; py -3.12 tools/trailer.py edit
```

Speeds are tuned at the slow motion used for filming (`rate` / `fps` in `trailer.json`). Flights
differ slightly at other rates, so retune after changing it, and expect some misses with `--live`.

While shooting, graphics are raised to Ultra, then set back to what you had. Each frame is rendered
at 6x the window's pixels and shrunk, which is what gives the smooth edges (anti-aliasing). The game
refuses frames that would not fit in GPU memory; the script warns when that happens.

`-enablemcp` turns on a saved game setting. While it is on, any program on the PC can run
code inside the game. To turn it off again:

```powershell
py -3.12 tools/bng.py lua "settings.setState({enableMcp=false})"
```

That call drops the connection, so an error from it is expected.

## How it works

- `stunts/corkscrew/stunt.json`: location, ramp shape, launch speed per car.
- `stunts/bus/`: the same for the bus. Heavy vehicles need `overlap` in the ramp: the deck keeps curving
  upward while it twists, which presses them onto it. Without that the bus managed only half a roll.
  `launch` makes it pull away from a standstill: stages of [fraction of the final speed, acceleration in
  m/s2]. Its engine runs, but the tow does most of the work. The two failed attempts are deliberate: one
  is too slow, the other 1.3 m off the centreline.
- `stunts/corkscrew/trailer.json`: cameras, the cut list for each jump, and titles.
- `stunts/cars.json`: which game vehicles are used. Run `tools/measure_cars.py` after adding one.
- `mod/`: the BeamNG mod. It builds the ramp, launches each car and records the flight.
- `tools/contact.py`: contact sheets of filmed takes, for a quick look.
- `tools/find_road.py`: finds straight, level road stretches on the loaded map.

The ramp uses the game's own wood textures, so nothing from the game is copied into this repo.
Bushes in the driving path are removed in memory only; reloading the level brings them back.

Each car is held at its speed and on the centreline until 5 m before the ramp, as if by a tow
cable. After that nothing pushes or steers it: the roll comes only from the shape of the ramp.

The trailer ends with a deliberate crash (`"crash": true` in `trailer.json`): at 29 m/s the car rolls
too far to land. A clean double roll was tried at several speeds and did not land repeatably.

Each jump in the trailer is one continuous take; the cameras are switched while it happens.

## The truck flip

Runs on West Coast USA at midnight, and uses only what ships with the game.

```powershell
py -3.12 tools/flip.py fly        # test flights
py -3.12 tools/match_film.py      # solve the cameras against them
py -3.12 tools/flip.py final      # film on Ultra (use shoot for a quick version)
py -3.12 tools/flip_edit.py       # out/truckflip.mp4, and a comparison with the film
```

- `tools/match_film.py` holds points measured by eye in frames of the film. It finds the moment the game's truck
  is at the same angle, then the camera position, direction and lens that put the truck on those points.
- `stunts/truckflip/stunt.json`: a spot on the street for each shot, the truck, hidden lights and a stand-in tower.
- The film used a piston under the trailer. Here a 0.12 s push swings the whole rig around its front bumper.
- The comparison needs your own clip in `out/ref/`. Film footage never goes into git.
