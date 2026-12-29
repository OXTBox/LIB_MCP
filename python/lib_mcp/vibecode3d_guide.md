# How to write a Vibecode3D game

A game is one script in xTalk (like HyperTalk). It is NOT JavaScript or Python: `put 5 into sX`, `add 1 to sX`, `if sX > 3 then` ... `end if`,
`"a" & sX` joins texts. No brackets round a command's parts, no `=` to set, no semicolons, no `+=`. Comments start with `--`.

Write the whole script with write_game. Start from this example, which runs, and change it. Take a word of your own in the place of `Turn`.

```
## CARD SCRIPT: "Play.Turn"   TURNING BOX
## One line that says what the game is.
## CONTROLS  click: the next colour
local sBox, sScore, sKeys
constant kFar = 600          -- how far away, in front of the camera

on Game.OnStart              -- once, when the game starts
   Camera.Reset
   Scene.ClearAll
   Particles.Clear
   HUD.Clear
   Collision.ClearRules
   put 0 into sScore
   Mesh.Define "Turn.Box", Mesh.Box(160, 160, 160)
   put Entity.Spawn("Turn.Box", 0, 0, kFar, "cyan") into sBox
   Entity.SetRotationSpeed sBox, 0.011, 0.023, 0
   HUD.Set "Turn.Score", "SCORE 0", 20, 120, 14
end Game.OnStart

on Game.OnUpdate             -- 30 times a second
   put the keysDown into sKeys          -- 65361 left, 65363 right, 65362 up, 65364 down, 32 space
   if 65361 is among the items of sKeys then Entity.SetPosition sBox, -100, 0, kFar
   if 65363 is among the items of sKeys then Entity.SetPosition sBox, 100, 0, kFar
end Game.OnUpdate

on Game.OnClick pX, pY, pButton         -- a mouse click
   add 1 to sScore
   Entity.SetColor sBox, any item of "red,orange,yellow,green,cyan,magenta"
   HUD.Set "Turn.Score", "SCORE" && sScore, 20, 120, 14
   Sound.Play "Pickup"
end Game.OnClick

on Game.OnStop               -- when it is left
   HUD.Remove "Turn.Score"
end Game.OnStop
```

## Rules
- x goes right, **y goes down**, z goes away from you. Things 400 to 1500 away are easy to see.
- Things are drawn as lines. First Mesh.Define a shape, then Entity.Spawn it; Entity.Spawn gives the thing's id: keep it.
- To make a thing turn, call Entity.SetRotationSpeed once, in Game.OnStart. Entity.SetRotation in Game.OnUpdate sets the same angle again and again: it stands still.
- What must last between handlers is a `local` at the top, named s...
- Every handler of your own starts with your word: `on Turn.NextLevel`. Do not use `on openCard`, `answer`, `wait` or `repeat forever`.

## Shapes
Mesh.Box(width, height, depth)   Mesh.Pyramid(sides, radius, height)   Mesh.Prism(sides, radius, height)
Mesh.Sphere(radius, rings, sides)   Mesh.Grid(columns, rows, spacing) is a floor

## Things
Entity.SetPosition id, x, y, z      Entity.SetRotation id, rx, ry, rz      Entity.SetRotationSpeed id, rx, ry, rz
Entity.SetVelocity id, vx, vy, vz   Entity.SetColor id, "red"              Entity.Exists(id) is true or false
Entity.Kill id takes it away        FX.Destroy id breaks it to pieces      FX.Sparks x, y, z, 6, "white"
Sound.Play "Pickup", or "Hit", "Hurt", "Explode", "Win", "Lose", "Warp", "Select"
