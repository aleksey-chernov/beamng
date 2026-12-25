-- Saves pictures at exact simulated moments. The simulation is slowed so that a step ends on the moment a
-- picture is due, then all but stopped while it is taken: uneven spacing looks like shaking.
local M = {}

local STOPPED = 0.0001 -- time scale while a picture is taken
local CLOSE_ENOUGH = 0.0006 -- seconds
local LONGEST_UPDATE = 0.1
local FIRST_UPDATE_GUESS = 0.03 -- seconds
local OLD_WEIGHT, NEW_WEIGHT = 0.8, 0.2 -- in the running average of update times
local APPROACH = 0.8 -- part of the time left that the next update may use up

-- A flight changes with every extra update, so each stunt keeps the counts it was tuned with:
-- takeOn and resumeOn are numbers of updates after the stop.
function M.new(capture, takeOn, resumeOn)
  return {
    name = capture.name,
    superSampling = capture.superSampling or 1,
    interval = 1 / capture.rate, -- real seconds the game needs to save one picture
    takeOn = takeOn,
    resumeOn = resumeOn,
    lastResume = 0,
    times = {},
  }
end

function M.measureUpdate(pictures, dtReal)
  local previous = pictures.updateTime
  pictures.updateTime = previous and previous * OLD_WEIGHT + math.min(dtReal, LONGEST_UPDATE) * NEW_WEIGHT
    or FIRST_UPDATE_GUESS
end

-- Slow down towards the moment that is timeLeft away, and stop there.
function M.approach(pictures, timeLeft, slowest, fastest)
  if timeLeft <= CLOSE_ENOUGH then
    pictures.stoppedFor = 0
    be:setSimulationTimeScale(STOPPED)
  else
    be:setSimulationTimeScale(clamp(timeLeft / pictures.updateTime * APPROACH, slowest, fastest))
  end
end

local function take(pictures, simTime)
  require('screenshot').createScreenshotTracked({
    filename = string.format('moviestunts/frames/%s_%04d', pictures.name, #pictures.times),
    writeJPG = true,
    superSampling = pictures.superSampling,
  })
  table.insert(pictures.times, simTime)
end

-- Call once per update while stopped. Returns true when the picture is saved and time may run again.
function M.expose(pictures, clock, simTime)
  pictures.stoppedFor = pictures.stoppedFor + 1
  if pictures.stoppedFor == pictures.takeOn then
    take(pictures, simTime)
  elseif pictures.stoppedFor >= pictures.resumeOn and clock - pictures.lastResume >= pictures.interval then
    pictures.lastResume = clock
    pictures.stoppedFor = nil
    return true
  end
  return false
end

return M
