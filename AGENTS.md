# Movie stunts in BeamNG.drive

Famous film car stunts, rebuilt as code. Python starts the game and sends it settings, a Lua mod
performs and films the stunt on real soft-body physics, Python cuts the pictures into a video.

## Commands

```bash
uv sync                              # everything, ffmpeg included
uv run stunts setup                  # check this PC, link the mod, install the git hook
uv run stunts --help                 # all commands
uv run stunts make corkscrew         # film and edit a whole video, from a closed game
uv run stunts film bus 3_corkscrew --draft   # one take, quickly
uv run pytest -q                     # pure functions only, no game needed
uv run python tools/format.py        # ruff and StyLua; --check only reports
```

Run the last two before you call a change done. The game is the only real test of anything that
moves: film a `--draft` and look at the contact sheet in `out/<stunt>/work/<take>.png`.

## Where things are

- `src/stunts/<stunt>/`: one folder per stunt. `stunt.json` is the physics. Cameras and cuts are in
  `trailer.json`, or for a matched film scene in `marks.json` (measured) and `shots.json` (solved from the marks).
- `src/stunts/ramp_jump/`: the crew shared by `corkscrew` and `bus`. `truckflip` has its own.
- `src/stunts/choreography/`: the crew of `eralash`, for cars on timed paths. Its `scenes.json` holds paths, cameras and cuts,
  `liveries.json` the paint that `tools/repair_moskvich.py` puts on the cars.
- `src/stunts/studio/`: what every stunt uses: game, graphics, frames, video, sound.
- `mod/`: the BeamNG mod. The game fixes the paths below it, and links to this folder, so edits are live.
- `refs/<stunt>.mp4`: the person's own film clips, the input. `out/<stunt>/`: videos, with working files in `work/`.
  Both stay on this machine.

## Rules

- **The game belongs to the person at the keyboard.** Before a command that uses it, say so, because
  filming needs it left alone. If BeamNG is already open, ask first. `--switch-level` needs their yes.
- **Commit only our own work.** Of a film, only numbers measured from it go into git: no clips, stills or sound.
  Game assets and other people's mods stay out too.
- **Earlier videos are kept.** A new one moves the previous to `out/archive/<stunt>/`. Ask before clearing that folder.
- **A stunt is tuned at filming speed.** Changing the ramp, speed, `rate`, `fps` or `slow` changes the
  flight, so run `stunts tune` again.
- **Settings are data, code is the spec.** Put numbers in the stunt's JSON under a telling name. Write a
  comment only for a reason the code cannot show, such as a quirk of the game.
- **Say what is staged.** Hidden pushes, tows and deliberate crashes are listed in the README.

## Skills

Read the matching file before you start; they hold what was learned the hard way.

- Filming, editing or judging a video: `.claude/skills/film-stunt/SKILL.md`
- A new stunt, vehicle, ramp or place: `.claude/skills/add-stunt/SKILL.md`
- Copying camera angles from a film clip: `.claude/skills/match-film-shot/SKILL.md`
- Editing Lua in `mod/`: `.claude/skills/write-beamng-lua/SKILL.md`
