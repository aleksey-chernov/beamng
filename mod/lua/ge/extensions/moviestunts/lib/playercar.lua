-- The cars of a playground: one for the person, who may swap it in the game's own menus, and others that stand around.
local M = {}

local SETTLE = "input.event('parkingbrake', 0, 2)"

-- mark: a field that tells our cars from the person's own. car: { model, config, plate, paint, paint2 }, the last three optional
function M.park(car, mark, position, rotation, plateDesign)
  local vehicle = core_vehicles.spawnNewVehicle(car.model, {
    config = car.config,
    pos = position,
    rot = rotation,
    paint = car.paint,
    paint2 = car.paint2,
    paint3 = car.paint,
    autoEnterVehicle = false,
  })
  if not vehicle then return error('the game could not spawn ' .. car.model) end
  vehicle:setField(mark, '', '1')
  if car.plate then core_vehicles.setPlateText(car.plate, vehicle:getId(), plateDesign) end
  return vehicle
end

function M.put(...)
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
  local vehicle = M.park(...)
  be:enterVehicle(0, vehicle)
  core_camera.exitCinematicCamera()
  vehicle:queueLuaCommand(SETTLE)
end

function M.remove(mark)
  for _, vehicle in ipairs(getAllVehicles()) do
    if vehicle:getField(mark, '') == '1' then vehicle:delete() end
  end
end

return M
