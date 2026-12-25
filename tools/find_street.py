"""List straight, level city streets with tall buildings on both sides and open sky above."""

import sys

from bng import lua

NEED = float(sys.argv[1]) if len(sys.argv) > 1 else 140
print(
    lua(
        """
local NEED = %f
local m = map.getMap().nodes
local up = vec3(0, 0, 1)
local found = {}
for a, na in pairs(m) do for b in pairs(na.links) do if m[b] then
  local start = vec3(na.pos)
  local dir = (vec3(m[b].pos) - start):z0()
  if dir:length() > 1 then
    dir:normalize()
    local cur, rad, seen, dz = b, math.min(na.radius, m[b].radius), {[a]=true}, math.abs(m[b].pos.z - na.pos.z)
    while true do
      seen[cur] = true
      local best
      for c in pairs(m[cur].links) do if m[c] and not seen[c] then
        local rel = (vec3(m[c].pos) - start):z0()
        local along = rel:dot(dir)
        if (rel - dir * along):length() < 2.5 and along > (vec3(m[cur].pos) - start):z0():dot(dir) then best = c end
      end end
      if not best then break end
      rad = math.min(rad, m[best].radius)
      dz = math.max(dz, math.abs(m[best].pos.z - start.z))
      cur = best
    end
    local stop = vec3(m[cur].pos)
    local len = (stop - start):z0():dot(dir)
    if len >= NEED and rad >= 3 and dz < len * 0.03 then
      local side = vec3(-dir.y, dir.x, 0)
      local n, both, tall, open = 0, 0, 0, 0
      for s = 0, len, 12 do
        local p = start + (stop - start) * (s / len)
        n = n + 1
        local l15 = castRayStatic(p + up * 15, side, 35) < 35
        local r15 = castRayStatic(p + up * 15, side * -1, 35) < 35
        if l15 and r15 then both = both + 1 end
        if castRayStatic(p + up * 35, side, 40) < 40 then tall = tall + 0.5 end
        if castRayStatic(p + up * 35, side * -1, 40) < 40 then tall = tall + 0.5 end
        if castRayStatic(p + up * 2, up, 30) >= 30 then open = open + 1 end
      end
      found[#found+1] = {score = (both + tall) / n * (open / n) ^ 2 + math.min(len, 300) / 1500, both = both / n, tall = tall / n, open = open / n,
        p = start, h = math.deg(math.atan2(dir.x, dir.y)), len = len, rad = rad, rise = stop.z - start.z, stop = stop}
    end
  end
end end end
table.sort(found, function(x, y) return x.score > y.score end)
local s, shown = #found .. " streets\\n", {}
for _, f in ipairs(found) do
  local dup
  local mid = (f.p + f.stop) * 0.5
  for _, g in ipairs(shown) do if (g - mid):length() < 45 then dup = true end end
  if not dup then
    shown[#shown+1] = mid
    s = s .. string.format("score %%.2f  at %%.1f %%.1f %%.1f  heading %%.1f  length %%.0f  halfwidth %%.1f  rise %%.1f  walls %%.0f%%%%  tall %%.0f%%%%  open sky %%.0f%%%%\\n",
      f.score, f.p.x, f.p.y, f.p.z, f.h, f.len, f.rad, f.rise, f.both * 100, f.tall * 100, f.open * 100)
    if #shown >= 14 then break end
  end
end
return s"""
        % NEED
    )
)
