"""List straight, level, unobstructed road stretches in the current level (at least 170 m)."""

from bng import lua

print(
    lua("""
local m = map.getMap().nodes
local H = function(p) return core_terrain.getTerrainHeight(p) or 0 end
local found = {}
for a, na in pairs(m) do for b in pairs(na.links) do if m[b] then
  local start = vec3(na.pos)
  local dir = (vec3(m[b].pos) - start):z0()
  if dir:length() > 1 then
    dir:normalize()
    local prev, cur, rad, seen = a, b, math.min(na.radius, m[b].radius), {[a]=true}
    local drv = na.links[b].drivability or 0
    while true do
      seen[cur] = true
      local best
      for c, l in pairs(m[cur].links) do if m[c] and not seen[c] then
        local rel = (vec3(m[c].pos) - start):z0()
        local along = rel:dot(dir)
        local side = (rel - dir * along):length()
        if side < 1.2 and along > (vec3(m[cur].pos) - start):z0():dot(dir) then best = c end
      end end
      if not best then break end
      rad = math.min(rad, m[best].radius)
      cur = best
    end
    local len = (vec3(m[cur].pos) - start):z0():dot(dir)
    if len >= 170 and rad >= 2.5 then
      local bestDev, bestS
      for s = 0, len - 165, 10 do
        local p0, p1 = start + dir * s, start + dir * (s + 165)
        local h0, h1, dev, bad = H(p0), H(p1), 0, 0
        local side = vec3(-dir.y, dir.x, 0)
        for t = 0, 165, 3 do
          for _, w in ipairs({-3, 0, 3}) do
            local p = p0 + dir * t + side * w
            local h = H(p)
            dev = math.max(dev, math.abs(h - (h0 + (h1 - h0) * t / 165)))
            if castRayStatic(vec3(p.x, p.y, h + 8), vec3(0, 0, -1), 9) < 7.6 then bad = bad + 1 end
          end
        end
        dev = dev + math.abs(h1 - h0) * 0.5 + bad * 0.3
        if not bestDev or dev < bestDev then bestDev, bestS = dev, s end
      end
      local p = start + dir * bestS
      found[#found+1] = {dev = bestDev, x = p.x, y = p.y, z = H(p), h = math.deg(math.atan2(dir.x, dir.y)), len = len, rad = rad, drv = drv,
        rise = H(p + dir * 165) - H(p)}
    end
  end
end end end
table.sort(found, function(a, b) return a.dev < b.dev end)
local s = #found .. " stretches\\n"
for i = 1, math.min(24, #found) do local f = found[i]
  s = s .. string.format("score %.2f at %.1f %.1f %.1f heading %.1f length %.0f halfwidth %.1f drivability %.2f rise %.1f\\n", f.dev, f.x, f.y, f.z, f.h, f.len, f.rad, f.drv, f.rise) end
return s""")
)
