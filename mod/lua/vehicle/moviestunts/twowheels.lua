-- Drives a car on its two left wheels. A ramp lifts the right side, then steering keeps the balance, as a stunt
-- driver does. Steering right presses the car further over, steering left brings it down.
local M = {}

local WHEELBASE = 2.4
local LIFT_STIFFNESS, LIFT_DAMPING = 110, 20
local SURE = math.rad(8) -- off balance by more than this teaches nothing about where the balance is
local GRAVITY = 9.81
local SMOOTHING = 25 -- per second, for the rate of lean

-- What a car's `twoWheels` settings may change. Angles in degrees, `twist` in rad/s2.
local USUAL = {
  from = 0, -- seconds; the twist starts here
  lean = 51, -- where the car balances; a first guess that the driver then corrects
  balanceFrom = 28, -- the lean at which the driver starts to balance; until then the car keeps straight on the ramp
  liftTwist = 0, -- the most that the twist may do while lifting
  liftFor = 0, -- seconds
  helpTwist = 10, -- the most that it may do afterwards; 0 leaves the balance to the steering alone
  stiffness = 24, -- m/s2 of sideways pull for each radian of lean missing
  damping = 9, -- the same for each rad/s
  learning = 0.01, -- how fast the balance point is corrected, from a car that turns more than its path does
  early = 0.6, -- seconds; how long before a turn the car starts to lean for it
  backToLine = 0.5, -- m/s2 for each metre beside the path
  backToCourse = 1.2, -- per second, for pointing another way than the path
  mostTurn = 7, -- m/s2 of sideways pull that following the path may ask for
  turnIn = 0.25, -- seconds to lean into a turn; quicker upsets the balance
  lock = 30, -- degrees; the most steering
}

function M.new(settings)
  return setmetatable({ rate = 0, wanted = 0 }, { __index = setmetatable(settings, { __index = USUAL }) })
end

local function twist(axis, amount, dt)
  local middle, mass = vec3(0, 0, 0), 0
  for _, node in pairs(v.data.nodes) do
    local m = obj:getNodeMass(node.cid)
    middle, mass = middle + obj:getNodePosition(node.cid) * m, mass + m
  end
  middle = middle / mass
  for _, node in pairs(v.data.nodes) do
    local arm = obj:getNodePosition(node.cid) - middle
    obj:applyForceVectorTime(node.cid, axis:cross(arm) * (amount * obj:getNodeMass(node.cid)), dt)
  end
end

-- pathPull: m/s2 to the right that the path asks for. turning: rad/s to the left that the car makes. Returns the steering angle, + left,
-- or nil while the car is still on its four wheels.
function M.steer(car, t, dt, speed, pathPull, turning)
  local forward, up = obj:getDirectionVector(), obj:getDirectionVectorUp()
  local lean = math.atan2(forward:cross(up).z, up.z) -- radians, + with the right side up
  local rate = (lean - (car.lean_now or lean)) / math.max(dt, 1e-4)
  car.rate = car.rate + (rate - car.rate) * math.min(dt * SMOOTHING, 1)
  car.lean_now = lean
  if t < car.from then return end
  car.target = car.target or math.rad(car.lean)
  local isLifting = t < car.from + car.liftFor
  car.isUp = car.isUp or lean >= math.rad(car.balanceFrom) -- the ramp does the lifting, without any twist
  if not (car.isUp or isLifting) then return end
  -- The car turns towards the side that it leans away from, so a turn starts with a change of lean.
  pathPull = isLifting and 0 or math.min(math.max(pathPull, -car.mostTurn), car.mostTurn)
  car.wanted = car.wanted + (pathPull - car.wanted) * math.min(dt / car.turnIn, 1)
  local missing = car.target - math.atan(car.wanted / GRAVITY) - lean
  if not isLifting and math.abs(missing) < SURE then
    car.target = car.target - car.learning * (turning * speed + car.wanted) * dt
  end
  local most = isLifting and car.liftTwist or car.helpTwist
  if most > 0 then
    local amount = missing * LIFT_STIFFNESS - car.rate * LIFT_DAMPING
    -- forward x up points right, so a turn about -forward lifts that side
    twist(forward, -math.min(math.max(amount, -most), most), dt)
  end
  if lean < math.rad(15) then return end -- back on four wheels
  local pull = car.stiffness * missing - car.damping * car.rate + car.wanted
  local lock = math.rad(car.lock)
  return -math.min(math.max(math.atan(pull * WHEELBASE / math.max(speed * speed, 4)), -lock), lock)
end

return M
