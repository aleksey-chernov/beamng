-- The Dark Knight truck flip: a semi and its trailer go end over end over the nose.
-- The film used a piston under the trailer. Here a short push swings the whole rig around its front bumper.
-- Street coordinates are { right, forward, up } in metres from the point where the truck starts.
local M = {}

local camerapath = require('moviestunts/truckflip/camerapath')
local effects = require('moviestunts/truckflip/effects')
local filmcamera = require('moviestunts/lib/filmcamera')
local heading = require('moviestunts/lib/heading')
local pictures = require('moviestunts/lib/pictures')
local set = require('moviestunts/truckflip/set')

local TAKE_ON, RESUME_ON = 3, 5
local SLOWEST = 0.01
local FAR_AWAY = 0.3 -- seconds before the next picture in which the game may run at full speed
local NEAR_SPEED = 0.35
-- The push starts on a game update. Small steps around it make it start at the same moment in every run.
local PUSH_SPEED = 0.1
local AROUND_PUSH = 0.1 -- seconds before and after

local DOWN = vec3(0, 0, -1)
local SPAWN_RAY_HEIGHT, SPAWN_RAY_LENGTH = 60, 200
local TRAILER_GAP = 16 -- metres the trailer spawns behind the truck
local SPAWN_HEIGHT = 0.3
local CLEARCOAT, CLEARCOAT_ROUGHNESS = 0.3, 0.1
local CAMERA_START = { 0, 0, 3 }
local HITCH_AT, DRIVE_AT, HITCH_TIMEOUT = 1, 4, 10 -- seconds after the rig appears
local RIG_MARK = 'stuntRig'
local ROLLING_WITH_LIGHTS = "input.event('parkingbrake', 0, 1) input.event('brake', 0, 1) electrics.setLightsState(1)"

-- seconds the cloud lasts, seconds its first burst lasts, seconds between puffs, particles in a puff
local STEAM = { lasts = 1.8, burst = 0.4, interval = 0.02, burstCount = 5, count = 1 }
local DUST = { lasts = 1.6, burst = 0.3, interval = 0.03, burstCount = 6, count = 2 }
local EARLIEST_LANDING = 1 -- seconds after the push
local ON_ITS_ROOF = -0.93 -- how far the trailer's up vector points up

local ROAD_FROM, ROAD_TO, ROAD_STEP = -60, 240, 5
local ROAD_COLUMNS = { 0, -6, -2 }
local ROAD_RAY_HEIGHT, ROAD_RAY_LENGTH = 12, 40

local run

local function toStreet(d) return { d:dot(run.right), d:dot(run.forward), d.z } end

local function toWorld(p) return run.origin + run.right * p[1] + run.forward * p[2] + vec3(0, 0, p[3]) end

local function roadHeight(p)
  local from = vec3(p.x, p.y, p.z + SPAWN_RAY_HEIGHT)
  return from.z - castRayStatic(from, DOWN, SPAWN_RAY_LENGTH)
end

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

function M.clear()
  stopFilming()
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
  for _, vehicle in ipairs(getAllVehicles()) do -- also rigs left by an interrupted run
    if vehicle:getField(RIG_MARK, '') == '1' then vehicle:delete() end
  end
  run = nil
end

-- paint: { red, green, blue, metallic, roughness }
local function newPaint(paint)
  local color = { x = paint[1], y = paint[2], z = paint[3], w = 1 }
  return createVehiclePaint(color, { paint[4], paint[5], CLEARCOAT, CLEARCOAT_ROUGHNESS })
end

local function spawnPart(part, behind)
  local position = run.origin - run.forward * behind
  position.z = roadHeight(vec3(position.x, position.y, run.origin.z)) + SPAWN_HEIGHT
  local vehicle = core_vehicles.spawnNewVehicle(part.model, {
    config = part.config,
    pos = position,
    rot = quatFromDir(run.forward, vec3(0, 0, 1)),
    paint = newPaint(part.paint),
    paint2 = newPaint(part.paint2),
    paint3 = newPaint(part.paint3),
    autoEnterVehicle = false,
  })
  if not vehicle then return end
  vehicle:setField(RIG_MARK, '', '1')
  return vehicle:getId()
end

-- cfg: { site = { x, y, z, heading }, truck, trailer, lights, scenery, speed, duration, pushAt = seconds
-- after the launch, pushSeconds, spinRadPerSecond, capture }
-- capture: { name, rate = pictures saved per real second, superSampling, frames = simulated time of each picture,
-- cam = keys for camerapath }
function M.start(cfg)
  M.clear()
  simTimeAuthority.setInstant(1)
  local forward, right = heading.axes(cfg.site.heading)
  local origin = vec3(cfg.site.x, cfg.site.y, 0)
  origin.z = roadHeight(vec3(origin.x, origin.y, cfg.site.z))
  run = { cfg = cfg, forward = forward, right = right, origin = origin, t = 0, phase = 'settle', samples = {} }
  set.dress(cfg.lights, cfg.scenery, toWorld)
  run.truck = spawnPart(cfg.truck, 0)
  run.trailer = run.truck and spawnPart(cfg.trailer, TRAILER_GAP)
  if not run.trailer then fail('the game could not spawn the truck and its trailer') end
end

local function hitch()
  local truckOffsets = core_vehicles.vehsCouplerOffset[run.truck]
  local trailerOffsets = core_vehicles.vehsCouplerOffset[run.trailer]
  if not truckOffsets or not trailerOffsets then
    if run.t > HITCH_TIMEOUT then fail('the game did not report the couplers of the truck and trailer') end
    return
  end
  for truckNode, tag in pairs(core_vehicles.vehsCouplerTags[run.truck]) do
    for trailerNode, coupler in pairs(core_vehicles.vehsCouplerCache[run.trailer]) do
      if coupler.tag == tag and tag:find('fifthwheel') then
        run.hitched = true
        spawn.placeTrailer(run.truck, truckOffsets[truckNode], run.trailer, trailerOffsets[trailerNode], tag)
        return
      end
    end
  end
  fail('the truck and trailer have no matching coupler')
end

local function aim()
  local pose = camerapath.at(run.cfg.capture.cam, run.picture)
  local x, y, z, yaw, pitch, roll, fov = unpack(pose)
  filmcamera.setPose(toWorld({ x, y, z }), run.cfg.site.heading + yaw, -pitch, roll, fov)
end

local function startFilming()
  run.filming = true
  run.clock = 0 -- real seconds
  run.picture = 0 -- the one being framed: the camera must hold still until time runs again
  run.pictures = pictures.new(run.cfg.capture, TAKE_ON, RESUME_ON)
  filmcamera.aimWith(aim)
  filmcamera.switchTo(toWorld(CAMERA_START))
end

local function drive(truck, trailer)
  run.phase, run.t = 'drive', 0
  if run.cfg.capture then startFilming() end
  local velocity = run.forward * run.cfg.speed
  for _, vehicle in ipairs({ truck, trailer }) do
    vehicle:queueLuaCommand(ROLLING_WITH_LIGHTS)
    vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 0, velocity.x, velocity.y, 0)
  end
end

local function settle(truck, trailer)
  if not run.hitched then
    if run.t > HITCH_AT then hitch() end
  elseif run.t > DRIVE_AT then
    drive(truck, trailer)
  end
end

local function pose(vehicle)
  return {
    p = toStreet(vehicle:getPosition() - run.origin),
    f = toStreet(vec3(vehicle:getDirectionVector())),
    u = toStreet(vec3(vehicle:getDirectionVectorUp())),
  }
end

local function isCoupled()
  local couplings = core_trailerRespawn and core_trailerRespawn.getTrailerData and core_trailerRespawn.getTrailerData()
  return couplings and couplings[run.truck] ~= nil
end

local function record(truck, trailer)
  table.insert(run.samples, {
    t = run.t,
    truck = pose(truck),
    trailer = pose(trailer),
    coupled = isCoupled(),
  })
end

local function pushOver(truck, trailer)
  run.phase = 'flip'
  local box = truck:getSpawnWorldOOBB()
  local centre, halfSize = box:getCenter(), box:getHalfExtents()
  local bumper = centre + run.forward * halfSize.y
  bumper.z = centre.z - halfSize.z
  local command = effects.push(bumper, run.forward, run.cfg.spinRadPerSecond, run.cfg.pushSeconds)
  truck:queueLuaCommand(command)
  trailer:queueLuaCommand(command)
end

local function puff(trailer, cloud, age, makeCommand)
  if run.t - (run.lastPuff or 0) <= cloud.interval then return end
  run.lastPuff = run.t
  trailer:queueLuaCommand(makeCommand(age < cloud.burst and cloud.burstCount or cloud.count))
end

local function addSteamAndDust(trailer)
  local sincePush = run.t - run.cfg.pushAt
  if sincePush > 0 and sincePush < STEAM.lasts then
    puff(trailer, STEAM, sincePush, effects.steam)
  end
  if sincePush > EARLIEST_LANDING and not run.landedT and trailer:getDirectionVectorUp().z < ON_ITS_ROOF then
    run.landedT = run.t
  end
  local sinceLanding = run.landedT and run.t - run.landedT
  if sinceLanding and sinceLanding < DUST.lasts then puff(trailer, DUST, sinceLanding, effects.dust) end
end

-- Heights along the run, for placing cameras: rows of { y, height at x = 0, -6 and -2 }.
local function measureRoad()
  local road = {}
  for y = ROAD_FROM, ROAD_TO, ROAD_STEP do
    local row = { y }
    for _, x in ipairs(ROAD_COLUMNS) do
      local distance = castRayStatic(toWorld({ x, y, ROAD_RAY_HEIGHT }), DOWN, ROAD_RAY_LENGTH)
      table.insert(row, ROAD_RAY_HEIGHT - distance)
    end
    table.insert(road, row)
  end
  return road
end

local function finish()
  be:setSimulationTimeScale(1)
  stopFilming()
  local times = run.pictures and run.pictures.times
  jsonWriteFile('moviestunts/result.json', { samples = run.samples, times = times, road = measureRoad() }, false)
  run.phase = 'done'
end

local function fastestNow()
  return math.abs(run.t - run.cfg.pushAt) < AROUND_PUSH and PUSH_SPEED or 1
end

local function film(dtReal)
  run.clock = run.clock + dtReal
  pictures.measureUpdate(run.pictures, dtReal)
  local due = run.cfg.capture.frames[run.picture + 1]
  if not due then
    finish()
  elseif not run.pictures.stoppedFor then
    local timeLeft = due - run.t
    local fastest = math.min(fastestNow(), timeLeft > FAR_AWAY and 1 or NEAR_SPEED)
    pictures.approach(run.pictures, timeLeft, SLOWEST, fastest)
  elseif pictures.expose(run.pictures, run.clock, run.t) then
    run.picture = run.picture + 1
  end
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' or run.phase == 'failed' then return end
  local truck, trailer = getObjectByID(run.truck), getObjectByID(run.trailer)
  if not truck or not trailer then return fail('the truck or its trailer disappeared') end
  if dtSim <= 0 then -- stopped for a picture
    if run.filming then film(dtReal) end
    return
  end
  run.t = run.t + dtSim
  if run.phase == 'settle' then return settle(truck, trailer) end
  record(truck, trailer)
  if run.phase == 'drive' and run.t > run.cfg.pushAt then pushOver(truck, trailer) end
  addSteamAndDust(trailer)
  if run.filming then
    film(dtReal)
  elseif run.t > run.cfg.duration then
    finish()
  else
    be:setSimulationTimeScale(fastestNow())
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
