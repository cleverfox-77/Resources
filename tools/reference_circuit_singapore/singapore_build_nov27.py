#!/usr/bin/env python3
"""Marina Bay (Singapore) master circuit builder & installer (November 27 2026).

Usage:
  py -I Tools/singapore_build_nov27.py [--install] [--repaint] [--no-props] [--no-backdrop] [--pit-boxes=<json>]
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from singapore_geo_nov27 import BUILD, PROJECT, load_osm, projection_for, write_json  # noqa: E402
from monaco_gltf_oct10 import GLB  # noqa: E402
from monaco_mesh_oct10 import Bucket  # noqa: E402
from singapore_track_nov27 import DEM, Track, gauss_circ  # noqa: E402
import singapore_trackgeo_nov27 as trackgeo  # noqa: E402
import singapore_pit_nov27 as pitd  # noqa: E402
from singapore_city_nov27 import City  # noqa: E402

ASSET_DIR = PROJECT / 'Assets' / 'Models' / 'Circuits' / 'SingaporeGP'
ROUTE_PATH = PROJECT / 'Assets' / 'Resources' / 'ApexFormula' / 'Circuits' / 'Routes' / 'SingaporeGP.json'
TEX_SGD = BUILD / 'textures'
TEX_BAKU = PROJECT / 'SourceData' / 'Baku' / 'build' / 'textures'
TEX_MONACO = PROJECT / 'SourceData' / 'Monaco' / 'build' / 'textures'

POLE_BEHIND_LINE = 6.0
GRID_HALF = 2.3
# 19 official 2023+ FIA corner apex stations (metres along smoothed loop, snapped +-15m to curvature peak)
TURN_APEX_S = [291, 382, 448, 563, 822, 898, 1672, 1889, 2077, 2540, 2676, 2732, 2927, 3479, 3719, 4232, 4299, 4588, 4685]
TERRAIN_TILE = 480.0
BUILDING_TILE = 320.0
GENERATOR = 'ApexFormula Singapore builder (original geometry; OSM ODbL; Terrain Tiles: AWS SRTM)'


def singapore_name(name):
    return 'Singapore_' + name[len('Monaco_'):] if name.startswith('Monaco_') else name


def singapore_texture(fname):
    for a, b in (('srgb_monaco_', 'srgb_singapore_'), ('linear_monaco_', 'linear_singapore_')):
        if fname.startswith(a):
            return b + fname[len(a):]
    return fname


def monaco_texture(fname):
    for a, b in (('srgb_singapore_', 'srgb_monaco_'), ('linear_singapore_', 'linear_monaco_')):
        if fname.startswith(a):
            return b + fname[len(a):]
    return fname


def baku_texture(fname):
    for a, b in (('srgb_singapore_', 'srgb_baku_'), ('linear_singapore_', 'linear_baku_')):
        if fname.startswith(a):
            return b + fname[len(a):]
    return fname


class SingaporeGLB(GLB):
    def __init__(self):
        super().__init__(generator=GENERATOR)

    def material(self, name, spec, texture_dir='MobileTextures/'):
        spec = dict(spec)
        for key in ('base', 'normal'):
            if spec.get(key):
                spec[key] = singapore_texture(spec[key])
        return super().material(singapore_name(name), spec, texture_dir)


def texture_source(fname):
    for cand in (TEX_SGD / fname, TEX_BAKU / baku_texture(fname), TEX_MONACO / monaco_texture(fname)):
        if cand.exists():
            return cand
    return None


def all_materials():
    from monaco_build_oct10 import all_materials as shared
    import singapore_buildings_nov27 as sb
    import singapore_landmarks_nov27 as sl
    import singapore_realism_nov27 as sr_mod
    import singapore_props_nov27 as sp_mod
    import singapore_backdrop_nov27 as sbd
    m = shared()
    for mod in (sb, sl, sr_mod, sp_mod, sbd, pitd):
        if hasattr(mod, 'MATERIALS_EXTRA'):
            m.update(mod.MATERIALS_EXTRA)
    return m


def turn_apexes(track):
    k = np.abs(gauss_circ(track.kappa, 3.0))
    out = []
    scale = track.length2d / 4940.86
    scaled = [int(round(s * scale)) for s in TURN_APEX_S]
    for j, s in enumerate(scaled):
        prev = scaled[j - 1] if j else s - 40
        nxt = scaled[j + 1] if j + 1 < len(scaled) else s + 40
        lo, hi = int(s - min(18, (s - prev) // 2)), int(s + min(18, (nxt - s) // 2))
        window = np.arange(lo, hi + 1) % track.n
        i = int(window[np.argmax(k[window])])
        out.append({'x': round(float(track.xz[i, 0]), 3), 'y': round(float(track.y[i]), 3), 'z': round(float(track.xz[i, 1]), 3)})
    return out


def route_json(track, materials):
    start = (track.length2d - POLE_BEHIND_LINE) % track.length2d
    pts = track.route_points(8.0, start)
    i = int(start) % track.n
    fwd = np.array([track.fwd[i, 0], 0.0, track.fwd[i, 1]])
    roles = {r: sorted(singapore_name(k) for k, v in materials.items() if v.get('role') == r)
             for r in ('road', 'ground', 'barrier', 'ignore')}
    return {
        'sourceAsset': 'Assets/Models/Circuits/SingaporeGP/singapore.glb',
        'routePoints': [{'x': round(float(p[0]), 4), 'y': round(float(p[1]), 4), 'z': round(float(p[2]), 4)} for p in pts],
        'gridPosition': {'x': round(float(pts[0][0]), 4), 'y': round(float(pts[0][1]), 4), 'z': round(float(pts[0][2]), 4)},
        'gridForward': {'x': round(float(fwd[0]), 4), 'y': 0.0, 'z': round(float(fwd[2]), 4)},
        'gridSlotSpacing': 8.0,
        'gridHalfWidth': GRID_HALF,
        'roadNodes': [],
        'groundNodes': [],
        'barrierNodes': [],
        'ignoreNodes': [],
        'roadMaterials': roles['road'],
        'groundMaterials': roles['ground'],
        'barrierMaterials': roles['barrier'],
        'ignoreMaterials': roles['ignore'],
        'turnApexes': turn_apexes(track),
    }


def atomic_copy(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def install_files(glb_path, textures, route):
    tex_dir = ASSET_DIR / 'MobileTextures'
    for name in textures:
        atomic_copy(texture_source(name), tex_dir / name)
    atomic_copy(glb_path, ASSET_DIR / 'singapore.glb')
    write_json(ROUTE_PATH, route)
    print('installed', ASSET_DIR / 'singapore.glb', len(textures), 'textures,', ROUTE_PATH, flush=True)


def main():
    install = '--install' in sys.argv
    repaint = '--repaint' in sys.argv
    use_props = '--no-props' not in sys.argv
    use_backdrop = '--no-backdrop' not in sys.argv
    t0 = time.time()

    import singapore_realism_nov27 as sr_mod
    import singapore_props_nov27 as sp_mod
    import singapore_buildings_nov27 as sb
    import singapore_landmarks_nov27 as sl
    import singapore_place_nov27 as place
    import singapore_backdrop_nov27 as sbd

    sr_mod.paint_textures(force=repaint)
    pitd.paint_textures(force=repaint)
    sp_mod.ensure_textures(force=repaint)

    box_arg = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--pit-boxes=')), None)
    boxes = pitd.load_boxes(box_arg)
    osm = load_osm('ways.json', 'multipolygons.json', 'circuit_relation.json', 'tagged_nodes.json')
    proj = projection_for(osm[0])
    dem = DEM()
    track = Track(dem)
    print(f'track: 2d {track.length2d:.2f} m, 3d {track.length3d:.2f} m, y {track.y.min():.2f}..{track.y.max():.2f}, w {track.width.min():.2f}..{track.width.max():.2f}', flush=True)

    circuit = Bucket()
    stats = {'track': trackgeo.build(track, circuit, dem, boxes=boxes)}
    stats['pit_marks'] = pitd.build_marks(track, circuit, boxes)
    stats['pit_boxes_from'] = box_arg
    stats['pit_design_json'] = pitd.write_design(track)
    stats['realism_trackside'] = sr_mod.trackside(track, circuit)

    city = City(osm, proj, dem, track)
    city.look = sr_mod.LOOK
    city.land_water()
    city.collect()

    terrain = Bucket(tile=TERRAIN_TILE)
    city.terrain(terrain)
    materials = all_materials()

    water = Bucket(tile=None)
    city.water_surfaces(water, horizon=not use_backdrop)

    buildings = Bucket(tile=BUILDING_TILE)
    stats['buildings2'] = sb.build_buildings(city, buildings, track)

    landmarks = Bucket(tile=BUILDING_TILE)
    stats['landmarks'] = sl.build_landmarks(city, landmarks, track)

    groups = [('Circuit', circuit), ('Terrain', terrain), ('Water', water), ('Buildings', buildings), ('Landmarks', landmarks)]
    if use_backdrop:
        backdrop, stats['backdrop'] = sbd.build_backdrop(city, proj)
        groups.append(('Backdrop', backdrop))

    glb = SingaporeGLB()
    for name, bucket in groups:
        glb.group(name)
        for tile, parts in bucket.parts():
            m = glb.mesh(f'{name}_{tile}', parts, materials)
            glb.add(f'{name}_{tile}', m, name)

    if use_props:
        from monaco_build_oct10 import mixed_props
        props = sp_mod.adapt_props(mixed_props())
        materials.update(props.PROP_MATERIALS)
        stats['placed'] = place.place_all(glb, materials, city, track, props, bp=sp_mod, realism=sr_mod)

    stats['realism_clutter'] = sr_mod.place_clutter(glb, materials, city, track)
    stats['city'] = city.stats
    tris = sum(glb.gltf['accessors'][p['indices']]['count'] // 3 for m in glb.gltf['meshes'] for p in m['primitives'])
    from monaco_build_oct10 import triangles_by_group
    stats['triangles_by_group'] = triangles_by_group(glb)
    stats['meshes'] = len(glb.gltf['meshes'])
    stats['triangles_unique_meshes'] = int(tris)

    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / 'singapore.glb'
    stats['glb_bytes'] = glb.save(out)
    route = route_json(track, materials)
    write_json(BUILD / 'SingaporeGP.route.json', route)
    stats['length2d'] = track.length2d
    stats['turns'] = len(route['turnApexes'])
    stats['route_points'] = len(route['routePoints'])

    used = sorted({img['uri'].split('/')[-1] for img in glb.gltf.get('images', [])})
    missing = [u for u in used if texture_source(u) is None]
    stats['textures'] = len(used)
    stats['missing_textures'] = missing
    stats['seconds'] = round(time.time() - t0, 1)
    write_json(BUILD / 'report.json', stats)
    print(f'BUILD COMPLETE in {stats["seconds"]}s | {tris} tris | {len(used)} tex | missing={missing}', flush=True)
    if install:
        if missing:
            raise SystemExit(f'Missing textures, not installing: {missing}')
        install_files(out, used, route)


if __name__ == '__main__':
    main()
