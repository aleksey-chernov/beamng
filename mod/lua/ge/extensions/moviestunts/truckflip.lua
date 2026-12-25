-- The Dark Knight truck flip: a semi and its trailer go end over end over the nose.
-- The film used a piston under the trailer. Here a short push does the same: every part of the rig
-- gets the acceleration it would have if the whole rig swung around the front bumper as one piece.
local M = {}
local run

local function clamp(v, a, b) return math.max(a, math.min(b, v)) end
local function dirs(h)
  local r = math.rad(h)
  return vec3(math.sin(r), math.cos(r), 0), vec3(math.cos(r), -math.sin(r), 0)
end

function M.clear() -- also removes rigs left by an interrupted run
  for _, v in ipairs(getAllVehicles()) do
    if v:getField('stuntRig', '') == '1' then v:delete() end
  end
  run = nil
end

local function toStreet(d) return { d:dot(run.right), d:dot(run.fwd), d.z } end
local function toWorld(p) return run.o + run.right * p[1] + run.fwd * p[2] + vec3(0, 0, p[3]) end

-- Hidden film lights { x, y, z, radius, intensity, red, green, blue } and stand-in buildings
-- { shape, x, y, z, scale }, in street coordinates.
local function dressSet(cfg)
  local old = scenetree.findObject('truckflip_set')
  if old then old:delete() end
  local group = createObject('SimGroup')
  group:registerObject('truckflip_set')
  group.canSave = false
  for _, l in ipairs(cfg.lights or {}) do
    local o = createObject('PointLight')
    o.canSave = false
    o:registerObject('')
    o:setPosition(toWorld(l))
    o:setField('radius', 0, tostring(l[4]))
    o:setField('intensity', 0, tostring(l[5]))
    o:setField('color', 0, string.format('%f %f %f 1', l[6], l[7], l[8]))
    o:setField('castShadows', 0, '0')
    o:postApply()
    group:addObject(o)
  end
  for _, b in ipairs(cfg.scenery or {}) do
    local o = createObject('TSStatic')
    o.canSave = false
    o:setField('shapeName', 0, b.shape)
    o:setField('collisionType', 0, 'None')
    o:registerObject('')
    -- the map's buildings are modelled at their place on the map, so move them by their middle
    local box = o:getObjBox()
    local mid = (vec3(box.minExtents) + vec3(box.maxExtents)) * 0.5
    local p = toWorld({ b.x, b.y, b.z }) - vec3(mid.x, mid.y, box.minExtents.z) * b.scale
    o:setPosition(p)
    o:setScale(vec3(b.scale, b.scale, b.scale))
    group:addObject(o)
  end
end

-- cfg: site { x, y, heading }, truck, trailer, speed, flipAt (seconds after launch), spin (rad/s), push (seconds)
function M.start(cfg)
  M.clear()
  simTimeAuthority.setInstant(1)
  local fwd, right = dirs(cfg.site.heading)
  local o = vec3(cfg.site.x, cfg.site.y, 0)
  local function road(p) return p.z + 60 - castRayStatic(vec3(p.x, p.y, p.z + 60), vec3(0, 0, -1), 200) end
  o.z = road(vec3(o.x, o.y, cfg.site.z))
  local q = quatFromDir(fwd, vec3(0, 0, 1))
  local function paint(p) -- red, green, blue, metallic, roughness
    return p and createVehiclePaint({ x = p[1], y = p[2], z = p[3], w = 1 }, { p[4], p[5], 0.3, 0.1 })
  end
  local function add(c, back)
    local p = o - fwd * back
    p.z = road(vec3(p.x, p.y, o.z)) + 0.3
    local v = core_vehicles.spawnNewVehicle(c.model, {
      config = c.config,
      pos = p,
      rot = q,
      paint = paint(c.paint),
      paint2 = paint(c.paint2 or c.paint),
      paint3 = paint(c.paint3 or c.paint),
      autoEnterVehicle = false,
    })
    v:setField('stuntRig', '', '1')
    return v:getId()
  end
  run = { cfg = cfg, fwd = fwd, right = right, o = o, t = 0, phase = 'settle', samples = {} }
  dressSet(cfg)
  run.truck = add(cfg.truck, 0)
  run.trailer = add(cfg.trailer, 16)
  return 'started'
end

-- The piston's cloud of steam: a burst from under the trailer that trails off as it rises.
local STEAM = [[
  if not steamLow then
    steamLow, steamHigh = {}, {}
    for _, n in pairs(v.data.nodes) do
      local p = n.pos
      if p.y > 3 and p.y < 9 then if p.z < 1.2 then table.insert(steamLow, n.cid) elseif p.z > 3 then table.insert(steamHigh, n.cid) end end
    end
  end
  for i = 1, %d do obj:addParticleByNodesRelative(steamLow[math.random(#steamLow)], steamHigh[math.random(#steamHigh)], -2 - math.random() * 5, %d, 0.5, 2) end
]]

local DUST = [[
  if not dustTop then
    dustTop, dustLow = {}, {}
    for _, n in pairs(v.data.nodes) do table.insert(n.pos.z > 3 and dustTop or dustLow, n.cid) end
  end
  for i = 1, %d do obj:addParticleByNodesRelative(dustTop[math.random(#dustTop)], dustLow[math.random(#dustLow)], math.random() * 3, 81, 0.8, 1) end
]]

local PUSH = [[
  local pivot, fwd, spin, T = vec3(%f,%f,%f), vec3(%f,%f,0), %f, %f
  local here = obj:getPosition()
  for _, n in pairs(v.data.nodes) do
    local r = here + obj:getNodePosition(n.cid) - pivot
    local a = (vec3(0, 0, 1) * -r:dot(fwd) + fwd * r.z) * (spin / T) + vec3(0, 0, 9.81)
    obj:applyForceVectorTime(n.cid, a * obj:getNodeMass(n.cid), T)
  end
]]

local function pose(id)
  local v = getObjectByID(id)
  local f, u, p = v:getDirectionVector(), v:getDirectionVectorUp(), v:getPosition() - run.o
  return {
    p = toStreet(p),
    f = toStreet(vec3(f)),
    u = toStreet(vec3(u)),
    y = p:dot(run.fwd),
    x = p:dot(run.right),
    z = p.z,
    fz = f.z,
    uz = u.z,
  }
end

-- Filming. cfg.capture: { name, fps, rate, superSampling, cam = { { picture, x, y, z, yaw, pitch, roll, fov }, ... },
-- frames = { simulated time of each picture } }. Camera positions are in street coordinates, angles in degrees.
local function camAt(keys, n)
  local i = 1
  while i < #keys - 1 and n > keys[i + 1][1] do
    i = i + 1
  end
  local k0, k1, k2, k3 = keys[math.max(i - 1, 1)], keys[i], keys[math.min(i + 1, #keys)], keys[math.min(i + 2, #keys)]
  local span = math.max(k2[1] - k1[1], 1e-6)
  local u = clamp((n - k1[1]) / span, 0, 1)
  local out = {}
  for j = 2, 8 do -- cubic through the keys
    local m1 = (k2[1] > k0[1]) and (k2[j] - k0[j]) / (k2[1] - k0[1]) * span or 0
    local m2 = (k3[1] > k1[1]) and (k3[j] - k1[j]) / (k3[1] - k1[1]) * span or 0
    local u2, u3 = u * u, u * u * u
    out[j - 1] = (2 * u3 - 3 * u2 + 1) * k1[j] + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * k2[j] + (u3 - u2) * m2
  end
  return out
end

function M.aim()
  local shot = run and run.shot
  if not shot then return end
  local c = camAt(shot.cam, run.pic)
  local cam = core_camera.getGlobalCameras().scriptedFree
  cam:setFOV(c[7])
  cam:setPose(toWorld(c), run.cfg.site.heading + c[4], -c[5], c[6])
end

local function hookCamera()
  local cam = core_camera.getGlobalCameras().scriptedFree
  if rawget(cam, 'truckflipUpdate') then return end
  local original = cam.update
  cam.truckflipUpdate = true
  cam.update = function(self, data)
    local ext = extensions.moviestunts_truckflip
    if ext and ext.aim then ext.aim() end
    return original(self, data)
  end
end

local STOPPED = 0.0001
local function capture(dtReal)
  local cap = run.cfg.capture
  run.clock = (run.clock or 0) + dtReal
  run.dtReal = run.dtReal and run.dtReal * 0.8 + math.min(dtReal, 0.1) * 0.2 or 0.03
  local due = cap.frames[run.pic + 1]
  if not due then
    be:setSimulationTimeScale(1)
    return true
  end
  if run.frozen then
    run.frozen = run.frozen + 1
    if run.frozen == 3 then
      require('screenshot').createScreenshotTracked({
        filename = string.format('moviestunts/frames/%s_%04d', cap.name, run.pic),
        writeJPG = true,
        superSampling = cap.superSampling or 1,
      })
      run.times[#run.times + 1] = run.t
    elseif run.frozen >= 5 and run.clock - (run.lastSave or 0) >= 1 / cap.rate then
      run.lastSave, run.frozen, run.pic = run.clock, nil, run.pic + 1
    end
    return
  end
  local left = due - run.t
  if left <= 0.0006 then
    run.frozen = 0
    be:setSimulationTimeScale(STOPPED)
  else
    be:setSimulationTimeScale(clamp(left / run.dtReal * 0.8, 0.01, left > 0.3 and 1 or 0.35))
  end
end

local function finish()
  be:setSimulationTimeScale(1)
  if run.shot then
    core_camera.exitCinematicCamera()
    run.shot = nil
  end
  local road = {} -- height of the street along the run, for placing cameras
  for y = -60, 240, 5 do
    local row = { y }
    for _, x in ipairs({ 0, -6, -2 }) do
      local p = toWorld({ x, y, 12 })
      row[#row + 1] = 12 - castRayStatic(p, vec3(0, 0, -1), 40)
    end
    road[#road + 1] = row
  end
  jsonWriteFile('moviestunts/flip.json', { samples = run.samples, times = run.times, road = road }, false)
  run.phase = 'done'
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == 'done' then return end
  if dtSim <= 0 then -- stopped for a picture
    if run.shot and capture(dtReal) then finish() end
    return
  end
  run.t = run.t + dtSim
  local truck, trailer, cfg = getObjectByID(run.truck), getObjectByID(run.trailer), run.cfg
  if not truck or not trailer then
    run.phase = 'done'
    return
  end
  if run.phase == 'settle' then
    local C = core_vehicles
    local a, b = C.vehsCouplerOffset[run.truck], C.vehsCouplerOffset[run.trailer]
    if run.t > 1 and not run.placed and a and b then
      for n, tag in pairs(C.vehsCouplerTags[run.truck]) do
        for m, node in pairs(C.vehsCouplerCache[run.trailer]) do
          if node.tag == tag and tag:find('fifthwheel') and not run.placed then
            run.placed = true
            spawn.placeTrailer(run.truck, a[n], run.trailer, b[m], tag)
          end
        end
      end
      if not run.placed then
        run.phase = 'done'
        run.error = 'no matching coupler'
      end
    elseif run.placed and run.t > 4 then
      run.phase, run.t = 'drive', 0
      if cfg.capture then
        hookCamera()
        run.shot, run.pic, run.times = cfg.capture, 0, {}
        core_camera.setByName(0, 'scriptedFree', false, { pos = toWorld({ 0, 0, 3 }), locked = true })
      end
      for _, v in ipairs({ truck, trailer }) do
        v:queueLuaCommand("input.event('parkingbrake', 0, 1) input.event('brake', 0, 1) electrics.setLightsState(1)")
        local d = run.fwd * cfg.speed
        v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, d.x, d.y, 0)
      end
    end
    return
  end
  local reg = core_trailerRespawn and core_trailerRespawn.getTrailerData and core_trailerRespawn.getTrailerData()
  run.samples[#run.samples + 1] = {
    t = run.t,
    truck = pose(run.truck),
    trailer = pose(run.trailer),
    v = truck:getVelocity():dot(run.fwd),
    coupled = reg and reg[run.truck] ~= nil,
  }
  if run.phase == 'drive' and run.t > cfg.flipAt then
    run.phase = 'flip'
    local c, ax, h =
      truck:getSpawnWorldOOBB():getCenter(),
      truck:getSpawnWorldOOBB():getAxis(1),
      truck:getSpawnWorldOOBB():getHalfExtents()
    local pivot = c + run.fwd * h.y
    pivot.z = c.z - h.z
    local s = PUSH:format(pivot.x, pivot.y, pivot.z, run.fwd.x, run.fwd.y, cfg.spin, cfg.push)
    truck:queueLuaCommand(s)
    trailer:queueLuaCommand(s)
  end
  local since = run.t - cfg.flipAt
  if since > 0 and since < 1.8 and run.t - (run.puff or 0) > 0.02 then
    run.puff = run.t
    trailer:queueLuaCommand(STEAM:format(since < 0.4 and 5 or 1, cfg.steam or 81))
  end
  -- dust when the roof hits the road
  if since > 1 and not run.landed and trailer:getDirectionVectorUp().z < -0.93 then run.landed = run.t end
  if run.landed and run.t - run.landed < 1.6 and run.t - (run.puff or 0) > 0.03 then
    run.puff = run.t
    trailer:queueLuaCommand(DUST:format(run.t - run.landed < 0.3 and 6 or 2))
  end
  if run.shot then
    if capture(dtReal) then finish() end
  elseif run.t > cfg.time then
    finish()
  end
end

function M.status()
  return jsonEncode({
    phase = run and run.phase or 'idle',
    error = run and run.error,
    t = run and run.t,
    pic = run and run.pic,
  })
end

return M
