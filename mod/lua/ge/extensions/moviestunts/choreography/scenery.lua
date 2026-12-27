-- What stands around the cars: the stand on the colonnade, the game's own props, and old tyre marks.
local blocks = require('moviestunts/choreography/blocks')
local stand = require('moviestunts/choreography/stand')
local props = require('moviestunts/choreography/props')

local M = {}

local UP = vec3(0, 0, 1)
local MARK_HEIGHT = 0.035 -- metres; just above the floor of the colonnade
local MARK_WIDTH, TRACK = 0.17, 1.27
local MARK_STEP = 6 -- degrees

local built

-- { x, y, radius, from, to }: the two rear tyres of a car that went round this spot, in degrees
local function addTyreMarks(part, mark)
  local x, y, radius, first, last = unpack(mark)
  local steps = math.max(1, math.ceil((last - first) / MARK_STEP))
  local function at(r, i)
    local a = math.rad(first + (last - first) * i / steps)
    return vec3(x + r * math.cos(a), y + r * math.sin(a), MARK_HEIGHT)
  end
  for _, r in ipairs({ radius - TRACK / 2, radius + TRACK / 2 }) do
    for i = 0, steps - 1 do
      -- thin where the tyres begin and stop to slip
      local w1 = MARK_WIDTH / 2 * math.min(1, 0.25 + i / 2, 0.25 + (steps - i) / 2)
      local w2 = MARK_WIDTH / 2 * math.min(1, 0.25 + (i + 1) / 2, 0.25 + (steps - i - 1) / 2)
      blocks.face(part, at(r - w1, i), at(r + w1, i), at(r + w2, i + 1), at(r - w2, i + 1), UP)
    end
  end
end

function M.remove()
  for _, id in ipairs(built and built.meshes or {}) do
    local object = scenetree.findObjectById(id)
    if object then object:delete() end
  end
  built = nil
end

-- Physics never learns about these meshes, so nothing here can touch a car.
-- scenery: { stand, see stand.lua, props, see props.lua, tyreMarks }
-- colonnade: carries the stand
function M.ensure(site, scenery, colonnade)
  local key = jsonEncode({ site, scenery, colonnade })
  if built and built.key == key then return end
  M.remove()
  loadJsonMaterialsFile('/art/moviestunts/main.materials.json')
  built = { meshes = {}, key = key }
  if scenery.props then built.meshes = props.add(scenery.props) end
  local parts = {}
  for _, name in ipairs({ 'tyremarks', 'stand', 'glazing', 'mullion' }) do
    parts[name] = blocks.newPart('moviestunts_' .. name)
  end
  if scenery.stand then stand.add(parts, scenery.stand, colonnade) end
  for _, mark in ipairs(scenery.tyreMarks) do
    addTyreMarks(parts.tyremarks, mark)
  end
  for name, part in pairs(parts) do
    if #part.verts > 0 then table.insert(built.meshes, blocks.addToLevel('moviestunts_scenery_' .. name, part)) end
  end
end

return M
