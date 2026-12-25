-- Vehicle Lua that pushes the rig over and makes its steam and dust.
local M = {}

local CLOUD_PARTICLE = 81 -- white, and one of the few types that show up at night

-- Every part gets the acceleration it would have if the whole rig swung around the pivot as one piece.
local PUSH = [[
  local pivot, fwd, spin, T = vec3(%f,%f,%f), vec3(%f,%f,0), %f, %f
  local here, againstGravity = obj:getPosition(), vec3(0, 0, 9.81)
  for _, n in pairs(v.data.nodes) do
    local r = here + obj:getNodePosition(n.cid) - pivot
    local a = (vec3(0, 0, 1) * -r:dot(fwd) + fwd * r.z) * (spin / T) + againstGravity
    obj:applyForceVectorTime(n.cid, a * obj:getNodeMass(n.cid), T)
  end
]]

-- Seeded once per trailer, so the clouds repeat from run to run.
local SEED = [[
  if not stuntSeeded then
    stuntSeeded = true
    math.randomseed(1)
  end
]]

-- The piston's cloud: a burst from under the trailer that trails off as it rises.
local STEAM = SEED
  .. [[
  if not steamLow then
    steamLow, steamHigh = {}, {}
    for _, n in pairs(v.data.nodes) do
      local p = n.pos
      if p.y > 3 and p.y < 9 then
        if p.z < 1.2 then table.insert(steamLow, n.cid) elseif p.z > 3 then table.insert(steamHigh, n.cid) end
      end
    end
  end
  for i = 1, %d do
    local from, to = steamLow[math.random(#steamLow)], steamHigh[math.random(#steamHigh)]
    obj:addParticleByNodesRelative(from, to, -2 - math.random() * 5, %d, 0.5, 2)
  end
]]

local DUST = SEED
  .. [[
  if not dustTop then
    dustTop, dustLow = {}, {}
    for _, n in pairs(v.data.nodes) do table.insert(n.pos.z > 3 and dustTop or dustLow, n.cid) end
  end
  for i = 1, %d do
    local from, to = dustTop[math.random(#dustTop)], dustLow[math.random(#dustLow)]
    obj:addParticleByNodesRelative(from, to, math.random() * 3, %d, 0.8, 1)
  end
]]

function M.push(pivot, forward, spin, seconds)
  return PUSH:format(pivot.x, pivot.y, pivot.z, forward.x, forward.y, spin, seconds)
end

function M.steam(count) return STEAM:format(count, CLOUD_PARTICLE) end

function M.dust(count) return DUST:format(count, CLOUD_PARTICLE) end

return M
