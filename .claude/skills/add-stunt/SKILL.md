---
name: add-stunt
description: Add or retune a stunt. Use for a new film stunt, vehicle, ramp or location, and when landings miss.
---

# Add a stunt

1. **Pick the crew.** A run over a ramp needs only `stunt.json` and `trailer.json` in a new folder, plus a line in
   `STUNTS` in `cli.py`; copy `src/stunts/bus/`. Anything else gets its own Lua extension and Python folder, as
   `truckflip` has. Look for what the game ships first: vehicles and props in `content/vehicles`, maps in `content/levels`.
2. **Find the place.** Open the level, then `uv run stunts scout road` or `scout street`. Done when a screenshot
   shows the whole run-up, flight and landing clear of bushes, poles and slopes.
3. **Measure the vehicle.** Add it to `ramp_jump/cars.json`, then `uv run stunts measure <car>`. The reference point of a
   vehicle is not on its centreline, and a jump is lost if the car meets the ramp off centre.
4. **Tune the line first, then the speed:** `uv run stunts tune <stunt> car=24@-0.4,0.05 car=25@-0.4,0.05` is speed, metres
   right of the centreline, and how far the wheel turns left on the twist. Aim for a speed whose neighbours land too, and
   save it under `speeds` and `lines`. Then film it: a filmed car can roll some 50° further than a tuned one, so done
   means it lands on film.
5. **Film** it (see film-stunt), and add it to the README with everything that is staged.

## Ramp physics learned so far

- The car rolls about its centre of gravity, so the deck twists around a path at height `cgHeight`, not around its own middle.
- The line sets the roll, speed only trims it. Left of the centre and a slight left turn near the exit throw the car higher
  and roll it more, so it needs less speed. In the middle, a few centimetres decide between landing and crashing.
  Too far left hangs the wheels over the edge: the car scrapes, and its speed at OFF drops by several m/s.
- Roll also comes from `roll` (final twist) and speed. Over-rotation: lower the speed first, then `roll`.
- `pitch` buys air time. `power` 2 starts the twist gently, which keeps the wheels on the deck.
- Heavy, softly sprung vehicles leave the deck early and take on half the spin. `overlap` keeps the ramp curving up while it
  twists, which presses them onto it. That took the bus from half a roll to a full one.
- Scaling up a ramp that works for a car does not work for a bus.
- Off-centre by 1.3 m is a reliable crash. A clean double roll never became repeatable.
- `launch` pulls away from a standstill in stages of [fraction of final speed, acceleration in m/s²].

## Other staging

- A flip is one short push on every part, as if the whole rig swung around its front bumper. For the semi,
  a `spinRadPerSecond` of 1.3 to 1.5 lands on the roof and 1.8 somersaults.
- Trailers only couple if the coupler tags match; the mod reports it when they do not.
