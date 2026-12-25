-- Films one jump as a list of shots, cut together without a break. capture is { name, fps, rate = pictures
-- saved per real second, catchUp, superSampling, shots = { { cam, slow, untilY, untilT, untilV, lasts, skip } } }.
local filmcamera = require('moviestunts/lib/filmcamera')
local pictures = require('moviestunts/lib/pictures')
local site = require('moviestunts/rampjump/site')

local M = {}

local TAKE_ON, RESUME_ON = 2, 4
local SETTLE_UPDATES = 8 -- a new camera needs these before its first picture
local SLOWEST = 0.02
local CAMERA_START = vec3(0, -20, 5)

local function nextShot(run)
  local capture = run.cfg.capture
  run.shotNumber = run.shotNumber + 1
  local cfg = capture.shots[run.shotNumber]
  if not cfg then return false end
  run.shot = { cfg = cfg, startT = run.t, settling = SETTLE_UPDATES }
  table.insert(run.cuts, { frame = #run.pictures.times, t = run.t })
  if not cfg.skip then
    if cfg.cam.view then
      core_camera.exitCinematicCamera()
      core_camera.setByName(0, cfg.cam.view, false)
    else
      filmcamera.switchTo(site.toWorld(CAMERA_START))
    end
  end
  be:setSimulationTimeScale(capture.rate * (cfg.slow or 1) / capture.fps)
  return true
end

local function isOver(run)
  local cfg, now = run.shot.cfg, run.samples[#run.samples]
  return (cfg.untilY and now.y > cfg.untilY)
    or (cfg.untilT and run.t > cfg.untilT)
    or (cfg.lasts and run.t - run.shot.startT > cfg.lasts)
    or (cfg.untilV and now.vy > cfg.untilV)
end

local function takePictures(run, dtReal)
  local capture, shot = run.cfg.capture, run.shot
  local slow = shot.cfg.slow or 1
  local fastest = capture.rate * capture.catchUp * slow / capture.fps -- makes up for the stops
  pictures.measureUpdate(run.pictures, dtReal)
  if shot.cfg.skip then
    be:setSimulationTimeScale(fastest)
  elseif shot.settling > 0 then
    shot.settling = shot.settling - 1
    run.nextPictureT = run.t
  elseif not run.pictures.stoppedFor then
    pictures.approach(run.pictures, run.nextPictureT - run.t, SLOWEST, fastest)
  elseif pictures.expose(run.pictures, run.clock, run.t) then
    run.nextPictureT = run.nextPictureT + slow / capture.fps
    be:setSimulationTimeScale(fastest)
  end
end

function M.usesSteeringWheel(capture)
  for _, shot in ipairs(capture.shots) do
    if shot.cam and shot.cam.wheelMount then return true end
  end
  return false
end

function M.start(run)
  run.pictures = pictures.new(run.cfg.capture, TAKE_ON, RESUME_ON)
  run.shotNumber = 0
  nextShot(run)
end

-- Returns false after the last shot.
function M.update(run, dtReal)
  if isOver(run) and not nextShot(run) then return false end
  takePictures(run, dtReal)
  return true
end

return M
