-- Several cars on timed paths, filmed by one camera. Each has a driver of its own, vehicle/extensions/moviestunts/driver.lua.
local M = {}

local camerapath = require('moviestunts/truckflip/camerapath')
local colonnade = require('moviestunts/choreography/colonnade')
local kickers = require('moviestunts/choreography/kickers')
local firering = require('moviestunts/choreography/firering')
local scenery = require('moviestunts/choreography/scenery')
local crew = require('moviestunts/choreography/crew')
local filmcamera = require('moviestunts/lib/filmcamera')
local pictures = require('moviestunts/lib/pictures')
local playercar = require('moviestunts/lib/playercar')
local stage = require('moviestunts/choreography/stage')

local TAKE_ON, RESUME_ON = 3, 5
local SLOWEST, NEAR_SPEED = 0.01, 0.35
local FAR_AWAY = 0.3 -- seconds before the next picture in which the game may run at full speed
local SPAWN_HEIGHT = 0.3
local PLACE_AT, DRIVE_AT = 1, 4 -- seconds after the cars appear
local DRIVE_TEST_AT = 2.2 -- the same when nothing is filmed
local CLEARCOAT, CLEARCOAT_ROUGHNESS = 0.3, 0.1
local CAR_MARK = 'stuntDancer'
local LIGHTS_ON = 'electrics.setLightsState(1)'
local DRIVE =
  "electrics.setLightsState(1) extensions.load('moviestunts_driver') extensions.moviestunts_driver.drive(%s, %s, %s)"

local run

local function stopFilming()
  if not run or not run.filming then return end
  run.filming = false
  filmcamera.release()
end

local function fail(problem)
  be:setSimulationTimeScale(1)
  stopFilming()
  run.phase, run.error = 'failed', problem
end

local function removeCars()
  crew.leave()
  for _, vehicle in ipairs(getAllVehicles()) do -- also cars left by an interrupted run
    if vehicle:getField(CAR_MARK, '') == '1' then vehicle:delete() end
  end
end

function M.clear()
  stopFilming()
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
  removeCars()
  scenery.remove()
  kickers.remove()
  firering.remove()
  colonnade.remove()
  run = nil
end

-- paint: { red, green, blue, metallic, roughness }
local function newPaint(paint)
  local color = { x = paint[1], y = paint[2], z = paint[3], w = 1 }
  return createVehiclePaint(color, { paint[4], paint[5], CLEARCOAT, CLEARCOAT_ROUGHNESS })
end

local function startOf(path)
  local first, second = path[1], path[2]
  local position = vec3(first.x, first.y, 0)
  local leg = vec3(second.x, second.y, 0) - position
  return position, leg:normalized(), leg:length() / (second.t - first.t)
end

local function spawnCar(car)
  local position, direction = startOf(car.path)
  local vehicle = core_vehicles.spawnNewVehicle(car.model, {
    config = car.config,
    pos = stage.toWorld(position + vec3(0, 0, SPAWN_HEIGHT)),
    rot = quatFromDir(stage.directionToWorld(direction), vec3(0, 0, 1)),
    paint = newPaint(car.paint),
    paint2 = newPaint(car.paint2),
    paint3 = newPaint(car.paint),
    autoEnterVehicle = false,
  })
  if not vehicle then return false end
  vehicle:setField(CAR_MARK, '', '1')
  car.id = vehicle:getId()
  core_vehicles.setPlateText(car.plate, car.id, run.cfg.plateDesign)
  return true
end

local function buildSet(cfg)
  stage.place(cfg.site)
  scenery.remove() -- new ramps make physics look at every mesh, and it must not learn of the scenery
  kickers.ensure(cfg.site, cfg.kickers or {})
  firering.ensure(cfg.site, cfg.fireRing)
  if cfg.colonnade then
    colonnade.ensure(cfg.site, cfg.colonnade)
    scenery.ensure(cfg.site, cfg.scenery, cfg.colonnade)
  else
    scenery.remove()
    colonnade.remove()
  end
end

-- cfg: { site, colonnade, scenery, cars = { [name] = { model, config, plate, paint, paint2, path, handbrake } }, duration, capture }
-- isTest sets off sooner. Without a colonnade and its scenery the ground is left open, for many cars side by side.
-- handbrake: { { from, to } } in the same seconds as path. driver: optional, see CAREFUL in driver.lua.
-- path: { t, x, y } for the front of the car; its first t is when that car sets off, negative during the run-up.
-- driverSeat: how the driver sits, for all cars alike; see crew.lua.
-- driverOutfit: { [material of the driver] = { color = { red, green, blue }, isPlain = without its own texture } }
-- plateDesign: a file in the game for the number plates.
-- kickers: ramps that tip cars onto two wheels, or launch them when as wide as the car, see kickers.lua.
-- fireRing: optional, see firering.lua.
-- isParked: the car only stands at the start of its path.
-- capture: { name, rate, superSampling, frames = simulated time of each picture, cam = keys for camerapath, mount }
-- capture.camAt: optional, the place on the camera's path for each of the frames, when several share one.
-- capture.live: { step = simulated seconds for each picture }; shows the shot at natural speed and takes no pictures.
-- mount: the car that carries the camera; cam is then { right, forward, up } from the middle of that car.
local startFilming

function M.start(cfg)
  stopFilming()
  removeCars()
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
  simTimeAuthority.setInstant(1)
  buildSet(cfg)
  run = { cfg = cfg, phase = 'settle', t = 0, samples = {} }
  run.startT = math.huge
  for name, car in pairs(cfg.cars) do
    if not spawnCar(car) then return fail('the game could not spawn ' .. name) end
    run.startT = math.min(run.startT, car.path[1].t)
  end
  if cfg.capture then
    local moving, model = {}, nil
    for _, car in pairs(cfg.cars) do
      if not car.isParked then table.insert(moving, car.id) end
      model = car.model
    end
    crew.board(moving, model, cfg.driverSeat, cfg.driverOutfit)
    if cfg.capture.live then startFilming() end -- the camera waits in its first place
  end
end

-- The whole set for a person to drive on; nothing is directed or filmed.
-- cfg: as for start, but with cars = { { model, config, plate, paint, paint2, place = { right, forward, heading } } },
-- the first of which is the person's
function M.playground(cfg)
  M.clear()
  buildSet(cfg)
  for i, car in ipairs(cfg.cars) do
    local right, forward, heading = unpack(car.place)
    local angle = math.rad(heading)
    local direction = stage.directionToWorld(vec3(math.sin(angle), math.cos(angle), 0))
    local position = stage.toWorld(vec3(right, forward, SPAWN_HEIGHT))
    car.paint, car.paint2 = newPaint(car.paint), newPaint(car.paint2)
    local place = i == 1 and playercar.put or playercar.park
    place(car, CAR_MARK, position, quatFromDir(direction, vec3(0, 0, 1)), cfg.plateDesign)
  end
end

-- The front of the car belongs on the path, but a car spawns by its reference node.
local function putOnPath(vehicle, car)
  local position, direction = startOf(car.path)
  local forward = stage.directionToWorld(direction)
  local box = vehicle:getSpawnWorldOOBB()
  local front = box:getCenter() + forward * box:getHalfExtents().y
  local offset = stage.toWorld(position) - front
  local now = vec3(vehicle:getPosition())
  local rotation = quatFromDir(forward * -1, vec3(0, 0, 1))
  vehicle:setPositionRotation(now.x + offset.x, now.y + offset.y, now.z, rotation.x, rotation.y, rotation.z, rotation.w)
end

local function toDriver(points, height, first)
  local path = {}
  for i, point in ipairs(points) do
    local world = stage.toWorld(vec3(point.x, point.y, 0))
    path[i] = { x = world.x, y = world.y, z = height, t = point.t - first }
  end
  return path
end

local function mannerOf(car, first)
  local manner = deepcopy(car.driver or {})
  manner.stopAt = manner.stopAt or run.cfg.duration -- or it drives on into something once the shot is over
  for _, moment in ipairs({ 'powerFrom', 'powerTo', 'stopAt' }) do
    if manner[moment] then manner[moment] = manner[moment] - first end
  end
  return manner
end

local function setOff(vehicle, car)
  car.isDriving = true
  if car.isParked then return end
  local first = car.path[1].t
  local _, direction, speed = startOf(car.path)
  local velocity = stage.directionToWorld(direction) * speed
  local pulls = {}
  for i, pull in ipairs(car.handbrake) do
    pulls[i] = { pull[1] - first, pull[2] - first }
  end
  vehicle:queueLuaCommand(LIGHTS_ON)
  local path = toDriver(car.path, car.frontZ, first)
  vehicle:queueLuaCommand(DRIVE:format(serialize(path), serialize(pulls), serialize(mannerOf(car, first))))
  vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 0, velocity.x, velocity.y, 0)
end

local function aim()
  local at = run.cfg.capture.camAt
  local picture = at and at[math.min(run.picture + 1, #at)] or run.picture
  local x, y, z, yaw, pitch, roll, fov = unpack(camerapath.at(run.cfg.capture.cam, picture))
  local mount = run.cfg.capture.mount
  if not mount then
    return filmcamera.setPose(stage.toWorld(vec3(x, y, z)), stage.heading + yaw, -pitch, roll, fov)
  end
  local vehicle = getObjectByID(run.cfg.cars[mount].id)
  if not vehicle then return end
  local forward, up = vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())
  local right = forward:cross(up)
  local position = vec3(vehicle:getSpawnWorldOOBB():getCenter()) + right * x + forward * y + up * z
  local heading = math.deg(math.atan2(forward.x, forward.y))
  filmcamera.setPose(position, heading + yaw, -pitch, roll, fov)
end

function startFilming()
  run.filming = true
  run.clock = 0 -- real seconds
  run.picture = 0 -- the one being framed: the camera must hold still until time runs again
  if not run.cfg.capture.live then run.pictures = pictures.new(run.cfg.capture, TAKE_ON, RESUME_ON) end
  filmcamera.aimWith(aim)
  filmcamera.switchTo(stage.toWorld(vec3(0, 0, 2)))
end

local function eachCar(action)
  for name, car in pairs(run.cfg.cars) do
    local vehicle = getObjectByID(car.id)
    if not vehicle then return fail(name .. ' disappeared') end
    action(vehicle, car, name)
  end
end

local function settle()
  if run.t > PLACE_AT and not run.placed then
    run.placed = true
    eachCar(putOnPath)
  elseif run.t > (run.cfg.isTest and DRIVE_TEST_AT or DRIVE_AT) then
    eachCar(function(vehicle, car) car.frontZ = vehicle:getSpawnWorldOOBB():getCenter().z end)
    run.phase, run.t = 'drive', run.startT
    if run.cfg.capture and not run.filming then startFilming() end
  end
end

local function record()
  local sample = { t = run.t, cars = {} }
  eachCar(function(vehicle, car, name)
    if not car.isDriving and run.t >= car.path[1].t then setOff(vehicle, car) end
    local box, state = vehicle:getSpawnWorldOOBB(), map.objects[car.id]
    local forward = vec3(vehicle:getDirectionVector())
    local front = stage.toStage(box:getCenter() + forward * box:getHalfExtents().y)
    local back = stage.toStage(box:getCenter() - forward * box:getHalfExtents().y)
    sample.cars[name] = {
      x = front.x,
      y = front.y,
      backX = back.x,
      backY = back.y,
      upright = vehicle:getDirectionVectorUp().z, -- 1 on its wheels, 0 on its side
      damage = state and state.damage or 0,
    }
  end)
  table.insert(run.samples, sample)
end

local function finish()
  be:setSimulationTimeScale(1)
  if run.pictures then stopFilming() end -- a live show keeps its camera until the next shot
  local times = run.pictures and run.pictures.times
  jsonWriteFile('moviestunts/result.json', { samples = run.samples, times = times }, false)
  run.phase = 'done'
end

local function showLive()
  run.picture = math.max(run.t, 0) / run.cfg.capture.live.step
  if run.t > run.cfg.duration then finish() end
end

local function film(dtReal)
  run.clock = run.clock + dtReal
  pictures.measureUpdate(run.pictures, dtReal)
  local due = run.cfg.capture.frames[run.picture + 1]
  if not due then
    finish()
  elseif not run.pictures.stoppedFor then
    local timeLeft = due - run.t
    pictures.approach(run.pictures, timeLeft, SLOWEST, timeLeft > FAR_AWAY and 1 or NEAR_SPEED)
  elseif pictures.expose(run.pictures, run.clock, run.t) then
    run.picture = run.picture + 1
  end
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' or run.phase == 'failed' then return end
  if dtSim <= 0 then -- stopped for a picture
    if run.pictures then film(dtReal) end
    return
  end
  run.t = run.t + dtSim
  if run.phase == 'settle' then return settle() end
  record()
  if run.phase ~= 'drive' then return end
  if run.pictures then
    film(dtReal)
  elseif run.filming then
    showLive()
  elseif run.t > run.cfg.duration then
    finish()
  end
end

function M.status()
  return jsonEncode({
    phase = run and run.phase or 'idle',
    t = run and run.t,
    picture = run and run.picture,
    error = run and run.error,
  })
end

return M
