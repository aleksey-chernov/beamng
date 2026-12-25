-- The camera kinds of trailer.json. Eye and aim points are { right, forward, up } in metres.
--   view        one of the game's own cameras, such as 'driver'
--   mount       fixed to the car, measured from its centre of gravity
--   wheelMount  fixed to the car, measured from the steering wheel's hub
--   to          moves from eye to this point
--   otherwise   a camera operator beside the road (or following along) who keeps the car in the picture
local car = require('moviestunts/rampjump/car')
local filmcamera = require('moviestunts/lib/filmcamera')
local site = require('moviestunts/rampjump/site')
local smooth = require('moviestunts/rampjump/smooth')

local M = {}

local OPERATOR_LAG = 0.05 -- seconds
local NARROWEST_FOV, WIDEST_FOV = 12, 70

local function point(p) return vec3(p[1], p[2], p[3]) end

local function setPose(eye, target, fov, roll)
  local d = site.directionToWorld(target - eye)
  d:normalize()
  local yaw, pitchDown = math.deg(math.atan2(d.x, d.y)), math.deg(math.asin(clamp(-d.z, -1, 1)))
  filmcamera.setPose(site.toWorld(eye), yaw, pitchDown, roll or 0, fov)
end

local function attached(origin, forward, up, offset)
  return origin + forward:cross(up) * offset[1] + forward * offset[2] + up * offset[3]
end

local function rollWith(eye, target, up)
  local direction = target - eye
  direction:normalize()
  return math.deg(car.rollOf(direction, up))
end

local function aimMounted(camera, position, forward, up)
  local eye = attached(position, forward, up, camera.mount)
  local target = attached(position, forward, up, camera.aim)
  setPose(eye, target, camera.fov, rollWith(eye, target, up))
end

local function findHub(vehicle, forward, up)
  -- despite its name, the live transform is relative to the car's position
  local d = vec3(car.steeringWheel(vehicle):getLiveTransformWorld():getColumn(3))
  return { d:dot(forward:cross(up)), d:dot(forward), d:dot(up) }
end

local function aimFromWheel(camera, run, vehicle)
  local forward, up = vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())
  -- found once, then fixed to the car: the wheel itself vibrates
  run.hub = run.hub or findHub(vehicle, forward, up)
  local hub = attached(vec3(vehicle:getPosition()), forward, up, run.hub)
  local eye = attached(hub, forward, up, camera.wheelMount)
  local target = attached(hub, forward, up, camera.aim)
  local direction = site.directionToLocal(target - eye)
  direction:normalize()
  local roll = math.deg(car.rollOf(direction, site.directionToLocal(up)))
  setPose(site.toLocal(eye), site.toLocal(target), camera.fov, roll)
end

local function aboveGround(eye) return vec3(eye.x, eye.y, eye.z + site.groundHeight(eye)) end

local function aimMoving(camera, elapsed)
  local from = point(camera.eye)
  local eye = from + (point(camera.to) - from) * smooth(elapsed / camera.duration)
  setPose(aboveGround(eye), point(camera.look), camera.fov)
end

-- A slightly late, eased aim looks like a human operator. It is exact for a steadily moving car, so uneven
-- update times do not make the aim wobble.
local function followWithLag(shot, position, dtSim)
  if not shot.target then
    shot.target = vec3(position)
  elseif dtSim > 1e-6 then
    local lag = (position - shot.lastPosition) * (OPERATOR_LAG / dtSim)
    shot.target = position - lag + (shot.target - shot.lastPosition + lag) * math.exp(-dtSim / OPERATOR_LAG)
  end
  shot.lastPosition = vec3(position)
  return shot.target
end

local function zoomToFit(camera, distance)
  local fov = math.deg(2 * math.atan(camera.metresInPicture / 2 / distance))
  return clamp(fov, camera.minFov or NARROWEST_FOV, camera.maxFov or WIDEST_FOV)
end

local function aimByOperator(camera, shot, position, dtSim)
  local eye = point(camera.eye)
  if camera.follow then eye.y = eye.y + position.y end
  eye = aboveGround(eye)
  local target = followWithLag(shot, position, dtSim)
  local fov = camera.metresInPicture and zoomToFit(camera, eye:distance(target)) or camera.fov
  setPose(eye, target, fov)
end

function M.aim(run, vehicle, dtSim)
  local shot = run.shot
  local camera = shot.cfg.cam
  if shot.cfg.skip or camera.view then return end
  local position, forward, up = car.pose(vehicle, run.cg)
  if camera.wheelMount then
    aimFromWheel(camera, run, vehicle)
  elseif camera.mount then
    aimMounted(camera, position, forward, up)
  elseif camera.to then
    aimMoving(camera, run.t - shot.startT)
  else
    aimByOperator(camera, shot, position, dtSim)
  end
end

return M
