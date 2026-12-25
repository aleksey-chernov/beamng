-- The twisted wooden ramp. It stays in place between cars and is rebuilt when its shape or place changes.
local mesh = require('moviestunts/rampjump/mesh')
local site = require('moviestunts/rampjump/site')
local smooth = require('moviestunts/rampjump/smooth')

local M = {}

local STATION_SPACING = 0.2 -- metres between cross-sections
local STATIONS_PER_TRESTLE = 9
local WOOD_SEED = 7
local BOARD_THICKNESS = 0.06
local BOARD_RISE = 0.01 -- the boards lie this far above the deck
local BOARD_GAP = 0.04 -- fraction of a board's length left open at each end
local SHORTEST_OVERHANG, OVERHANG_SPREAD = 0.02, 0.07 -- board ends stick out unevenly
local BEAM_DROP = 0.12 -- below the deck
local BRACE_FROM = 0.9 -- height of a trestle that needs diagonal braces
local FOOT_DEPTH = 0.3
local BRACE_BOTTOM, BRACE_TOP = vec3(0, 0, 0.4), vec3(0, 0, 0.1)
local BEAM, POST, BRACE = 0.12, 0.14, 0.08 -- timber thickness
local CLEAR_LEFT, CLEAR_RIGHT = 6, 6 -- metres beside the centreline without bushes
local CLEAR_BEFORE_START = 20
local CLEAR_RAMP_LENGTHS = 5.2 -- how far past the foot of the ramp, in lengths of the ramp
local SIDES = { 'left', 'right' }

local built

local function deckAxes(pitch, roll)
  local forward = vec3(0, math.cos(pitch), math.sin(pitch))
  local levelUp = vec3(0, -math.sin(pitch), math.cos(pitch))
  local levelRight = vec3(1, 0, 0)
  local up = levelUp * math.cos(roll) + levelRight * math.sin(roll)
  local right = levelRight * math.cos(roll) - levelUp * math.sin(roll)
  return forward, up, right
end

-- The deck is offset from the path of the car's centre of gravity, so the car rolls about its own
-- centre of gravity instead of being thrown sideways.
local function crossSections(shape)
  local sections = {}
  local path = vec3(0, 0, shape.cgHeight)
  local travelled = 0
  -- With overlap the twist starts while the ramp still curves upward, which keeps a heavy vehicle
  -- pressed onto the deck.
  local twistStart = shape.climb - (shape.overlap or 0)
  local length = twistStart + shape.twist
  while true do
    local pitch = math.rad(shape.pitch) * smooth(travelled / shape.climb)
    local roll = math.rad(shape.roll) * clamp((travelled - twistStart) / shape.twist, 0, 1) ^ shape.power
    local _, up, right = deckAxes(pitch, roll)
    local centre = path - up * shape.cgHeight
    table.insert(sections, {
      left = centre - right * shape.halfWidth,
      right = centre + right * shape.halfWidth,
      up = up,
    })
    if travelled >= length - 1e-6 then return sections, path end
    local step = math.min(STATION_SPACING, length - travelled)
    path = path + deckAxes(pitch, 0) * step
    travelled = travelled + step
  end
end

-- The surface the cars drive on is smooth and single-sided: a second face below it would trap wheels.
local function buildDeck(sections)
  local deck = mesh.newPart('moviestunts_wood_dark')
  for i = 1, #sections - 1 do
    local near, far = sections[i], sections[i + 1]
    mesh.face(deck, near.left, near.right, far.right, far.left, near.up)
  end
  return deck
end

local function randomOverhang() return SHORTEST_OVERHANG + OVERHANG_SPREAD * math.random() end

local function addBoard(boards, near, far)
  local across = near.right - near.left
  local gap = (far.left - near.left) * BOARD_GAP
  across:normalize()
  local leftOverhang = across * randomOverhang()
  local rightOverhang = across * randomOverhang()
  local grain = math.random()
  local rise = near.up * BOARD_RISE
  local a = near.left - leftOverhang + rise + gap
  local b = near.right + rightOverhang + rise + gap
  local c = far.right + rightOverhang + rise - gap
  local d = far.left - leftOverhang + rise - gap
  local down = near.up * BOARD_THICKNESS
  mesh.face(boards, a, b, c, d, near.up, grain)
  mesh.face(boards, a, b, b - down, a - down, vec3(0, -1, 0), grain)
  mesh.face(boards, d, c, c - down, d - down, vec3(0, 1, 0), grain)
  mesh.face(boards, a, d, d - down, a - down, across * -1, grain)
  mesh.face(boards, b, c, c - down, b - down, across, grain)
end

-- For looks only, so board edges cannot disturb the physics.
local function buildBoards(sections)
  local boards = mesh.newPart('moviestunts_wood')
  for i = 1, #sections - 1 do
    addBoard(boards, sections[i], sections[i + 1])
  end
  return boards
end

local function footBelow(top) return vec3(top.x, top.y, site.groundHeight(top) - FOOT_DEPTH) end

local function newTrestle(section)
  local trestle = {
    left = section.left - section.up * BEAM_DROP,
    right = section.right - section.up * BEAM_DROP,
    foot = {},
  }
  for _, side in ipairs(SIDES) do
    trestle.foot[side] = footBelow(trestle[side])
  end
  return trestle
end

local function heightOf(trestle, side) return trestle[side].z - trestle.foot[side].z end

local function addBrace(frame, foot, top, scale)
  mesh.timber(frame, foot + BRACE_BOTTOM, top - BRACE_TOP, BRACE * scale)
end

local function addTrestle(frame, trestle, scale)
  mesh.timber(frame, trestle.left, trestle.right, BEAM * scale)
  for _, side in ipairs(SIDES) do
    mesh.timber(frame, trestle.foot[side], trestle[side], POST * scale)
  end
  if math.min(heightOf(trestle, 'left'), heightOf(trestle, 'right')) > BRACE_FROM then
    addBrace(frame, trestle.foot.left, trestle.right, scale)
    addBrace(frame, trestle.foot.right, trestle.left, scale)
  end
end

local function joinTrestles(frame, near, far, scale)
  for _, side in ipairs(SIDES) do
    mesh.timber(frame, near[side], far[side], BEAM * scale)
    if heightOf(far, side) > BRACE_FROM or heightOf(near, side) > BRACE_FROM then
      addBrace(frame, near.foot[side], far[side], scale)
      addBrace(frame, far.foot[side], near[side], scale)
    end
  end
end

local function buildFrame(sections, scale)
  local frame = mesh.newPart('moviestunts_wood')
  local every = math.floor(STATIONS_PER_TRESTLE * scale + 0.5)
  local previous
  for i = 1, #sections, every do
    local isLast = #sections - i < every
    local trestle = newTrestle(sections[isLast and #sections - 1 or i])
    addTrestle(frame, trestle, scale)
    if previous then joinTrestles(frame, previous, trestle, scale) end
    previous = trestle
  end
  return frame
end

-- Remove bushes a car would hit. In memory only: reloading the level brings them back.
local function clearBushes(shape, runUp)
  local forest = core_forest.getForestObject()
  if not forest then return end
  local data = forest:getData()
  local farthest = (shape.climb + shape.twist) * CLEAR_RAMP_LENGTHS
  for _, item in ipairs(data:getItems()) do
    local p = site.toLocal(item:getPosition())
    local isBeside = p.x > -CLEAR_LEFT and p.x < (shape.clearRight or CLEAR_RIGHT)
    local isAlong = p.y > -runUp - CLEAR_BEFORE_START and p.y < farthest
    if isBeside and isAlong then data:removeItem(item) end
  end
end

local function build(shape)
  math.randomseed(WOOD_SEED)
  local sections, lip = crossSections(shape)
  local deck = buildDeck(sections)
  local boards = buildBoards(sections)
  local frame = buildFrame(sections, shape.timber or 1)
  built.lip = lip
  table.insert(built.meshes, mesh.addToLevel('moviestunts_ramp_deck', deck))
  be:reloadCollision() -- without this, physics ignores the new mesh
  -- Added after the collision bake: collisionType 'None' does not stop these from being solid.
  table.insert(built.meshes, mesh.addToLevel('moviestunts_ramp_boards', boards))
  table.insert(built.meshes, mesh.addToLevel('moviestunts_ramp_frame', frame))
end

function M.remove()
  for _, id in ipairs(built and built.meshes or {}) do
    local object = scenetree.findObjectById(id)
    if object then object:delete() end
  end
  built = nil
end

-- Returns { lip }.
function M.ensure(cfg)
  local key = jsonEncode({ cfg.site, cfg.ramp })
  if built and built.key == key then return built end
  M.remove()
  loadJsonMaterialsFile('/art/moviestunts/main.materials.json')
  clearBushes(cfg.ramp, cfg.runUp)
  built = { meshes = {} }
  build(cfg.ramp)
  built.key = key
  return built
end

return M
