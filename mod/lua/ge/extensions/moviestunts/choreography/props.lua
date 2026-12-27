-- Objects from the game's own levels, borrowed by their file names. Visual only, so no car can touch one.
local stage = require('moviestunts/choreography/stage')

local M = {}

local loaded = {} -- { [folder] = true }

-- A level's materials are only known while that level is open.
local function loadMaterials(shape)
  local folder = shape:match('^(.*)/[^/]*$')
  while folder and folder:find('/art') and not loaded[folder] do
    loaded[folder] = true
    for _, file in ipairs(FS:findFiles(folder, '*.materials.json', 0, false, false)) do
      loadJsonMaterialsFile(file)
    end
    folder = folder:match('^(.*)/[^/]*$')
  end
end

-- prop: { shape = file in the game, at = { { x, y, heading, height } }, scale }; heading and height are optional
-- Returns the ids of the new objects.
function M.add(props)
  local ids = {}
  for _, prop in ipairs(props) do
    loadMaterials(prop.shape)
    local scale = prop.scale or 1
    for _, spot in ipairs(prop.at) do
      local object = createObject('TSStatic')
      object:setField('shapeName', 0, prop.shape)
      object:setField('collisionType', 0, 'None')
      object:setField('decalType', 0, 'None')
      object.canSave = false
      object:registerObject('')
      local at = stage.toWorld(vec3(spot[1], spot[2], spot[4] or 0))
      local turn = quatFromEuler(0, 0, math.rad(stage.heading + (spot[3] or 0)))
      object:setPosRot(at.x, at.y, at.z, turn.x, turn.y, turn.z, turn.w)
      object:setScale(vec3(scale, scale, scale))
      scenetree.MissionGroup:addObject(object.obj)
      table.insert(ids, object:getId())
    end
  end
  return ids
end

return M
