# 02. Blender & GLB Technical Specification

This is the binding geometry, UV, naming, material, and performance contract that every circuit `.glb` must satisfy when imported into Unity (`glTFast`).

---

## 1. Coordinate System, Scale & Export Orientation
- **Units & Scale**: `1 unit = 1 metre`. Export at `scale = 1.0`.
- **World Origin**: `(0, 0, 0)` placed near the Start/Finish line or track centre, with **Unity world axes**:
  - `+X = East`
  - `+Y = Up`
  - `+Z = North`
- **Blender -> glTF -> Unity Sign Behavior**:
  - Standard Blender `(X_b, Y_b, Z_b)` exports to glTF as `(X_b, Z_b, -Y_b)`, and Unity's `glTFast` mirrors `X` (`Unity.x = -glTF.x`), so verify in Unity (and in your `Routes/<Circuit>.json`) that the imported track sits at exact Unity world coordinates (`+X` East, `+Y` Up, `+Z` North).
  - Always leave circuit meshes **un-combined by role** (`Road`, `Kerb`, `Barrier`, `Ground`, `Buildings`, `Trees`, `Props` separated) so Unity's runtime combiner (`F1CircuitMeshCombiner`) can assign physics colliders, layers, and per-device culling cleanly.
- **Mesh Readability**: Every mesh in your GLB MUST stay readable (`mesh.isReadable == true` in Unity). Never strip CPU mesh data.

---

## 2. Physics, Safety & Drivability Geometry Rules

| Element | Hard Requirement | Why |
|---|---|---|
| **Asphalt Width & Subdivision** | Typical 10 to 15 m track width; longitudinal segments every 1 to 2 m in curves; **zero triangle edges > 400 m** | Smooth wheel raycasts and avoids runtime collision mesh subdivision |
| **Kerbs** | Vertical rise **`6 mm` to `16 mm` max** (`0.006` to `0.016 m`), smooth beveled profile (`0.0 -> 0.016 -> 0.016 -> 0.0`), clamped on tight apexes so inner edges never fold | High or vertical kerbs launch open-wheel cars into the air |
| **Runoff / Gravel Join** | Join flush to the kerb/road outer edge; **vertical step drops <= 30 mm** | Avoids sharp wheel steps that trigger suspension spikes |
| **Vertical Crests & Compression** | Smooth vertical curves; inner-edge grade in tight corners `<= 10%`; no micro-kinks across segments | Prevents sudden downforce loss or bottoming at 300+ km/h |
| **Physical Barriers** | Solid walls (`1.0 m` concrete or `0.75 m` Armco) at continuous track boundary; zero gaps along outside of corners | Thin walls `< 0.5 m` still collide, but clean extruded barriers are strongly preferred; `F1ImportedCircuitSafetyValidation` checks 0 barrier gaps |
| **Catch Fences** | Visual-only (`ignore` role), typically `3.2` to `4.5 m` tall above the barrier, `MASK` alpha cutout | Must NOT block car chassis raycasts as ground |
| **Footbridges / Gantries** | Clear underside **`>= 6.0 m`** above highest road point directly underneath; piers placed `>= 1.0 m` outside barriers | Ensures camera/T-cam/aero clearances and zero track obstructions |
| **Starting Grid Straight** | At least `152 m` (`19 * 8.0 m`) behind pole with gentle curvature, all 4 wheels of every slot on `Road` surface, `<= 0.5 m` across-car plane height delta | Required for 20-car starting grid validation (`80/80` tyres on road) |
| **No Coplanar Twin Faces** | Never duplicate overlapping polygons (same 3 vertices within `0.5 mm`), including back-to-back doubled cards | `F1CircuitTwinFaces` + `F1FoliageGeometry` check for twin faces and z-fighting; use `doubleSided` material (`Cull Off`) instead of duplicated faces |

---

## 3. Texture & UV Contract

### Mandatory Naming & Placement
Place all external textures (unless embedded for Blender previewing) in a sibling folder `MobileTextures/` next to `<circuit>.glb`, using **exact prefixes**:
- **`srgb_<name>.png`**: Color/albedo textures (imported with sRGB = true).
- **`linear_<name>.png`**: Normal maps (OpenGL `+Y` tangent space), roughness/metallic, or layer masks (imported as Unity `Default` linear texture, NOT Unity `NormalMap`, so glTFast reads raw channels correctly).
- **Resolution Rules**:
  - Standard textures: **max `1024 x 1024`** (`512` to `1024` recommended for barriers/props/walls).
  - Include **`_2k`** in filename ONLY when `2048 x 2048` (e.g. `srgb_mytrack_facade_trim_2k.png`, `srgb_mytrack_props2_crowd_2k.png`). Anything > 1024 px without `_2k` is downscaled to 1024 px on phones.
  - All alpha-tested (`MASK`) textures (foliage, catch fences, crowds, railings) MUST have RGB dilated into transparent border pixels (`tools/core/polish_foliage_bleed_nov27.py`) so mipmapping does not create black halos, and must be listed in `coverage-textures.json`.

### Critical UV Conventions
Remember that glTF stores `v = 0` at the **top** of the image (`Unity.v = 1 - source.v` on import):
- **Main Track Asphalt (`<Pfx>_Asphalt`)**: **MANDATORY continuous lap UV**:
  - `u = 0.0` (left asphalt edge) to `u = 1.0` (right asphalt edge). Painted white edge lines live at `u < 0.012` and `u > 0.988`.
  - `v = distance_along_track_metres / 8.0`.
  - Do NOT rotate UV0 (`angle = 0`) or apply non-identity material tiling on the main asphalt, because Unity's `RoadLayers` system overlays the `256 x 8192` rubber/braking-mark lap map directly onto `u = 0..1`.
- **Kerbs (`<Pfx>_Kerb`)**: `u = 0..1` across kerb width (`u = 0` touches asphalt), `v = distance / 2.0`.
- **Street Asphalt, Grass, Concrete, Gravel, Rock, Roofs**: World planar `u = x / tile_m`, `v = z / tile_m` (`tile_m = 4..10`).
- **Armco / Tyres / Catch Fences**: `u = length / tile_m` (`4.0` armco, `2.4` tyres, `2.5` fence), `v = 0..1` bottom-to-top.
- **Banners (`<Pfx>_Banner`)**: 8 horizontal strips in the `1024x1024` banner atlas (`row k` = `v` in `[k/8, (k+1)/8]`). **Right-hand trackside banners reverse `u`** so sponsor logos read left-to-right when viewed from the car.
- **Facades**: Upright (`v = 1` at ground, `v = 0` at roof).

---

## 4. Material Naming Prefixes, Roles & Substring Traps

Give every material a clean circuit prefix (`<Prefix>_<SurfaceName>`, e.g., `Suzuka_Asphalt`, `Suzuka_ConcreteBarrier`). Unity classifies colliders, PBR shaders, mobile batching layers, shadow casting, and surface physics directly from **Route JSON role lists AND material name keywords**.

### Recommended Material Set & Role Mapping

| Material Name Pattern | Route JSON Role | Physics / Shader / Render Behavior |
|---|---|---|
| `<Pfx>_Asphalt` (optional `<Pfx>_AsphaltB`) | `roadMaterials` | `Road` collider + track limits pass; `ApexRoadSurface` layered asphalt; no shadow casting |
| `<Pfx>_Kerb` | `roadMaterials` | `Road` collider + kerb rumble audio/grip (`0.93` dry, `0.82` wet); `ApexTrackSurface`; no shadow casting |
| `<Pfx>_PitLane` | `groundMaterials` | `Ground` collider; triggers `Outside` track-limits probe if car cuts pit; `ApexRoadSurface` (`nolap`) |
| `<Pfx>_RunOff`, `<Pfx>_StreetAsphalt` | `groundMaterials` | `Ground` collider; runoff (`0.96` grip); **explicitly list in `groundMaterials`** |
| `<Pfx>_Grass`, `<Pfx>_Field` | `groundMaterials` | `Ground` collider (`0.52` grip, `0.05` drag); `MobileGrass` shader; no shadow casting |
| `<Pfx>_Gravel`, `<Pfx>_Concrete`, `<Pfx>_Pavement`, `<Pfx>_Rock` | `groundMaterials` | `Ground` collider (gravel `0.36` grip, `0.35` drag); no shadow casting |
| `<Pfx>_ConcreteBarrier`, `<Pfx>_Armco`, `<Pfx>_Tyres`, `<Pfx>_TunnelWall` | `barrierMaterials` | Solid chassis collision (`Barrier`); `ApexTrackSurface`; casts shadows |
| `<Pfx>_Fence`, `<Pfx>_FencePost`, `<Pfx>_Banner`, `<Pfx>_StartLine` | `ignoreMaterials` | Visual only (`Decoration`, NO collider); fences/banners skip shadow casting |
| `<Pfx>_VegFoliage` (or `<Pfx>_NatureFoliage`), `<Pfx>_VegBark` | `ignoreMaterials` | Visual only (`Decoration`, NO collider); `MobileFoliage` (`Cull Off`) / `MobileBark` |
| `<Pfx>_P2Crowd` (contains `crowd`) | `ignoreMaterials` | Visual only; `MobileCrowd` shader (`Cull Off`); `CircuitCrowds` layer |
| `<Pfx>_Facade*`, `<Pfx>_Bld*`, `<Pfx>_BldGlass`, `<Pfx>_Roof*`, `<Pfx>_PitGarage`, `<Pfx>_P2StandFrame` | `ignoreMaterials` | Visual only (unless a trackside pit/barrier wall also needs collision); `ApexBuilding` shader; `CircuitBuildings` layer |
| `<Pfx>_Sea`, `<Pfx>_PoolWater` | `ignoreMaterials` | `MobileWater` dual-scrolling normal reflection shader; no shadows |
| `<Pfx>_BackdropTerrain`, `<Pfx>_BackdropBuildings` | `ignoreMaterials` | `CircuitBackdrop` layer; no collider, no shadows |

### Critical Substring Traps to Avoid!
1. Never put **`road`** inside a barrier or kerb material name (Unity excludes `road` substrings from shadow casting and can confuse surface probes).
2. Never put **`stone`** inside a tree/foliage material name (`F1CircuitPBRManager` treats `"stone"` as concrete).
3. Always explicitly list `<Pfx>_StreetAsphalt` in `groundMaterials` (because `"street"` contains `"tree"`, which triggers a fallback hard-exclude if left unclassified).
4. Always use `Trees_*` and `Trunks_*` object/node names for tree tiles if you plan to support runtime `PhotoTrees` extraction later.

---

## 5. Spatial Chunking & Mobile Galaxy A36 Performance Budgets

Unity tests mobile rendering against **Android Galaxy A36 (Adreno 710, `Mid` budget tier)**:
- **Total unique triangles**: **700,000 to 950,000 recommended** (1,100,000 hard comfort zone across shipped circuits).
- **Source `.glb` file size**: **40 MB to 65 MB target** (never exceed 75 MB).
- **Distinct materials**: Keep to **50 to 75 materials** total (every extra material multiplies mobile draw calls).
- **Spatial Chunking (for static scene meshes)**: Group or split meshes into grid chunks before exporting rather than making 5,000 tiny unmerged objects OR 1 giant whole-circuit mesh:
  - Props / street furniture: ~`180 m` chunks
  - Trees / foliage & crowds: ~`200 to 220 m` chunks
  - Barriers: ~`260 m` chunks
  - Buildings & landmarks: ~`320 m` chunks
  - Ground / terrain: ~`450 m` chunks
  - Main road asphalt & backdrop: can be few large chunks (`<= 220,000` vertices per chunk; `<= 400 m` max triangle edge).
- **Shadows on Mobile (`Mid` tier)**:
  - Shadow distance is **110 m**, budget **200,000 tris / 120 casters**. Do not enable shadows on tiny trackside bolts/posts, catch fences, banners, distant trees (>35 m bounds), or flat ground.
- **Minimum Vertex Attributes**: Every primitive must include `POSITION`, `NORMAL`, and `TEXCOORD_0`. Foliage, bark, grass, terrain, and crowds also read `COLOR_0` (`UINT8` normalized RGBA).
