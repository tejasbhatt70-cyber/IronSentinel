# Iron Sentinel — Unreal Engine 5.9

Blueprint-only Unreal Engine 5.9 project for Iron Man style flight combat.

The map `/Game/Maps/L_IronSentinel` is built by `Scripts/BuildIronSentinel.py` from the FBX models in `Import/`. The script imports the models and textures, creates the materials, creates the hero pawn and game mode blueprints, and places the city, lights and sky sphere.

## Open and run

- Open `IronSentinel.uproject` in Unreal Engine 5.9, or
- Run `LaunchIronSentinel.bat` (edit the paths inside if Unreal is installed in a different place).

## Screenshots

![Unreal game window](screenshots/unreal-window.png)

The game window: second-person view. The hero is part of the player pawn, stands in front of the camera and faces it. It moves and turns together with the player.

![Unreal game after flying forward](screenshots/unreal-flying.png)

After flying forward down the main road: the city moves past, the hero stays in front of the camera.

## The city

The map is 400 m x 400 m plus a large grass plain around it.

- Roads: 5 north-south and 5 east-west roads, 12 m wide, on an 80 m grid. Each road has a tiled asphalt texture with a dashed yellow centre line and white edge lines.
- Sidewalks: concrete slabs on the office blocks, grass on the house blocks.
- Skyscrapers and offices: 4 towers (62-88 m) in the centre blocks and 16 mid-rise offices (24-44 m) on the side blocks, using the textured CC0 building models.
- Houses: 24 houses on the four corner blocks. Each house has a coloured wall and a gabled roof.
- Cars: about 200 cars and trucks on both lanes of every road, in six paint colours.
- Enemies: 8 battle robots on the main road and 8 drones hovering over the city.

## Combat status

The enemy robots and drones are in the map as targets, but they do not move and cannot be hit yet. Shooting and damage need Blueprint node graphs in the editor (or C++). The Python build script can set blueprint properties and place actors, but it cannot create blueprint node graphs. So this project has no working weapons yet.

## The hero pawn

The hero is part of the player pawn. The blueprint `BP_HeroPawn` is a child of the engine DefaultPawn and uses the hero model as its mesh, placed in front of the camera (360 cm ahead, 80 cm down) and turned to face it. The hero therefore moves and turns together with the player. The blueprint `BP_IronSentinelGameMode` sets the game mode to use `BP_HeroPawn`.

## Rebuild the map

Run the editor with the Python script:

```
UnrealEditor.exe IronSentinel.uproject -ExecutePythonScript="Scripts/BuildIronSentinel.py" -unattended -nosplash
```

On a machine with little video memory, add `-nullrhi`. The build then defers shader compilation, and the game compiles the materials on first load.

## Controls (DefaultPawn flight)

- W / S: forward / back
- A / D: strafe
- Space / C: up / down
- Mouse: look

## Hardware note

Tuned for Intel UHD Graphics: 1280x720, 75% resolution, low shadows, Lumen off.

## Models

Free CC0 FBX models (hero, 5 buildings, 4 vehicles, 4 robots and drones) in `Import/`. The building and hero folders hold their textures. See `public/models/CREDITS.md` in the `IronSentinel-Web` repository for the source list.

The browser (Three.js) version of this game is in the `IronSentinel-Web` repository.
