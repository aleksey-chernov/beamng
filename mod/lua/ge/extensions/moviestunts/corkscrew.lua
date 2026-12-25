-- Corkscrew jump: one twisted wooden ramp on a road, one car per run.
-- Builds the ramp from parameters, launches the car and records the flight.
-- Filming runs in slow motion so each video frame can be saved.
--
-- All maths is in ramp coordinates: the origin is the foot of the ramp, +Y is the driving
-- direction, +X is right, and roll is positive when the right side goes down.

local M = {}
local DS = 0.2 -- metres between ramp cross-sections
local TOW_END = -5 -- the tow lets go this far before the ramp

local run = nil
local ramp = nil -- { key, meshes, lip, clearance }; stays in place between cars
local site = nil -- { o, fwd, right, rot }

local function setSite(c)
  local h = math.rad(c.heading)
  site = { fwd = vec3(math.sin(h), math.cos(h), 0), right = vec3(math.cos(h), -math.sin(h), 0) }
  site.o = vec3(c.x, c.y, 0)
  site.o.z = core_terrain.getTerrainHeight(site.o) or 0
  site.rot = quatFromAxisAngle(vec3(0, 0, 1), -h)
  if (site.rot * vec3(0, 1, 0)):dot(site.fwd) < 0.99 then site.rot = quatFromAxisAngle(vec3(0, 0, 1), h) end
end
local function dirToWorld(d) return site.right * d.x + site.fwd * d.y + vec3(0, 0, d.z) end
local function toWorld(p) return site.o + dirToWorld(p) end
local function dirToLocal(d) return vec3(d:dot(site.right), d:dot(site.fwd), d.z) end
local function toLocal(p) return dirToLocal(p - site.o) end
local function groundZ(p) return (core_terrain.getTerrainHeight(toWorld(p)) or 0) - site.o.z end

local function smooth(u)
  u = clamp(u, 0, 1)
  return u * u * (3 - 2 * u)
end

local function axes(pitch, roll)
  local fwd = vec3(0, math.cos(pitch), math.sin(pitch))
  local up0 = vec3(0, -math.sin(pitch), math.cos(pitch))
  local right0 = vec3(1, 0, 0)
  local up = up0 * math.cos(roll) + right0 * math.sin(roll)
  local right = right0 * math.cos(roll) - up0 * math.sin(roll)
  return fwd, up, right
end

-- The deck is offset from the path of the car's centre of gravity, so the car rolls about
-- its own CG instead of being thrown sideways.
local function rampStations(p)
  local out, cg, s = {}, vec3(0, 0, p.hcg), 0
  -- overlap: metres of twist done while the ramp still curves upward, which keeps a heavy vehicle
  -- pressed onto the deck
  local flat = p.climb - (p.overlap or 0)
  local total = flat + p.twist
  while true do
    local pitch = math.rad(p.pitch) * smooth(s / p.climb)
    local roll = math.rad(p.roll) * clamp((s - flat) / p.twist, 0, 1) ^ p.power
    local _, up, right = axes(pitch, roll)
    local c = cg - up * p.hcg
    out[#out + 1] = { l = c - right * p.halfWidth, r = c + right * p.halfWidth, up = up }
    if s >= total - 1e-6 then return out, cg end
    local ds = math.min(DS, total - s)
    cg = cg + axes(pitch, 0) * ds
    s = s + ds
  end
end

local function newPart(material)
  local part = require('editor/toolUtilities/meshPart').newPart()
  part.material = material
  return part
end

-- One flat face; n points to the visible side. The wood grain runs along a -> b.
local function face(part, a, b, c, d, n, grain)
  local w, h = a:distance(b) / 2, a:distance(d) / 2
  local o = grain or 0
  require('editor/toolUtilities/meshPart').face4(
    part,
    a,
    b,
    c,
    d,
    n.x,
    n.y,
    n.z,
    { o, o },
    { o, o + w },
    { o + h, o + w },
    { o + h, o }
  )
end

-- Square timber between two points.
local function timber(part, p, q, size)
  local dir = q - p
  if dir:length() < 0.05 then return end
  dir:normalize()
  local side = dir:cross(math.abs(dir.z) > 0.9 and vec3(0, 1, 0) or vec3(0, 0, 1))
  side:normalize()
  local top = side:cross(dir)
  local g = math.random()
  for _, ax in ipairs({ { side, top }, { side * -1, top }, { top, side }, { top * -1, side } }) do
    local n, t = ax[1] * (size / 2), ax[2] * (size / 2)
    face(part, p + n - t, q + n - t, q + n + t, p + n + t, ax[1], g)
  end
  face(
    part,
    p - side * (size / 2) - top * (size / 2),
    p + side * (size / 2) - top * (size / 2),
    p + side * (size / 2) + top * (size / 2),
    p - side * (size / 2) + top * (size / 2),
    dir * -1,
    g
  )
  face(
    part,
    q - side * (size / 2) - top * (size / 2),
    q + side * (size / 2) - top * (size / 2),
    q + side * (size / 2) + top * (size / 2),
    q - side * (size / 2) + top * (size / 2),
    dir,
    g
  )
end

local function addMesh(name, part)
  local function convert(list, fn)
    for i, v in ipairs(list) do
      local w = fn(vec3(v.x, v.y, v.z))
      list[i] = { x = w.x, y = w.y, z = w.z }
    end
  end
  convert(part.verts, toWorld)
  convert(part.normals, dirToWorld)
  local m = createObject('ProceduralMesh')
  m:registerObject(name)
  m.canSave = false
  scenetree.MissionGroup:addObject(m.obj)
  m:createMesh({ { part } })
  table.insert(ramp.meshes, m:getId())
end

-- Cars drive on a smooth, single-sided deck (a second face below it would trap wheels). The boards, 1 cm proud of it, and the frame are visual only,
-- so board edges cannot disturb the physics.
local function buildDeckAndFrame(st, thick)
  math.randomseed(7)
  local deck, boards, frame = newPart('moviestunts_wood_dark'), newPart('moviestunts_wood'), newPart('moviestunts_wood')
  local clearance = math.huge
  for i = 1, #st do
    local c = st[i]
    clearance = math.min(clearance, c.l.z - groundZ(c.l), c.r.z - groundZ(c.r))
  end
  for i = 1, #st - 1 do
    local a, b = st[i], st[i + 1]
    face(deck, a.l, a.r, b.r, b.l, a.up)
    -- board: slightly uneven length, small gap to the next one
    local across, gap = a.r - a.l, (b.l - a.l) * 0.04
    across:normalize()
    local ol, orr = across * (0.02 + 0.07 * math.random()), across * (0.02 + 0.07 * math.random())
    local up, g = a.up * 0.01, math.random()
    local p1, p2, p3, p4 = a.l - ol + up + gap, a.r + orr + up + gap, b.r + orr + up - gap, b.l - ol + up - gap
    local d = a.up * 0.06
    face(boards, p1, p2, p3, p4, a.up, g)
    face(boards, p1, p2, p2 - d, p1 - d, vec3(0, -1, 0), g)
    face(boards, p4, p3, p3 - d, p4 - d, vec3(0, 1, 0), g)
    face(boards, p1, p4, p4 - d, p1 - d, across * -1, g)
    face(boards, p2, p3, p3 - d, p2 - d, across, g)
  end
  local prev
  local every = math.floor(9 * thick + 0.5)
  for i = 1, #st, every do
    if #st - i < every then i = #st - 1 end
    local c = st[i]
    local cur = { l = c.l - c.up * 0.12, r = c.r - c.up * 0.12 }
    cur.gl = vec3(cur.l.x, cur.l.y, groundZ(cur.l) - 0.3)
    cur.gr = vec3(cur.r.x, cur.r.y, groundZ(cur.r) - 0.3)
    timber(frame, cur.l, cur.r, 0.12 * thick)
    for _, k in ipairs({ 'l', 'r' }) do
      timber(frame, cur['g' .. k], cur[k], 0.14 * thick)
    end
    if math.min(cur.l.z - cur.gl.z, cur.r.z - cur.gr.z) > 0.9 then
      timber(frame, cur.gl + vec3(0, 0, 0.4), cur.r - vec3(0, 0, 0.1), 0.08 * thick)
      timber(frame, cur.gr + vec3(0, 0, 0.4), cur.l - vec3(0, 0, 0.1), 0.08 * thick)
    end
    if prev then
      for _, k in ipairs({ 'l', 'r' }) do
        timber(frame, prev[k], cur[k], 0.12 * thick)
        if cur[k].z - cur['g' .. k].z > 0.9 or prev[k].z - prev['g' .. k].z > 0.9 then
          timber(frame, prev['g' .. k] + vec3(0, 0, 0.4), cur[k] - vec3(0, 0, 0.1), 0.08 * thick)
          timber(frame, cur['g' .. k] + vec3(0, 0, 0.4), prev[k] - vec3(0, 0, 0.1), 0.08 * thick)
        end
      end
    end
    prev = cur
  end
  addMesh('moviestunts_ramp_deck', deck)
  be:reloadCollision() -- without this, physics ignores the new mesh
  -- Added after the collision bake: collisionType 'None' does not stop these from being solid.
  addMesh('moviestunts_ramp_boards', boards)
  addMesh('moviestunts_ramp_frame', frame)
  return clearance
end

-- Remove bushes a car would hit. In memory only: reloading the level brings them back.
local function clearPath(cfg)
  local forest = core_forest.getForestObject()
  if not forest then return end
  local data = forest:getData()
  for _, item in ipairs(data:getItems()) do
    local p = toLocal(item:getPosition())
    if
      p.x > -6
      and p.x < (cfg.ramp.clearRight or 6)
      and p.y > -cfg.runUp - 20
      and p.y < (cfg.ramp.climb + cfg.ramp.twist) * 5.2
    then
      data:removeItem(item)
    end
  end
end

local function removeRamp()
  for _, id in ipairs(ramp and ramp.meshes or {}) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  ramp = nil
end

local function ensureRamp(cfg)
  local key = jsonEncode({ cfg.site, cfg.ramp })
  if ramp and ramp.key == key then return end
  removeRamp()
  loadJsonMaterialsFile('/art/moviestunts/main.materials.json')
  clearPath(cfg)
  ramp = { key = key, meshes = {} }
  local stations, lip = rampStations(cfg.ramp)
  ramp.lip = lip
  ramp.clearance = buildDeckAndFrame(stations, cfg.ramp.timber or 1)
end

local function rollOf(fwd, up)
  local right0 = fwd:cross(vec3(0, 0, 1))
  right0:normalize()
  return math.atan2(up:dot(right0), up:dot(right0:cross(fwd)))
end

-- Hand the view back to the player; the filming camera overrides every normal one.
local function giveCamera()
  core_camera.exitCinematicCamera()
  local v = run and run.vid and getObjectByID(run.vid)
  if v then be:enterVehicle(0, v) end
end

-- The steering wheel, which the interior cameras are placed from.
local function wheelProp()
  local v = run and getObjectByID(run.vid)
  local data = v and core_vehicle_manager.getVehicleData(run.vid)
  for i, p in pairs(data and data.vdata.props or {}) do
    if p.func == 'steering' and p.mesh and v:getProp(p.pid or i) then return v:getProp(p.pid or i) end
  end
end

local function removeCar()
  local v = run and run.vid and getObjectByID(run.vid)
  if v then v:delete() end
end

function M.clear()
  removeCar()
  removeRamp()
  run = nil
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
end

-- Vehicle Lua reports its centre of gravity relative to the reference node.
function M.onCg(vid, dx, dy, dz)
  if not run or run.vid ~= vid then return end
  local v = getObjectByID(vid)
  local f, u = vec3(v:getDirectionVector()), vec3(v:getDirectionVectorUp())
  local d, p = vec3(dx, dy, dz), vec3(v:getPosition())
  run.cg = { f = d:dot(f), u = d:dot(u), r = d:dot(f:cross(u)) }
  run.cgHeight = p.z + dz - core_terrain.getTerrainHeight(p)
end

-- cfg: { site = {x, y, heading}, ramp = {...}, car = {model, config, refOffsetX, yaw = degrees to straighten a model that spawns crooked}, speed, runUp, time, capture }
-- timeScale: flights differ slightly between normal speed and slow motion, so tune at filming speed.
-- launch: accelerate from a standstill, see tow(). offsetX: metres right of the centreline.
-- capture: { name, fps, rate = frames saved per real second, shots = { { cam = {...}, untilY, untilT, untilV, lasts, slow, skip } } }; shots are cut together in one take.
function M.start(cfg)
  removeCar()
  be:setSimulationTimeScale(1)
  setSite(cfg.site)
  for _, id in ipairs(cfg.removeVehicles or {}) do
    local v = getObjectByID(id)
    if v then v:delete() end
  end
  ensureRamp(cfg)
  run = {
    cfg = cfg,
    phase = 'settle',
    clock = 0,
    frame = 0,
    t = 0,
    turns = 0,
    samples = {},
    cuts = {},
    frameTimes = {},
    lastSave = 0,
  }
  local start = vec3((cfg.car.refOffsetX or 0) + (cfg.offsetX or 0), -cfg.runUp, 0)
  start.z = groundZ(start) + 0.5
  local v = core_vehicles.spawnNewVehicle(cfg.car.model, {
    config = cfg.car.config,
    pos = toWorld(start),
    rot = quatFromAxisAngle(vec3(0, 0, 1), math.rad(cfg.car.yaw or 0)) * site.rot,
    autoEnterVehicle = false,
  })
  run.vid = v:getId()
  giveCamera()
  v:queueLuaCommand(
    "input.event('parkingbrake', 0, 2); if controller.mainController and controller.mainController.setStarter then controller.mainController.setStarter(true) end"
  )
  be:setPhysicsRunning(true)
  return 'started'
end

local function carPose(v) -- centre of gravity, forward and up, as of now
  local f, u = dirToLocal(vec3(v:getDirectionVector())), dirToLocal(vec3(v:getDirectionVectorUp()))
  local cg = run.cg or { f = 0, u = 0, r = 0 }
  return toLocal(vec3(v:getPosition())) + f * cg.f + u * cg.u + f:cross(u) * cg.r, f, u
end

local function sample()
  local v = getObjectByID(run.vid)
  if not v then return end
  local p, f, u = carPose(v)
  local vel = dirToLocal(vec3(v:getVelocity()))
  local roll = rollOf(f, u)
  if run.lastRoll then
    if roll - run.lastRoll > math.pi then run.turns = run.turns - 1 end
    if roll - run.lastRoll < -math.pi then run.turns = run.turns + 1 end
  end
  run.lastRoll = roll
  run.pos = p
  local o = map.objects[run.vid]
  table.insert(run.samples, {
    t = run.t,
    x = p.x,
    y = p.y,
    z = p.z,
    vx = vel.x,
    vy = vel.y,
    vz = vel.z,
    roll = math.deg(roll + run.turns * 2 * math.pi),
    pitch = math.deg(math.asin(clamp(f.z, -1, 1))),
    yaw = math.deg(math.atan2(f.x, f.y)),
    damage = o and o.damage or 0,
  })
end

local function finish()
  be:setSimulationTimeScale(1)
  if run.cfg.capture then giveCamera() end
  jsonWriteFile('moviestunts/result.json', {
    cg = run.cg,
    cgHeight = run.cgHeight,
    frames = run.frame,
    cuts = run.cuts,
    frameTimes = run.frameTimes,
    lip = { y = ramp.lip.y, z = ramp.lip.z },
    clearance = ramp.clearance,
    samples = run.samples,
  }, false)
  run.phase = 'done'
end

local function v3(t) return vec3(t[1], t[2], t[3]) end

local function setPose(eye, look, fov, roll)
  local cam = core_camera.getGlobalCameras().scriptedFree
  local d = dirToWorld(look - eye)
  d:normalize()
  cam:setFOV(fov)
  cam:setPose(toWorld(eye), math.deg(math.atan2(d.x, d.y)), math.deg(math.asin(clamp(-d.z, -1, 1))), roll or 0)
end

-- Camera kinds: view (a game camera such as 'driver'), mount (fixed to the car),
-- wheelMount (fixed to the car, placed from the steering wheel),
-- to (a move from eye to to), otherwise a tripod (or follow) that tracks the car.
local AIM_LAG = 0.05 -- seconds a roadside camera trails the car
local STOPPED = 0.0001 -- time scale while a picture is taken
local RUN_FACTOR = 2 -- run faster between pictures to make up for the stops
local function aimCamera(dtSim)
  local shot = run.shot
  local c = shot and not shot.skip and shot.cam
  local car = getObjectByID(run.vid)
  if not c or c.view or not run.pos or not car then return end
  local pos = carPose(car)
  if c.wheelMount then -- offsets in metres (right, forward, up) from the steering wheel's hub
    local f, u = vec3(car:getDirectionVector()), vec3(car:getDirectionVectorUp())
    local r = f:cross(u)
    if not run.hub then -- found once, then fixed to the car: the wheel itself vibrates
      -- despite its name, the live transform is relative to the car's position
      local d = vec3(wheelProp():getLiveTransformWorld():getColumn(3))
      run.hub = vec3(d:dot(r), d:dot(f), d:dot(u))
    end
    local hub = vec3(car:getPosition()) + r * run.hub.x + f * run.hub.y + u * run.hub.z
    local function at(o) return hub + r * o[1] + f * o[2] + u * o[3] end
    local eye, look = at(c.wheelMount), at(c.aim)
    local dir = dirToLocal(look - eye)
    dir:normalize()
    return setPose(toLocal(eye), toLocal(look), c.fov, math.deg(rollOf(dir, dirToLocal(u))))
  end
  if c.mount then
    local v = getObjectByID(run.vid)
    local f, u = dirToLocal(vec3(v:getDirectionVector())), dirToLocal(vec3(v:getDirectionVectorUp()))
    local r = f:cross(u)
    local function at(o) return pos + r * o[1] + f * o[2] + u * o[3] end
    local eye, look = at(c.mount), at(c.aim)
    local dir = look - eye
    dir:normalize()
    return setPose(eye, look, c.fov, math.deg(rollOf(dir, u)))
  end
  local eye = v3(c.eye)
  if c.to then
    local k = smooth((run.t - run.shotT) / c.duration)
    eye = eye + (v3(c.to) - eye) * k
    eye.z = eye.z + groundZ(eye)
    return setPose(eye, v3(c.look), c.fov)
  end
  if c.follow then eye.y = eye.y + pos.y end
  eye.z = eye.z + groundZ(eye)
  -- a slightly late, eased aim looks like a human operator
  -- (exact for a steadily moving car, so uneven frame times do not make the aim wobble)
  if not run.aim then
    run.aim = vec3(pos)
  elseif dtSim > 1e-6 then
    local lag = (pos - run.aimed) * (AIM_LAG / dtSim)
    run.aim = pos - lag + (run.aim - run.aimed + lag) * math.exp(-dtSim / AIM_LAG)
  end
  run.aimed = vec3(pos)
  local fov = c.fov
  if c.frame then -- zoom so that c.frame metres fill the picture height
    fov = clamp(math.deg(2 * math.atan(c.frame / 2 / eye:distance(run.aim))), c.minFov or 12, c.maxFov or 70)
  end
  setPose(eye, run.aim, fov)
end

-- Aim from inside the camera's own update, which the game runs after the physics step and just before
-- drawing. Aiming in onUpdate used the car's position from one step earlier, which made close shots shake.
local function hookCamera()
  local cam = core_camera.getGlobalCameras().scriptedFree
  if rawget(cam, 'moviestuntsUpdate') then return end
  local original = cam.update
  cam.moviestuntsUpdate = true
  cam.update = function(self, data)
    local ext = extensions.moviestunts_corkscrew
    if ext and ext.aimCamera then ext.aimCamera(data.dtSim or 0) end
    return original(self, data)
  end
end

local function nextShot()
  local cap = run.cfg.capture
  run.shotIndex = (run.shotIndex or 0) + 1
  run.shot = cap.shots[run.shotIndex]
  if not run.shot then return false end
  run.aim, run.shotT, run.holdFrames = nil, run.t, 8
  table.insert(run.cuts, { frame = run.frame, t = run.t })
  if run.shot.skip then
    -- the previous camera stays
  elseif run.shot.cam.view then
    core_camera.exitCinematicCamera()
    core_camera.setByName(0, run.shot.cam.view, false)
  else
    core_camera.setByName(0, 'scriptedFree', false, { pos = toWorld(vec3(0, -20, 5)), locked = true })
  end
  be:setSimulationTimeScale(cap.rate * (run.shot.slow or 1) / cap.fps)
  return true
end

-- Hold the car at its speed and on the centreline until just before the ramp, like a tow cable.
-- With cfg.launch, a list of { speed, acceleration }, it pulls away from a standstill instead: each
-- acceleration applies until that speed is reached. The engine runs too, so the vehicle moves like
-- a driven one, but the cable does most of the work.
local function tow(dtSim)
  local s = run.samples[#run.samples]
  if run.cfg.speed == 0 or not s or run.released then return end
  local v = getObjectByID(run.vid)
  if s.y > TOW_END then
    run.released = true
    if run.cfg.launch then v:queueLuaCommand("input.event('throttle', 0, 2)") end
    return
  end
  local limit, target = 0.1, run.cfg.speed
  if run.cfg.launch then
    run.target = run.target or 0
    for _, step in ipairs(run.cfg.launch) do
      if run.target < step[1] then
        run.target = math.min(step[1], run.target + step[2] * dtSim)
        break
      end
    end
    target, limit = run.target, 0.25
  end
  local goalX = run.cfg.offsetX or 0
  run.drift = clamp((run.drift or 0) + (goalX - s.x) * 1.5 * dtSim, -0.6, 0.6) -- the road slopes sideways
  -- small corrections only: the measured speed lags the push by a few frames
  local dv = site.fwd * clamp((target - s.vy) * 0.08, -limit, limit)
    + site.right
      * clamp((clamp(goalX - s.x, -0.5, 0.5) + run.drift - s.vx) * 0.08, -0.05, 0.05)
      * math.min(1, target / 5)
  v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 1, dv.x, dv.y, 0)
end

-- Save frames at exact, even moments. The simulation is slowed so that a step ends on the moment the
-- frame is due, then all but stopped while the picture is taken; uneven spacing looks like shaking.
local function captureFrame(cap, dtReal)
  local slow = run.shot.slow or 1
  local full = cap.rate * RUN_FACTOR * slow / cap.fps
  run.dtReal = run.dtReal and run.dtReal * 0.8 + math.min(dtReal, 0.1) * 0.2 or 0.03
  if run.shot.skip then
    be:setSimulationTimeScale(full)
    return
  end -- drive on without filming
  if run.holdFrames > 0 then -- let the new camera settle before saving frames
    run.holdFrames = run.holdFrames - 1
    run.nextFrameT = run.t
    return
  end
  if run.frozen then
    run.frozen = run.frozen + 1
    if run.frozen == 2 then
      require('screenshot').createScreenshotTracked({
        filename = string.format('moviestunts/frames/%s_%04d', cap.name, run.frame),
        writeJPG = true,
        superSampling = cap.superSampling or 1,
      })
      table.insert(run.frameTimes, run.t)
      run.frame = run.frame + 1
    elseif run.frozen >= 4 and run.clock - run.lastSave >= 1 / cap.rate then -- the picture is taken
      run.lastSave = run.clock
      run.frozen = nil
      run.nextFrameT = run.nextFrameT + slow / cap.fps
      be:setSimulationTimeScale(full)
    end
    return
  end
  local left = run.nextFrameT - run.t
  if left <= 0.0006 then
    run.frozen = 0
    be:setSimulationTimeScale(STOPPED)
  else
    be:setSimulationTimeScale(math.min(full, math.max(left / run.dtReal * 0.8, 0.02)))
  end
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' then return end
  run.clock = run.clock + dtReal
  local cap = run.cfg.capture

  if run.phase == 'settle' then
    if run.clock > 2 and not run.asked then
      run.asked = true
      getObjectByID(run.vid):queueLuaCommand(
        "local c = obj:calcCenterOfGravity(false) - obj:getPosition(); obj:queueGameEngineLua(string.format('extensions.moviestunts_corkscrew.onCg(%d,%f,%f,%f)', obj:getId(), c.x, c.y, c.z))"
      )
    end
    if run.clock > 3 then
      local v = getObjectByID(run.vid)
      be:setSimulationTimeScale(run.cfg.timeScale or 1)
      if cap then
        hookCamera()
        nextShot()
      end
      v:queueLuaCommand("input.event('parkingbrake', 0, 2); input.event('steering', 0, 2)")
      if run.cfg.launch then
        v:queueLuaCommand("input.event('throttle', 1, 2)")
      else
        local vel = site.fwd * run.cfg.speed
        v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, vel.x, vel.y, 0)
      end
      run.phase = 'fly'
    end
    return
  end

  run.t = run.t + dtSim
  sample()
  tow(dtSim)
  if cap then
    local shot = run.shot
    if
      (shot.untilY and run.pos.y > shot.untilY)
      or (shot.untilT and run.t > shot.untilT)
      or (shot.lasts and run.t - run.shotT > shot.lasts)
      or (shot.untilV and run.samples[#run.samples].vy > shot.untilV)
    then
      if not nextShot() then return finish() end
      shot = run.shot
    end
    captureFrame(cap, dtReal)
  end
  if run.t >= run.cfg.time then finish() end
end

function M.aimCamera(dtSim)
  if run and run.phase == 'fly' and run.cfg.capture then aimCamera(dtSim) end
end

function M.status()
  return run and string.format('%s t=%.2f frame=%d', run.phase, run.t, run.frame) or 'idle'
end

function M.startFile(path) return M.start(jsonReadFile(path)) end

return M
