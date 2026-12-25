-- The game's scripted free camera, aimed by a stunt while it films.
local M = {}

local function scripted() return core_camera.getGlobalCameras().scriptedFree end

function M.switchTo(position) core_camera.setByName(0, 'scriptedFree', false, { pos = position, locked = true }) end

function M.setPose(position, yaw, pitchDown, roll, fov)
  local camera = scripted()
  camera:setFOV(fov)
  camera:setPose(position, yaw, pitchDown, roll)
end

-- The game updates the camera after the physics step and just before drawing. Aiming in onUpdate instead
-- uses the car's position from one step earlier, which makes close shots shake.
function M.aimWith(aim)
  local camera = scripted()
  -- The game's own update stays on the camera's class, so a hook left by older code is never wrapped.
  local original = getmetatable(camera).__index.update
  camera.update = function(self, data)
    aim(data.dtSim or 0)
    return original(self, data)
  end
end

function M.release()
  scripted().update = nil
  if getPlayerVehicle(0) then
    core_camera.exitCinematicCamera()
  else
    commands.setFreeCamera() -- without a vehicle the game cannot leave the scripted camera
  end
end

return M
