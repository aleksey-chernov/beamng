-- Flat faces and timbers, collected in parts and added to the level as meshes.
local meshPart = require('editor/toolUtilities/meshPart')
local site = require('moviestunts/rampjump/site')

local M = {}

local SHORTEST_TIMBER = 0.05
local UPRIGHT = 0.9 -- vertical part of a timber's direction

function M.newPart(material)
  local part = meshPart.newPart()
  part.material = material
  return part
end

-- The normal points to the visible side. The wood grain runs along a -> b.
function M.face(part, a, b, c, d, normal, grain)
  local width, height = a:distance(b) / 2, a:distance(d) / 2
  local offset = grain or 0
  local uvA, uvB = { offset, offset }, { offset, offset + width }
  local uvC, uvD = { offset + height, offset + width }, { offset + height, offset }
  meshPart.face4(part, a, b, c, d, normal.x, normal.y, normal.z, uvA, uvB, uvC, uvD)
end

local function timberEnd(part, centre, side, top, normal, grain)
  local a, b = centre - side - top, centre + side - top
  local c, d = centre + side + top, centre - side + top
  M.face(part, a, b, c, d, normal, grain)
end

function M.timber(part, from, to, thickness)
  local along = to - from
  if along:length() < SHORTEST_TIMBER then return end
  along:normalize()
  local isUpright = math.abs(along.z) > UPRIGHT
  local side = along:cross(isUpright and vec3(0, 1, 0) or vec3(0, 0, 1))
  side:normalize()
  local top = side:cross(along)
  local grain = math.random()
  for _, axes in ipairs({ { side, top }, { side * -1, top }, { top, side }, { top * -1, side } }) do
    local normal = axes[1]
    local out, across = normal * (thickness / 2), axes[2] * (thickness / 2)
    M.face(part, from + out - across, to + out - across, to + out + across, from + out + across, normal, grain)
  end
  local halfSide, halfTop = side * (thickness / 2), top * (thickness / 2)
  timberEnd(part, from, halfSide, halfTop, along * -1, grain)
  timberEnd(part, to, halfSide, halfTop, along, grain)
end

local function convert(vectors, toWorld)
  for i, v in ipairs(vectors) do
    local world = toWorld(vec3(v.x, v.y, v.z))
    vectors[i] = { x = world.x, y = world.y, z = world.z }
  end
end

function M.addToLevel(name, part)
  convert(part.verts, site.toWorld)
  convert(part.normals, site.directionToWorld)
  local object = createObject('ProceduralMesh')
  object:registerObject(name)
  object.canSave = false
  scenetree.MissionGroup:addObject(object.obj)
  object:createMesh({ { part } })
  return object:getId()
end

return M
