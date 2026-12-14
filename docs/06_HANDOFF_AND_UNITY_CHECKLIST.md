# 06. Handoff Package & Unity Integration Checklist

Follow Part A before sending a completed track back for integration, and follow Part B inside the **ApexFormula** Unity repository to wire, import, and validate the circuit.

---

## Part A: Track Creator Deliverable Checklist

Deliver a single clean folder `<CircuitName>/` containing:
1. `<circuit>.glb` (readable meshes, `40 to 65 MB` target, `700k to 950k` tris target, `50 to 75` distinct materials, `unity_space` verified so `+X = East`, `+Y = Up`, `+Z = North` in Unity).
2. `MobileTextures/` alongside `<circuit>.glb` with all external PNG textures named strictly `srgb_*.png` or `linear_*.png` (`max 1024 px` unless `_2k`).
3. `coverage_textures.txt` (list of every alpha-`MASK` texture filename and its cutoff, e.g. `srgb_mytrack_veg_foliage.png cutoff=0.5`, crowds, catch fences).
4. `Routes_<Circuit>.json` matching [`docs/04_PIT_LANE_AND_ROUTE_SPEC.md`](04_PIT_LANE_AND_ROUTE_SPEC.md) (forward-direction 8 m `routePoints`, pole `gridPosition`, `gridForward`, `gridHalfWidth`, `turnApexes`, and complete material role lists).
5. Pit data: either `pit_design.json` (pit lane centerline stations + geometry notes so `tools/core/pit_lane_extract_nov05.py` can extract & sweep-verify) OR a pre-verified `Pits_<Circuit>.json`.
6. **Mandatory local QA pass before handoff**:
   ```bash
   python tools/validate_track_glb.py path/to/<circuit>.glb
   ```
   Verify `[PASS]` with zero errors, zero substring-trap warnings, and clean material role classification.

---

## Part B: Unity Engineer Integration Checklist (Inside ApexFormula)

### 1. Place Files into Unity Assets
- Copy `<circuit>.glb` + `MobileTextures/` -> `Assets/Models/Circuits/<Circuit>/`
- Append every alpha-cutout (`MASK`) texture `{ "path": "Assets/Models/Circuits/<Circuit>/MobileTextures/<file>.png", "cutoff": 0.5 }` to `Assets/Models/Circuits/coverage-textures.json`.
- Copy Route JSON -> `Assets/Resources/ApexFormula/Circuits/Routes/<Circuit>.json`.
- Extract / copy Pit JSON -> `Assets/Resources/ApexFormula/Circuits/Pits/<Circuit>.json` (run `tools/core/pit_lane_extract_nov05.py` and verify `crossSlopeWaiver = 0`, `coverage = 1.0`, `obstacleSamples = 0`, `blockedBoxes = 0`).
- Bake `Assets/Resources/ApexFormula/Graphics/RoadLayers/<Circuit>_lap.png` (`256 x 8192` linear RGBA, U Clamp, V Repeat) + kerb/wall/armco/tyre normal & mask PNGs and register entries in:
  - `Assets/Resources/ApexFormula/Graphics/RoadLayers/layers.json`
  - `Assets/Resources/ApexFormula/Graphics/RoadDetail/manifest.json` (at least 1 entry per circuit required by validation)
- *(Optional)* Add PhotoTrees `Assets/Resources/ApexFormula/PhotoTrees/<Circuit>_phototrees.bytes` + `_cards.json`, or leave off `F1PhotoTrees.DefaultCircuits` to render baked GLB `Trees_*` tiles.
- *(Optional)* Add track card image `Assets/Resources/ApexFormula/Lobby/Tracks/<Circuit>.png` (`F1WorksTrackArt.cs` falls back to procedural route outline if omitted).

### 2. Core C# Circuit Wiring
- `Assets/Scripts/Environment/F1Circuit3DLoader.cs`: **Append** `<Circuit>` to the **end** of `F1CircuitType` enum (never reorder existing ordinals!) and add its `LoadCircuit` path case.
- `Assets/Scripts/Environment/F1CircuitRoster.cs`: Add `<Circuit>` to `Kept[]`.
- `Assets/Scripts/Environment/F1ImportedCircuitDefinition.cs`: **CRITICAL**: Extend `IsNewCircuit(F1CircuitType)` upper bound to include `<Circuit>` so forward race direction (`F1RaceDirection`) and `RoleOf` work cleanly.
- `Assets/Scripts/Environment/F1CircuitCollisionRepair.cs`: Add `<Circuit>` to `IsOctober7Import` / `AppliesTo`.
- `Assets/Scripts/F1RuntimeAssets.cs`: Add `GetCircuit` case returning `LoadPrefab("Circuits/<Circuit>")`.
- `Assets/Scripts/Environment/F1CircuitNames.cs`: Add `DisplayName` (`"TRACK: <COUNTRY>"`, zero real venue/brand words) and `Country`.
- `Assets/Scripts/Editor/F1MobileDrivingLab.cs`: Add `PrepareEntry("Circuits/<Circuit>", "Assets/Models/Circuits/<Circuit>/<file>.glb")` and run **`ApexFormula/Mobile/Prepare Runtime Asset Catalog`** to generate `Assets/Resources/ApexFormula/Circuits/<Circuit>.asset`.
- `Assets/Scripts/Editor/F1ImportedContentMenu.cs`: Add Editor menu item for `<Circuit>`.

### 3. Shaders, Atmosphere, Lobby & Economy Wiring
- Material prefix allowlists:
  - `Assets/Scripts/FX/F1CircuitPBRManager.cs` (`CircuitPrefixes`)
  - `Assets/Scripts/Environment/F1ForestEnhancer.cs` (`CreateCutout` `inHouse`)
  - `Assets/Scripts/Environment/F1CrowdEnhancer.cs` (`CreateCutout` `inHouse`)
  - `Assets/Scripts/Environment/F1GrassEnhancer.cs` (`IsSupportedCircuit` + biome tuning)
  - `Assets/Scripts/Environment/F1BuildingEnhancer.cs` (`IsSupportedCircuit`)
  - `Assets/Scripts/Environment/F1WaterSurface.cs` (if track has water meshes)
- Atmosphere & gameplay:
  - `Assets/Scripts/Environment/F1MonzaAtmosphere.cs` (`FarClipFor` `15000 m` + daylight calibration)
  - `Assets/Scripts/Camera/F1BroadcastPostProcess.cs` (`circuitTemp`)
  - `Assets/Scripts/Race/F1DrsZones.cs` (`MaxZones`, default 2)
  - If Night-enabled: `F1WeatherConditions.cs`, `F1WeatherManager.cs`, `F1NightEmissives.cs` (`WindowVenue`), `F1WeatherValidation.cs`
- Lobby & Economy:
  - `Assets/Scripts/Lobby/F1LobbyStrings.cs` (`CircuitCodes` 3-letter code + switch)
  - `Assets/Scripts/Lobby/F1LobbyLayout.cs` (`DriveCircuitCount` +1)
  - `Assets/Scripts/Economy/F1EconomyRules.cs` (`CircuitPrice` or `FreeCircuits`)
  - `Assets/Scripts/Economy/F1EconomyBadges.cs` (`"circuits"` badge target = new kept count)

### 4. Update & Run All Unity Validation Gates
Update the expected kept-circuit counts/lists in:
- `Assets/Scripts/Editor/F1MobileValidation.cs` (`circuits.Length` + `ordinals[]`)
- `Assets/Scripts/Editor/F1LobbyValidation.cs` (`codes[]`, matrix assertion `14 * keptCount * 5 * 3 * 2`, `RouteTurns[]`, `RouteKm[]`, `kept.Length`)
- `Assets/Scripts/Editor/F1PitLaneValidation.cs` (add to `p1` in-house `"mesh"` check)
- `Assets/Scripts/Editor/F1RoadLayerValidation.cs` (`Circuits[]`)

Then run and verify **0 failures** on:
1. **`ApexFormula/Mobile/Run Foundation Checks`** (`F1MobileValidation.RunAll()` -> `Failures: 0`)
2. **`ApexFormula/Validation/Pit Lane Data and Rules`** (`F1PitLaneValidation` -> `0 FAIL`)
3. **`ApexFormula/Validation/Road Layers`** (`F1RoadLayerValidation`)
4. **`ApexFormula/Validation/Inspect Loaded Imported Circuit Safety`** (`F1ImportedCircuitSafetyValidation` in Play Mode -> `15/15` pass: `0` road holes, `0` barrier gaps, `80/80` grid tyres on road, `0` slot overlaps, safety catch floor intact)
5. **`F1LobbyValidation.RunAllTests()`** (`0` failed) & **`F1EconomyValidation`** (`0` failed).
6. **Surface & Route Probe**: verify `0` barrier crossings, `0` vertical steps > 45 mm on racing surface, and `Mobile` quality level 0 (`Mobile_RPAsset`) mobile census meets frame budget.
