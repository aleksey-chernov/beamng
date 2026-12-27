-- The stand above the colonnade: a wall that leans out over the cars like a funnel, with curved ribs and glazing.
local blocks = require('moviestunts/choreography/blocks')

local M = {}

local UP = vec3(0, 0, 1)
local STEPS = 10 -- straight pieces in each curve
local RIB_WIDTH = 0.55
local SLAB = 1.6 -- metres of concrete at the top, seen from outside
local MULLION, MULLIONS = 0.09, 6 -- the glazing bars: width, and how many between two ribs

-- share 0 is at the foot, 1 at the top. The curve is steep first and leans out ever more.
local function curve(stand, share, inset)
  local lean = stand.overhang * share ^ 2.4
  return stand.radius - inset * (1 - share * 0.75) + lean,
    stand.from + (stand.to - SLAB - stand.from) * math.sin(share * math.pi / 2) ^ 0.9
end

local function at(centre, radius, degrees, height)
  local a = math.rad(degrees)
  return vec3(centre[1] + radius * math.cos(a), centre[2] + radius * math.sin(a), height)
end

local function normalOf(a, b, c)
  local n = (b - a):cross(c - a)
  n:normalize()
  return n
end

local function addSkin(part, stand, centre, first, last, inset)
  for i = 0, STEPS - 1 do
    local r1, h1 = curve(stand, i / STEPS, inset)
    local r2, h2 = curve(stand, (i + 1) / STEPS, inset)
    local a, b = at(centre, r1, first, h1), at(centre, r1, last, h1)
    local c, d = at(centre, r2, last, h2), at(centre, r2, first, h2)
    blocks.face(part, a, b, c, d, normalOf(a, b, d))
  end
end

-- A fin across the wall; its front edge is `front` metres back from the curve and its foot `back` metres.
local function addFin(part, stand, centre, angle, width, front, back)
  local half = math.deg(width / 2 / stand.radius)
  for i = 0, STEPS - 1 do
    local s1, s2 = i / STEPS, (i + 1) / STEPS
    local f1, h1 = curve(stand, s1, front)
    local f2, h2 = curve(stand, s2, front)
    local b1, g1 = curve(stand, s1, back)
    local b2, g2 = curve(stand, s2, back)
    local side = at({ 0, 0 }, 1, angle + 90, 0)
    for _, sign in ipairs({ -1, 1 }) do
      local turn = angle + sign * half
      blocks.face(
        part,
        at(centre, b1, turn, g1),
        at(centre, f1, turn, h1),
        at(centre, f2, turn, h2),
        at(centre, b2, turn, g2),
        side * sign
      )
    end
    local a, b = at(centre, f1, angle - half, h1), at(centre, f1, angle + half, h1)
    local c, d = at(centre, f2, angle + half, h2), at(centre, f2, angle - half, h2)
    blocks.face(part, a, b, c, d, normalOf(a, b, d))
  end
end

local function addTop(part, stand, centre, first, last)
  local radius, foot = curve(stand, 1, 0)
  local rim = radius + 0.35
  local outward = at({ 0, 0 }, 1, (first + last) / 2, 0)
  local function edge(r, h) return at(centre, r, first, h), at(centre, r, last, h) end
  local a, b = edge(rim, foot)
  local d, c = edge(rim, stand.to)
  blocks.face(part, a, b, c, d, outward)
  local e, f = edge(stand.radius - 4, foot)
  blocks.face(part, a, b, f, e, UP * -1)
  local h, g = edge(stand.radius - 8, stand.to)
  blocks.face(part, d, c, g, h, UP)
end

-- stand: { from, to = heights, overhang = metres the top leans out, ribs = between two columns }
-- shape: the colonnade below, see colonnade.lua
function M.add(parts, stand, shape)
  local outermost = 0
  for _, radius in ipairs(shape.rows) do
    outermost = math.max(outermost, radius)
  end
  stand = {
    from = stand.from,
    to = stand.to,
    overhang = stand.overhang,
    ribs = stand.ribs,
    radius = outermost + shape.roofEdge,
  }
  local step = shape.angleStep / stand.ribs
  for i = 0, (shape.columns - 1) * stand.ribs - 1 do
    local angle = shape.firstAngle + i * step
    addFin(parts.stand, stand, shape.centre, angle, RIB_WIDTH, 0, 2.6)
    addSkin(parts.glazing, stand, shape.centre, angle, angle + step, 2.3)
    for bar = 1, MULLIONS - 1 do
      addFin(parts.mullion, stand, shape.centre, angle + step * bar / MULLIONS, MULLION, 2.1, 2.3)
    end
    addTop(parts.stand, stand, shape.centre, angle, angle + step)
  end
end

return M
