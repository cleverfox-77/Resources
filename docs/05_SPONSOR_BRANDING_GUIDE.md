# 05. Sponsor Branding Guide & Brand Assets

Every billboard, gantry, bridge sign, pit wall graphic, flag, and trackside LED board in ApexFormula uses **strictly original in-house brands**. Zero real-world F1 teams, sponsors, energy drinks, tyre makers, watches, or championship logos may appear anywhere on a track.

All official logos, color palettes, and banner atlases live in `assets/sponsors/`.

---

## 1. The 5 Official Sponsor Brands & Palettes

Exact RGB and Hex values are stored in `assets/sponsors/brand_palettes.json`.

| Brand | Identity | Primary Colors | Logo Files Included |
|---|---|---|---|
| **OctaDezx** | Deep navy corporate tech | Navy `#071B4F` `[7, 27, 79]`, Royal `#1D4ED8`, Sky Accent `#64A9E4`, Light Ink `#F1F4F7` | `octadezx_mark`, `octadezx_word`, `Logo_OctaDezx.png` |
| **Zeriotic** | High-contrast studio black & signal orange | Ink `#0C0C0E` `[12, 12, 14]`, Accent Orange `#E6773E`, Light Ink `#EEEFEE` | `zeriotic_mark`, `zeriotic_word`, `Logo_Zeriotic.png`, `SteeringZerioticHeader.png` |
| **Dezxcorp** | Heritage gold & dark slate | Gold `#CBA44E` `[203, 164, 78]`, Charcoal `#1F2329`, Cream `#F2EFE8` | `dezxcorp_eagle`, `SponsorDezxcorp.png`, `Logo_Dezxcorp.png` |
| **Mozzart.tech** | Cyber cyan & ember fire | Deep Teal `#0F232B` `[15, 35, 43]`, Cyan `#54B2C0`, Fire Ember `#FF661A`, Light `#EFF5F6` | `mozzart_firesmile`, `SponsorMozzartTech.png` |
| **Accert / Accert One** | Racing crimson & graphite | Racing Red `#C62832` `[198, 40, 50]`, Dark Ink `#231D1A`, Warm Light `#EDE6D3`, Copper Accent `#B65829` | `UI_Logo_AccertOne.png`, `T_WallBranding_AccertOne.png`, `Logo_13.png`, `Logo_Mark.png`, `Logo_Wordmark.png` |

---

## 2. How to Pick the Right Logo File

- **`assets/sponsors/logos/transparent_white/*.png`**: High-resolution RGBA white silhouettes with clean alpha transparency (`octadezx_mark_white.png`, `octadezx_word_white.png`, `zeriotic_mark_white.png`, `zeriotic_word_white.png`, `dezxcorp_eagle_white.png`, `mozzart_firesmile_white.png`). Best for stamping onto dark barriers, black banners, bridges, and illuminated LED boards.
- **`assets/sponsors/logos/transparent_brand_color/*.png`**: High-resolution RGBA brand-colored versions ready to place on cream, white, metallic, or custom-painted boards (`dezxcorp_eagle_gold.png`, `octadezx_mark_navy.png`, `octadezx_word_navy.png`, `zeriotic_mark_ink.png`, `zeriotic_word_ink.png`, `mozzart_firesmile_ember.png`, `mozzart_firesmile_ink.png`).
- **`assets/sponsors/logos/masters_alpha_masks/*.png`**: Original grayscale `L` alpha masks (`0 = transparent`, `255 = opaque`) for custom shader/compositor workflows.
- **`assets/sponsors/logos/in_game_rgba/*.png`**: Exact ready-made lockups (`T_WallBranding_AccertOne.png`, `SponsorDezxcorp.png`, `SponsorMozzartTech.png`, `Logo_OctaDezx.png`, `Logo_Zeriotic.png`, `intro_*`).

---

## 3. Ready-to-Use Trackside Banner Atlases (`assets/sponsors/trackside_banners/`)

You can immediately reuse our shipped `1024 x 1024` trackside banner atlases on `<Prefix>_Banner` meshes:
- **`srgb_standard_banners.png`**: Used across Silverstone, Monaco, Baku, and Singapore (8 horizontal banner strips across all 5 brands).
- **`srgb_austin_banners.png`**: Circuit of the Americas style banner strip atlas.
- **`srgb_monza_banners.png`** & **`srgb_monza_lm_sponsor.png`**: Classic European barrier banners and Monza-style overhead/tower signage.
- **`srgb_interlagos_banners_albedo.png`** & **`srgb_interlagos_sponsors_led.png`**: Barrier banners + dark LED night/broadcast strips.

### Banner UV & Night-Glow Contract
1. **8-Row Atlas Layout**: Each `1024 x 1024` banner atlas stacks `8` full-width `6.0 m x 0.75 m` strips vertically (`row k`: `v` in `[k / 8, (k + 1) / 8]`, image stored upright with `v = 0` at top of atlas).
2. **Cockpit Readability (U-Flip on Right Barriers)**: On trackside banners along the **left** barrier, map `u` from `0 -> 1` in travel direction. On the **right** barrier, reverse `u` (`1 -> 0`) so text and logos read **left-to-right** from the approaching cockpit camera rather than backwards.
3. **Night Glow Trigger**: Naming your banner material `<Prefix>_Banner` (or `<Prefix>_Sponsor`) automatically lets Unity's `F1NightEmissives` illuminate LED trackside boards during Night sessions (`1.6x` emissive glow). Keep banners out of `barrierMaterials` (`ignoreMaterials` only) and `shadowCastingMode = Off`.

---

## 4. Strict Legal, Naming & Clean-Copy Rules

1. **Zero Real Brands**: Never use Pirelli, Aramco, DHL, Rolex, Heineken, AWS, Crypto.com, Ferrari, Mercedes, Red Bull, F1, FIA, or any real sponsor logo or slogan on walls, bridges, kerbs, buildings, or props.
2. **Zero Real Venue/Corner Trademarks in UI**: Every circuit uses a country-only UI title (`TRACK: <COUNTRY>`, e.g., `TRACK: JAPAN`, `TRACK: SPAIN`) and numbered corners (`TURN 1`, `TURN 2`, ... from `turnApexes[]`). Avoid trademarked circuit slogans or real corner names on visible signage inside textures too.
3. **No Em Dashes or En Dashes**: Any ASCII signage, metadata notes, or UI copy should use `-`, `:`, `,`, or `.` cleanly with zero Unicode em/en dashes.
4. **Mix Brands Naturally**: Rotate all 5 brands across straights, braking-zone overhead bridges, DRS boards, and podium backdrops so the track reads like a believable global championship venue.
