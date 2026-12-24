-- Corkscrew jump. Builds twisted ramps from parameters, launches one car per lane,
-- and records the flight. Filming runs in slow motion so each video frame can be saved.
-- Conventions: cars drive along +Y, +X is right, roll is positive when the right side goes down.

local M = {}
local TAG = 'moviestunts'
local DS = 0.2               -- metres between ramp cross-sections
local RUN_UP = 14            -- metres between the car and the takeoff ramp

local run = nil

local function smooth(u) u = clamp(u, 0, 1); return u * u * (3 - 2 * u) end

local function axes(pitch, roll)
  local fwd = vec3(0, math.cos(pitch), math.sin(pitch))
  local up0 = vec3(0, -math.sin(pitch), math.cos(pitch))
  local right0 = vec3(1, 0, 0)
  local up = up0 * math.cos(roll) + right0 * math.sin(roll)
  local right = right0 * math.cos(roll) - up0 * math.sin(roll)
  return fwd, up, right
end

-- The surface is offset from the path of the car's centre of gravity, so a wheel-hugging
-- car rolls about its own CG instead of being thrown sideways.
local function station(cg, pitch, roll, hcg, hw)
  local _, up, right = axes(pitch, roll)
  local c = cg - up * hcg
  return { l = c - right * hw, r = c + right * hw, up = up }
end

local function takeoffStations(x, p, hcg)
  local out, cg, s = {}, vec3(x, 0, hcg), 0
  local pitchEnd, rollEnd, total = math.rad(p.pitch), math.rad(p.roll), p.climb + p.twist
  while true do
    local pitch = pitchEnd * smooth(s / p.climb)
    local u = clamp((s - p.climb) / p.twist, 0, 1)
    out[#out + 1] = station(cg, pitch, rollEnd * u ^ p.power, hcg, p.halfWidth)
    if s >= total - 1e-6 then break end
    local ds = math.min(DS, total - s)
    cg = cg + axes(pitch, 0) * ds
    s = s + ds
  end
  return out, cg
end

-- p.y, p.z: where the car's CG should meet the ramp. It untwists from -p.roll to level.
local function landingStations(x, p, hcg)
  local function build(straight)
    local out, cg, s = {}, vec3(x + (p.dx or 0), p.y, p.z), 0
    local total = p.twist + straight + p.flare
    while true do
      local pitch = -math.rad(p.pitch) * (1 - smooth((s - p.twist - straight) / p.flare))
      local roll = -math.rad(p.roll) * (1 - clamp(s / p.twist, 0, 1)) ^ p.power
      out[#out + 1] = station(cg, pitch, roll, hcg, p.halfWidth)
      if s >= total - 1e-6 then break end
      local ds = math.min(DS, total - s)
      cg = cg + axes(pitch, 0) * ds
      s = s + ds
    end
    return out, cg
  end
  local _, endCg = build(0)
  local straight = math.max(0, (endCg.z - hcg) / math.sin(math.rad(p.pitch)))
  return build(straight)
end

local function buildMesh(name, st)
  local mk = require('editor/toolUtilities/meshPart')
  local part = mk.newPart()
  part.material = 'moviestunts_ramp'
  local lowest = math.huge
  local function g(v) return vec3(v.x, v.y, -0.3) end
  local function quadFace(a, b, c, d, n)
    mk.face4(part, a, b, c, d, n.x, n.y, n.z, {0, 0}, {1, 0}, {1, 1}, {0, 1})
  end
  for i = 1, #st do lowest = math.min(lowest, st[i].l.z, st[i].r.z) end
  for i = 1, #st - 1 do
    local a, b = st[i], st[i + 1]
    quadFace(a.l, a.r, b.r, b.l, a.up)
    quadFace(a.l, b.l, g(b.l), g(a.l), vec3(-1, 0, 0))
    quadFace(a.r, b.r, g(b.r), g(a.r), vec3(1, 0, 0))
  end
  local f, e = st[1], st[#st]
  quadFace(f.l, f.r, g(f.r), g(f.l), vec3(0, -1, 0))
  quadFace(e.l, e.r, g(e.r), g(e.l), vec3(0, 1, 0))
  local m = createObject('ProceduralMesh')
  m:registerObject(name)
  m.canSave = false
  scenetree.MissionGroup:addObject(m.obj)
  m:createMesh({ { part } })
  return m:getId(), lowest
end

local function rollOf(fwd, up)
  local right0 = fwd:cross(vec3(0, 0, 1)); right0:normalize()
  return math.atan2(up:dot(right0), up:dot(right0:cross(fwd)))
end

function M.clear()
  if run then
    for _, id in ipairs(run.meshes) do local o = scenetree.findObjectById(id); if o then o:delete() end end
    for _, l in ipairs(run.lanes) do local v = l.vid and getObjectByID(l.vid); if v then v:delete() end end
  end
  run = nil
  be:setSimulationTimeScale(1)
  be:setPhysicsRunning(true)
end

-- Vehicle Lua reports its centre of gravity relative to the reference node.
function M.onCg(vid, dx, dy, dz)
  for _, l in ipairs(run and run.lanes or {}) do
    if l.vid == vid then
      local v = getObjectByID(vid)
      local f, u = vec3(v:getDirectionVector()), vec3(v:getDirectionVectorUp())
      local d = vec3(dx, dy, dz)
      l.cg = { f = d:dot(f), u = d:dot(u), r = d:dot(f:cross(u)) }
      l.cgHeight = v:getPosition().z + dz
    end
  end
end

-- cfg: { car, config, refOffsetX, hcg, time, capture, lanes = { {speed, takeoff, landing} } }
function M.start(cfg)
  M.clear()
  for _, id in ipairs(cfg.removeVehicles or {}) do local v = getObjectByID(id); if v then v:delete() end end
  loadJsonMaterialsFile('/art/moviestunts/main.materials.json')
  run = { cfg = cfg, lanes = {}, meshes = {}, phase = 'settle', clock = 0, frame = 0 }
  for i, lc in ipairs(cfg.lanes) do
    local x = (i - 1) * 16
    local st, lip = takeoffStations(x, lc.takeoff, cfg.hcg)
    local id, low = buildMesh('moviestunts_takeoff_' .. i, st)
    table.insert(run.meshes, id)
    local lane = { cfg = lc, x = x, lip = lip, takeoffLowest = low, samples = {}, turns = 0 }
    if lc.landing then
      local ls = landingStations(x, lc.landing, cfg.hcg)
      local lid, ll = buildMesh('moviestunts_landing_' .. i, ls)
      table.insert(run.meshes, lid)
      lane.landingLowest = ll
    end
    local v = core_vehicles.spawnNewVehicle(cfg.car, {
      config = cfg.config, pos = vec3(x + (cfg.refOffsetX or 0), -RUN_UP, 0.5), rot = quat(0, 0, 0, 1), autoEnterVehicle = false,
    })
    lane.vid = v:getId()
    v:queueLuaCommand("input.event('parkingbrake', 0, 1)")
    run.lanes[i] = lane
  end
  be:reloadCollision() -- without this, physics ignores the new meshes
  be:setPhysicsRunning(true)
  return #run.lanes
end

local function sample(lane, t)
  local v = getObjectByID(lane.vid)
  if not v then return end
  local f, u = vec3(v:getDirectionVector()), vec3(v:getDirectionVectorUp())
  local cg = lane.cg or { f = 0, u = 0, r = 0 }
  local p = vec3(v:getPosition()) + f * cg.f + u * cg.u + f:cross(u) * cg.r
  local vel = vec3(v:getVelocity())
  local roll = rollOf(f, u)
  if lane.lastRoll then
    if roll - lane.lastRoll > math.pi then lane.turns = lane.turns - 1 end
    if roll - lane.lastRoll < -math.pi then lane.turns = lane.turns + 1 end
  end
  lane.lastRoll = roll
  local o = map.objects[lane.vid]
  table.insert(lane.samples, { t = t, x = p.x - lane.x, y = p.y, z = p.z, vx = vel.x, vy = vel.y, vz = vel.z,
    roll = math.deg(roll + lane.turns * 2 * math.pi), pitch = math.deg(math.asin(clamp(f.z, -1, 1))),
    yaw = math.deg(math.atan2(f.x, f.y)), damage = o and o.damage or 0 })
  lane.pos = p
end

local function finish()
  local out = { lanes = {} }
  for i, l in ipairs(run.lanes) do
    out.lanes[i] = { cfg = l.cfg, cg = l.cg, cgHeight = l.cgHeight, lip = { y = l.lip.y, z = l.lip.z },
      takeoffLowest = l.takeoffLowest, landingLowest = l.landingLowest, samples = l.samples }
  end
  be:setSimulationTimeScale(1)
  jsonWriteFile('moviestunts/result.json', out, false)
  run.phase = 'done'
end

local function aimCamera()
  local shot, lane = run.cfg.capture, run.lanes[1]
  if not shot or not lane.pos then return end
  local cams = core_camera.getGlobalCameras()
  local cam = cams and cams.scriptedFree
  if not cam then return end
  local eye = vec3(shot.eye[1], shot.eye[2], shot.eye[3])
  if shot.follow then eye = eye + vec3(0, lane.pos.y, 0) end
  local target = shot.look and vec3(shot.look[1], shot.look[2], shot.look[3]) or lane.pos
  cam:setFOV(shot.fov or 40)
  cam:setTarget({ pos = eye, lookAt = target, time = 0 })
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' then return end
  run.clock = run.clock + dtReal

  if run.phase == 'settle' then
    if run.clock > 2 and not run.asked then
      run.asked = true
      for _, l in ipairs(run.lanes) do
        getObjectByID(l.vid):queueLuaCommand(
          "local c = obj:calcCenterOfGravity(false) - obj:getPosition(); obj:queueGameEngineLua(string.format('extensions.moviestunts_corkscrew.onCg(%d,%f,%f,%f)', obj:getId(), c.x, c.y, c.z))")
      end
    end
    if run.clock > 3 then
      if run.cfg.capture then be:setSimulationTimeScale(run.cfg.capture.timeScale or 0.1) end
      for _, l in ipairs(run.lanes) do
        local v = getObjectByID(l.vid)
        v:queueLuaCommand("input.event('parkingbrake', 0, 1); input.event('steering', 0, 1)")
        v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, 0, l.cfg.speed, 0)
      end
      if run.cfg.capture then
        be:enterVehicle(0, getObjectByID(run.lanes[1].vid))
        core_camera.setByName(0, 'scriptedFree', false, { pos = vec3(0, -20, 5), locked = true })
      end
      run.phase = 'fly'
    end
    return
  end

  run.t = (run.t or 0) + dtSim
  for _, l in ipairs(run.lanes) do sample(l, run.t) end
  aimCamera()
  local shot = run.cfg.capture
  if shot and run.t >= run.frame / (shot.fps or 30) then
    require('screenshot').createScreenshotTracked({
      filename = string.format('moviestunts/frames/%s_%04d', shot.name, run.frame), writeJPG = true, superSampling = 1 })
    run.frame = run.frame + 1
  end
  if run.t >= run.cfg.time then finish() end
end

function M.status()
  return run and string.format('%s t=%.2f frame=%d', run.phase, run.t or 0, run.frame) or 'idle'
end

function M.startFile(path) return M.start(jsonReadFile(path)) end

return M
