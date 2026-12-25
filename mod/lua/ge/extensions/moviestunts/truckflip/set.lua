-- What the camera sees besides the rig: hidden film lights and stand-in buildings, in street coordinates.
local M = {}

local GROUP = 'truckflip_set'

-- light: { x, y, z, radius, intensity, red, green, blue }
local function addLight(group, light, toWorld)
  local object = createObject('PointLight')
  object.canSave = false
  object:registerObject('')
  object:setPosition(toWorld(light))
  object:setField('radius', 0, tostring(light[4]))
  object:setField('intensity', 0, tostring(light[5]))
  object:setField('color', 0, string.format('%f %f %f 1', light[6], light[7], light[8]))
  object:setField('castShadows', 0, '0')
  object:postApply()
  group:addObject(object)
end

-- building: { shape, x, y, z, scale }
local function addBuilding(group, building, toWorld)
  local object = createObject('TSStatic')
  object.canSave = false
  object:setField('shapeName', 0, building.shape)
  object:setField('collisionType', 0, 'None')
  object:registerObject('')
  -- the map's buildings are modelled at their place on the map, so move them by their middle
  local box = object:getObjBox()
  local middle = (vec3(box.minExtents) + vec3(box.maxExtents)) * 0.5
  local base = vec3(middle.x, middle.y, box.minExtents.z)
  object:setPosition(toWorld({ building.x, building.y, building.z }) - base * building.scale)
  object:setScale(vec3(building.scale, building.scale, building.scale))
  group:addObject(object)
end

function M.dress(lights, scenery, toWorld)
  local old = scenetree.findObject(GROUP)
  if old then old:delete() end
  local group = createObject('SimGroup')
  group:registerObject(GROUP)
  group.canSave = false
  for _, light in ipairs(lights or {}) do
    addLight(group, light, toWorld)
  end
  for _, building in ipairs(scenery or {}) do
    addBuilding(group, building, toWorld)
  end
end

return M
