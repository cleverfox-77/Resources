"""Marina Bay (Singapore) prop placement: trees, bayfront boats, floodlight poles, grandstands, start gantry,
and marshal posts (November 27 2026).

Sets pit_footprint on monaco_place_oct10 using singapore_pit_nov27 so trees and posts stay off the pit complex.
"""
import numpy as np

import monaco_place_oct10 as mp
from monaco_place_oct10 import Library, merge_instance, yaw_towards  # noqa: F401
from monaco_city_oct10 import rnd
from singapore_track_nov27 import STEP
import singapore_trackgeo_nov27 as tg
import singapore_pit_nov27 as pitd

# Grandstands: opposite pit building along Republic Blvd, Sheares T1-T3, Raffles Blvd/T7, Padang, Esplanade, Raffles Ave
GRANDSTAND_ZONES = [
    (4760, 4920),
    (20, 240),
    (270, 480),
    (1550, 1730),
    (2120, 2480),
    (3520, 4180),
]


def pit_footprint(track):
    return pitd.footprint_polygon(track, extra=1.0)


def place_all(glb, materials, city, track, props, bp=None, realism=None):
    from monaco_mesh_oct10 import Bucket
    mp.pit_footprint = pit_footprint
    # Ensure pit constants referenced inside monaco_place_oct10 match Singapore
    mp.PIT_SIDE = tg.PIT_SIDE
    mp.PIT_FROM = tg.PIT_FROM
    mp.PIT_TO = tg.PIT_TO

    lib = Library(glb, materials, props)
    stats = {}
    trees = Bucket()
    p_trees = bp.place_trees if bp is not None and hasattr(bp, 'place_trees') else mp.place_trees
    stats['trees'] = p_trees(trees, lib, city, track, props)
    glb.group('Trees')
    for tile, parts in trees.parts():
        m = glb.mesh(f'Trees_{tile}', parts, materials)
        glb.add(f'Trees_{tile}', m, 'Trees')
    stats['tree_tris'] = trees.triangle_count()

    if bp is not None and hasattr(bp, 'place_boats'):
        boats = Bucket()
        stats['boats'] = bp.place_boats(boats, lib, city, track, props)
        if boats.triangle_count() > 0:
            glb.group('Boats')
            for tile, parts in boats.parts():
                m = glb.mesh(f'Boats_{tile}', parts, materials)
                glb.add(f'Boats_{tile}', m, 'Boats')
            stats['boat_tris'] = boats.triangle_count()

    furniture = Bucket()
    stats['lamps'] = place_lamps(furniture, lib, city, track, props, realism=realism)
    stats['grandstands'] = place_grandstands(glb, lib, city, track, props)
    stats['gantry'] = mp.place_gantry(glb, lib, city, track, props)
    stats['marshal_posts'] = mp.place_marshals(furniture, lib, city, track, props)
    group = glb.group('StreetFurniture')
    for tile, parts in furniture.parts():
        m = glb.mesh(f'StreetFurniture_{tile}', parts, materials)
        glb.add(f'StreetFurniture_{tile}', m, group)
    stats['furniture_tris'] = furniture.triangle_count()
    print('placed', stats, flush=True)
    return stats


def place_lamps(bucket, lib, city, track, props, realism=None):
    if realism is not None and hasattr(realism, 'lamp_parts'):
        single = lib.parts_only('singapore_lamp_single', lambda: realism.lamp_parts('single'))[3]
        double = lib.parts_only('singapore_lamp_double', lambda: realism.lamp_parts('double'))[3]
    else:
        single = lib.parts_only('lamp_single', lambda: props.lamp_post('single'))[3]
        double = lib.parts_only('lamp_double', lambda: props.lamp_post('double'))[3]
    pit_fp = pit_footprint(track)
    pitm = tg.s_mask(track, [(tg.PIT_FROM, tg.PIT_TO)])
    count = 0
    for k, s in enumerate(np.arange(15.0, track.length2d - 15.0, 34.0)):
        i = int(round(s / STEP)) % track.n
        side = +1 if k % 2 == 0 else -1
        if (side == tg.PIT_SIDE and pitm[i]) or track.shared_side[i] == side or track.bridge[i]:
            continue
        xz, inward = track.barrier_xy(side, [i], extra=0.8)
        p = xz[0]
        from shapely.geometry import Point
        if not city.land.contains(Point(p[0], p[1])) or pit_fp.contains(Point(p[0], p[1])):
            continue
        if not city.building_union.is_empty and city.building_union.contains(Point(p[0], p[1])):
            continue
        y = float(city.terrain_height(np.array([p[0]]), np.array([p[1]]))[0])
        yaw = yaw_towards(float(inward[0, 0]), float(inward[0, 1]))
        merge_instance(bucket, single, (float(p[0]), min(y, float(track.y[i])) - 0.05, float(p[1])), yaw)
        count += 1
    return count


def place_grandstands(glb, lib, city, track, props):
    import shapely
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    pit_fp = pit_footprint(track)
    blocked = unary_union([
        city.carve.buffer(0.8),
        city.building_union.buffer(1.2) if not city.building_union.is_empty else Polygon(),
        city.water.buffer(0.8),
        pit_fp.buffer(1.5),
    ]).buffer(0)
    shapely.prepare(blocked)

    used_polys = []
    stands = []
    group = glb.group('Grandstands')
    idx_out = 0
    half_L, half_D = 11.3, 4.2  # singapore_grandstand_22 is 22.07 m x 7.83 m; +margin
    extra_center = 6.5          # front fascia (-3.91 m) clears barrier front by >= 2.5 m and carve.buffer(0.8) by >= 1.1 m
    for a, b in GRANDSTAND_ZONES:
        span_len = (b - a) % int(track.length2d)
        step = 32.0
        for off in np.arange(0, max(span_len - 20.0, 1.0), step):
            i = int(round((a + off) % track.n))
            for side in (-1, +1):
                if side == tg.PIT_SIDE and pit_fp.distance(Point(track.xz[i, 0], track.xz[i, 1])) < 40.0:
                    continue
                if track.shared_side[i] == side or track.bridge[i]:
                    continue
                cap = (track.cap_left if side > 0 else track.cap_right)[i]
                bar = (track.barrier_left if side > 0 else track.barrier_right)[i]
                # Only use ray cap as quick cull when a real corridor hit exists (< 29.5 m)
                if cap < 29.5 and (cap - bar) < 9.5:
                    continue
                p_xz, inward = track.barrier_xy(side, [i], extra=extra_center)
                c = p_xz[0]
                inw = inward[0] / max(float(np.linalg.norm(inward[0])), 1e-9)
                away = -inw
                along = np.array([-away[1], away[0]])
                corners = [
                    c + along * half_L + away * half_D,
                    c - along * half_L + away * half_D,
                    c - along * half_L - away * half_D,
                    c + along * half_L - away * half_D,
                ]
                fp = Polygon(corners)
                if not city.land.contains(fp) or fp.intersects(blocked):
                    continue
                if any(fp.intersects(u) for u in used_polys):
                    continue
                cx = np.array([c[0]] + [p[0] for p in corners], float)
                cz = np.array([c[1]] + [p[1] for p in corners], float)
                y = float(np.min(city.terrain_height(cx, cz)))
                yaw = yaw_towards(float(away[0]), float(away[1]))
                mi = lib.get('singapore_grandstand_22', lambda: props.grandstand(22.0, 7))[0]
                glb.add(f'Grandstand_{idx_out}', mi, group, (float(c[0]), y, float(c[1])), yaw_deg=yaw)
                used_polys.append(fp.buffer(2.0))
                stands.append(idx_out)
                idx_out += 1
                break
    return len(stands)
