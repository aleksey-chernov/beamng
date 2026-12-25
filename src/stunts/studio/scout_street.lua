-- Straight streets between tall buildings and open to the sky, best first.
local SHORTEST_STREET = 140 -- metres
local NARROWEST_HALF_WIDTH = 3
local STEEPEST = 0.03 -- metres of height per metre of street
local SHORTEST_LINK = 1
local LARGEST_BEND = 2.5 -- metres a road node may lie beside the straight line
local CHECK_SPACING = 12
local WALL_HEIGHT, WALL_REACH = 15, 35
local TALL_HEIGHT, TALL_REACH = 35, 40
local SKY_HEIGHT, SKY_REACH = 2, 30
local LONG_ENOUGH, LENGTH_DIVISOR = 300, 1500 -- length adds at most 0.2 to the score
local SAME_STREET = 45 -- metres between the middles of two finds
local SHOWN = 14
local UP = vec3(0, 0, 1)

local nodes = map.getMap().nodes

local function positionOnLine(line, id)
  local offset = (vec3(nodes[id].pos) - line.start):z0()
  local along = offset:dot(line.direction)
  local aside = (offset - line.direction * along):length()
  return along, aside
end

local function nextNode(line, current, visited)
  local reached = positionOnLine(line, current)
  local following
  for id in pairs(nodes[current].links) do
    if nodes[id] and not visited[id] then
      local along, aside = positionOnLine(line, id)
      if aside < LARGEST_BEND and along > reached then following = id end
    end
  end
  return following
end

local function followStraight(first, second)
  local start = vec3(nodes[first].pos)
  local direction = (vec3(nodes[second].pos) - start):z0()
  if direction:length() <= SHORTEST_LINK then return end
  direction:normalize()
  local street = { start = start, direction = direction, halfWidth = nodes[first].radius, climb = 0 }
  local visited, current = { [first] = true }, second
  while current do
    visited[current] = true
    street.halfWidth = math.min(street.halfWidth, nodes[current].radius)
    street.stop = vec3(nodes[current].pos)
    street.climb = math.max(street.climb, math.abs(street.stop.z - start.z))
    street.length = positionOnLine(street, current)
    current = nextNode(street, current, visited)
  end
  return street
end

local function isSuitable(street)
  return street.length >= SHORTEST_STREET
    and street.halfWidth >= NARROWEST_HALF_WIDTH
    and street.climb < street.length * STEEPEST
end

local function isHit(from, direction, reach) return castRayStatic(from, direction, reach) < reach end

-- Stores which parts of the street have walls on both sides, tall buildings and open sky.
local function lookAround(street)
  local left = vec3(-street.direction.y, street.direction.x, 0)
  local right = left * -1
  local checks, walls, tall, open = 0, 0, 0, 0
  for along = 0, street.length, CHECK_SPACING do
    local p = street.start + (street.stop - street.start) * (along / street.length)
    local wallHeight, tallHeight = p + UP * WALL_HEIGHT, p + UP * TALL_HEIGHT
    checks = checks + 1
    if isHit(wallHeight, left, WALL_REACH) and isHit(wallHeight, right, WALL_REACH) then walls = walls + 1 end
    if isHit(tallHeight, left, TALL_REACH) then tall = tall + 0.5 end
    if isHit(tallHeight, right, TALL_REACH) then tall = tall + 0.5 end
    if not isHit(p + UP * SKY_HEIGHT, UP, SKY_REACH) then open = open + 1 end
  end
  street.walls, street.tall, street.open = walls / checks, tall / checks, open / checks
  street.score = (walls + tall) / checks * street.open ^ 2 + math.min(street.length, LONG_ENOUGH) / LENGTH_DIVISOR
end

local function findStreets()
  local found = {}
  for first, node in pairs(nodes) do
    for second in pairs(node.links) do
      local street = nodes[second] and followStraight(first, second)
      if street and isSuitable(street) then
        lookAround(street)
        table.insert(found, street)
      end
    end
  end
  table.sort(found, function(a, b) return a.score > b.score end)
  return found
end

local function isNearAny(middles, middle)
  for _, other in ipairs(middles) do
    if (other - middle):length() < SAME_STREET then return true end
  end
  return false
end

local function describe(street)
  local start, direction = street.start, street.direction
  return string.format(
    'score %.2f  at %.1f %.1f %.1f  heading %.1f  length %.0f  halfwidth %.1f  rise %.1f  walls %.0f%%  tall %.0f%%  open sky %.0f%%\n',
    street.score,
    start.x,
    start.y,
    start.z,
    math.deg(math.atan2(direction.x, direction.y)),
    street.length,
    street.halfWidth,
    street.stop.z - start.z,
    street.walls * 100,
    street.tall * 100,
    street.open * 100
  )
end

local streets = findStreets()
local report, middles = { #streets .. ' streets\n' }, {}
for _, street in ipairs(streets) do
  local middle = (street.start + street.stop) * 0.5
  if not isNearAny(middles, middle) then
    table.insert(middles, middle)
    table.insert(report, describe(street))
    if #middles >= SHOWN then break end
  end
end
return table.concat(report)
