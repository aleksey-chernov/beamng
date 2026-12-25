local M = {}

-- 0 degrees points along +Y and the angle grows clockwise.
function M.axes(degrees)
  local angle = math.rad(degrees)
  local forward = vec3(math.sin(angle), math.cos(angle), 0)
  local right = vec3(math.cos(angle), -math.sin(angle), 0)
  return forward, right
end

return M
