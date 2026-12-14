# 03. Trees, Foliage & Vegetation Guide (Reusable Biome Kits + PhotoTrees)

ApexFormula uses **both** baked 3D tree models inside circuit GLBs **and** a runtime `PhotoTrees` layer on top. This repository gives you ready-to-use trees for both workflows.

---

## 1. Ready-to-Use 3D Biome Tree Kits for Blender (`assets/trees/blender_3d_trees/`)

You do **not** need to extract trees out of huge circuit GLBs or rebuild tree geometry from scratch. Six **self-contained, texture-embedded `.glb` packs** are included in `assets/trees/blender_3d_trees/`, built directly from the game's active 2K/4K photographic foliage & bark textures and multi-LOD species generators:

| Kit File | Biome / Track Match | Exported Nodes | Key Species Included (each with `near`, `mid`, `far` LODs) |
|---|---|---:|---|
| `trees_temperate_silverstone.glb` | British Parkland (Silverstone style) | 36 (12 species x 3 LODs) | `oak`, `ash`, `beech`, `chestnut`, `maple`, `willow`, `birch`, `poplar`, `scots_pine`, `corsican_pine`, `hawthorn`, `blackthorn` |
| `trees_temperate_monza.glb` | Continental European Forest (Monza style) | 42 (14 species x 3 LODs) | `oak`, `plane`, `chestnut`, `ash`, `maple`, `hornbeam`, `lime`, `locust`, `poplar`, `alder`, `scots_pine`, `cedar`, `hazel`, `elder` |
| `trees_hillcountry_austin.glb` | Texas Hill Country / Scrub (Austin style) | 45 (15 species x 3 LODs) | `liveoak`, `postoak`, `cedarelm`, `hackberry`, `pecan`, `cottonwood`, `willow`, `mesquite`, `juniper`, `cypress`, `crape`, `yaupon`, `agarita`, `pear`, `tuft` |
| `trees_mediterranean_monaco.glb` | Riviera Coastal & Palms (Monaco style) | 33 (11 species x 3 LODs) | `phoenix` palm, `washingtonia` fan palm, `plane`, `evergreen`, `olive`, `stone_pine`, `aleppo_pine`, `cypress`, `oleander`, `pittosporum`, `bougainvillea` |
| `trees_mediterranean_baku_singapore.glb` | Warm Coastal / Urban Tropics (Baku & Singapore style) | 30 (10 species x 3 LODs) | `eldar_pine`, `aleppo_pine`, `stone_pine`, `mulberry`, `plane`, `olive`, `cypress`, `washingtonia` palm, `oleander`, `pittosporum` |
| `trees_subtropical_interlagos.glb` | South American Subtropical (Interlagos style) | 27 (9 species x 3 LODs) | `tipuana`, `figueira`, `eucalyptus`, `araucaria`, `jacaranda`, `cypress`, `queen_palm`, `shrub_a`, `shrub_b` |

See `assets/trees/blender_3d_trees/tree_kits_manifest.json` for exact triangle counts per species and LOD.

### How to Use the Tree Kits in Blender
1. Open Blender -> **File -> Import -> glTF 2.0 (.glb/.gltf)** and select the biome kit matching your circuit's climate.
2. Each species is spaced cleanly at `(y = 0)` ground level in three LOD rows:
   - `z = 0 m`: **`*_near`** (~150 to 350 tris: trunk + limbs + outer spray cards, use **0 to 45 m** from track)
   - `z = 18 m`: **`*_mid`** (~28 to 60 tris: 3-plane impostor + outer cluster cards, use **45 to 140 m** from track)
   - `z = 36 m`: **`*_far`** (~4 to 8 tris: lightweight crossed impostor, use **140 to 700 m** from track)
3. Duplicate (`Alt+D` linked instances while positioning) around your circuit:
   - Keep `*_near` trees strictly behind barriers (`>= 2 m` clearance from asphalt) and never inside cockpit sightlines, pit lane, or overhead bridge footprints.
   - Apply random Z-rotation (`0 to 360 deg`) and scale (`0.8x to 1.25x`) so treelines feel organic.
4. Before final `.glb` export, join tree instances into spatial **200 to 220 m grid tiles**:
   - Join foliage cards per cell as `Trees_<cx>_<cz>` using `<Prefix>_VegFoliage` (or `<Prefix>_NatureFoliage`).
   - Join trunks/bark per cell as `Trunks_<cx>_<cz>` using `<Prefix>_VegBark`.
   - Join dense outer treeline strips/hedges as `Trees_*` with the foliage material.
5. Also available in `assets/trees/palms_highdetail/`: high-detail 3D procedural `palm_date.gltf` and `palm_fan.gltf` models + bark/frond PNGs if you want hero close-up palms or want to render custom foliage cards.

---

## 2. How the Runtime `PhotoTrees` System Works (`assets/trees/phototrees_atlases/`)

On all 7 shipped circuits, Unity runs a specialized **PhotoTrees** pass at load (`F1PhotoTrees.cs`):
1. If `<Circuit>_phototrees.bytes` (`APT1` placement data) and `<Circuit>_phototrees_cards.json` exist in Unity `Resources/ApexFormula/PhotoTrees/`, Unity hides the circuit GLB's `Trees_*` and `Trunks_*` tiles and replaces them with ultra-fast crossed photo-card trees, far billboards, kept hedge/treeline ribbons, and projected ground shadow decals from one of **3 shared 4096x4096 atlases** (all included in `assets/trees/phototrees_atlases/`):
   - **`SilverstoneGP_phototrees_atlas.png`**: Temperate Broadleaf/Conifer (`OAK_A`, `OAK_B`, `BEECH`, `ASH`, `BIRCH`, `SCOTS`, `CORSICAN`, `SHRUB_A`, `SHRUB_B` + `hedge`, `hedge_b`, `treeline` ribbons).
   - **`MED_phototrees_atlas.png`**: Mediterranean & Warm Coastal (`OAK_A` plane, `OAK_B` holm oak, `OLIVE`, `STONE_PINE`, `CORSICAN` eldar pine, `SCOTS` aleppo pine, `CYPRESS`, `PALM_DATE`, `PALM_FAN`, `SHRUB_A` oleander, `SHRUB_B` pittosporum).
   - **`TROP_phototrees_atlas.png`**: Subtropical (`tipuana`, `figueira`, `jacaranda`, pale `eucalyptus`, `araucaria`, `cypress`, `queen_palm`, `SHRUB_A`, `SHRUB_B`).
2. **If your new track does NOT ship a custom `PhotoTrees` binary yet**, leaving it out of `F1PhotoTrees.DefaultCircuits` simply keeps your **baked 3D tree tiles** (`Trees_*` / `Trunks_*`) visible in-game and automatically shaded by `MobileFoliage.shader` + `MobileBark.shader`!

---

## 3. Shader, Vertex Color, Normal & Alpha-Mip Rules for Trees

Whether rendered directly from your GLB or used as fallback, Unity's `F1ForestEnhancer` binds your vegetation materials to `MobileFoliage.shader` and `MobileBark.shader` with these strict rules:

1. **Vertex Attributes Required**: Every tree mesh must carry `POSITION`, `NORMAL`, `TEXCOORD_0`, and `COLOR_0`.
2. **Vertex Color `COLOR_0` Semantics (Do NOT break these!)**:
   - **Foliage**: `COLOR_0.rgb` encodes baked canopy ambient occlusion (dark core `~0.35` to bright outer canopy `~0.90 to 1.0`). `MobileFoliage.shader` computes **wind flutter amplitude from RGB luminance** (`dot(color.rgb, (0.299, 0.587, 0.114))`), NOT from `COLOR.a`! All biome tree kits in `blender_3d_trees/` already have calibrated canopy AO + chlorophyll tint baked into `COLOR_0`.
   - **Bark**: `COLOR_0.rgb` encodes root-to-crown vertical AO; dark trunk bases automatically receive subtle moss blending in `MobileBark.shader`.
   - **Color Tint Trap**: Keep foliage green channel `G >= R` in `COLOR_0` and albedo textures so ACES tone mapping + warm Sunlight never turns leaves muddy beige.
3. **Normals (`NORMAL`)**:
   - Foliage cards use blended spherical crown normals biased upward (`N.y >= +0.08`, typically `>= +0.25` to `+0.40`). Avoid sharp flat card normals pointing downward; keep the exported normals from our biome kits intact (`Cull Off`, `AlphaTest` cutoff `0.50` / `0.34`, no duplicated opposite faces).
4. **Foliage Material Hygiene**:
   - Material name must trigger foliage detection: e.g. `<Prefix>_VegFoliage` or `<Prefix>_NatureFoliage`.
   - Material name for trunks must end in `_VegBark` or `_Bark`: e.g. `<Prefix>_VegBark`.
   - **Do NOT attach a `metallicRoughnessTexture` or `UV1` rotation** to foliage materials (`F1ForestEnhancer` bypasses mapped materials that carry metallic-roughness maps).
   - **Alpha Bleed & Coverage Mips**: Any custom foliage texture must have RGB dilated into `alpha = 0` pixels (`tools/core/polish_foliage_bleed_nov27.py`) and be added to `coverage-textures.json` (`cutoff: 0.5`).
