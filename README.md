# Iron Sentinel — Unreal Engine 5.9

Blueprint-only Unreal Engine 5.9 project for Iron Man style flight combat.

The map `/Game/Maps/L_IronSentinel` is built by `Scripts/BuildIronSentinel.py` from the FBX models in `Import/`. The script imports the models and textures, creates the materials, and places the ground, lake, hills, buildings, hero pawn, lights and sky sphere.

## Open and run

- Open `IronSentinel.uproject` in Unreal Engine 5.9, or
- Run `LaunchIronSentinel.bat` (edit the paths inside if Unreal is installed in a different place).

## Screenshot

![Unreal game window](screenshots/unreal-window.png)

This is the Unreal game window as captured on the last run. The sky sphere and lighting render; the textured hero and buildings were imported, but the in-game view was not fully verified on the test PC (Intel UHD Graphics, 1 GB shared). Shader compilation takes several minutes on that hardware.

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
