# Unreal project (game code)

This folder holds the Unreal Engine 5.8 project files: the C++ game code (`Source/`), the settings (`Config/`) and
`Jinnistan.uproject`. The `Content/` folder (the level and all imported assets, about 8 GB) is too large for GitHub.
It is rebuilt from this repo by the pipeline in `tools/` (see the main README), and the packaged Mac game is linked
from the GitHub Releases page.

| File | What it does |
|---|---|
| `JinnistanPlayerController` | walking and driving, minimap, 3D map with zoom, fast travel, quality settings, frame-rate logging |
| `JinnistanWeather` | time of day, weather presets, rain, fog |
| `JinnistanGrass` | grass around the player at run time |
| `JinnistanCrowd` | street people: walkers, talking groups, shop workers, tea makers |
| `JinnistanHero`, `JinnistanBike`, `JinnistanHeli` | player character and vehicles |
| `JinnistanFrontEnd`, `JinnistanGameMode` | start screen and game rules |
| `JinnistanCrowdData.inc`, `JinnistanLabels.inc` | data written by the Python tools (crowd spots, map labels) |

Build the editor module:

```sh
"<UE_5.8>/Engine/Build/BatchFiles/Mac/Build.sh" JinnistanEditor Mac Development -Project="$PWD/Jinnistan.uproject" -WaitMutex
```

Copy `Source/`, `Config/` and the `.uproject` into a UE 5.8 project folder next to a `Content/` folder built by the
tools. The Android file server token in `Config/DefaultEngine.ini` is left blank on purpose.
