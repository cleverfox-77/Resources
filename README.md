# ApexFormula Track Creation Resources & Brand Kit

Complete documentation, technical specifications, reusable 3D biome tree kits, props, road/barrier textures, shaders, and official sponsor branding assets for building new circuits for **ApexFormula** (`Accert One`).

## Choose Your Workflow

### Option A: Authoring a Track in Blender (Recommended for 3D Track Artists)
1. Read [`docs/02_BLENDER_AND_GLB_SPEC.md`](docs/02_BLENDER_AND_GLB_SPEC.md) for scale (`1 unit = 1 m`), coordinate conventions (`+X` East, `+Z` North, `Y` up), material naming prefixes, road UVs (`u = 0..1` width, `v = distance / 8`), kerb height limits (`<= 16 mm`), bridge clearances (`>= 6.0 m`), and mobile performance budgets (Galaxy A36 / Adreno 710 Mid profile).
2. Read [`docs/03_TREES_AND_VEGETATION_GUIDE.md`](docs/03_TREES_AND_VEGETATION_GUIDE.md) and append reusable trees from the self-contained biome `.glb` kits in [`assets/trees/blender_3d_trees/`](assets/trees/blender_3d_trees/).
3. Dress your circuit with reusable grandstands, start gantry, TV towers, brake boards, and yachts from [`assets/props/`](assets/props/), and textures from [`assets/track_materials/`](assets/track_materials/).
4. Stamp official sponsor banners, bridges, and buildings using [`docs/05_SPONSOR_BRANDING_GUIDE.md`](docs/05_SPONSOR_BRANDING_GUIDE.md) and [`assets/sponsors/`](assets/sponsors/). Zero real-world brands or F1/FIA marks are permitted.
5. Author or generate the racing centreline, 20-car starting grid, and pit lane metadata per [`docs/04_PIT_LANE_AND_ROUTE_SPEC.md`](docs/04_PIT_LANE_AND_ROUTE_SPEC.md).
6. Run `python tools/validate_track_glb.py path/to/your_track.glb` and prepare the handoff package listed in [`docs/06_HANDOFF_AND_UNITY_CHECKLIST.md`](docs/06_HANDOFF_AND_UNITY_CHECKLIST.md).

### Option B: Procedural Python + GIS Track Pipeline (How Existing Tracks Were Built)
All 7 shipped circuits (`Monaco`, `Baku`, `Interlagos`, `SilverstoneGP`, `MonzaGP`, `AustinGP`, `SingaporeGP`) were generated from public OpenStreetMap + bare-earth/Terrarium elevation data using pure Python scripts exporting directly to glTF 2.0 `.glb` + `Routes/*.json` + `Pits/*.json`.
- Read [`docs/01_HOW_WE_BUILT_TRACKS_FROM_SCRATCH.md`](docs/01_HOW_WE_BUILT_TRACKS_FROM_SCRATCH.md) for all 8 stages.
- Inspect the core modules in [`tools/core/`](tools/core/) and our newest full reference circuit builder in [`tools/reference_circuit_singapore/`](tools/reference_circuit_singapore/).

---

## Repository Map

| Folder | What Is Inside |
|---|---|
| [`docs/`](docs/) | Six step-by-step guides covering the from-scratch pipeline, Blender/GLB contracts, trees/foliage, pit lane/routes, sponsor branding, and Unity handoff |
| [`assets/sponsors/`](assets/sponsors/) | Canonical brand palettes (`brand_palettes.json`), master alpha masks, transparent white & brand-colored RGBA logos (`OctaDezx`, `Zeriotic`, `Dezxcorp`, `Mozzart.tech`, `Accert / Accert One`), and trackside banner atlases |
| [`assets/trees/blender_3d_trees/`](assets/trees/blender_3d_trees/) | Six self-contained `.glb` biome tree kits (Silverstone, Monza, Austin, Monaco, Baku/Singapore, Interlagos) with embedded foliage/bark textures and near/mid/far LODs |
| [`assets/trees/palms_highdetail/`](assets/trees/palms_highdetail/) | High-detail 3D procedural Date Palm & Fan Palm `.gltf` models and frond textures |
| [`assets/trees/phototrees_atlases/`](assets/trees/phototrees_atlases/) | Active runtime 4096x4096 `PhotoTrees` biome atlases (`SilverstoneGP`, `MED`, `TROP`), ground shadow blob, and card manifests |
| [`assets/track_materials/`](assets/track_materials/) | Reusable asphalt, road micro/mid/grime, kerbs, barriers, fences, grass, water, crowd, facade, and pit-lane textures |
| [`assets/props/`](assets/props/) | Self-contained `.glb` prop packs (`grandstand_36.glb`, `start_gantry.glb`, `trackside_furniture.glb`, `yacht_variants.glb`) + pit crew FBX scale references |
| [`assets/shaders_reference/`](assets/shaders_reference/) | Production URP shaders & HLSL includes used by Unity at runtime |
| [`schemas_and_examples/`](schemas_and_examples/) | Real working JSONs from `SingaporeGP` and `AustinGP` (route, pit lane, pit design, road layers, road detail, coverage mips) |
| [`tools/`](tools/) | Standalone `validate_track_glb.py`, core Python geometry/GLB/pit/sanitizer modules, and the full Singapore circuit reference builder |

---

## Non-Negotiable Rules at a Glance

1. **Scale & Origin**: `1 unit = 1 m`. World origin `(0, 0, 0)` sits at the start/finish anchor with `+X = East`, `+Y = Up`, `+Z = North`.
2. **Texture Naming**: Every texture shipped alongside a track `.glb` must live in `MobileTextures/` named `srgb_<name>.png` (color) or `linear_<name>.png` (normal maps in OpenGL `+Y` format, roughness, masks). Textures >1024 px must include `_2k` (max 2048 px on standard maps).
3. **Material Separation**: Never combine road asphalt, kerbs, runoff/grass, barriers, and decorative buildings/trees into the same material. Keep distinct material count around 50 to 75 and total unique triangles between 700k and 950k (<= 1.1M max, GLB <= 65 MB).
4. **No Twin Faces**: Never export duplicate coplanar back-to-back triangles on asphalt, decals, signage, or foliage cards. Alpha cutouts use single-sided cards rendered with `Cull Off`.
5. **Authentic Safety & Kerb Geometry**: Kerb height `<= 16 mm` with smooth beveled edges; overhead bridges `>= 6.0 m` above asphalt; flat or `<= 4%` cross-slope pit lane (`crossSlopeWaiver = 0`).
6. **100% Original Branding**: Use only `OctaDezx`, `Zeriotic`, `Dezxcorp`, `Mozzart.tech`, and `Accert` / `Accert One`. Never include real-world sponsors, Championship trademarks, or real circuit/corner names in artwork or metadata.
