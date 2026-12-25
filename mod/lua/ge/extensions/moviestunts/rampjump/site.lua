-- Ramp coordinates, used by everything in rampjump: the origin is the foot of the ramp, +Y is the driving
-- direction, +X is right, and roll is positive when the right side goes down.
local heading = require('moviestunts/lib/heading')

local M = {}

local UP = vec3(0, 0, 1)
local SAME_DIRECTION = 0.99 -- cosine of the angle between them

local origin

-- The true rotation is +heading. Within 4 degrees of north or south the mirrored one passes the check, and it
-- must: at -177.7 cars spawn 4.6 degrees crooked, their speeds were tuned that way, and the bus's yaw corrects it.
local function rotationOf(degrees)
  local mirrored = quatFromAxisAngle(UP, -math.rad(degrees))
  if (mirrored * vec3(0, 1, 0)):dot(M.forward) >= SAME_DIRECTION then return mirrored end
  return quatFromAxisAngle(UP, math.rad(degrees))
end

function M.place(place)
  M.forward, M.right = heading.axes(place.heading)
  M.vehicleRotation = rotationOf(place.heading)
  origin = vec3(place.x, place.y, 0)
  origin.z = core_terrain.getTerrainHeight(origin) or 0
end

function M.directionToWorld(d) return M.right * d.x + M.forward * d.y + vec3(0, 0, d.z) end

function M.toWorld(p) return origin + M.directionToWorld(p) end

function M.directionToLocal(d) return vec3(d:dot(M.right), d:dot(M.forward), d.z) end

function M.toLocal(p) return M.directionToLocal(p - origin) end

function M.groundHeight(p) return (core_terrain.getTerrainHeight(M.toWorld(p)) or 0) - origin.z end

return M
