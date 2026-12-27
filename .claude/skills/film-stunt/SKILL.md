---
name: film-stunt
description: Film, edit and judge a stunt video. Use for reshoots, camera or cut changes, shaky or choppy pictures, lost frames, anti-aliasing and graphics quality.
---

# Film a stunt

1. Ask for the game: filming takes 5 to 15 minutes, looks jerky live and breaks if anyone touches the game.
2. Film the changed takes with `uv run stunts film <stunt> <take> --draft`. Done when each prints its
   landing and the contact sheet `out/<stunt>/work/<take>.png` shows the vehicle framed in every shot.
3. Run `uv run stunts make <stunt>`; the previous video moves to `out/archive/`. Done when it exits with 0.
4. Look at stills of the finished video from every cut. You cannot hear the sound or see motion, so say
   that and ask the person to judge both.
5. When they are finished for the day, run `uv run stunts disconnect`. While the game's MCP server is on, any
   program on the PC can run code in the game.

## What this project's videos look like

- Mostly outside shots. At most one short interior view per car, over the shoulder, never through the helmet.
- Steady cameras. The car may bounce, the camera may not.
- Smooth edges: every picture is rendered at several times its size (`superSampling`) and shrunk.
- A heavy vehicle visibly works up to its speed; an instant launch looks like a bullet.
- Failures are welcome when they are labelled as attempts.

## When something looks wrong

| Symptom | Cause |
|---|---|
| Close shots shake | The camera was aimed before the car moved. Aim only inside the camera's own update (`lib/`). |
| Interior shot shakes | The camera hangs on the steering wheel, which vibrates. Find the wheel once, then fix to the body. |
| Motion stutters | Pictures were not evenly spaced in simulated time. The mod stops time for each one; keep it so. |
| Pictures are missing | They did not fit in GPU memory. Lower `superSampling`: 6 fits 8 GB with a 1489x696 game window, 9 does not. |
| Take misses its landing | Normal once in a while, so `film` tries three times. If all miss, retune (see add-stunt). |
| The game keeps Ultra graphics | The shoot was interrupted: `uv run stunts restore-graphics`. |
| Cars drive empty | The HOTW driver mod is not installed (README). |
| "Unresponsive UI process", out of memory | The game had filmed for hours. Close it and film the rest in groups, with a fresh game for each. |
| The first pictures show grey cars | A freshly installed mod's paint is still loading. Run one draft first. |

In `trailer.json` a take is one continuous run; `cuts` switch cameras during it. `slow` below 1 is slow motion,
`skip` drives on without filming, `metresInPicture` zooms to keep that many metres in the picture's height.
