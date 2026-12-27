-- The space under a round stadium: curved rows of concrete columns below a dark roof with beams.
-- shape: { centre, rows = radii, firstAngle, angleStep, columns, width, height, plinth, roofEdge }
local blocks = require('moviestunts/choreography/blocks')

local newPart, face, box = blocks.newPart, blocks.face, blocks.box

local M = {}

local CONCRETE, PLINTH = 'moviestunts_concrete', 'moviestunts_plinth'
local CEILING, FLOOR = 'moviestunts_ceiling', 'moviestunts_floor'
local FLOOR_HEIGHT = 0.02 -- metres above the ground: enough to hide it, too little to feel
local PLINTH_RIM = 0.03 -- metres the plinth sticks out
local BEAM_WIDTH, BEAM_DEPTH = 0.5, 0.7
local ROOF_THICKNESS = 1.6
local UP = vec3(0, 0, 1)

local built

local function onCircle(shape, radius, angle, height)
  local a = math.rad(angle)
  return vec3(shape.centre[1] + radius * math.cos(a), shape.centre[2] + radius * math.sin(a), height)
end

local function addColumn(parts, shape, radius, angle)
  local half, plinth = shape.width / 2, shape.plinth
  local inner, outer = onCircle(shape, radius - half, angle, 0), onCircle(shape, radius + half, angle, 0)
  local rim = (outer - inner):normalized() * PLINTH_RIM
  local plinthMiddle = UP * (plinth / 2)
  box(parts.plinth, inner - rim + plinthMiddle, outer + rim + plinthMiddle, shape.width + PLINTH_RIM * 2, plinth)
  local middle = UP * ((plinth + shape.height) / 2)
  box(parts.concrete, inner + middle, outer + middle, shape.width, shape.height - plinth)
end

local function addRoofAndFloor(parts, shape)
  local innermost, outermost = math.huge, 0
  for _, radius in ipairs(shape.rows) do
    innermost, outermost = math.min(innermost, radius), math.max(outermost, radius)
  end
  innermost, outermost = innermost - shape.roofEdge, outermost + shape.roofEdge
  local beamHeight, top = shape.height + BEAM_DEPTH / 2, shape.height + ROOF_THICKNESS
  for i = 0, shape.columns - 2 do
    local angle, nextAngle = shape.firstAngle + i * shape.angleStep, shape.firstAngle + (i + 1) * shape.angleStep
    local function corners(height)
      return onCircle(shape, innermost, angle, height),
        onCircle(shape, outermost, angle, height),
        onCircle(shape, outermost, nextAngle, height),
        onCircle(shape, innermost, nextAngle, height)
    end
    local i1, i2, i3, i4 = corners(FLOOR_HEIGHT)
    face(parts.floor, i1, i2, i3, i4, UP)
    local ceiling = shape.height + BEAM_DEPTH
    local a, b, c, d = corners(ceiling)
    face(parts.ceiling, a, b, c, d, UP * -1)
    local e, f, g, h = corners(top)
    face(parts.concrete, e, f, g, h, UP)
    local lip = UP * -BEAM_DEPTH
    face(parts.concrete, b + lip, c + lip, g, f, (b + c) * 0.5 - onCircle(shape, 0, 0, ceiling))
    face(parts.concrete, a + lip, d + lip, h, e, onCircle(shape, 0, 0, ceiling) - (a + d) * 0.5)
    local middleAngle = (angle + nextAngle) / 2
    for _, beamAngle in ipairs({ angle, middleAngle }) do
      local from = onCircle(shape, innermost, beamAngle, beamHeight)
      box(parts.ceiling, from, onCircle(shape, outermost, beamAngle, beamHeight), BEAM_WIDTH, BEAM_DEPTH)
    end
    for _, radius in ipairs(shape.rows) do
      local from = onCircle(shape, radius, angle, beamHeight)
      box(parts.ceiling, from, onCircle(shape, radius, nextAngle, beamHeight), BEAM_WIDTH, BEAM_DEPTH)
    end
  end
end

function M.remove()
  for _, id in ipairs(built and built.meshes or {}) do
    local object = scenetree.findObjectById(id)
    if object then object:delete() end
  end
  if built then be:reloadCollision() end
  built = nil
end

function M.stands(site, shape) return built ~= nil and built.key == jsonEncode({ site, shape }) end

function M.ensure(site, shape)
  if M.stands(site, shape) then return end
  M.remove()
  loadJsonMaterialsFile('/art/moviestunts/main.materials.json')
  built = { meshes = {}, key = jsonEncode({ site, shape }) }
  local parts =
    { concrete = newPart(CONCRETE), plinth = newPart(PLINTH), ceiling = newPart(CEILING), floor = newPart(FLOOR) }
  for i = 0, shape.columns - 1 do
    for _, radius in ipairs(shape.rows) do
      addColumn(parts, shape, radius, shape.firstAngle + i * shape.angleStep)
    end
  end
  addRoofAndFloor(parts, shape)
  for name, part in pairs(parts) do
    table.insert(built.meshes, blocks.addToLevel('moviestunts_colonnade_' .. name, part))
  end
  be:reloadCollision() -- without this, physics ignores the new meshes
end

return M
