# Movie stunts in BeamNG.drive

Famous film car stunts, rebuilt as scripts and run on BeamNG's soft-body physics.

## Stunts

| Stunt | Film | Status |
|---|---|---|
| Corkscrew jump | The Man with the Golden Gun (1974) | Prototype: full 360° roll, lands on its wheels and drives on |

## Requirements

- BeamNG.drive 0.41 or later (it uses the MCP server built into the game)
- Python 3.12 (standard library only)
- `ffmpeg` on the PATH, for filming

## Run it

```powershell
# Once: link the mod folder into BeamNG's user folder
powershell -ExecutionPolicy Bypass -File tools/setup.ps1

# Start the game from its install folder, on the flat grid map
.\BeamNG.drive.exe -enablemcp -level smallgrid/info.json

# Film the stunt; clips go to out/
py -3.12 tools/film.py            # all shots
py -3.12 tools/film.py side       # one shot
```

`film.py` removes every vehicle currently in the level.

`-enablemcp` turns on a saved game setting. While it is on, any program on the PC can run
code inside the game. To turn it off again:

```powershell
py -3.12 tools/bng.py lua "settings.setState({enableMcp=false})"
```

That call drops the connection, so an error from it is expected.

## How it works

- `stunts/corkscrew/stunt.json`: car, launch speed, ramp shapes and camera positions.
- `mod/`: the BeamNG mod. It generates both twisted ramps, launches the car and records the flight.
- `tools/sweep_takeoff.py`, `tools/sweep_landing.py`: try several variants side by side in one run.

The car gets its launch speed directly instead of driving a run-up. After that nothing pushes
or steers it: the roll comes only from the shape of the ramp.
