-- Puts a visible driver in every moving car. They come from the HOTW mod, which seats one per split-screen player,
-- so each car is given a player of its own while we film. Without the mod the cars drive empty.
local M = {}

local seats -- { split, players = HOTW's own function, count }
local calibration -- { files, get, bodyFor = HOTW's own functions }

-- seat: { size = 1 for the driver's own, position = { right, back, up } in metres, lean = degrees back }
-- The person's own HOTW settings are neither read from disk again nor saved.
local function adjustSeats(model, seat)
  local files, directory = require('hotw/calibrationFiles'), '/vehicles/' .. model .. '/'
  local body = deepcopy(files.get('body'))
  body.scales = body.scales or {}
  body.scales[directory] = seat.size
  local posture = { position = seat.position, rotation = { seat.lean, 0, 0 }, natural = true }
  calibration = { files = files, get = files.get, bodyFor = files.bodyFor }
  local own = calibration
  files.get = function(scope, ...) return scope == 'body' and body or own.get(scope, ...) end
  files.bodyFor = function(car, ...) return car == directory and posture or own.bodyFor(car, ...) end
end

local outfit -- { [material] = { field = the driver's own value } }

local function setFields(name, fields)
  local material = scenetree.findObject(name)
  if not material then return end
  local before = {}
  for field, value in pairs(fields) do
    before[field] = material:getField(field, 0)
    material:setField(field, 0, value)
  end
  material:flush()
  material:reload()
  return before
end

local function dress(colors)
  outfit = {}
  for name, color in pairs(colors) do
    local fields = { baseColorFactor = string.format('%g %g %g 1', unpack(color.color)) }
    if color.isPlain then fields.baseColorMap = '' end
    outfit[name] = setFields(name, fields)
  end
end

function M.board(ids, model, seat, colors)
  M.leave()
  if not extensions.hotw then return end
  local split, players = require('hotw/splitScreenDrivers'), {}
  for i, id in ipairs(ids) do
    be:enterVehicle(i - 1, getObjectByID(id))
    players[i] = i - 1
  end
  seats = { split = split, players = split.players, count = #ids }
  split.players = function() return players end
  if seat then adjustSeats(model, seat) end
  if colors then dress(colors) end
end

function M.leave()
  if not seats then return end
  seats.split.players = seats.players
  if calibration then
    calibration.files.get, calibration.files.bodyFor = calibration.get, calibration.bodyFor
    calibration = nil
  end
  for name, fields in pairs(outfit or {}) do
    setFields(name, fields)
  end
  outfit = nil
  for player = seats.count - 1, 1, -1 do
    be:exitVehicle(player)
  end
  seats = nil
end

return M
