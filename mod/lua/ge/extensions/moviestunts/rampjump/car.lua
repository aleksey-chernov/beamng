local site = require('moviestunts/rampjump/site')

local M = {}

local CENTRE_OF_GRAVITY_UNKNOWN = { f = 0, u = 0, r = 0 }

-- cg is the centre of gravity as seen from the car's reference node. Everything returned is in ramp coordinates.
function M.pose(vehicle, cg)
  cg = cg or CENTRE_OF_GRAVITY_UNKNOWN
  local forward = site.directionToLocal(vec3(vehicle:getDirectionVector()))
  local up = site.directionToLocal(vec3(vehicle:getDirectionVectorUp()))
  local reference = site.toLocal(vec3(vehicle:getPosition()))
  local position = reference + forward * cg.f + up * cg.u + forward:cross(up) * cg.r
  return position, forward, up
end

function M.rollOf(forward, up)
  local levelRight = forward:cross(vec3(0, 0, 1))
  levelRight:normalize()
  return math.atan2(up:dot(levelRight), up:dot(levelRight:cross(forward)))
end

function M.steeringWheel(vehicle)
  local data = core_vehicle_manager.getVehicleData(vehicle:getId())
  for i, prop in pairs(data and data.vdata.props or {}) do
    local wheel = prop.func == 'steering' and prop.mesh and vehicle:getProp(prop.pid or i)
    if wheel then return wheel end
  end
end

return M
