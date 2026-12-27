-- One car per run over a twisted wooden ramp: spawn, settle, tow, fly, film, finish.
local M = {}

local cameras = require('moviestunts/rampjump/cameras')
local car = require('moviestunts/rampjump/car')
local filmcamera = require('moviestunts/lib/filmcamera')
local filming = require('moviestunts/rampjump/filming')
local playercar = require('moviestunts/lib/playercar')
local ramp = require('moviestunts/rampjump/ramp')
local site = require('moviestunts/rampjump/site')

local MEASURE_AT, LAUNCH_AT = 2, 3 -- real seconds after the car appears
local SPAWN_HEIGHT = 0.5
local PLAYER_MARK = 'stuntPlayer'
local BOOST_WIDTH, BOOST_MIN_SPEED = 4, 3 -- metres beside the centreline, and m/s
local TOW_END = -5 -- the tow lets go this far before the ramp
local TOW_GAIN = 0.08 -- corrections stay small because the measured speed lags the push by a few updates
local STRONGEST_PUSH, STRONGEST_LAUNCH_PUSH = 0.1, 0.25 -- m/s per update
local STRONGEST_STEER = 0.05
local DRIFT_GAIN, LARGEST_DRIFT = 1.5, 0.6
local FASTEST_SIDESTEP = 0.5 -- m/s
local FULL_STEER_SPEED = 5 -- m/s; a slower car is steered less

local START_ENGINE = [[
  input.event('parkingbrake', 0, 2)
  if controller.mainController and controller.mainController.setStarter then controller.mainController.setStarter(true) end
]]
local MEASURE_CENTRE_OF_GRAVITY = [[
  local c = obj:calcCenterOfGravity(false) - obj:getPosition()
  obj:queueGameEngineLua(string.format('extensions.moviestunts_rampjump.onCg(%d,%f,%f,%f)', obj:getId(), c.x, c.y, c.z))
]]
local STEER = "input.event('steering', %f, 2)" -- 1 is full lock to the right
local RELEASE_CONTROLS = "input.event('parkingbrake', 0, 2); input.event('steering', 0, 2)"
local FULL_THROTTLE = "input.event('throttle', 1, 2)"
local NO_THROTTLE = "input.event('throttle', 0, 2)"

local run
local boost -- { speed, acceleration, runUp }: in a playground, the help a slow vehicle gets towards the ramp

local function runningCar() return run and run.vid and getObjectByID(run.vid) end

local function enterCar()
  local vehicle = runningCar()
  if vehicle then be:enterVehicle(0, vehicle) end
end

local function stopFilming()
  if not run or not run.filming then return end
  run.filming = false
  filmcamera.release()
  enterCar()
end

local function removeCar()
  local vehicle = runningCar()
  if vehicle then vehicle:delete() end
end

local function fail(problem)
  be:setSimulationTimeScale(1)
  stopFilming()
  run.phase, run.error = 'failed', problem
end

function M.clear()
  stopFilming()
  removeCar()
  playercar.remove(PLAYER_MARK)
  ramp.remove()
  run, boost = nil, nil
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
end

-- cfg: { site, ramp, runUp, speed, duration, car = { model, config, refOffsetX, yaw }, launch, offsetX, steerLeft,
-- timeScale, capture }. offsetX is metres right of the centreline. steerLeft is how far the wheel is turned while the
-- deck twists, 1 being full lock: the left side of the deck rises more, so it adds roll. timeScale: flights differ slightly between normal speed and
-- slow motion, so tune at filming speed.
function M.start(cfg)
  stopFilming()
  removeCar()
  be:setSimulationTimeScale(1)
  site.place(cfg.site)
  run = {
    cfg = cfg,
    phase = 'settle',
    ramp = ramp.ensure(cfg),
    clock = 0, -- real seconds
    t = 0, -- simulated seconds since the launch
    turns = 0,
    drift = 0,
    towSpeed = 0,
    samples = {},
    cuts = {},
  }
  local position = vec3((cfg.car.refOffsetX or 0) + (cfg.offsetX or 0), -cfg.runUp, 0)
  position.z = site.groundHeight(position) + SPAWN_HEIGHT
  local vehicle = core_vehicles.spawnNewVehicle(cfg.car.model, {
    config = cfg.car.config,
    pos = site.toWorld(position),
    rot = quatFromAxisAngle(vec3(0, 0, 1), math.rad(cfg.car.yaw or 0)) * site.vehicleRotation,
    autoEnterVehicle = false,
  })
  if not vehicle then return fail('the game could not spawn ' .. cfg.car.model) end
  run.vid = vehicle:getId()
  enterCar() -- first, because without a player vehicle the game cannot leave the scripted camera
  core_camera.exitCinematicCamera()
  vehicle:queueLuaCommand(START_ENGINE)
  be:setPhysicsRunning(true)
end

-- The ramp and one car for a person to drive. cfg: { site, ramp, runUp, car, boost = optional, see above }
function M.playground(cfg)
  M.clear()
  site.place(cfg.site)
  ramp.ensure(cfg)
  local position = vec3(cfg.car.refOffsetX or 0, -cfg.runUp, 0)
  position.z = site.groundHeight(position) + SPAWN_HEIGHT
  local rotation = quatFromAxisAngle(vec3(0, 0, 1), math.rad(cfg.car.yaw or 0)) * site.vehicleRotation
  playercar.put(cfg.car, PLAYER_MARK, site.toWorld(position), rotation)
  boost = cfg.boost
end

-- Pushes whatever the person drives along the run-up while they hold the throttle.
local function helpPlayer(dtSim)
  local vehicle = getPlayerVehicle(0)
  if not vehicle or dtSim <= 0 then return end
  core_vehicleBridge.registerValueChangeNotification(vehicle, 'throttle_input')
  local throttle = core_vehicleBridge.getCachedVehicleData(vehicle:getId(), 'throttle_input') or 0
  local at, velocity = site.toLocal(vec3(vehicle:getPosition())), vec3(vehicle:getVelocity())
  local speed = site.directionToLocal(velocity).y
  local isOnRunUp = math.abs(at.x) < BOOST_WIDTH and at.y > -boost.runUp - BOOST_WIDTH and at.y < TOW_END
  if not isOnRunUp or throttle < 0.5 or speed < BOOST_MIN_SPEED or speed > boost.speed then return end
  local push = velocity:normalized() * (boost.acceleration * dtSim)
  vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 1, push.x, push.y, 0)
end

-- Vehicle Lua reports its centre of gravity relative to the reference node.
function M.onCg(vid, dx, dy, dz)
  if not run or run.vid ~= vid then return end
  local vehicle = getObjectByID(vid)
  if not vehicle then return end
  local forward, up = vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())
  local offset, position = vec3(dx, dy, dz), vec3(vehicle:getPosition())
  run.cg = { f = offset:dot(forward), u = offset:dot(up), r = offset:dot(forward:cross(up)) }
  run.cgHeight = position.z + dz - core_terrain.getTerrainHeight(position)
end

local function aim(dtSim)
  local vehicle = runningCar()
  if vehicle and #run.samples > 0 then cameras.aim(run, vehicle, dtSim) end
end

local function launch(vehicle)
  local cfg = run.cfg
  if cfg.capture and filming.usesSteeringWheel(cfg.capture) and not car.steeringWheel(vehicle) then
    return fail(cfg.car.model .. ' has no steering wheel to place the camera from')
  end
  be:setSimulationTimeScale(cfg.timeScale or 1)
  if cfg.capture then
    run.filming = true
    filmcamera.aimWith(aim)
    filming.start(run)
  end
  vehicle:queueLuaCommand(RELEASE_CONTROLS)
  if cfg.launch then
    vehicle:queueLuaCommand(FULL_THROTTLE)
  else
    local velocity = site.forward * cfg.speed
    vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 0, velocity.x, velocity.y, 0)
  end
  run.phase = 'fly'
end

local function settle(vehicle)
  if run.clock > MEASURE_AT and not run.measured then
    run.measured = true
    vehicle:queueLuaCommand(MEASURE_CENTRE_OF_GRAVITY)
  end
  if run.clock > LAUNCH_AT then launch(vehicle) end
end

local function totalRoll(roll)
  if run.lastRoll then
    if roll - run.lastRoll > math.pi then run.turns = run.turns - 1 end
    if roll - run.lastRoll < -math.pi then run.turns = run.turns + 1 end
  end
  run.lastRoll = roll
  return roll + run.turns * 2 * math.pi
end

local function record(vehicle)
  local position, forward, up = car.pose(vehicle, run.cg)
  local velocity = site.directionToLocal(vec3(vehicle:getVelocity()))
  local state = map.objects[run.vid]
  local sample = {
    t = run.t,
    x = position.x,
    y = position.y,
    z = position.z,
    vx = velocity.x,
    vy = velocity.y,
    vz = velocity.z,
    roll = math.deg(totalRoll(car.rollOf(forward, up))),
    pitch = math.deg(math.asin(clamp(forward.z, -1, 1))),
    yaw = math.deg(math.atan2(forward.x, forward.y)),
    damage = state and state.damage or 0,
  }
  table.insert(run.samples, sample)
  return sample
end

-- launch is a list of { speed, acceleration }: each acceleration applies until that speed is reached.
local function launchSpeed(dtSim)
  for _, stage in ipairs(run.cfg.launch) do
    local speed, acceleration = stage[1], stage[2]
    if run.towSpeed < speed then
      run.towSpeed = math.min(speed, run.towSpeed + acceleration * dtSim)
      break
    end
  end
  return run.towSpeed
end

-- Hold the car at its speed and on the centreline until just before the ramp, like a tow cable. With cfg.launch it
-- pulls away from a standstill instead. The engine runs too, so the vehicle moves like a driven one, but the cable
-- does most of the work.
local function tow(vehicle, now, dtSim)
  local cfg = run.cfg
  if cfg.speed == 0 or run.released then return end
  if now.y > TOW_END then
    run.released = true
    if cfg.launch then vehicle:queueLuaCommand(NO_THROTTLE) end
    return
  end
  local speed = cfg.launch and launchSpeed(dtSim) or cfg.speed
  local strongest = cfg.launch and STRONGEST_LAUNCH_PUSH or STRONGEST_PUSH
  local aside = (cfg.offsetX or 0) - now.x
  run.drift = clamp(run.drift + aside * DRIFT_GAIN * dtSim, -LARGEST_DRIFT, LARGEST_DRIFT) -- the road slopes sideways
  local push = clamp((speed - now.vy) * TOW_GAIN, -strongest, strongest)
  local sidewaysSpeed = clamp(aside, -FASTEST_SIDESTEP, FASTEST_SIDESTEP) + run.drift
  local steer = clamp((sidewaysSpeed - now.vx) * TOW_GAIN, -STRONGEST_STEER, STRONGEST_STEER)
  local change = site.forward * push + site.right * steer * math.min(1, speed / FULL_STEER_SPEED)
  vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 1, change.x, change.y, 0)
end

local function steerOnRamp(vehicle, now)
  local steerLeft, shape = run.cfg.steerLeft or 0, run.cfg.ramp
  if steerLeft == 0 then return end
  local twistStart = shape.climb - (shape.overlap or 0)
  local isTwisting = now.y > twistStart and now.y < run.ramp.lip.y
  if isTwisting ~= (run.isSteering or false) then
    run.isSteering = isTwisting
    vehicle:queueLuaCommand(STEER:format(isTwisting and -steerLeft or 0))
  end
end

local function finish()
  be:setSimulationTimeScale(1)
  stopFilming()
  local pictureTimes = run.pictures and run.pictures.times or {}
  jsonWriteFile('moviestunts/result.json', {
    cg = run.cg,
    cgHeight = run.cgHeight,
    frames = #pictureTimes,
    cuts = run.cuts,
    frameTimes = pictureTimes,
    lip = { y = run.ramp.lip.y },
    samples = run.samples,
  }, false)
  run.phase = 'done'
end

local function fly(vehicle, dtReal, dtSim)
  run.t = run.t + dtSim
  local now = record(vehicle)
  tow(vehicle, now, dtSim)
  steerOnRamp(vehicle, now)
  local isFilmed = run.filming and not filming.update(run, dtReal)
  if isFilmed or run.t >= run.cfg.duration then finish() end
end

function M.onUpdate(dtReal, dtSim)
  if boost then helpPlayer(dtSim) end
  if not run or run.phase == 'done' or run.phase == 'failed' then return end
  run.clock = run.clock + dtReal
  local vehicle = runningCar()
  if not vehicle then return fail('the car disappeared') end
  if run.phase == 'settle' then
    settle(vehicle)
  else
    fly(vehicle, dtReal, dtSim)
  end
end

function M.status()
  return jsonEncode({
    phase = run and run.phase or 'idle',
    t = run and run.t,
    picture = run and run.pictures and #run.pictures.times,
    error = run and run.error,
  })
end

return M
