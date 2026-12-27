-- Simple solids in stage coordinates, for building a set out of code.
local meshPart = require('editor/toolUtilities/meshPart')
local stage = require('moviestunts/choreography/stage')

local M = {}

local UP = vec3(0, 0, 1)

function M.newPart(material)
  local part = meshPart.newPart()
  part.material = material
  return part
end

function M.face(part, a, b, c, d, normal)
  local width, height = a:distance(b) / 2, a:distance(d) / 2
  meshPart.face4(
    part,
    a,
    b,
    c,
    d,
    normal.x,
    normal.y,
    normal.z,
    { 0, 0 },
    { width, 0 },
    { width, height },
    { 0, height }
  )
end

-- A box around the line from -> to, which is level, with its middle at that height.
function M.box(part, from, to, width, height)
  local along = to - from
  along:normalize()
  local side, top = along:cross(UP) * (width / 2), UP * (height / 2)
  local corners = { side + top, side - top, side * -1 - top, side * -1 + top }
  for i = 1, 4 do
    local p, q = corners[i], corners[i % 4 + 1]
    M.face(part, from + p, to + p, to + q, from + q, p + q)
  end
  M.face(part, from + corners[1], from + corners[2], from + corners[3], from + corners[4], along * -1)
  M.face(part, to + corners[1], to + corners[2], to + corners[3], to + corners[4], along)
end

local function convert(vectors, toWorld)
  for i, v in ipairs(vectors) do
    local world = toWorld(vec3(v.x, v.y, v.z))
    vectors[i] = { x = world.x, y = world.y, z = world.z }
  end
end

-- Returns the id of the new object.
function M.addToLevel(name, part)
  convert(part.verts, stage.toWorld)
  convert(part.normals, stage.directionToWorld)
  local object = createObject('ProceduralMesh')
  object:registerObject(name)
  object.canSave = false
  scenetree.MissionGroup:addObject(object.obj)
  object:createMesh({ { part } })
  return object:getId()
end

return M
