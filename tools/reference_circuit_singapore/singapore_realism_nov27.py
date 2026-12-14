"""Marina Bay (Singapore) realism pass (November 27 2026): trackside textures, CC0 2K tropical turf, owner banner
atlas, asphalt, kerbs, floodlight poles, footbridges, video screens, marshal cabins, TV towers and brake boards.

Strictly uses the 5 owner sponsors via Documentation/SponsorArt/masters/*.png ONLY (zero real brands).
Material keys keep the shared 'Monaco_*' contract (renamed 'Singapore_*' by singapore_build_nov27.py).
"""
from __future__ import annotations

import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_realism_nov04 as sr  # noqa: E402
import all_circuits_grass_nov25 as gr  # noqa: E402
from singapore_geo_nov27 import BUILD  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEX = BUILD / 'textures'
MONACO_TEX = ROOT / 'SourceData' / 'Monaco' / 'build' / 'textures'
BAKU_TEX = ROOT / 'SourceData' / 'Baku' / 'build' / 'textures'

KIT = 'Monaco_StreetKit'
MARKS = 'Monaco_RoadMarks'
SIDEWALK_MAT = 'Monaco_Sidewalk'

# Equatorial Singapore material specs
ASPHALT = dict(
    seed=6101, tone=(70, 72, 75), width_m=13.0, agg=0.08, chips=0.28, rubber=0.22, dust=0.09,
    dust_col=(110, 112, 108), joints=[0.28, 0.50, 0.72], joint_dark=0.66,
    ghost=[(0.28, 3.0, 5.0, 0.14, 0.15), (0.50, 3.0, 5.0, 0.14, 0.12), (0.72, 3.0, 5.0, 0.14, 0.15)],
    line_col=(228, 228, 224), line_wear=0.38, warm=0.01, photo='clean_asphalt', photo_m=2.0,
    photo_sat=0.38, photo_contrast=1.12,
)
KERB = dict(
    seed=6121, red=(176, 46, 42), white=(216, 216, 210), concrete=(132, 132, 128),
    rubber=0.48, chips=0.85, dust_col=(128, 128, 122),
)
PH_PAVEMENT = dict(seed=6135, asset='granite_tile_03', reps=2, tile=3.6, tone=(114, 114, 112), sat=0.50,
                   grime=0.34, stain=0.28, gum=0.7, dust=0.20, dust_col=(110, 110, 106), normal=1.0)
PH_SIDEWALK = dict(seed=6145, asset='concrete_tiles_02', reps=2, tile=3.65, tone=(104, 104, 102), sat=0.42,
                   grime=0.36, stain=0.30, gum=0.6, dust=0.18, dust_col=(106, 106, 102), normal=1.0)
PH_CONCRETE = dict(seed=6155, asset='concrete_wall_008', reps=2, tile=5.42, tone=(152, 150, 144), sat=0.50,
                   grime=0.28, stain=0.25, dust=0.22, normal=1.0)
PH_ROCK = dict(seed=6165, asset='old_sandstone_02', reps=2, tile=3.06, tone=(134, 128, 116), sat=0.60,
               grime=0.32, stain=0.25, dust=0.24, dust_col=(130, 126, 116), normal=1.0)
WALL = dict(seed=6171, colours=[(182, 48, 44), (212, 212, 206)], block=2.0, concrete=(148, 148, 144),
            dust_col=(126, 126, 120))
FOAM = dict(seed=6181, colour_a=(36, 78, 146), colour_b=(208, 208, 204))
MARKS_SPEC = dict(seed=6191, rubber=(22, 22, 22), seal=(20, 20, 21), patch_tone=(66, 67, 68),
                  dust=(142, 142, 134), metal=(74, 74, 72), zebra_dark=0.22, skid_alpha=0.62)

KIT_CELLS = {
    'cladding': dict(cell=(0, 0), colour=(216, 218, 220), grime=0.28),
    'cladding_grey': dict(cell=(1, 0), colour=(128, 132, 138), grime=0.30),
    'steel': dict(cell=(2, 0), colour=(132, 136, 142), grime=0.28),
    'dark': dict(cell=(3, 0), colour=(28, 30, 34), grime=0.10),
    'hazard': dict(cell=(4, 0), kind='stripes', colour=(212, 172, 42), colour_b=(28, 28, 30), n=4, grime=0.22),
    'stripe': dict(cell=(5, 0), colour=(218, 72, 24), grime=0.20),
    'lamp': dict(cell=(6, 0), colour=(92, 96, 102), grime=0.18),
    'led': dict(cell=(7, 0), colour=(236, 240, 244), grime=0.0),
    'cabin': dict(cell=(0, 1), span=(2, 1), kind='panel', colour=(220, 222, 224), window=(38, 52, 68), grime=0.32),
    'board150': dict(cell=(2, 1), kind='board', text='150', colour=(28, 28, 30), ink=(236, 236, 230), border=(218, 86, 24)),
    'board100': dict(cell=(3, 1), kind='board', text='100', colour=(28, 28, 30), ink=(236, 236, 230), border=(218, 86, 24)),
    'board50': dict(cell=(4, 1), kind='board', text='50', colour=(28, 28, 30), ink=(236, 236, 230), border=(218, 86, 24)),
    'grate': dict(cell=(5, 1), kind='grate', colour=(116, 118, 120)),
    'screen': dict(cell=(6, 1), span=(2, 1), kind='screen'),
    'louvre': dict(cell=(0, 2), kind='louvre', colour=(176, 178, 180)),
    'concrete': dict(cell=(1, 2), colour=(148, 148, 144), grime=0.35),
}

PHOTOS = all(sr.photo_path(a) is not None for a in ('clean_asphalt', 'granite_tile_03', 'concrete_tiles_02',
                                                     'concrete_wall_008', 'old_sandstone_02'))


def _copy_atomic(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def _asphalt_normal():
    tile = sr.photo_tile(ASPHALT['photo'], 1024, 1024, ASPHALT['width_m'] / 2.0, 4, kind='normal')
    n = tile / 127.5 - 1.0
    n[..., :2] *= 0.92
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    return np.clip(np.round((n * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)


def _paint_tropical_grass(force=False):
    g_dst = TEX / 'srgb_singapore_grass.png'
    n_dst = TEX / 'linear_singapore_grass_normal.png'
    if not force and g_dst.exists() and n_dst.exists():
        return
    N = 2048
    silv_src = gr.SRC_SILV_BAK if gr.SRC_SILV_BAK.exists() else gr.SRC_SILV_CUR
    sub_m = gr.match_lum(gr.load_seam_lin(gr.SRC_GRASS, N, 240.0), 0.22)
    silv_m = gr.match_lum(gr.load_seam_lin(silv_src, N, 220.0), 0.22)
    flor_m = gr.match_lum(gr.load_seam_lin(gr.SRC_FOREST_FLOOR, N, 240.0), 0.22)
    moss_m = gr.match_lum(gr.load_seam_lin(gr.SRC_MOSS, N, 220.0), 0.22)
    moss_n = gr.load_moss_normal_1k()
    sub_l = gr.lum_lin(sub_m)
    crevice = np.clip((0.23 - sub_l) / 0.14, 0.0, 1.0)
    wf = np.clip(0.11 + 0.08 * crevice, 0.05, 0.35)
    ws = np.clip(0.50 - 0.04 * crevice, 0.15, 0.75)
    wm = np.full_like(wf, 0.19)
    wv = np.full_like(wf, 0.20)
    tot = wf + ws + wm + wv
    mix = (sub_m * ws[..., None] + silv_m * wv[..., None] + moss_m * wm[..., None] + flor_m * wf[..., None]) / tot[..., None]
    # Natural equatorial Padang green (restrained AC/iRacing range, never neon)
    alb_u8 = gr.calibrate_albedo(mix, (68.0, 86.0, 49.0), power=1.10, cap=0.44)
    gr.check_border_seam(alb_u8, 'srgb_singapore_grass.png')
    gr.save_atomic_png(alb_u8, g_dst)
    nrm_u8 = gr.build_normal_from_albedo(alb_u8, moss_n)
    gr.save_atomic_png(nrm_u8, n_dst)


def _paint_street_asphalt(N=1024):
    """CC0 clean_asphalt re-toned to darker Singapore avenue tarmac and conditioned by road_layers_nov09.soft_asphalt."""
    import road_layers_nov09 as rl
    import common_nov09 as C
    if PHOTOS:
        ph = sr.photo_tile('clean_asphalt', N, N, 6.0 / 2.0, 3, kind='diff')
        img = sr.retone(ph, (74, 75, 78), sat=0.32, contrast=1.02)
        base_u8 = sr.to_srgb8(img)
    else:
        base_u8 = np.full((N, N, 3), 75, dtype=np.uint8)
    tmp = TEX / '_tmp_street_base.png'
    sr.save_png(tmp, base_u8)
    try:
        lin_soft = rl.soft_asphalt(tmp, seed=6199, sat_limit=0.06, contrast=0.92)
        return np.clip(C.lin2srgb(lin_soft) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    finally:
        if tmp.exists():
            tmp.unlink()


def _clean_roadmarks(arr):
    """Strip low-res skid strips and hard rectangular patch borders so RoadLayered_HQ_Lap owns skids & tonal patches."""
    rgb = arr[..., :3].astype(np.float32)
    a = arr[..., 3].astype(np.float32) / 255.0
    H, W = a.shape
    S = H // 16
    a[:4 * S] = 0.0
    a[4 * S:8 * S] *= 0.60
    for x0, x1 in ((0, W // 4), (W // 4, W // 2), (W // 2, 3 * W // 4)):
        y0, y1 = H // 2, 3 * H // 4
        ch, cw = y1 - y0, x1 - x0
        yy = (np.arange(ch) + 0.5) / ch
        xx = (np.arange(cw) + 0.5) / cw
        rim = np.minimum.outer(np.minimum(yy, 1.0 - yy), np.minimum(xx, 1.0 - xx)).astype(np.float32)
        inner = rim > 0.14
        if inner.any():
            base_col = rgb[y0:y1, x0:x1][inner].mean(0)
            rgb[y0:y1, x0:x1] = base_col[None, None, :]
        t = np.clip((rim - 0.06) / 0.20, 0.0, 1.0)
        fade = t * t * (3.0 - 2.0 * t)
        a[y0:y1, x0:x1] *= 0.55 * fade
    out = arr.copy()
    out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    return out


def paint_street_paint(N=1024, seed=6241):
    """RGBA atlas for authentic Singapore boulevard lane lines, kerbside yellow lines, street arrows & escape chevrons."""
    rng = np.random.default_rng(seed)
    rgb = np.zeros((N, N, 3), np.float64)
    a = np.zeros((N, N), np.float64)
    wear = np.clip(0.74 + 0.34 * sr.noise(N, N, seed + 1, beta=1.2, size=(4.0, 4.0), hi=14), 0.30, 1.0)
    speck = sr.smoothstep(0.9, 2.2, sr.white(N, N, seed + 2, 1.0))

    # Row 0 (u 0..1, v 0..0.25): dashed white boulevard lane divider
    R0 = N // 4
    yy, xx = np.mgrid[0:R0, 0:N].astype(float) + 0.5
    u = xx / N
    dash = ((u * 2.0) % 1.0) < 0.44
    band_y = sr.smoothstep(0.24 * R0, 0.28 * R0, yy) * (1.0 - sr.smoothstep(0.72 * R0, 0.76 * R0, yy))
    m0 = dash * band_y * wear[:R0, :] * (1.0 - 0.25 * speck[:R0, :])
    rgb[:R0, :] = sr.lin((220, 220, 214))
    a[:R0, :] = np.clip(m0 * 0.78, 0.0, 1.0)

    # Row 1 (u 0..1, v 0.25..0.50): muted Singapore yellow kerbside single line
    R1 = N // 2
    yy1 = (np.mgrid[0:R0, 0:N][0].astype(float) + 0.5)
    band1 = sr.smoothstep(0.32 * R0, 0.36 * R0, yy1) * (1.0 - sr.smoothstep(0.64 * R0, 0.68 * R0, yy1))
    m1 = band1 * wear[R0:R1, :] * (1.0 - 0.22 * speck[R0:R1, :])
    rgb[R0:R1, :] = sr.lin((198, 162, 58))
    a[R0:R1, :] = np.clip(m1 * 0.76, 0.0, 1.0)

    # Cell (0, 0.5..1.0) [0..N/2, N/2..N]: faded white boulevard straight arrow (pointing along u+)
    Q = N // 2
    ya, xa = np.mgrid[0:Q, 0:Q].astype(float) / Q
    shaft = (np.abs(ya - 0.5) < 0.07) & (xa > 0.10) & (xa < 0.66)
    head = (xa >= 0.56) & (xa <= 0.90) & (np.abs(ya - 0.5) <= (0.90 - xa) * 0.68)
    arr_m = sr.fblur((shaft | head).astype(float), 1.4)
    rgb[Q:, :Q] = sr.lin((218, 218, 212))
    a[Q:, :Q] = np.clip(arr_m * wear[Q:, :Q] * (1.0 - 0.25 * speck[Q:, :Q]) * 0.68, 0.0, 1.0)

    # Cell (0.5..1.0, 0.5..1.0): muted FIA Marina Bay escape-bay diagonal stripe (slate blue & off-white, scuffed)
    yb, xb = np.mgrid[0:Q, 0:Q].astype(float) / Q
    diag = np.mod((xb * 1.4 + yb * 1.4), 1.0)
    blue_m = sr.smoothstep(0.03, 0.06, diag) * (1.0 - sr.smoothstep(0.42, 0.45, diag))
    wht_m = sr.smoothstep(0.53, 0.56, diag) * (1.0 - sr.smoothstep(0.92, 0.95, diag))
    mask_fia = np.clip(blue_m + wht_m, 0.0, 1.0)
    col_fia = np.where((blue_m > wht_m)[..., None], sr.lin((52, 88, 140))[None, None, :], sr.lin((198, 198, 192))[None, None, :])
    scuff = np.clip(0.62 + 0.36 * sr.noise(Q, Q, seed + 5, beta=1.1, size=(2.0, 2.0), hi=12), 0.25, 1.0)
    rgb[Q:, Q:] = col_fia
    a[Q:, Q:] = np.clip(mask_fia * scuff * (1.0 - 0.22 * speck[Q:, Q:]) * 0.64, 0.0, 1.0)

    del rng
    return np.concatenate([sr.to_srgb8(rgb), np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)[..., None]], -1)


def paint_textures(force=False):
    TEX.mkdir(parents=True, exist_ok=True)
    road_dir = str(ROOT / 'SourceData' / 'Content_nov09' / 'road')
    if road_dir not in sys.path:
        sys.path.insert(0, road_dir)
    import road_layers_nov09 as rl
    import common_nov09 as C

    # 1. Owner sponsor banner atlas (generated straight from Documentation/SponsorArt/masters/*.png)
    ban_dst = TEX / 'srgb_singapore_banners.png'
    if force or not ban_dst.exists():
        import monaco_textures_oct10 as mt
        old_out = mt.OUT
        mt.OUT = TEX
        try:
            img = mt.tex_banners()
            sr.save_png(ban_dst, img)
        finally:
            mt.OUT = old_out

    # 2. Tropical turf + normal
    _paint_tropical_grass(force=force)

    # 3. Road, kerbs, walls, decals, kit, glass, boulevard paint
    import baku_realism_nov04 as br
    def _track_asphalt_neutral():
        raw = sr.paint_asphalt(ASPHALT)
        tmp = TEX / '_tmp_track_asphalt.png'
        sr.save_png(tmp, raw)
        try:
            lin_n = rl.neutral_strip(tmp, desat=0.05)
            return np.clip(C.lin2srgb(lin_n) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        finally:
            if tmp.exists():
                tmp.unlink()

    jobs = {
        'srgb_singapore_kerb.png': lambda: sr.paint_kerb(KERB),
        'srgb_singapore_barrier_concrete.png': lambda: sr.paint_wall(WALL),
        'srgb_singapore_tyres.png': lambda: sr.paint_foam_blocks(FOAM),
        'srgb_singapore_roadmarks.png': lambda: _clean_roadmarks(sr.paint_roadmarks(MARKS_SPEC)),
        'srgb_singapore_streetpaint.png': paint_street_paint,
        'srgb_singapore_streetkit.png': lambda: sr.paint_kit(KIT_CELLS, seed=6201),
        'srgb_singapore_tower_glass.png': lambda: br.paint_glass(seed=6211),
        'srgb_singapore_track_asphalt.png': _track_asphalt_neutral,
        'srgb_singapore_street_asphalt.png': _paint_street_asphalt,
    }
    if PHOTOS:
        jobs['linear_singapore_asphalt_n.png'] = _asphalt_normal
        pairs = {
            ('srgb_singapore_pavement.png', 'linear_singapore_pavement_n.png'): lambda: sr.paint_photo_ground(PH_PAVEMENT),
            ('srgb_singapore_sidewalk.png', 'linear_singapore_sidewalk_n.png'): lambda: sr.paint_photo_ground(PH_SIDEWALK),
            ('srgb_singapore_concrete.png', 'linear_singapore_concrete_n.png'): lambda: sr.paint_photo_ground(PH_CONCRETE),
            ('srgb_singapore_rock.png', 'linear_singapore_rock_n.png'): lambda: sr.paint_photo_ground(PH_ROCK),
        }
    else:
        pairs = {}

    done = {}
    for name, fn in jobs.items():
        if force or not (TEX / name).exists():
            arr = fn()
            sr.save_png(TEX / name, arr)
            done[name] = sr.mean_srgb(arr)
    for (a, b), fn in pairs.items():
        if force or not (TEX / a).exists() or not (TEX / b).exists():
            rgb, nrm = fn()
            sr.save_png(TEX / a, rgb)
            if nrm is not None:
                sr.save_png(TEX / b, nrm)
            done[a] = sr.mean_srgb(rgb)

    # 4. Harbour bay water colour
    wat_dst = TEX / 'srgb_singapore_water.png'
    if force or not wat_dst.exists():
        src = MONACO_TEX / 'srgb_monaco_water.png'
        from PIL import Image
        im = np.asarray(Image.open(src).convert('RGB'), np.float32) * np.array([0.85, 0.96, 0.92])[None, None, :]
        sr.save_png(wat_dst, np.clip(im, 0, 255).astype(np.uint8))
    return done


STREET_PAINT = 'Monaco_StreetPaint'
MATERIALS_EXTRA = {
    'Monaco_Asphalt': dict(base='srgb_monaco_track_asphalt.png', normal='linear_monaco_asphalt_n.png', roughness=0.82, role='road'),
    'Monaco_Kerb': dict(base='srgb_monaco_kerb.png', normal=None, roughness=0.62, role='road'),
    'Monaco_Pavement': dict(base='srgb_monaco_pavement.png', normal='linear_monaco_pavement_n.png', roughness=0.82, role='ground', tile=PH_PAVEMENT['tile']),
    SIDEWALK_MAT: dict(base='srgb_monaco_sidewalk.png', normal='linear_monaco_sidewalk_n.png', roughness=0.86, role='ground', tile=PH_SIDEWALK['tile']),
    'Monaco_Concrete': dict(base='srgb_monaco_concrete.png', normal='linear_monaco_concrete_n.png', roughness=0.90, role='ground', tile=PH_CONCRETE['tile']),
    'Monaco_Grass': dict(base='srgb_monaco_grass.png', normal='linear_monaco_grass_normal.png', roughness=0.95, role='ground', tile=6.0),
    'Monaco_Rock': dict(base='srgb_monaco_rock.png', normal='linear_monaco_rock_n.png', roughness=0.90, role='ground', tile=PH_ROCK['tile']),
    'Monaco_ConcreteBarrier': dict(base='srgb_monaco_barrier_concrete.png', roughness=0.85, role='barrier'),
    'Monaco_Tyres': dict(base='srgb_monaco_tyres.png', roughness=0.85, role='barrier'),
    MARKS: dict(base='srgb_monaco_roadmarks.png', roughness=0.75, alpha='BLEND', role='ignore'),
    STREET_PAINT: dict(base='srgb_monaco_streetpaint.png', roughness=0.78, alpha='BLEND', role='ignore'),
    KIT: dict(base='srgb_monaco_streetkit.png', roughness=0.70, metallic=0.12, role='ignore'),
    'Monaco_TowerGlass': dict(base='srgb_monaco_tower_glass.png', metallic=0.45, roughness=0.18, role='ignore'),
    'Monaco_PitBuildingGlass': dict(base='srgb_monaco_tower_glass.png', metallic=0.45, roughness=0.22, role='ignore'),
}

LOOK = dict(
    materials=MATERIALS_EXTRA,
    ground_clamp=dict(sigma=22.0, base=0.25, slope=0.06, far=(60.0, 125.0)),
    sidewalk=dict(material=SIDEWALK_MAT, within=5.0),
    ao=dict(building=3.0, strength=0.30, carve=1.4, carve_strength=0.20),
)


def _vertex_colours(city, V):
    from monaco_realism_nov04 import contact_ao
    return contact_ao(city, V, LOOK['ao'])


LOOK['vertex_colours'] = _vertex_colours

DECALS = dict(seed=6301, seal=0.24, patch=0.18, manhole=0.14, drain=0.20, stain=0.06, gap=(12, 26),
              skids_per_corner=0, exit_skids=0, zebra_gap=(260, 480), corner_kappa=1 / 60.0, min_straight=50)
UPPER_BANNER_Y = 2.3


def place_singapore_street_paint(bucket, track):
    """Add Singapore public boulevard lane markings on wide runoffs + muted FIA chevron paint in escape bays."""
    import singapore_trackgeo_nov27 as tg
    import singapore_pit_nov27 as pitd
    n = track.n
    pit = tg.s_mask(track, [(pitd.ENTRY_REF - 10, pitd.EXIT_REF + 10)])
    tris = 0
    UV_DASH = (0.0, 0.0, 1.0, 0.25)
    UV_YEL = (0.0, 0.25, 1.0, 0.50)
    UV_ARROW = (0.0, 0.50, 0.50, 1.0)
    UV_CHEVRON = (0.50, 0.50, 1.0, 1.0)

    # 1. White dashed public boulevard lane divider & kerbside yellow edge along wide runoffs
    for side in (+1, -1):
        bar = track.barrier_left if side > 0 else track.barrier_right
        kerb = (track.kerb_left if side > 0 else track.kerb_right) * 1.2
        gap = bar - (track.width / 2.0 + kerb)
        wide = (gap >= 2.6) & ~track.bridge & (track.shared_side != side)
        if side == tg.PIT_SIDE:
            wide = wide & ~pit
        for r0, r1 in track.runs(wide):
            if r1 - r0 < 18:
                continue
            lat_mid = float(np.median((track.width[r0:r1] / 2.0 + bar[r0:r1]) * 0.5)) * side
            s_cur = r0 + 4
            while s_cur + 14 < r1 - 4:
                seg_len = min(24.0, (r1 - 4) - s_cur)
                if seg_len >= 8.0:
                    tris += sr.decal_strip(bucket, STREET_PAINT, track, int(s_cur) % n, seg_len, lat_mid, 0.35, UV_DASH, dy=0.018)
                s_cur += 24.0
            # Kerbside yellow edge line 0.55 m inside barrier
            s_cur = r0 + 4
            while s_cur + 10 < r1 - 4:
                i0 = int(s_cur) % n
                lat_y = float(bar[i0] - 0.55) * side
                seg_len = min(20.0, (r1 - 4) - s_cur)
                if seg_len >= 6.0:
                    tris += sr.decal_strip(bucket, STREET_PAINT, track, i0, seg_len, lat_y, 0.28, UV_YEL, dy=0.018)
                s_cur += 20.0

    # 2. Directional street arrows on wide avenue runoffs
    for s_arr in (380, 620, 1150, 1450, 1600, 2250, 3580, 3920, 4420):
        i = int(round(s_arr * track.length2d / 4901.0)) % n
        for side in (+1, -1):
            if track.bridge[i] or (side == tg.PIT_SIDE and pit[i]):
                continue
            bar = track.barrier_left[i] if side > 0 else track.barrier_right[i]
            hw = track.width[i] / 2.0 + 1.2
            if bar - hw >= 3.0:
                lat = side * (hw + 1.55)
                tris += sr.decal_quad(bucket, STREET_PAINT, track, i, lat, 3.8, 1.35, UV_ARROW, rot=0.0, dy=0.019)

    # 3. Muted FIA escape-bay chevron stripes inside wide heavy-braking corner pockets
    scale_s = track.length2d / 4901.0
    for s_c, side, half_span in (
        (285, -1, 32), (815, +1, 24), (1658, -1, 34), (2060, -1, 22),
        (2520, -1, 24), (2903, -1, 26), (3455, +1, 28), (4198, +1, 34), (4552, -1, 24),
    ):
        ic = int(round(s_c * scale_s)) % n
        for s_off in range(-half_span, half_span + 1, 6):
            ii = (ic + s_off) % n
            if track.bridge[ii] or track.shared_side[ii] == side:
                continue
            bar = float(track.barrier_left[ii] if side > 0 else track.barrier_right[ii])
            inner = float(track.width[ii] / 2.0 + 1.4)
            avail = bar - inner
            if avail < 5.5:
                continue
            span_w = avail - 1.8
            lat_c = side * (inner + 0.8 + span_w * 0.5)
            tris += sr.decal_quad(bucket, STREET_PAINT, track, ii, lat_c, 4.2, min(span_w, 5.2), UV_CHEVRON, rot=0.0, dy=0.019)
    return tris


def trackside(track, bucket):
    import singapore_trackgeo_nov27 as tg
    skip = tg.s_mask(track, [(track.length2d - 14, 8)])
    stats = {'decals': sr.place_road_decals(bucket, MARKS, track, DECALS, skip=skip)}
    stats['street_paint_tris'] = place_singapore_street_paint(bucket, track)
    stats['upper_banners'] = upper_banners(track, bucket)
    return stats


def upper_banners(track, bucket):
    from singapore_trackgeo_nov27 import ribbon_vertical, BANNER_LEN, BANNER_ROWS
    import singapore_pit_nov27 as pitd
    import singapore_trackgeo_nov27 as tg
    a = np.abs(sr.gauss1(track.kappa, 4.0))
    straight = (a < 1 / 280.0) & ~track.bridge
    pit_side = tg.s_mask(track, [(pitd.ENTRY_REF, pitd.EXIT_REF)])
    lat_l, exists_l = pitd.left_lateral(track, track.barrier_left)
    wall_at_bar = pitd.pit_wall_mask(track) | (exists_l & (np.abs(lat_l - track.barrier_left) < 1e-6))
    count = placed = 0
    for side in (+1, -1):
        bar = track.barrier_left if side > 0 else track.barrier_right
        ok = straight & (track.shared_side != side)
        for r0, r1 in track.runs(ok):
            if r1 - r0 < 150:
                continue
            idx = np.arange(r0 + 10, r1 - 10) % track.n
            P = np.stack([track.xz[idx, 0] + track.left[idx, 0] * side * bar[idx], track.y[idx],
                          track.xz[idx, 1] + track.left[idx, 1] * side * bar[idx]], -1)
            toward = np.stack([-track.left[idx, 0] * side, np.zeros(len(idx)), -track.left[idx, 1] * side], -1)
            seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, [0, 2]], axis=0), axis=1))])
            k = 4.0
            while k + BANNER_LEN <= seg[-1] - 4:
                if count % 6 >= 2:
                    k += BANNER_LEN + 0.5
                    count += 1
                    continue
                ia = min(len(idx) - 1, int(np.searchsorted(seg, k)))
                ib = min(len(idx) - 1, int(np.searchsorted(seg, k + BANNER_LEN)))
                if side == tg.PIT_SIDE and not (wall_at_bar[idx[ia]] and wall_at_bar[idx[ib]]):
                    k += BANNER_LEN + 0.3
                    count += 1
                    continue
                d = np.concatenate([[k], seg[(seg > k) & (seg < k + BANNER_LEN)], [k + BANNER_LEN]])
                bp = np.stack([np.interp(d, seg, P[:, c]) for c in range(3)], -1)
                bt = np.stack([np.interp(d, seg, toward[:, c]) for c in range(3)], -1)
                bt /= np.maximum(np.linalg.norm(bt, axis=1, keepdims=True), 1e-9)
                r = (2 + count) % BANNER_ROWS
                uu = (d - k) / BANNER_LEN if side > 0 else 1.0 - (d - k) / BANNER_LEN
                ribbon_vertical(bucket, 'Monaco_Banner', bp - bt * 0.21 + [0, UPPER_BANNER_Y, 0], 0.75, bt, uu,
                                (r + 1) / BANNER_ROWS, r / BANNER_ROWS)
                if side == tg.PIT_SIDE and pit_side[idx[ia]]:
                    ribbon_vertical(bucket, 'Monaco_PitBannerBack', bp - bt * 0.23 + [0, UPPER_BANNER_Y, 0], 0.75, -bt,
                                    uu, 1, 0)
                count += 1
                placed += 1
                k += BANNER_LEN + 0.3
    return placed


def U(name):
    c = KIT_CELLS[name]
    return sr.kit_rect(c['cell'], c.get('span', (1, 1)))


def footbridge(bucket, track, i, off_l, off_r, clearance=6.8):
    from singapore_trackgeo_nov27 import ribbon_vertical, BANNER_ROWS
    f = np.array([track.fwd[i, 0], 0, track.fwd[i, 1]])
    L = np.array([track.left[i, 0], 0, track.left[i, 1]])
    c = np.array([track.xz[i, 0], float(track.y[i]), track.xz[i, 1]])
    yaw = math.atan2(f[0], f[2])
    top = clearance + 0.7 + 1.5
    for side, off in ((+1, off_l), (-1, off_r)):
        q = c + L * side * off
        sr.box_uv(bucket, KIT, q - [0, 0.3, 0], (4.0, top + 0.7, 3.8), yaw, U('cladding'), U('cladding_grey'))
        sr.box_uv(bucket, KIT, q + [0, 2.4, 0], (4.04, 0.5, 3.84), yaw, U('stripe'), U('stripe'), faces='sides')
        sr.box_uv(bucket, KIT, q + [0, top - 0.9, 0], (4.04, 0.6, 3.84), yaw, U('louvre'), U('louvre'), faces='sides')
    a = c + L * (off_l - 1.9)
    b = c - L * (off_r - 1.9)
    span = np.linalg.norm(b - a)
    mid = (a + b) * 0.5
    sr.box_uv(bucket, KIT, mid + [0, clearance, 0], (span, 0.7, 3.4), yaw, U('cladding_grey'), U('grate'))
    for sgn in (-1, 1):
        sr.box_uv(bucket, KIT, mid + f * sgn * 1.6 + [0, clearance + 0.7, 0], (span, 1.5, 0.18), yaw,
                  U('cladding'), U('cladding'))
    n = max(1, int(round(span / 6.0)))
    for sgn, nrm in ((-1, -f), (1, f)):
        for j in range(n):
            p = a + (b - a) * j / n
            q = a + (b - a) * (j + 1) / n
            base = np.stack([p, q]) + nrm * 1.72 + [0, clearance + 0.35, 0]
            r = (int(i) + j + (sgn > 0) * 4) % BANNER_ROWS
            uu = np.array([0.0, 1.0]) if sgn < 0 else np.array([1.0, 0.0])
            ribbon_vertical(bucket, 'Monaco_Banner', base, 0.9, np.stack([nrm, nrm]), uu,
                            (r + 1) / BANNER_ROWS, r / BANNER_ROWS)


def lamp_parts(kind='single'):
    """Signature Singapore stadium-truss trackside floodlight pole with angled cantilever arm & bright LED head."""
    from monaco_mesh_oct10 import Bucket
    b = Bucket(tile=None)
    sr.cylinder(b, KIT, (0, 0, 0), (0, 0.6, 0), 0.22, 8, U('lamp'), cap=False)
    sr.cylinder(b, KIT, (0, 0.6, 0), (0, 10.6, 0), 0.12, 8, U('lamp'), r1=0.07)
    arms = (1,) if kind == 'single' else (1, -1)
    for s in arms:
        a = np.array([0, 10.2, 0])
        m = np.array([0, 10.8, s * 1.3])
        e = np.array([0, 11.1, s * 2.4])
        sr.beam(b, KIT, a, m, 0.08, 0.08, U('lamp'))
        sr.beam(b, KIT, m, e, 0.07, 0.07, U('lamp'))
        sr.box_uv(b, KIT, e + [0, -0.14, s * 0.25], (0.65, 0.14, 0.95), 0, U('lamp'))
        sr.quad(b, KIT, e + [-0.28, -0.15, s * 0.65], e + [0.28, -0.15, s * 0.65],
                e + [0.28, -0.15, -s * 0.15], e + [-0.28, -0.15, -s * 0.15], np.array([0, -1.0, 0]), U('led'))
    parts = []
    for _, prts in b.parts():
        for p in prts:
            parts.append(dict(material=p['material'], positions=p['positions'] * [-1, 1, 1],
                              normals=p['normals'] * [-1, 1, 1], uvs=p['uvs'], indices=p['indices']))
    return parts


def place_clutter(glb, materials, city, track):
    import baku_realism_nov04 as br
    from monaco_mesh_oct10 import Bucket
    import singapore_place_nov27 as sp
    import singapore_trackgeo_nov27 as tg
    import singapore_pit_nov27 as pitd
    from monaco_realism_nov04 import grandstand_blocks

    stats = dict(footbridges=0, screens=0, cabins=0, boards=0, towers=0)
    bucket = Bucket()
    free = sr.FreeSpace(city, extra=[sp.pit_footprint(track).buffer(1.0)] + grandstand_blocks(glb))
    n = track.n
    a = np.abs(sr.gauss1(track.kappa, 4.0))
    pit = tg.s_mask(track, [(pitd.ENTRY_REF - 30, pitd.EXIT_REF + 30)])
    WT = tg.WALL_T

    def ground(p2, i):
        return min(float(city.terrain_height(np.array([p2[0]]), np.array([p2[1]]))[0]), float(track.y[i]) + 0.3)

    def yaw_of(v2):
        return math.atan2(v2[0], v2[1])

    # Overhead sponsor footbridges (Republic Blvd, Raffles Blvd, Nicoll Hwy, Raffles Ave)
    cands = []
    for i in range(0, n, 4):
        w = np.arange(i - 30, i + 30) % n
        if a[w].max() > 1 / 350.0 or pit[w].any() or track.bridge[w].any() or (track.shared_side[w] != 0).any():
            continue
        rl, _ = sr.room_behind(track, i, +1)
        rr, _ = sr.room_behind(track, i, -1)
        if rl < 5.2 or rr < 5.2:
            continue
        cands.append((sr.straight_before(track, i), i))
    cands.sort(reverse=True)
    chosen = []
    for _, i in cands:
        if any(min(abs(i - j), n - abs(i - j)) < 650 for j in chosen):
            continue
        offs = []
        ok = True
        for side in (+1, -1):
            _, bar = sr.room_behind(track, i, side)
            off = bar + WT + 0.3 + 1.9
            p2 = track.xz[i] + track.left[i] * side * off
            fp = sr.footprint(p2, track.fwd[i], track.left[i], 4.2, 3.9)
            if not free.ok(fp):
                ok = False
            offs.append((off, fp))
        if not ok:
            continue
        footbridge(bucket, track, i, offs[0][0], offs[1][0])
        for _, fp in offs:
            free.claim(fp)
        chosen.append(i)
        stats['footbridges'] += 1
        if len(chosen) >= 4:
            break

    # Video screens
    br.KIT = KIT
    br.KIT_CELLS = KIT_CELLS
    for za, zb in sp.GRANDSTAND_ZONES:
        done = False
        for s in np.arange(za, zb, 15.0):
            i = int(s) % n
            for side in (+1, -1):
                room, bar = sr.room_behind(track, i, side)
                if room < 5.0 or (side == tg.PIT_SIDE and pit[i]) or track.shared_side[i] == side or track.bridge[i]:
                    continue
                p2 = track.xz[i] + track.left[i] * side * (bar + WT + 3.0)
                fp = sr.footprint(p2, track.fwd[i], track.left[i], 9.6, 1.8)
                if not free.ok(fp):
                    continue
                toward = -track.left[i] * side
                br.video_screen(bucket, np.array([p2[0], ground(p2, i), p2[1]]), yaw_of(-toward))
                free.claim(fp, 1.0)
                stats['screens'] += 1
                done = True
                break
            if done:
                break

    # Brake boards (150, 100, 50)
    for c in sr.corners(track, 1 / 45.0, sep=60):
        turn_in, st = sr.approach(track, c['entry'])
        if st < 120:
            continue
        side = -c['turn']
        for dist in ((150, 100, 50) if st >= 180 else (100, 50)):
            i = (turn_in - dist) % n
            if track.shared_side[i] == side or (side == tg.PIT_SIDE and pit[i]) or track.bridge[i]:
                continue
            _, bar = sr.room_behind(track, i, side)
            p2 = track.xz[i] + track.left[i] * side * (bar + WT + 0.2)
            br.brake_board(bucket, np.array([p2[0], float(track.y[i]), p2[1]]), yaw_of(-track.fwd[i]), str(dist))
            stats['boards'] += 1

    # Marshal cabins
    for k, s in enumerate(np.arange(75, track.length2d - 20, 150.0)):
        i = int(s) % n
        for side in ((+1, -1) if k % 2 == 0 else (-1, +1)):
            room, bar = sr.room_behind(track, i, side)
            if room < WT + 2.8 or track.shared_side[i] == side or (side == tg.PIT_SIDE and pit[i]) or track.bridge[i]:
                continue
            p2 = track.xz[i] + track.left[i] * side * (bar + WT + 1.3)
            fp = sr.footprint(p2, track.fwd[i], track.left[i], 2.8, 2.2)
            if not free.ok(fp):
                continue
            br.marshal_cabin(bucket, np.array([p2[0], ground(p2, i), p2[1]]), yaw_of(track.left[i] * side))
            free.claim(fp)
            stats['cabins'] += 1
            break

    # TV camera towers
    for c in sr.corners(track, 1 / 35.0, sep=120):
        if stats['towers'] >= 7:
            break
        side = -c['turn']
        for ds in (20, 30, 40, 10, 55):
            i = (c['apex'] + ds) % n
            room, bar = sr.room_behind(track, i, side)
            if room < WT + 3.0 or track.shared_side[i] == side or track.bridge[i]:
                continue
            p2 = track.xz[i] + track.left[i] * side * (bar + WT + 1.6)
            fp = sr.footprint(p2, track.fwd[i], track.left[i], 2.8, 2.8)
            if not free.ok(fp):
                continue
            br.tv_tower(bucket, np.array([p2[0], ground(p2, i), p2[1]]), yaw_of(track.left[i] * side))
            free.claim(fp)
            stats['towers'] += 1
            break

    group = glb.group('Trackside')
    for tile, parts in bucket.parts():
        m = glb.mesh(f'Trackside_{tile}', parts, materials)
        glb.add(f'Trackside_{tile}', m, group)
    stats['tris'] = int(bucket.triangle_count())
    return stats
