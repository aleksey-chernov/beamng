---
name: match-film-shot
description: Recreate a film's camera angles one to one from a clip. Use to match framing, lens, camera movement, timing or colour of a real shot.
---

# Match a film shot

You need the person's own clip, saved as `refs/<stunt>.mp4`; angles recalled from memory are guesses. The clip and
everything pictured in it stay on this machine. Only `marks.json` and `shots.json`, plain numbers, are committed, and
they are enough to film the stunt anywhere.

1. **Split the clip into shots.** `uv run stunts stills <stunt>` saves one still per detected cut to
   `out/<stunt>/work/stills/`; flashes can look like cuts, so confirm by eye.
   Note each shot's first and last moment and the border around the picture.
2. **Measure marks.** Take stills with `uv run stunts stills <stunt> 33.8 34.3` (seconds; 1000 pixels wide)
   and read the pixels of 4 to 8 points you can also name on the game's vehicle: bumper corners, wheels, trailer corners. Add the street's vanishing point (`VP`); it fixes the direction when the
   vehicle is small. Take 3 or 4 moments per shot, including the first and last. Write them to `marks.json`, with the
   clip's size and border.
3. **Match the timing.** Note the vehicle's angle at several moments (`trailerAngles`). Each film moment is paired with the
   simulated moment at the same angle, so the action lines up even if the physics runs faster or slower.
4. **Solve:** `uv run stunts solve`. Errors are pixels in the 1000-wide picture. Done when most are below 40; a single bad
   point is usually a misread mark.
5. **Film a draft, edit, compare:** `stunts film truckflip --draft`, `stunts edit truckflip`, `stunts compare`.
   In the overlay row the two vehicles must coincide at every marked moment. Then film in full quality.
6. **Match the colour last,** by measuring: mean RGB and the 25/50/75/95 % brightness of both clips, not by eye.

## Worth knowing

- Only `truckflip` solves its cameras; `eralash` can compare too. For a second scene, move what it shares into `studio/`.
- Fix the lens and the camera's height above the road before solving; distance and lens trade off against each other.
- Shots of one scene can be filmed at different places. Pick the spot whose background fits each shot.
- Night streets in the game are far darker than a film's: add hidden lights and a stand-in for landmarks (`stunt.json`).
- List what still differs: vehicle, street, extras, and where the timing was bent.
