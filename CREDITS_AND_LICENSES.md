# Credits and Licenses

## In-House Ownership (`DezxCorp` / `Zeriotic` / `OctaDezx` / `Accert One`)
All ApexFormula custom tools, shaders, documentation, track geometry builders, sponsor logos (`OctaDezx`, `Zeriotic`, `Dezxcorp`, `Mozzart.tech`, `Accert`), trackside banner atlases, procedural track textures, and procedural 3D tree/palm/prop kits in this repository are original project assets created for ApexFormula. Do not redistribute under third-party branding or attach real-world motorsport trademarks.

## CC0 Public Domain Assets (`Poly Haven`)
Several base photographic tree scans, 2K bark textures, surface PBR scans, and HDRI references used in creating our foliage atlases, bark maps, and road/concrete reference textures originate from **Poly Haven** (`https://polyhaven.com`) under the **CC0 1.0 Universal** license:
- Foliage & bark references: `tree_small_02`, `island_tree_01`, `island_tree_02`, `island_tree_03`, `pine_sapling_small`, `searsia_lucida`, `jacaranda_tree`, `jolcham_oak_bark_01`, `bark_platanus`, `pine_bark`, `trident_maple_bark`, `eucalyptus_bark`.
- Road & surface PBR references: `asphalt_track`, `asphalt_pit_lane`, `concrete_pavement_02`, `concrete_wall_003`, `gravel_stones`, `forrest_ground_01`.

## Map & Elevation Attribution (When Using the Optional GIS Python Pipeline)
If you build tracks from public geographic datasets using the scripts in `tools/core/` and `tools/reference_circuit_singapore/`:
- **OpenStreetMap**: Track centrelines, street footprints, building outlines, coastline, and landuse polygons are sourced from OpenStreetMap (`https://www.openstreetmap.org/copyright`), licensed under **ODbL 1.0**.
- **Elevation (DEM)**: Terrain elevation tiles use AWS Terrain Tiles (Mapzen / Tilezen joerd: SRTM, GMTED2010, ETOPO1) or national open bare-earth datasets where permitted.

## Excluded Third-Party Models
Archived third-party circuit/prop references (including older Sketchfab imports previously evaluated during prototyping) are excluded from this repository. Pit crew FBX files in `assets/props/pit_crew/` are included strictly as **1:1 metric scale/bounding references** for sizing pit boxes and garage aprons; rebuild custom pit crew meshes from scratch before shipping commercial builds if required.
