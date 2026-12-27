-- Drives this vehicle along a timed path with nothing but its own steering, throttle, brake and handbrake.
local M = {}

local twowheels = require('moviestunts/twowheels')

local LOOK_AHEAD, NEAREST = 0.55, 2.4 -- seconds, metres
local CATCH_UP, MOST_CATCH_UP = 0.5, 1 -- m/s for each metre behind the plan, m/s
local FORESIGHT = 0.35 -- seconds; how early to brake or speed up for the place ahead
local LIFT_FROM, LIFT_OVER = math.rad(10), math.rad(25) -- slide at which to ease off the gas, and by how much more to lift fully
local SPIN_FROM, SPIN_OVER = 0.15, 0.5 -- the same for turning faster than the path needs, rad/s
local WHEELSPIN_FROM, WHEELSPIN_OVER = 0.8, 2.5 -- the same for rear wheels faster than the car, m/s
local BRAKE, COASTING = 0.35, 0.8 -- per m/s too fast; m/s too fast before braking

-- What a car's `driver` settings may change.
local CAREFUL = {
  lock = 39, -- degrees of wheel angle at full steering input
  farthest = 6, -- metres that the driver looks ahead at most; above 13 m/s that is too near, and the car weaves
  steady = 0.3, -- radians of steering for each rad/s between the turn that the path needs and the one the car makes; less above 13 m/s
  gas = 0.3, -- throttle per m/s of missing speed
  mostLift = 0.8, -- how much of the gas a slide may take away; 0 keeps the foot down
  slideGas = 0, -- least throttle while the car slides
  tractionControl = true,
  powerFrom = math.huge, -- seconds; from then until powerTo the gas is at least powerGas, wheelspin or not, for a smoking exit
  powerTo = math.huge,
  powerGas = 1,
  powerSpin = math.huge, -- m/s of wheelspin and
  powerSlide = 90, -- degrees of slide that the power may cause before the driver eases off
  wag = 0, -- degrees of steering, left and right in turn under power, to shake the tail; + starts to the left
  wagPeriod = 0.7, -- seconds for a swing to both sides
  smokeFrom = 4, -- m/s of slip at which the tyres start to smoke
  stopAt = math.huge, -- seconds; brakes to a halt from then on
  bite = 18, -- degrees; most angle between the front wheels and the way they travel, as tyres turned further only plough
  reaction = 0, -- seconds between corrections; without it slow motion, as when filming, makes the driver correct more often
  twoWheels = nil, -- settings of twowheels.lua, for a car that drives on its left wheels
  spin = 0, -- 1 keeps the front tyres pulling to the left while the handbrake is on, -1 to the right: to turn right round
  pullSteer = 0, -- share of that angle to hold into the turn while the handbrake is on
}
local SLIDING = math.rad(12)
local TO_FRONT_AXLE = 1.2 -- metres from the middle of the car

local PUFFS = 3 -- for each contact; the game's single one hardly shows on film
local RUBBER, ASPHALT, TYRE_SMOKE, GAME_SMOKES_FROM = 4, 10, 22, 12 -- as in the game's particles.json; m/s

local plan
local HANDS = 0.25 -- seconds; how slowly the hands follow the steering on two wheels, applied twice
local handsAreCalm
local smokesEarlier = false

local function wheelspin(speed)
  local fastest = 0
  for _, wheel in pairs(wheels.wheels) do
    if wheel.name:sub(1, 1) == 'R' then fastest = math.max(fastest, math.abs(wheel.wheelSpeed)) end
  end
  return fastest - speed
end

-- The game's tyre smoke, from the same contact points, but at the slip of a small car instead of 12 m/s.
local function smokeEarlier()
  local gamesOwn = particlefilter.nodeCollision
  particlefilter.nodeCollision = function(contact)
    local isTyreOnRoad = contact.materialID1 == ASPHALT and contact.materialID2 == RUBBER
    if isTyreOnRoad and contact.slipVel > GAME_SMOKES_FROM and contact.slipVel < plan.manner.smokeFrom then return end
    gamesOwn(contact)
    if isTyreOnRoad and contact.slipVel > plan.manner.smokeFrom and contact.slipVel <= GAME_SMOKES_FROM then
      obj:addParticleVelWidthTypeCount(contact.id1, contact.normal, contact.nodeVel, 0.1, 1, TYRE_SMOKE, PUFFS)
    end
  end
end

-- On two wheels the steering corrects itself many times a second, which no hand could. The wheel in the cabin, and with
-- it the driver's hands, shows the same steering without the tremble. The front wheels keep the real one.
local function calmHands()
  local moveProps, first, shown, last = props.updateGFX, nil, nil, nil
  props.updateGFX = function(...)
    local values = electrics.values
    if plan and plan.twoWheels and values.steering then
      if last ~= plan.path then
        first, shown, last = values.steering, values.steering, plan.path
        plan.shownAt = plan.t
      end
      local share = 1 - math.exp(-(plan.t - plan.shownAt) / HANDS)
      plan.shownAt = plan.t
      first = first + (values.steering - first) * share
      shown = shown + (first - shown) * share
      plan.realSteering, values.steering = values.steering, shown
    end
    return moveProps(...)
  end
end

local function control(name, value) input.event(name, value, 'FILTER_AI', nil, nil, nil, 'ai') end

local function release()
  for _, name in ipairs({ 'steering', 'throttle', 'brake', 'parkingbrake' }) do
    control(name, 0)
  end
end

-- path: { x, y, t } in world metres and seconds from now. handbrake: { { from, to } } in the same seconds.
-- manner: see CAREFUL; with `log`, a file name, it also writes down its controls until `logUntil` seconds.
function M.drive(path, handbrake, manner)
  local along = { 0 }
  for i = 2, #path do
    along[i] = along[i - 1] + math.sqrt((path[i].x - path[i - 1].x) ^ 2 + (path[i].y - path[i - 1].y) ^ 2)
  end
  plan = { path = path, along = along, handbrake = handbrake or {}, t = 0, waited = 0, leg = 1, log = {} }
  plan.manner = setmetatable(manner or {}, { __index = CAREFUL })
  plan.twoWheels = plan.manner.twoWheels and twowheels.new(plan.manner.twoWheels)
  if not smokesEarlier then smokeEarlier() end
  smokesEarlier = true
  if not handsAreCalm then calmHands() end
  handsAreCalm = true
  ai.setMode('disabled')
  controller.mainController.setGearboxMode('arcade')
  M.updateGFX = M.follow
  extensions.hookUpdate('updateGFX')
end

-- How far along the path the car's nose is; it never goes back.
local function progress(nose)
  local best, bestDistance = nil, math.huge
  for i = plan.leg, math.min(plan.leg + 12, #plan.path - 1) do
    local a, b = plan.path[i], plan.path[i + 1]
    local dx, dy = b.x - a.x, b.y - a.y
    local share = ((nose.x - a.x) * dx + (nose.y - a.y) * dy) / math.max(dx * dx + dy * dy, 1e-6)
    share = math.min(math.max(share, 0), 1)
    local distance = (nose.x - a.x - share * dx) ^ 2 + (nose.y - a.y - share * dy) ^ 2
    if distance < bestDistance then
      best, bestDistance = i, distance
      plan.now = plan.along[i] + share * (plan.along[i + 1] - plan.along[i])
    end
  end
  plan.leg = best or plan.leg
  return plan.now
end

local function pointAt(distance)
  local i = plan.leg
  while i < #plan.path - 1 and plan.along[i + 1] < distance do
    i = i + 1
  end
  local a, b = plan.path[i], plan.path[i + 1]
  local share = (distance - plan.along[i]) / math.max(plan.along[i + 1] - plan.along[i], 1e-3)
  return a.x + (b.x - a.x) * share, a.y + (b.y - a.y) * share
end

-- Radians, + to the left of the x axis.
local function headingAt(distance)
  local x, y = pointAt(distance - 0.5)
  local toX, toY = pointAt(distance + 0.5)
  return math.atan2(toY - y, toX - x)
end

local function between(a, b) return (a - b + math.pi) % (2 * math.pi) - math.pi end

-- Sideways pull, + to the right, that keeps a car on its path: the turn that lies `early` seconds ahead, and gentle corrections.
local function pullOfPath(car, now, nose, heading, speed)
  local place = now + speed * car.early
  local bend = between(headingAt(place + 1), headingAt(place - 1)) / 2 -- radians for each metre
  local x, y = pointAt(now)
  local course = headingAt(now)
  local offLine = (nose.x - x) * -math.sin(course) + (nose.y - y) * math.cos(course)
  return -bend * speed * speed + offLine * car.backToLine + between(heading, course) * speed * car.backToCourse
end

local function speedOfLeg(i) return (plan.along[i + 1] - plan.along[i]) / (plan.path[i + 1].t - plan.path[i].t) end

local function plannedDistance(t)
  local path, i = plan.path, 1
  while i < #path - 1 and path[i + 1].t < t do
    i = i + 1
  end
  return plan.along[i] + speedOfLeg(i) * (t - path[i].t)
end

local function plannedSpeed(distance)
  local i = plan.leg
  while i < #plan.path - 1 and plan.along[i + 1] < distance do
    i = i + 1
  end
  return speedOfLeg(i)
end

-- Degrees that the front left wheel is turned, + to the left.
local function wheelAngle()
  local forward, up = obj:getDirectionVector(), obj:getDirectionVectorUp()
  for _, wheel in pairs(wheels.wheels) do
    if wheel.name == 'FL' then
      local axle = (obj:getNodePosition(wheel.node1) - obj:getNodePosition(wheel.node2)):normalized()
      local rolling = axle:cross(up)
      if rolling:dot(forward) < 0 then rolling = rolling * -1 end
      return math.deg(math.atan2(forward:cross(rolling):dot(up), rolling:dot(forward)))
    end
  end
end

local function writeDown(speed, slide)
  local now = electrics.values
  table.insert(plan.log, {
    t = plan.t,
    speed = speed,
    slide = math.deg(slide),
    lean = plan.twoWheels and math.deg(plan.twoWheels.lean_now),
    target = plan.twoWheels and math.deg(plan.twoWheels.target or 0),
    throttle = now.throttle,
    brake = now.brake,
    handbrake = now.parkingbrake,
    steering = now.steering_input,
    cabinWheel = now.steering,
    realCabinWheel = plan.realSteering,
    wheelAngle = wheelAngle(),
    gear = now.gear,
    rpm = now.rpm,
    wheelspin = wheelspin(speed),
  })
  if plan.t > plan.manner.logUntil then
    jsonWriteFile('moviestunts/' .. plan.manner.log, plan.log)
    plan.manner.log = nil
  end
end

-- Which way the front axle moves, in radians to the left of where the car points.
local function frontTravel(forward, velocity)
  local sideways = forward.x * velocity.y - forward.y * velocity.x + plan.turning * TO_FRONT_AXLE
  return math.atan2(sideways, math.max(forward:dot(velocity), 0.5))
end

function M.follow(dt)
  plan.t = plan.t + dt
  plan.waited = plan.waited + dt
  if plan.waited < plan.manner.reaction then return end
  dt, plan.waited = plan.waited, 0
  if plan.t > plan.path[#plan.path].t then
    M.updateGFX = nop
    release()
    control('parkingbrake', 1)
    return
  end
  local nose, forward, velocity = obj:getFrontPosition(), obj:getDirectionVector(), obj:getVelocity()
  local speed = velocity:length()
  local now = progress(nose)

  local ahead = math.min(math.max(speed * LOOK_AHEAD, NEAREST), plan.manner.farthest)
  local x, y = pointAt(now + ahead)
  local toX, toY = x - nose.x, y - nose.y
  local left = math.atan2(forward.x * toY - forward.y * toX, forward.x * toX + forward.y * toY)
  local heading = math.atan2(forward.y, forward.x)
  local turning = ((heading - (plan.heading or heading) + math.pi) % (2 * math.pi) - math.pi) / math.max(dt, 1e-4)
  plan.heading = heading
  plan.turning = (plan.turning or 0) + (turning - (plan.turning or 0)) * math.min(dt * 15, 1)
  local needed = 2 * speed * math.sin(left) / ahead
  local steer = left + (needed - plan.turning) * plan.manner.steady
  local slide = math.abs(math.atan2(forward.x * velocity.y - forward.y * velocity.x, forward:dot(velocity)))
  local spin = math.abs(plan.turning) - math.abs(needed)
  local lift = math.max((slide - LIFT_FROM) / LIFT_OVER, (spin - SPIN_FROM) / SPIN_OVER)
  lift = math.min(lift, plan.manner.mostLift)
  if plan.manner.tractionControl then lift = math.max(lift, (wheelspin(speed) - WHEELSPIN_FROM) / WHEELSPIN_OVER) end
  lift = speed > 2 and math.min(math.max(lift, 0), 1) or 0

  local behind = plannedDistance(plan.t) - now
  local wanted = plannedSpeed(now + speed * FORESIGHT)
    + math.min(math.max(behind * CATCH_UP, -MOST_CATCH_UP), MOST_CATCH_UP)
  local pulled = 0
  for _, pull in ipairs(plan.handbrake) do
    if plan.t >= pull[1] and plan.t < pull[2] then pulled = 1 end
  end
  local short = wanted - speed
  local isPowering = plan.t >= plan.manner.powerFrom and plan.t < plan.manner.powerTo
  local bite = math.rad(plan.manner.bite)
  local travel = speed > 1.5 and frontTravel(forward, velocity) or 0
  if pulled == 1 and plan.manner.spin ~= 0 then
    steer = travel + plan.manner.spin * bite
  elseif pulled == 1 and plan.manner.pullSteer > 0 then
    steer = travel + (needed > 0 and 1 or -1) * bite * plan.manner.pullSteer
  elseif speed > 1.5 then
    steer = math.min(math.max(steer, travel - bite), travel + bite)
  end
  if isPowering then
    local phase = (plan.t - plan.manner.powerFrom) / plan.manner.wagPeriod
    steer = steer + math.rad(plan.manner.wag) * math.sin(phase * 2 * math.pi)
  end
  local balancing = plan.twoWheels
    and twowheels.steer(
      plan.twoWheels,
      plan.t,
      dt,
      speed,
      pullOfPath(plan.twoWheels, now, nose, heading, speed),
      plan.turning
    )
  if balancing then
    steer, lift = balancing, 0
  end
  local isStopping = plan.t >= plan.manner.stopAt
  local lock = math.min(math.max(-steer / math.rad(plan.manner.lock), -1), 1)
  control('steering', lock)
  control('parkingbrake', isStopping and 1 or pulled)
  local gas = math.min(math.max(short * plan.manner.gas + 0.12, 0), 1) * (1 - lift)
  local sliding = slide > SLIDING and speed > 2
  if sliding then gas = math.max(gas, plan.manner.slideGas) end
  if isPowering then
    local tooMuch = math.max(
      (wheelspin(speed) - plan.manner.powerSpin) / WHEELSPIN_OVER,
      (slide - math.rad(plan.manner.powerSlide)) / LIFT_OVER
    )
    gas = math.max(gas, plan.manner.powerGas * (1 - math.min(math.max(tooMuch, 0), 1)))
  end
  control('throttle', (pulled == 1 or isStopping) and 0 or gas)
  local braking = pulled == 0 and not isPowering and short < -COASTING and not (sliding and plan.manner.slideGas > 0)
  -- The arcade gearbox takes a brake held at a standstill for a wish to reverse.
  control('brake', isStopping and (speed > 1.5 and 1 or 0) or braking and math.min(-short * BRAKE, 1) or 0)
  if plan.manner.log then writeDown(speed, slide) end
end

return M
