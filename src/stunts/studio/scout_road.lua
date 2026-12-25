-- Straight, level roads without obstacles, best first. The score is roughly how many metres the ground is off.
local STRETCH = 165 -- metres a stunt needs
local SHORTEST_ROAD = 170
local NARROWEST_HALF_WIDTH = 2.5
local SHORTEST_LINK = 1
local LARGEST_BEND = 1.2 -- metres a road node may lie beside the straight line
local START_SPACING, CHECK_SPACING = 10, 3
local CHECKED_LANES = { -3, 0, 3 } -- metres beside the middle of the road
local RAY_HEIGHT, RAY_LENGTH, CLEAR_RAY = 8, 9, 7.6 -- a ray from above that stops sooner hit an obstacle
local SLOPE_PENALTY, OBSTACLE_PENALTY = 0.5, 0.3
local SHOWN = 24
local DOWN = vec3(0, 0, -1)

local nodes = map.getMap().nodes

local function groundHeight(p) return core_terrain.getTerrainHeight(p) or 0 end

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
  local road = { start = start, direction = direction, halfWidth = nodes[first].radius }
  local visited, current = { [first] = true }, second
  while current do
    visited[current] = true
    road.halfWidth = math.min(road.halfWidth, nodes[current].radius)
    road.length = positionOnLine(road, current)
    current = nextNode(road, current, visited)
  end
  return road
end

local function hasObstacle(p, height)
  return castRayStatic(vec3(p.x, p.y, height + RAY_HEIGHT), DOWN, RAY_LENGTH) < CLEAR_RAY
end

local function scoreStretch(road, begin)
  local direction = road.direction
  local from = road.start + direction * begin
  local side = vec3(-direction.y, direction.x, 0)
  local startHeight = groundHeight(from)
  local rise = groundHeight(road.start + direction * (begin + STRETCH)) - startHeight
  local unevenness, obstacles = 0, 0
  for along = 0, STRETCH, CHECK_SPACING do
    local evenHeight = startHeight + rise * along / STRETCH
    for _, lane in ipairs(CHECKED_LANES) do
      local p = from + direction * along + side * lane
      local height = groundHeight(p)
      unevenness = math.max(unevenness, math.abs(height - evenHeight))
      if hasObstacle(p, height) then obstacles = obstacles + 1 end
    end
  end
  return unevenness + math.abs(rise) * SLOPE_PENALTY + obstacles * OBSTACLE_PENALTY
end

local function bestStretch(road)
  local bestScore, bestBegin
  for begin = 0, road.length - STRETCH, START_SPACING do
    local score = scoreStretch(road, begin)
    if not bestScore or score < bestScore then
      bestScore, bestBegin = score, begin
    end
  end
  return bestScore, road.start + road.direction * bestBegin
end

local function findStretches()
  local found = {}
  for first, node in pairs(nodes) do
    for second, link in pairs(node.links) do
      local road = nodes[second] and followStraight(first, second)
      if road and road.length >= SHORTEST_ROAD and road.halfWidth >= NARROWEST_HALF_WIDTH then
        road.score, road.from = bestStretch(road)
        road.drivability = link.drivability or 0
        table.insert(found, road)
      end
    end
  end
  table.sort(found, function(a, b) return a.score < b.score end)
  return found
end

local function describe(road)
  local from, direction = road.from, road.direction
  local height = groundHeight(from)
  return string.format(
    'score %.2f at %.1f %.1f %.1f heading %.1f length %.0f halfwidth %.1f drivability %.2f rise %.1f\n',
    road.score,
    from.x,
    from.y,
    height,
    math.deg(math.atan2(direction.x, direction.y)),
    road.length,
    road.halfWidth,
    road.drivability,
    groundHeight(from + direction * STRETCH) - height
  )
end

local stretches = findStretches()
local report = { #stretches .. ' stretches\n' }
for i = 1, math.min(SHOWN, #stretches) do
  table.insert(report, describe(stretches[i]))
end
return table.concat(report)
