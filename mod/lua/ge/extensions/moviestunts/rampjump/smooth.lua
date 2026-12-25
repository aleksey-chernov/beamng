-- From 0 to 1 with a gentle start and end.
return function(progress)
  local u = clamp(progress, 0, 1)
  return u * u * (3 - 2 * u)
end
