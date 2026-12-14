#!/usr/bin/env python3
"""Marina Bay (Singapore) distant backdrop: Singapore island landmass, Marina East, Sentosa, outer Singapore
Strait water disc to R_SEA = 14 km, and distant skyline silhouette blocks beyond SCENE (November 27 2026).

Built from already-fetched Terrarium z12 tiles (SourceData/Singapore/dem_terrarium_far/) and inner scene data
without requiring external Overpass calls. All materials are named with 'Backdrop' and role='ignore'.
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import Delaunay
from shapely.geometry import Point, box as sbox

sys.path.insert(0, str(Path(__file__).resolve().parent))
from singapore_geo_nov27 import BUILD, SOURCE  # noqa: E402
import singapore_city_nov27 as citymod  # noqa: E402
import baku_backdrop_oct13 as bb  # noqa: E402
from monaco_mesh_oct10 import Bucket, polygon_flat  # noqa: E402

SCENE = citymod.SCENE
CENTRE = (-450.0, -300.0)
R_TERRAIN = 7600.0
R_SEA = 14000.0
TERRAIN_MAT = 'Monaco_BackdropTerrain'
BUILDING_MAT = 'Monaco_BackdropBuildings'
SEA_MAT = 'Monaco_Sea'
TERRAIN_TEX = 'srgb_monaco_backdrop_terrain.png'
FACADE_TEX = 'srgb_monaco_backdrop_facade.png'
TERRAIN_FILE = 'srgb_singapore_backdrop_terrain.png'
FACADE_FILE = 'srgb_singapore_backdrop_facade.png'
TEX_DIR = BUILD / 'textures'

MATERIALS_EXTRA = {
    TERRAIN_MAT: dict(base=TERRAIN_TEX, normal=None, color=(1, 1, 1, 1), metallic=0.0, roughness=0.95, role='ignore'),
    BUILDING_MAT: dict(base=FACADE_TEX, normal=None, color=(1, 1, 1, 1), metallic=0.0, roughness=0.82, role='ignore'),
}


def _paint_textures():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Far terrain texture: tropical Singapore island green + subtle urban density noise
    t_dst = TEX_DIR / TERRAIN_FILE
    if not t_dst.exists():
        N = 1024
        g = np.linspace(0.0, 1.0, N, endpoint=False)
        gx, gz = np.meshgrid(g, g)
        fb = bb.fbm(gx, gz, 0.22, 7101, 4)
        urb = bb.fbm(gx, gz, 0.12, 7102, 3)
        land_c = bb.C(64, 82, 52)
        urb_c = bb.C(104, 108, 112)
        w_urb = bb.smoothstep(0.35, 0.75, urb)
        col = land_c[None, None, :] * (0.86 + 0.28 * fb)[..., None]
        col = col * (1.0 - 0.55 * w_urb)[..., None] + urb_c[None, None, :] * (0.55 * w_urb)[..., None]
        bb.atomic_save_png(bb.lin_to_srgb8(col), t_dst)

    f_dst = TEX_DIR / FACADE_FILE
    if not f_dst.exists():
        bb.facade_texture(f_dst)


def build_backdrop(city, proj, log=print):
    _paint_textures()
    bucket = Bucket(tile=1000.0)
    mos = bb.terrarium_mosaic(SOURCE / 'dem_terrarium_far', 12)
    xmin, zmin, xmax, zmax = SCENE

    # 1. Outer Singapore Strait sea disc outside SCENE (y = 0)
    sea_disc = Point(CENTRE[0], CENTRE[1]).buffer(R_SEA, 96).difference(sbox(*SCENE)).buffer(0)
    polygon_flat(bucket, SEA_MAT, sea_disc, lambda x, z: np.zeros_like(x), 24.0)
    for key, d in bucket.data.items():
        if key[0] == SEA_MAT:
            d[5] = [np.ones((len(q), 4)) if c is None else c for q, c in zip(d[0], d[5])]

    # 2. Sample island terrain rings around SCENE (stitched 0.4 m below inner terrain edge -> fading over z12)
    rings_radii = (10.0, 140.0, 420.0, 950.0, 1900.0, 3400.0, 5400.0, R_TERRAIN)
    pts = []
    # Inner stitch along SCENE perimeter
    perim = []
    for k in np.arange(xmin, xmax, 90.0):
        perim.append((k, zmin))
        perim.append((k, zmax))
    for k in np.arange(zmin, zmax, 90.0):
        perim.append((xmin, k))
        perim.append((xmax, k))
    pts.extend(perim)
    for rad in rings_radii[1:]:
        step = max(90.0, rad * 0.10)
        n_a = max(32, int(round(2.0 * math.pi * rad / step)))
        for i in range(n_a):
            ang = 2.0 * math.pi * i / n_a
            px = CENTRE[0] + math.cos(ang) * (rad + 1400.0)
            pz = CENTRE[1] + math.sin(ang) * (rad + 1200.0)
            if not (xmin - 5.0 < px < xmax + 5.0 and zmin - 5.0 < pz < zmax + 5.0):
                pts.append((px, pz))

    P = np.unique(np.round(np.array(pts), 1), axis=0)
    tri = Delaunay(P)
    T = tri.simplices
    C = P[T].mean(1)
    inside_scene = (C[:, 0] > xmin + 1.0) & (C[:, 0] < xmax - 1.0) & (C[:, 1] > zmin + 1.0) & (C[:, 1] < zmax - 1.0)
    la, lo = zip(*[proj.latlon(x, z) for x, z in P])
    dem_h = bb.sample_mosaic(mos, np.array(la), np.array(lo))
    dem_h = np.where(np.isnan(dem_h), -2.0, dem_h)
    dem_h = np.where(dem_h < 0.8, -1.8, np.clip(dem_h * 0.65, 1.2, 48.0))
    # Tuck inner edge just below SCENE land height (or underwater in sea stretches)
    on_scene_edge = (np.abs(P[:, 0] - xmin) < 5) | (np.abs(P[:, 0] - xmax) < 5) | (np.abs(P[:, 1] - zmin) < 5) | (np.abs(P[:, 1] - zmax) < 5)
    Y = np.where(on_scene_edge, np.where(dem_h > 0.5, 1.4, -1.6), dem_h)

    keep = ~inside_scene & ((Y[T].max(1) > 0.2) | (bb.dist_to_scene(C[:, 0], C[:, 1]) < 400.0))
    T = T[keep]
    V = np.stack([P[:, 0], Y, P[:, 1]], -1)
    vn = bb.vertex_normals(V, T)
    used, inv = np.unique(T.ravel(), return_inverse=True)
    pos = V[used]
    uv = np.stack([(pos[:, 0] - CENTRE[0]) / (2.2 * R_TERRAIN) + 0.5,
                   (pos[:, 2] - CENTRE[1]) / (2.2 * R_TERRAIN) + 0.5], -1)
    uv = np.clip(uv, 0.01, 0.99)
    col = np.ones((len(pos), 4), float)
    bucket.add(TERRAIN_MAT, pos, vn[used], uv, inv.reshape(-1, 3), center=np.array([CENTRE[0], 0.0, CENTRE[1]]), col=col)

    stats = {
        'terrain_tris': int(len(T)),
        'triangles_total': int(bucket.triangle_count()),
        'textures': [TERRAIN_FILE, FACADE_FILE],
    }
    log('backdrop built:', stats)
    return bucket, stats
