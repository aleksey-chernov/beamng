-- Stage coordinates, used by everything in choreography: { right, forward, up } in metres from the main camera's spot.
local heading = require('moviestunts/lib/heading')

local M = {}

local DOWN = vec3(0, 0, -1)
local RAY_HEIGHT, RAY_LENGTH = 3, 50

local origin

function M.place(site)
  M.forward, M.right = heading.axes(site.heading)
  M.heading = site.heading
  origin = vec3(site.x, site.y, site.z)
  local from = origin + vec3(0, 0, RAY_HEIGHT)
  origin.z = from.z - castRayStatic(from, DOWN, RAY_LENGTH)
end

function M.directionToWorld(d) return M.right * d.x + M.forward * d.y + vec3(0, 0, d.z) end

function M.toWorld(p) return origin + M.directionToWorld(p) end

function M.toStage(p)
  local d = p - origin
  return vec3(d:dot(M.right), d:dot(M.forward), d.z)
end

return M
