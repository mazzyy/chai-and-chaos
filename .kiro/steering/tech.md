---
inclusion: always
---

# Tech setup (read before running anything)

## Where things are
| What | Path |
|---|---|
| Repo (pipelines, sources, docs) | `/Users/soomro/Desktop/Projects/GTA Pakistan` (no git yet) |
| **Live Unreal project** | `~/UnrealBuild/Jinnistan/Jinnistan.uproject` (internal disk) |
| Old copy – do NOT use | `/Volumes/CrucialSSD/Unreal Projects/Jinnistan` (stale since 27 Nov) |
| Unreal Engine 5.8.4 | `/Volumes/CrucialSSD/Unreal Engine/UE_5.8` (portable SSD must be connected) |
| Blender 5.3 | `/Applications/Blender.app/Contents/MacOS/Blender` |
| Python for tools | `tools/.venv/bin/python` (numpy, shapely, pillow, scipy, pyproj) |
| Packaged game | `~/Desktop/JinnistanGame/Mac/Jinnistan.app` |
| Backups | `/Volumes/CrucialSSD/GTA Pakistan data/backup-2026-12-01/` |
| Level | `/Game/Jinnistan/Maps/L_KarachiCity` (World Partition) |

## Running Unreal headless
- Import / edit / save: `tools/unreal/check/headless.sh <script.py>` (UnrealEditor-Cmd, -nullrhi). Bulk imports must keep
  `r.GenerateMeshDistanceFields=False` (90 min → 4 min).
- Render check without saving: `tools/unreal/check/render.sh <script.py> <name> [shots]` → `build/check/<name>/*.png`.
  `-ExecCmds=py` cannot take a path with spaces; render.sh copies scripts to `/tmp/jinnistan_check`.
- C++ editor module: `"/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Build/BatchFiles/Mac/Build.sh" JinnistanEditor Mac Development -Project="$HOME/UnrealBuild/Jinnistan/Jinnistan.uproject" -WaitMutex`
- Game package (only when the owner asks): `tools/unreal/placement/cook_and_copy.sh` (~15 min). It must keep `-build`,
  or C++ changes never reach the game. It re-signs the app (the SSD adds `._` files that break the signature).
- Frame rate: launch the game with `-JinnPlace="Burns Road" -JinnYaw=-95 -JinnPerf` → `[jinn-perf]` lines in the log
  (`tools/unreal/check/perf.sh`). Kill `UnrealTraceServer` / `CrashReportClient` before measuring.
- Mac has ~10–25 GB free. Watch `df -h /` before cooks; staging goes to the SSD.

## Hard-won gotchas
- Unreal re-import does **not** refresh existing textures: delete the asset folder or use a new file name.
- Materials created headless need `used_with_nanite=True` set by hand, or the packaged game shows the default material.
- Detailed or very wide meshes: `affect_distance_field_lighting=False` (+ simple proxy volumes) or Lumen paints black blotches.
- Nanite on hero meshes: `target_minimum_residency_in_kb` (16384) or shapes look spiky / half loaded.
- Two-sided foliage needs world-space normals (`VertexNormalWS`, tangent_space_normal off) or leaves go black.
- Cloud shadows cost 41 ms/frame on the M4: `r.VolumetricCloud.ShadowMap 0` (set in C++ ApplyQuality).
- Editor capture renders may show half-streamed spiky buildings; confirm in the game before calling it a bug.
- Never run `tools/unreal/export_for_unreal.py main()`: it deletes `build/unreal` incl. the compacted `world.json`.
  Use `tools/unreal/reconvert_colors.py`.
- `tools/map/compact_world.py` must also shift `w['props']` (balconies, ACs, doors).
- Always back up `Content/__ExternalActors__`, `Content/Jinnistan/Maps`, `Source`, `Config` before saving the level.

## Coordinates
world.json metres: east, south. Unreal cm: X = east, Y = south (×100). Places: see `Places[]` in
`~/UnrealBuild/Jinnistan/Source/Jinnistan/JinnistanPlayerController.cpp`.
