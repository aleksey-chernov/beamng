-- Corkscrew jump: one twisted wooden ramp on a road, one car per run.
-- Builds the ramp from parameters, launches the car and records the flight.
-- Filming runs in slow motion so each video frame can be saved.
--
-- All maths is in ramp coordinates: the origin is the foot of the ramp, +Y is the driving
-- direction, +X is right, and roll is positive when the right side goes down.

local M = {}
local DS = 0.2               -- metres between ramp cross-sections
local TOW_END = -5           -- the tow lets go this far before the ramp

local run = nil
local ramp = nil             -- { key, meshes, lip, clearance }; stays in place between cars
local site = nil             -- { o, fwd, right, rot }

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

local function smooth(u) u = clamp(u, 0, 1); return u * u * (3 - 2 * u) end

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
  local total = p.climb + p.twist
  while true do
    local pitch = math.rad(p.pitch) * smooth(s / p.climb)
    local roll = math.rad(p.roll) * clamp((s - p.climb) / p.twist, 0, 1) ^ p.power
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
  require('editor/toolUtilities/meshPart').face4(part, a, b, c, d, n.x, n.y, n.z,
    { o, o }, { o, o + w }, { o + h, o + w }, { o + h, o })
end

-- Square timber between two points.
local function timber(part, p, q, size)
  local dir = q - p
  if dir:length() < 0.05 then return end
  dir:normalize()
  local side = dir:cross(math.abs(dir.z) > 0.9 and vec3(0, 1, 0) or vec3(0, 0, 1)); side:normalize()
  local top = side:cross(dir)
  local g = math.random()
  for _, ax in ipairs({ { side, top }, { side * -1, top }, { top, side }, { top * -1, side } }) do
    local n, t = ax[1] * (size / 2), ax[2] * (size / 2)
    face(part, p + n - t, q + n - t, q + n + t, p + n + t, ax[1], g)
  end
  face(part, p - side * (size/2) - top * (size/2), p + side * (size/2) - top * (size/2),
    p + side * (size/2) + top * (size/2), p - side * (size/2) + top * (size/2), dir * -1, g)
  face(part, q - side * (size/2) - top * (size/2), q + side * (size/2) - top * (size/2),
    q + side * (size/2) + top * (size/2), q - side * (size/2) + top * (size/2), dir, g)
end

local function addMesh(name, part)
  local function convert(list, fn)
    for i, v in ipairs(list) do local w = fn(vec3(v.x, v.y, v.z)); list[i] = { x = w.x, y = w.y, z = w.z } end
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
local function buildDeckAndFrame(st)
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
  local every = 9
  for i = 1, #st, every do
    if #st - i < every then i = #st - 1 end
    local c = st[i]
    local cur = { l = c.l - c.up * 0.12, r = c.r - c.up * 0.12 }
    cur.gl = vec3(cur.l.x, cur.l.y, groundZ(cur.l) - 0.3)
    cur.gr = vec3(cur.r.x, cur.r.y, groundZ(cur.r) - 0.3)
    timber(frame, cur.l, cur.r, 0.12)
    for _, k in ipairs({ 'l', 'r' }) do timber(frame, cur['g' .. k], cur[k], 0.14) end
    if math.min(cur.l.z - cur.gl.z, cur.r.z - cur.gr.z) > 0.9 then
      timber(frame, cur.gl + vec3(0, 0, 0.4), cur.r - vec3(0, 0, 0.1), 0.08)
      timber(frame, cur.gr + vec3(0, 0, 0.4), cur.l - vec3(0, 0, 0.1), 0.08)
    end
    if prev then
      for _, k in ipairs({ 'l', 'r' }) do
        timber(frame, prev[k], cur[k], 0.12)
        if cur[k].z - cur['g' .. k].z > 0.9 or prev[k].z - prev['g' .. k].z > 0.9 then
          timber(frame, prev['g' .. k] + vec3(0, 0, 0.4), cur[k] - vec3(0, 0, 0.1), 0.08)
          timber(frame, cur['g' .. k] + vec3(0, 0, 0.4), prev[k] - vec3(0, 0, 0.1), 0.08)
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
local function clearPath()
  local forest = core_forest.getForestObject()
  if not forest then return end
  local data = forest:getData()
  for _, item in ipairs(data:getItems()) do
    local p = toLocal(item:getPosition())
    if math.abs(p.x) < 6 and p.y > -75 and p.y < 125 then data:removeItem(item) end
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
  clearPath()
  ramp = { key = key, meshes = {} }
  local stations, lip = rampStations(cfg.ramp)
  ramp.lip = lip
  ramp.clearance = buildDeckAndFrame(stations)
end

local function rollOf(fwd, up)
  local right0 = fwd:cross(vec3(0, 0, 1)); right0:normalize()
  return math.atan2(up:dot(right0), up:dot(right0:cross(fwd)))
end

-- Hand the view back to the player; the filming camera overrides every normal one.
local function giveCamera()
  core_camera.exitCinematicCamera()
  local v = run and run.vid and getObjectByID(run.vid)
  if v then be:enterVehicle(0, v) end
end

-- Driver's hands: a mesh that follows the live transform of the steering wheel.
-- wheel (from stunts/cars.json): { radius, z, axis } of the rim centreline in the wheel's own
-- frame, where z is the distance along the steering axis ('z' unless axis says 'y').
local GRIP_ANGLE = 52 -- degrees either side of the top of the wheel

local function wheelProp()
  local v = run and getObjectByID(run.vid)
  local data = v and core_vehicle_manager.getVehicleData(run.vid)
  for i, p in pairs(data and data.vdata.props or {}) do
    if p.func == 'steering' and p.mesh and v:getProp(p.pid or i) then return v:getProp(p.pid or i), p.mesh end
  end
end

local function placeHands()
  if not run or not run.hands then return end
  local v = getObjectByID(run.vid)
  if not v then return end
  local m = run.wheelProp:getLiveTransformWorld() -- despite the name, relative to the car's position
  local x, y, z, p = vec3(m:getColumn(0)), vec3(m:getColumn(1)), vec3(m:getColumn(2)), vec3(m:getColumn(3)) + vec3(v:getPosition())
  x:normalize(); y:normalize(); z:normalize()
  if not run.handsBuilt then
    run.handsBuilt = true
    local up = vec3(v:getDirectionVectorUp())
    -- e1, e2 span the rim and e3 is the steering axis, in the wheel's own frame (w1, w2, w3 in the world)
    local e1, e2, e3, w1, w2, w3 = vec3(1, 0, 0), vec3(0, 1, 0), vec3(0, 0, 1), x, y, z
    if run.cfg.car.wheel.axis == 'y' then e1, e2, e3, w1, w2, w3 = e3, e1, e2, z, x, y end
    local top = math.atan2(up:dot(w2), up:dot(w1)) -- where the top of the wheel is
    local face = w3:dot(vec3(v:getDirectionVector())) < 0 and 1 or -1 -- some wheels are modelled facing away
    local wheel, src = run.cfg.car.wheel, jsonReadFile('/art/moviestunts/hands.json')
    local parts = {}
    for name, g in pairs(src) do
      for _, side in ipairs({ 1, -1 }) do
        local a = top + math.rad(GRIP_ANGLE) * side
        local r, t = e1 * math.cos(a) + e2 * math.sin(a), (e1 * math.sin(a) - e2 * math.cos(a)) * side
        local part = { verts = {}, normals = {}, uvs = { { u = 0, v = 0 } }, faces = {}, material = 'moviestunts_' .. name }
        for k = 1, #g.verts, 3 do
          local w = r * (wheel.radius + g.verts[k + 1]) + t * g.verts[k] + e3 * (wheel.z + face * g.verts[k + 2])
          local n = r * g.normals[k + 1] + t * g.normals[k] + e3 * (face * g.normals[k + 2])
          part.verts[#part.verts + 1] = { x = w.x, y = w.y, z = w.z }
          part.normals[#part.normals + 1] = { x = n.x, y = n.y, z = n.z }
        end
        for k = 1, #g.faces, 3 do
          local i, j, l = g.faces[k], g.faces[k + 1], g.faces[k + 2]
          local function V(q) return vec3(part.verts[q + 1].x, part.verts[q + 1].y, part.verts[q + 1].z) end
          local n = part.normals[i + 1]
          -- this mesh class wants the winding normal to point away from the visible side
          if (V(j) - V(i)):cross(V(l) - V(i)):dot(vec3(n.x, n.y, n.z)) > 0 then j, l = l, j end
          for _, q in ipairs({ i, j, l }) do part.faces[#part.faces + 1] = { v = q, n = q, u = 0 } end
        end
        parts[#parts + 1] = part
      end
    end
    run.hands:createMesh({ parts })
  end
  local q = m:toQuatF()
  run.hands:setPosRot(p.x, p.y, p.z, q.x, q.y, q.z, q.w)
end

local function addHands()
  local prop, mesh = wheelProp()
  run.wheelMesh = mesh
  if not prop or not run.cfg.car.wheel then return end
  run.wheelProp = prop
  run.hands = createObject('ProceduralMesh')
  run.hands:registerObject('moviestunts_hands')
  run.hands.canSave = false
  scenetree.MissionGroup:addObject(run.hands.obj)
end

local function removeCar()
  if run and run.hands then run.hands:delete(); run.hands = nil end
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

-- cfg: { site = {x, y, heading}, ramp = {...}, car = {model, config, refOffsetX, wheel}, speed, runUp, time, capture }
-- timeScale: flights differ slightly between normal speed and slow motion, so tune at filming speed.
-- capture: { name, fps, rate = frames saved per real second, shots = { { cam = {...}, untilY, untilT, slow } } }; shots are cut together in one take.
function M.start(cfg)
  removeCar()
  be:setSimulationTimeScale(1)
  setSite(cfg.site)
  for _, id in ipairs(cfg.removeVehicles or {}) do local v = getObjectByID(id); if v then v:delete() end end
  ensureRamp(cfg)
  run = { cfg = cfg, phase = 'settle', clock = 0, frame = 0, t = 0, turns = 0, samples = {}, cuts = {} }
  local start = vec3(cfg.car.refOffsetX or 0, -cfg.runUp, 0)
  start.z = groundZ(start) + 0.5
  local v = core_vehicles.spawnNewVehicle(cfg.car.model, {
    config = cfg.car.config, pos = toWorld(start), rot = site.rot, autoEnterVehicle = false,
  })
  run.vid = v:getId()
  giveCamera()
  v:queueLuaCommand("input.event('parkingbrake', 0, 2); if controller.mainController and controller.mainController.setStarter then controller.mainController.setStarter(true) end")
  be:setPhysicsRunning(true)
  return 'started'
end

local function sample()
  local v = getObjectByID(run.vid)
  if not v then return end
  local f, u = dirToLocal(vec3(v:getDirectionVector())), dirToLocal(vec3(v:getDirectionVectorUp()))
  local cg = run.cg or { f = 0, u = 0, r = 0 }
  local p = toLocal(vec3(v:getPosition())) + f * cg.f + u * cg.u + f:cross(u) * cg.r
  local vel = dirToLocal(vec3(v:getVelocity()))
  local roll = rollOf(f, u)
  if run.lastRoll then
    if roll - run.lastRoll > math.pi then run.turns = run.turns - 1 end
    if roll - run.lastRoll < -math.pi then run.turns = run.turns + 1 end
  end
  run.lastRoll = roll
  run.pos = p
  local o = map.objects[run.vid]
  table.insert(run.samples, { t = run.t, x = p.x, y = p.y, z = p.z, vx = vel.x, vy = vel.y, vz = vel.z,
    roll = math.deg(roll + run.turns * 2 * math.pi), pitch = math.deg(math.asin(clamp(f.z, -1, 1))),
    yaw = math.deg(math.atan2(f.x, f.y)), damage = o and o.damage or 0 })
end

local function finish()
  be:setSimulationTimeScale(1)
  if run.cfg.capture then giveCamera() end
  jsonWriteFile('moviestunts/result.json', { cg = run.cg, cgHeight = run.cgHeight, wheelMesh = run.wheelMesh, frames = run.frame, cuts = run.cuts,
    lip = { y = ramp.lip.y, z = ramp.lip.z }, clearance = ramp.clearance, samples = run.samples }, false)
  run.phase = 'done'
end

local function v3(t) return vec3(t[1], t[2], t[3]) end

local function setPose(eye, look, fov, roll)
  local cam = core_camera.getGlobalCameras().scriptedFree
  local d = dirToWorld(look - eye); d:normalize()
  cam:setFOV(fov)
  cam:setPose(toWorld(eye), math.deg(math.atan2(d.x, d.y)), math.deg(math.asin(clamp(-d.z, -1, 1))), roll or 0)
end

-- Camera kinds: view (a game camera such as 'driver'), mount (fixed to the car),
-- to (a move from eye to to), otherwise a tripod (or follow) that tracks the car.
local function aimCamera(dtSim)
  local shot = run.shot
  local c = shot and shot.cam
  if not c or c.view or not run.pos then return end
  if c.mount then
    local v = getObjectByID(run.vid)
    local f, u = dirToLocal(vec3(v:getDirectionVector())), dirToLocal(vec3(v:getDirectionVectorUp()))
    local r = f:cross(u)
    local function at(o) return run.pos + r * o[1] + f * o[2] + u * o[3] end
    local eye, look = at(c.mount), at(c.aim)
    local dir = look - eye; dir:normalize()
    return setPose(eye, look, c.fov, math.deg(rollOf(dir, u)))
  end
  local eye = v3(c.eye)
  if c.to then
    local k = smooth((run.t - run.shotT) / c.duration)
    eye = eye + (v3(c.to) - eye) * k
    eye.z = eye.z + groundZ(eye)
    return setPose(eye, v3(c.look), c.fov)
  end
  if c.follow then eye.y = eye.y + run.pos.y end
  eye.z = eye.z + groundZ(eye)
  -- a slightly late, eased aim looks like a human operator
  run.aim = run.aim and run.aim + (run.pos - run.aim) * (1 - math.exp(-dtSim / 0.05)) or vec3(run.pos)
  local fov = c.fov
  if c.frame then -- zoom so that c.frame metres fill the picture height
    fov = clamp(math.deg(2 * math.atan(c.frame / 2 / eye:distance(run.aim))), c.minFov or 12, c.maxFov or 70)
  end
  setPose(eye, run.aim, fov)
end

local function nextShot()
  local cap = run.cfg.capture
  run.shotIndex = (run.shotIndex or 0) + 1
  run.shot = cap.shots[run.shotIndex]
  if not run.shot then return false end
  run.aim, run.shotT, run.holdFrames = nil, run.t, 8
  table.insert(run.cuts, { frame = run.frame, t = run.t })
  if run.shot.cam.view then
    core_camera.exitCinematicCamera()
    core_camera.setByName(0, run.shot.cam.view, false)
  else
    core_camera.setByName(0, 'scriptedFree', false, { pos = toWorld(vec3(0, -20, 5)), locked = true })
  end
  be:setSimulationTimeScale(cap.rate * (run.shot.slow or 1) / cap.fps)
  return true
end

-- Hold the car at its speed and on the centreline until just before the ramp, like a tow cable.
local function tow()
  local s = run.samples[#run.samples]
  if run.cfg.speed == 0 or not s or run.released then return end
  if s.y > TOW_END then run.released = true return end
  local v = getObjectByID(run.vid)
  -- small corrections only: the measured speed lags the push by a few frames
  local dv = site.fwd * clamp((run.cfg.speed - s.vy) * 0.08, -0.1, 0.1)
    + site.right * clamp((clamp(-s.x, -0.5, 0.5) - s.vx) * 0.08, -0.05, 0.05)
  v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 1, dv.x, dv.y, 0)
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' then return end
  run.clock = run.clock + dtReal
  local cap = run.cfg.capture

  if run.phase == 'settle' then
    if run.clock > 2 and not run.asked then
      run.asked = true
      getObjectByID(run.vid):queueLuaCommand(
        "local c = obj:calcCenterOfGravity(false) - obj:getPosition(); obj:queueGameEngineLua(string.format('extensions.moviestunts_corkscrew.onCg(%d,%f,%f,%f)', obj:getId(), c.x, c.y, c.z))")
    end
    if run.clock > 3 then
      local v = getObjectByID(run.vid)
      addHands()
      be:setSimulationTimeScale(run.cfg.timeScale or 1)
      if cap then nextShot() end
      v:queueLuaCommand("input.event('parkingbrake', 0, 2); input.event('steering', 0, 2)")
      local vel = site.fwd * run.cfg.speed
      v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, vel.x, vel.y, 0)
      run.phase = 'fly'
    end
    return
  end

  run.t = run.t + dtSim
  sample()
  tow()
  if cap then
    local shot = run.shot
    if (shot.untilY and run.pos.y > shot.untilY) or (shot.untilT and run.t > shot.untilT) then
      if not nextShot() then return finish() end
      shot = run.shot
    end
    aimCamera(dtSim)
    if run.holdFrames > 0 then -- let the new camera settle before saving frames
      run.holdFrames = run.holdFrames - 1
      run.nextFrameT = run.t
    elseif run.t >= run.nextFrameT then
      require('screenshot').createScreenshotTracked({
        filename = string.format('moviestunts/frames/%s_%04d', cap.name, run.frame), writeJPG = true, superSampling = cap.superSampling or 1 })
      run.frame = run.frame + 1
      run.nextFrameT = run.nextFrameT + (shot.slow or 1) / cap.fps
    end
  end
  if run.t >= run.cfg.time then finish() end
end

function M.onPreRender() placeHands() end

function M.status()
  return run and string.format('%s t=%.2f frame=%d', run.phase, run.t, run.frame) or 'idle'
end

function M.startFile(path) return M.start(jsonReadFile(path)) end

return M
