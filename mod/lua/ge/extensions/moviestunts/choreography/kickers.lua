-- Low, narrow ramps for the wheels of one side, which tip a car onto the other two.
local blocks = require('moviestunts/choreography/blocks')

local M = {}

local UP = vec3(0, 0, 1)
local STEPS = 12
local FOOT = 0.005 -- metres above the ground at the start

local built

-- { x, y = middle of its foot, heading = degrees the car drives, + to the right, length, height, width,
--   curve = 1 for a straight slope, more to steepen towards the end }
local function addKicker(part, kicker)
  local heading = math.rad(kicker.heading)
  local ahead = vec3(math.sin(heading), math.cos(heading), 0)
  local right = vec3(ahead.y, -ahead.x, 0) * (kicker.width / 2)
  local foot = vec3(kicker.x, kicker.y, 0)
  local function top(i)
    local share = i / STEPS
    return foot + ahead * (kicker.length * share) + UP * (FOOT + kicker.height * share ^ kicker.curve)
  end
  local function ground(p) return vec3(p.x, p.y, 0) end
  for i = 0, STEPS - 1 do
    local a, b = top(i), top(i + 1)
    local normal = right:cross(b - a)
    normal:normalize()
    blocks.face(part, a - right, a + right, b + right, b - right, normal)
    for _, side in ipairs({ right, right * -1 }) do
      local outward = vec3(side.x, side.y, 0):normalized()
      blocks.face(part, ground(a + side), ground(b + side), b + side, a + side, outward)
    end
  end
  local last = top(STEPS)
  blocks.face(part, ground(last - right), ground(last + right), last + right, last - right, ahead)
end

function M.remove()
  if not built then return end
  local object = scenetree.findObjectById(built.id)
  if object then object:delete() end
  built = nil
  be:reloadCollision()
end

function M.ensure(site, kickers)
  local key = jsonEncode({ site, kickers })
  if built and built.key == key then return end
  M.remove()
  if #kickers == 0 then return end
  local part = blocks.newPart('moviestunts_concrete')
  for _, kicker in ipairs(kickers) do
    addKicker(part, kicker)
  end
  built = { id = blocks.addToLevel('moviestunts_kickers', part), key = key }
  be:reloadCollision()
end

return M
