---
name: write-beamng-lua
description: Edit the BeamNG Lua mod in mod/. Use for new game-engine calls, extensions, ramp meshes, cameras, particles or lights.
---

# Write BeamNG Lua

The best documentation is the game's own source: `lua/ge/extensions/` in the install folder (`uv run stunts setup` prints it).
Search it for a working call before you use one, and leave that folder unchanged. Try a snippet with `uv run stunts lua "return ..."`.

## Loading

- `mod/lua/ge/extensions/moviestunts/truckflip.lua` is the extension `moviestunts_truckflip`. An underscore in a file name
  is doubled in the extension name, so file names have none.
- Shared code lives in `lib/` and is loaded with `require('moviestunts/lib/...')`. Indexing it through `extensions.` would turn it
  into an extension.
- `extensions.reload` keeps required modules cached. Python drops them by hand (`RELOAD` in `studio/game.py`).
- Two Lua worlds: `mod/lua/ge` runs in the game engine; strings given to `vehicle:queueLuaCommand` run inside one vehicle.

## Quirks that cost time

- **Collision:** a new mesh is ignored by physics until `be:reloadCollision()`. `collisionType 'None'` does not stop a
  `ProceduralMesh` from being solid, so visual-only parts are added after the reload.
- **A deck with a second face below it traps wheels.** Keep the driven surface single-sided and smooth.
- **Vehicle position** is the reference node, not the centre of gravity and not the centreline.
- **`getLiveTransformWorld`** of a prop is relative to the vehicle's position, despite its name.
- **Camera:** `onUpdate` sees the car one physics step late. Aim inside the `scriptedFree` camera's update, and release the
  camera afterwards or the player cannot change views.
- **Point lights** need an `intensity` in the thousands; street lamps are about 1000.
- **Particles:** type 81 is the white steam and dust that shows up at night; 43 and 48 are invisible.
- **Map buildings** are modelled at their place on the map, so place them by the middle of their bounding box.
- **Time of day:** 0 is noon, 0.5 is midnight. `setTimeOfDay` ignores anything but a table.
- **Ground height:** use the terrain where a ramp stands (a ray would hit the ramp) and a ray in a city (streets are meshes).
- Reloading Lua during a level leaves `worldReadyState` at -1, so nothing waits for it correctly until the next level load.

Done when `uv run python tools/format.py --check` passes and a `--draft` of every stunt that uses the changed file still ends as before.
