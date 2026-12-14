# 01. How Existing Tracks Were Built From Scratch

Every one of the **7 playable circuits** currently shipped in ApexFormula (`Monaco`, `Baku`, `Interlagos`, `SilverstoneGP`, `MonzaGP`, `AustinGP`, `SingaporeGP`) was built **100% in-house from scratch** using a deterministic Python + GIS procedural pipeline that writes glTF 2.0 `.glb` binaries directly. All older third-party internet circuit imports were retired and removed from the active build.

Even if you plan to model a new track manually in Blender, understanding the 8 stages below explains every layer, file, and rule your track must produce at the end.

---

## Summary of the 7 Shipped Circuits

| Circuit Enum | UI Display Name | Layout | Primary Method & Special Notes |
|---|---|---|---|
| `Monaco` | `TRACK: MONACO` | 3,315.3 m, 19 turns, CW | OSM street/harbor loop + IGN high-res bare-earth DEM + procedural cliff walls, yachts, grandstands, tunnel cover |
| `Baku` | `TRACK: AZERBAIJAN` | 5,967.8 m, 20 turns, CCW | OSM + Terrarium DEM (`DATUM_LIFT = +27 m`), native 2-pass designed pit lane (`0` runtime wall cuts) |
| `Interlagos` | `TRACK: BRAZIL` | 4,297.9 m, 15 turns, CCW | OSM + Terrarium DEM (`-736 m`), subtropical `TROP` photo trees, karting infield |
| `SilverstoneGP` | `TRACK: GREAT BRITAIN` | 5,888.6 m, 18 turns, CW | OSM + Terrarium DEM (`-100 m`), Wing pit building, Copse/Maggotts stands, temperate `SilverstoneGP` photo trees + ribbons |
| `MonzaGP` | `TRACK: ITALY` | 5,795.8 m, 11 turns, CW | OSM + TINITALY 10 m bare-earth DTM (`-159 m`), banked old oval backdrop, park canopy photo trees + ribbons |
| `AustinGP` | `TRACK: USA` | 5,504.9 m, 20 turns, CCW | OSM + Terrarium DEM (`-136 m`), signature tower + amphitheatre landmarks, trackside TV towers & brake boards |
| `SingaporeGP` | `TRACK: SINGAPORE` | 4,901.1 m, 19 turns, CCW | Newest clean modular Python blueprint (`tools/reference_circuit_singapore/`), Night-enabled street lighting, native pit lane |

---

## The 8-Stage Creation Pipeline

### Stage 0: Coordinate Frame & GIS Data Collection (`*_fetch_*.py`)
1. Origin `(0, 0, 0)` is placed at the real-world start/finish point in a **left-handed Unity metre tangent plane**: `+X = East`, `+Y = Up`, `+Z = North`.
2. Public OpenStreetMap ways/relations (track loop, pit lane, buildings, parks, water, coastline) and elevation grids (AWS Terrain Tiles Terrarium PNGs or bare-earth DTMs) are downloaded locally.

### Stage 1: Clean Centreline, Bare-Earth DEM & Free Corridor (`*_centreline_*.py`, `*_dem_*.py`, `*_corridor_*.py`)
1. The circuit relation is chained into a single closed loop in **actual forward racing direction**, starting at the pole / start line (`s = 0`).
2. DSM elevation data is morphologically opened (`OPEN_RADIUS = 17 m`) and smoothed (`BLUR = 6 m`) to remove false elevation spikes from trees and buildings, producing a 2 m local ground height grid.
3. Corridor clearance rays (`>= 30 m` left/right) are cast at 2 m stations against building footprints, walls, and water so street walls and verges never intersect existing buildings (ignoring elevated bridges `layer >= 1` and tunnels `layer <= -1`).

### Stage 2: 3D Profile, Widths & Vertical Sanitization (`*_track_*.py`, `track_profile_sanitize_nov26.py`)
1. Centreline stations are resampled to `1.0 m` spacing with smooth elevations, curvature `kappa`, track width, kerb masks, barrier offsets, barrier types (`wall` vs `armco`), and gravel/runoff widths.
2. **`track_profile_sanitize_nov26.py`** runs across the closed loop to cap inner-corner crossfall/grade in tight hairpins (`<= 10%`) and smooth high-speed vertical crests where `v^2 / R` would exceed `0.60 * (weight + downforce)`, ensuring cars never get launched airborne over micro-bumps.

### Stage 3: Road, Kerbs, Barriers & Pit Complex (`*_trackgeo_*.py`, `*_pit_*.py`)
1. **Road ribbon**: Longitudinal triangle strip (`ROAD_COLS = 3`) with exact UV mapping (`u = 0..1` full track width, painted edge lines at `u < 0.012` and `u > 0.988`; `v = distance / 8.0`).
2. **Kerbs**: Beveled strips (`6 mm` to `16 mm` max vertical height) clamped geometrically around tight inside corners so triangles never fold over themselves. Assigned to `road` (never `barrier`).
3. **Runoff & Verges**: Joined flush to the kerb/road edge with zero step drops > `30 mm` (`ground` collision role).
4. **Barriers & Fences**: Physical wall meshes (`1.0 m` concrete or `0.75 m` Armco, `barrier` collision role) topped by visual-only `4.5 m` catchfences and dark posts (`ignore` role) plus 8-row trackside sponsor banner quads.
5. **Pit Complex**: Built directly as an `8.2 m` wide flat-crossfall pit lane + nose-to-nose pit wall + attenuator + garages, exporting `pit_design.json` for Pass-1 box placement and then re-built in Pass-2 using the final `Pits/<Circuit>.json` so painted stall boxes and garage doors align 1:1.

### Stage 4: Terrain, Water, Buildings, Landmarks & Props (`*_city_*.py`, `*_buildings_*.py`, `*_landmarks_*.py`, `*_backdrop_*.py`, `*_props_*.py`)
1. **Constrained Delaunay Terrain**: Carves out the track + barrier + pit footprint (zero floating terrain poking through asphalt!), levels the pit apron, and triangulates `480 m` terrain tiles with subtle vertex-color tinting.
2. **Buildings & Landmarks**: Extruded in `320 m` spatial chunks with `1.0 m` ground skirts below sloping terrain (preventing floating bottoms), `>= 6.0 m` clearance under footbridges, and `>= 1.0 m` pier clearance outside barriers.
3. **Backdrop Terrain**: A `13 to 15 km` outer DEM ring stitched seamlessly (`0 m` vertical step) to the near terrain perimeter.
4. **Props & Vegetation**: Places grandstands (verified against the full road + barrier + building footprint), start gantry, marshal posts, lamp posts, brake distance boards, and biome trees LOD-tiered by distance from the track.

### Stage 5: Textures, Materials & Road Layers (`monaco_materials_oct10.py`, `road_layers_nov09.py`)
1. Textures are written as external PNGs under `MobileTextures/` with strict `srgb_` / `linear_` prefixes.
2. `road_layers_nov09.py` bakes a `256 x 8192` lap wear/rubbering texture (`<Circuit>_lap.png`) matched to the continuous `u = 0..1` road UV.
3. Alpha-cutout textures (foliage, crowds, fences) have RGB color dilated into transparent pixels (`polish_foliage_bleed_nov27.py`) and are listed in `coverage-textures.json` for coverage-preserving mipmaps.

### Stage 6: Binary GLB Export & Route JSON (`monaco_gltf_oct10.py`)
1. `monaco_gltf_oct10.GLB` packs all spatial mesh chunks into a single `.glb`, flipping `X` (`unity_space=True`) and fixing triangle winding to match vertex normals so Unity's glTFast importer restores exact left-handed Unity coordinates.
2. Emits `Routes/<Enum>.json` (closed-loop 8 m route points, pole position, `gridForward`, `gridHalfWidth`, material classification lists, and `turnApexes`).

### Stage 7: Pit Lane Extraction & Geometry Audit (`pit_lane_extract_nov05.py`)
1. Reads the exported `.glb` directly, extracts/validates the 2 m-spaced pit path, entry/exit speed-limit lines, 8 or 12 pit stalls, and ground/obstacle probe across every box wheel (`100%` coverage, `<= 4%` cross-slope, `0` obstacles), writing `Pits/<Enum>.json`.

### Stage 8: Unity Registration & Validation Gates
1. Imports the GLB + textures into Unity, adds the enum entry & C# material/weather/lobby/validator hooks, generates the `F1RuntimeAsset`, and passes Edit-Mode Foundation checks, Pit Lane checks, Road Layer checks, and 15/15 Play-Mode Circuit Safety checks.

---

## Which Approach Should You Pick?
- **Blender Modeling (`02_BLENDER_AND_GLB_SPEC.md`)**: Best if you are designing a **fictional original circuit** or sculpting bespoke trackside architecture by hand. You still use our reusable tree kits, props, materials, sponsor logos, and JSON specs so it drops cleanly into Unity.
- **Python GIS Builder (`tools/reference_circuit_singapore/`)**: Best if you are recreating a **real-world circuit** from OpenStreetMap + DEM elevation data and want automated road/kerb/pit/terrain/city generation.
