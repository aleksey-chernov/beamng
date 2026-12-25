local M = {}

local PICTURE = 1
local LAST_VALUE = 8

-- keys: { picture, x, y, z, yaw, pitch, roll, fov }, solved from the film for a few pictures.
-- Returns { x, y, z, yaw, pitch, roll, fov } for any picture, on a smooth cubic through the keys.
function M.at(keys, picture)
  local i = 1
  while i < #keys - 1 and picture > keys[i + 1][PICTURE] do
    i = i + 1
  end
  local before, from = keys[math.max(i - 1, 1)], keys[i]
  local to, after = keys[math.min(i + 1, #keys)], keys[math.min(i + 2, #keys)]
  local span = math.max(to[PICTURE] - from[PICTURE], 1e-6)
  local u = clamp((picture - from[PICTURE]) / span, 0, 1)
  local u2, u3 = u * u, u * u * u

  local function slope(a, b, value)
    if b[PICTURE] <= a[PICTURE] then return 0 end
    return (b[value] - a[value]) / (b[PICTURE] - a[PICTURE]) * span
  end

  local pose = {}
  for value = PICTURE + 1, LAST_VALUE do
    local slopeFrom, slopeTo = slope(before, to, value), slope(from, after, value)
    pose[value - 1] = (2 * u3 - 3 * u2 + 1) * from[value]
      + (u3 - 2 * u2 + u) * slopeFrom
      + (-2 * u3 + 3 * u2) * to[value]
      + (u3 - u2) * slopeTo
  end
  return pose
end

return M
