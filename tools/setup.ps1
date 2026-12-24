# Links the repo's mod folder into BeamNG's user folder, so edits are live in the game.
$mods = Join-Path $env:LOCALAPPDATA 'BeamNG\BeamNG.drive\current\mods\unpacked'
$link = Join-Path $mods 'movie_stunts'
$target = (Resolve-Path (Join-Path $PSScriptRoot '..\mod')).Path
New-Item -ItemType Directory -Force $mods | Out-Null
if (Test-Path $link) { "Already linked: $link" } else { New-Item -ItemType Junction -Path $link -Target $target | Out-Null; "Linked $link -> $target" }
