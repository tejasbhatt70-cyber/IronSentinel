# Iron Sentinel — Unreal Engine 5.9

Blueprint-only Unreal Engine 5.9 project for Iron Man style flight combat.

The map `/Game/Maps/L_IronSentinel` is built by `Scripts/BuildIronSentinel.py` from the FBX models in `Import/`. The script imports the models and textures, creates the materials, creates the hero pawn and game mode blueprints, and places the ground, lake, hills, buildings, lights and sky sphere.

## Open and run

- Open `IronSentinel.uproject` in Unreal Engine 5.9, or
- Run `LaunchIronSentinel.bat` (edit the paths inside if Unreal is installed in a different place).

## Screenshot

![Unreal game window](screenshots/unreal-window.png)

The game window: the textured hero hovers in front of the player camera, with textured skyscrapers, ground and sky behind it. Shader compilation takes a few minutes on the first run on slow hardware (Intel UHD Graphics, 1 GB shared).

The FBX buildings import at about 2 m tall. The build script scales them to 40-90 m high, stands them on the ground and spreads them around the map.

The hero is part of the player pawn. The blueprint `BP_HeroPawn` is a child of the engine DefaultPawn and uses the hero model as its mesh, placed in front of the camera, facing it. The hero therefore moves and turns together with the player. The blueprint `BP_IronSentinelGameMode` sets the game mode to use `BP_HeroPawn`.

## Rebuild the map

Run the editor with the Python script:

```
UnrealEditor.exe IronSentinel.uproject -ExecutePythonScript="Scripts/BuildIronSentinel.py" -unattended -nosplash
```

## Controls (DefaultPawn flight)

- W / S: forward / back
- A / D: strafe
- Space / C: up / down
- Mouse: look

## Hardware note

Tuned for Intel UHD Graphics: 1280x720, 75% resolution, low shadows, Lumen off.

## Models

Free CC0 FBX models (hero + 5 buildings) with their texture folders in `Import/`. See `public/models/CREDITS.md` in the `IronSentinel-Web` repository for the source list.

The browser (Three.js) version of this game is in the `IronSentinel-Web` repository.
