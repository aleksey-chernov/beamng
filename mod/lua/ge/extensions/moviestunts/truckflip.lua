-- The Dark Knight truck flip: a semi and its trailer go end over end over the nose.
-- The film used a piston under the trailer. Here a short push does the same: every part of the rig
-- gets the acceleration it would have if the whole rig swung around the front bumper as one piece.
local M = {}
local run

local function dirs(h) local r = math.rad(h) return vec3(math.sin(r), math.cos(r), 0), vec3(math.cos(r), -math.sin(r), 0) end

function M.clear()
  if not run then return end
  for _, id in ipairs({run.truck, run.trailer}) do
    local v = id and getObjectByID(id)
    if v then v:delete() end
  end
  run = nil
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
  local function add(c, back)
    local p = o - fwd * back
    p.z = road(vec3(p.x, p.y, o.z)) + 0.3
    local v = core_vehicles.spawnNewVehicle(c.model, {config = c.config, pos = p, rot = q, autoEnterVehicle = false})
    return v:getId()
  end
  run = {cfg = cfg, fwd = fwd, right = right, o = o, t = 0, phase = "settle", samples = {}}
  run.truck = add(cfg.truck, 0)
  run.trailer = add(cfg.trailer, 16)
  return "started"
end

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
  return {y = p:dot(run.fwd), x = p:dot(run.right), z = p.z, fz = f.z, uz = u.z, along = f:dot(run.fwd)}
end

function M.onUpdate(dtReal, dtSim)
  if not run or run.phase == "done" or dtSim <= 0 then return end
  run.t = run.t + dtSim
  local truck, trailer, cfg = getObjectByID(run.truck), getObjectByID(run.trailer), run.cfg
  if not truck or not trailer then run.phase = "done" return end
  if run.phase == "settle" then
    local C = core_vehicles
    local a, b = C.vehsCouplerOffset[run.truck], C.vehsCouplerOffset[run.trailer]
    if run.t > 1 and not run.placed and a and b then
      for n, tag in pairs(C.vehsCouplerTags[run.truck]) do
        for m, node in pairs(C.vehsCouplerCache[run.trailer]) do
          if node.tag == tag and tag:find("fifthwheel") and not run.placed then
            run.placed = true
            spawn.placeTrailer(run.truck, a[n], run.trailer, b[m], tag)
          end
        end
      end
      if not run.placed then run.phase = "done" run.error = "no matching coupler" end
    elseif run.placed and run.t > 4 then
      run.phase, run.t = "drive", 0
      for _, v in ipairs({truck, trailer}) do
        v:queueLuaCommand("input.event('parkingbrake', 0, 1) input.event('brake', 0, 1)")
        local d = run.fwd * cfg.speed
        v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, d.x, d.y, 0)
      end
    end
    return
  end
  local reg = core_trailerRespawn and core_trailerRespawn.getTrailerData and core_trailerRespawn.getTrailerData()
  run.samples[#run.samples + 1] = {t = run.t, truck = pose(run.truck), trailer = pose(run.trailer), v = truck:getVelocity():dot(run.fwd),
    coupled = reg and reg[run.truck] ~= nil}
  if run.phase == "drive" and run.t > cfg.flipAt then
    run.phase = "flip"
    local c, ax, h = truck:getSpawnWorldOOBB():getCenter(), truck:getSpawnWorldOOBB():getAxis(1), truck:getSpawnWorldOOBB():getHalfExtents()
    local pivot = c + run.fwd * h.y
    pivot.z = c.z - h.z
    local s = PUSH:format(pivot.x, pivot.y, pivot.z, run.fwd.x, run.fwd.y, cfg.spin, cfg.push)
    truck:queueLuaCommand(s)
    trailer:queueLuaCommand(s)
  elseif run.t > cfg.time then run.phase = "done" end
end

function M.status() return jsonEncode({phase = run and run.phase or "idle", error = run and run.error, samples = run and run.phase == "done" and run.samples or nil}) end

return M
