-- A burning hoop on two posts for a car to jump through. The hoop has no collision, so a brush does not wreck the car.
local blocks = require('moviestunts/choreography/blocks')
local stage = require('moviestunts/choreography/stage')

local M = {}

local UP = vec3(0, 0, 1)
local SEGMENTS, THICKNESS = 32, 0.07 -- metres
local POST = 0.12 -- metres

local built -- { ids, key }

-- One straight piece of the hoop, square in section; `ahead` is the way through the hoop.
local function addSegment(part, centre, from, to, ahead)
  local along = (to - from):normalized()
  local out = ((from + to) / 2 - centre):normalized() * (THICKNESS / 2)
  local through = ahead * (THICKNESS / 2)
  local corners = { out + through, out - through, out * -1 - through, out * -1 + through }
  local overlap = along * (THICKNESS / 4)
  for i = 1, 4 do
    local p, q = corners[i], corners[i % 4 + 1]
    blocks.face(part, from - overlap + p, to + overlap + p, to + overlap + q, from - overlap + q, (p + q):normalized())
  end
end

local function addFlame(name, emitter, position)
  local flame = createObject('ParticleEmitterNode')
  flame:setPosition(stage.toWorld(position))
  flame:setField('dataBlock', 0, 'lightExampleEmitterNodeData1')
  flame:setField('emitter', 0, emitter)
  flame.canSave = false
  flame:registerObject(name)
  scenetree.MissionGroup:addObject(flame.obj)
  return flame:getId()
end

function M.remove()
  if not built then return end
  for _, id in ipairs(built.ids) do
    local object = scenetree.findObjectById(id)
    if object then object:delete() end
  end
  built = nil
end

-- ring: { x, y, height = its middle, in metres; heading = degrees the car drives, + to the right; radius,
--   flames = how many, bareBelow = degrees at the bottom without any, so that they do not hide the car, emitter = the game's name for the kind of flame }
function M.ensure(site, ring)
  local key = jsonEncode({ site, ring or {} })
  if built and built.key == key then return end
  M.remove()
  if not ring then return end
  local heading = math.rad(ring.heading)
  local ahead = vec3(math.sin(heading), math.cos(heading), 0)
  local right = vec3(ahead.y, -ahead.x, 0)
  local centre = vec3(ring.x, ring.y, ring.height)
  local function at(share)
    local angle = share * 2 * math.pi
    return centre + (right * math.cos(angle) + UP * math.sin(angle)) * ring.radius
  end
  local part = blocks.newPart('moviestunts_concrete')
  for i = 1, SEGMENTS do
    addSegment(part, centre, at((i - 1) / SEGMENTS), at(i / SEGMENTS), ahead)
  end
  for _, side in ipairs({ right, right * -1 }) do
    local foot = vec3(ring.x, ring.y, 0) + side * (ring.radius + POST / 2)
    addSegment(part, vec3(ring.x, ring.y, 0), foot, foot + UP * ring.height, ahead)
  end
  built = { ids = { blocks.addToLevel('moviestunts_firering', part) }, key = key }
  for i = 1, ring.flames do
    local degrees = -90 + ring.bareBelow / 2 + (360 - ring.bareBelow) * (i - 1) / (ring.flames - 1)
    table.insert(built.ids, addFlame('moviestunts_flame' .. i, ring.emitter, at(degrees / 360)))
  end
end

return M
