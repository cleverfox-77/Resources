"""Marina Bay (Singapore) city terrain, water basins, streets, parks, quays and buildings collector (November 27 2026).

Adapted from baku_city_oct13.py. Properly carves Marina Reservoir (Marina Bay basin), Singapore River (under
Anderson Bridge and Esplanade Drive bridge), Kallang Basin, and coastline water polygons at y = 0.0 m.
Keeps Anderson & Esplanade bridge spans clear over river water instead of filling terrain across the channel.
"""
import hashlib
import math

import numpy as np
import shapely
from scipy.spatial import Delaunay, cKDTree
from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as sbox
from shapely.ops import linemerge, polygonize, unary_union

from monaco_mesh_oct10 import box, polygon_flat

SCENE = (-2140.0, -1790.0, 1240.0, 1340.0)
CORE = 360.0
BUILDING_RADIUS = 1550.0
COAST_REACH = 700.0
STREET_HALF = {
    'motorway': 6.0, 'trunk': 6.0, 'primary': 4.5, 'secondary': 4.0, 'tertiary': 3.5,
    'unclassified': 3.0, 'residential': 3.0, 'living_street': 2.5, 'service': 2.2,
    'primary_link': 3.0, 'secondary_link': 3.0, 'tertiary_link': 3.0, 'pedestrian': 2.8, 'raceway': 0,
}
GREEN = {
    ('landuse', 'grass'), ('leisure', 'park'), ('leisure', 'garden'), ('natural', 'wood'), ('natural', 'scrub'),
    ('landuse', 'forest'), ('landuse', 'meadow'), ('landuse', 'flowerbed'), ('landuse', 'orchard'),
    ('natural', 'grassland'), ('natural', 'shrubbery'), ('landuse', 'village_green'), ('leisure', 'pitch'),
}
WOODY = {('natural', 'wood'), ('landuse', 'forest'), ('natural', 'scrub'), ('landuse', 'orchard')}
DEM_FLOOR = 0.5


def clean_dem(dem):
    import copy
    from scipy import ndimage
    h = dem.h
    bad = np.isfinite(h) & (h < DEM_FLOOR)
    out = copy.copy(dem)
    out.cleaned_cells = int(bad.sum())
    if bad.any():
        good = np.isfinite(h) & ~bad
        if good.any():
            _, (jj, ii) = ndimage.distance_transform_edt(~good, return_indices=True)
            out.h = h.copy()
            out.h[bad] = h[jj[bad], ii[bad]]
    return out


def h32(*parts):
    return int(hashlib.md5('|'.join(str(p) for p in parts).encode()).hexdigest()[:8], 16)


def rnd(*parts):
    return h32(*parts) / 0xFFFFFFFF


class City:
    def __init__(self, osm, proj, dem, track):
        self.nodes, self.ways, self.rels = osm
        self.proj, self.dem, self.track = proj, clean_dem(dem), track
        self.cache = {}
        self.scene = sbox(*SCENE)
        self.track_line = LineString(np.vstack([track.xz, track.xz[:1]]))
        self.track_tree = cKDTree(track.xz)
        self.carve = track.footprint('barrier', 0.35)
        self.shell = Polygon()
        self.portals = []
        self.slab = {}
        self.stats = {}

    def xy(self, n):
        if n not in self.cache:
            lat, lon, _ = self.nodes[n]
            self.cache[n] = self.proj.en(lat, lon)
        return self.cache[n]

    def way_coords(self, w):
        return [self.xy(n) for n in w['nodes'] if n in self.nodes]

    def way_polygon(self, w):
        c = self.way_coords(w)
        if len(c) < 4 or w['nodes'][0] != w['nodes'][-1]:
            return None
        p = Polygon(c)
        if not p.is_valid:
            p = p.buffer(0)
        return p if not p.is_empty else None

    def relation_polygons(self, r):
        outers, inners = [], []
        for m in r['members']:
            if m['type'] != 'way' or m['ref'] not in self.ways:
                continue
            c = self.way_coords(self.ways[m['ref']])
            if len(c) >= 2:
                (inners if m.get('role') == 'inner' else outers).append(LineString(c))
        polys = list(polygonize(unary_union(outers))) if outers else []
        holes = list(polygonize(unary_union(inners))) if inners else []
        if not polys:
            return None
        g = unary_union(polys)
        if holes:
            g = g.difference(unary_union(holes))
        return g.buffer(0)

    def areas(self, pred):
        out = []
        for w in self.ways.values():
            t = w.get('tags', {})
            if pred(t):
                p = self.way_polygon(w)
                if p is not None:
                    out.append((w['id'], t, p))
        for r in self.rels.values():
            t = r.get('tags', {})
            if t.get('type') == 'multipolygon' and pred(t):
                p = self.relation_polygons(r)
                if p is not None:
                    out.append((r['id'], t, p))
        return out

    def land_water(self):
        # First start with coastal land vs outer Singapore Strait
        reach = self.scene.buffer(COAST_REACH)
        coast = [w for w in self.ways.values() if w.get('tags', {}).get('natural') == 'coastline'
                 and len(self.way_coords(w)) >= 2 and LineString(self.way_coords(w)).intersects(reach)]
        segs, lines = [], []
        for w in coast:
            c = self.way_coords(w)
            if len(c) >= 2:
                lines.append(LineString(c))
                for p, q in zip(c, c[1:]):
                    segs.append((p, q))
        ext = []
        for g in (lambda m: m.geoms if hasattr(m, 'geoms') else [m])(linemerge(lines)) if lines else []:
            c = list(g.coords)
            if not g.is_closed and len(c) >= 2:
                for end, prev in ((0, 1), (-1, -2)):
                    d = np.subtract(c[end], c[prev])
                    d = d / max(np.hypot(*d), 1e-9) * 500.0
                    ext.append(LineString([c[end], tuple(np.add(c[end], d))]))
        if lines:
            merged = unary_union(lines + ext + [self.scene.exterior])
            faces = [f for f in polygonize(merged) if f.within(self.scene.buffer(0.5))]
            seg_lines = [LineString(s) for s in segs]
            tree = STRtree(seg_lines)
            land = []
            for f in faces:
                votes = 0
                for j in tree.query(f.buffer(0.2)):
                    p, q = segs[j]
                    mid = ((p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5)
                    d = (q[0] - p[0], q[1] - p[1])
                    ln = math.hypot(*d)
                    if ln < 0.05:
                        continue
                    left = (mid[0] - d[1] / ln * 0.3, mid[1] + d[0] / ln * 0.3)
                    right = (mid[0] + d[1] / ln * 0.3, mid[1] - d[0] / ln * 0.3)
                    if f.contains(Point(left)):
                        votes += 1
                    elif f.contains(Point(right)):
                        votes -= 1
                if votes == 0:
                    rp = f.representative_point()
                    v = self.dem.sample(np.array([rp.x]), np.array([rp.y]))[0]
                    votes = 1 if v > 0.5 and not math.isnan(v) else -1
                if votes > 0:
                    land.append(f)
            base_land = unary_union(land).buffer(0)
        else:
            base_land = self.scene

        # Subtract inland bays, reservoirs & rivers (Marina Reservoir, Singapore River, Dragonfly Lake, etc.)
        inland_water = [p for _, t, p in self.areas(lambda t: t.get('natural') == 'water' or t.get('waterway') == 'riverbank')
                        if p.area > 80.0 and p.intersects(self.scene)]
        if inland_water:
            wu = unary_union(inland_water).buffer(0).intersection(self.scene)
            self.land = base_land.difference(wu).buffer(0)
        else:
            self.land = base_land
        self.water = self.scene.difference(self.land).buffer(0)
        self.stats['land_km2'] = round(self.land.area / 1e6, 3)
        self.stats['water_km2'] = round(self.water.area / 1e6, 3)
        return self.land, self.water

    def collect(self):
        streets = []
        for w in self.ways.values():
            t = w.get('tags', {})
            hw = t.get('highway')
            if hw not in STREET_HALF or STREET_HALF[hw] <= 0 or t.get('tunnel') == 'yes' or str(t.get('layer', '0')).startswith('-'):
                continue
            if t.get('area') == 'yes':
                continue
            c = self.way_coords(w)
            if len(c) < 2:
                continue
            half = STREET_HALF[hw]
            if t.get('lanes', '').isdigit():
                half = max(half, int(t['lanes']) * 1.55)
            streets.append(LineString(c).buffer(half, cap_style=2, join_style=2))
        core = self.track_line.buffer(CORE + 200)
        self.streets = unary_union([s for s in streets if s.intersects(core)]).intersection(self.land).buffer(0)
        self.green = unary_union([p for _, t, p in self.areas(lambda t: any((k, t.get(k)) in GREEN for k in ('landuse', 'leisure', 'natural')))]).buffer(0)
        self.woody = [p for _, t, p in self.areas(lambda t: any((k, t.get(k)) in WOODY for k in ('landuse', 'natural')))]
        pool_keep_out = self.carve.buffer(2.0)
        self.pools = [p for _, t, p in self.areas(lambda t: t.get('leisure') == 'swimming_pool')
                      if p.area > 12 and self.track_line.distance(p) < CORE and not p.intersects(pool_keep_out)]
        piers = []
        for w in self.ways.values():
            t = w.get('tags', {})
            if t.get('man_made') not in ('pier', 'breakwater', 'groyne'):
                continue
            p = self.way_polygon(w)
            if p is None:
                c = self.way_coords(w)
                if len(c) >= 2:
                    p = LineString(c).buffer(1.4, cap_style=2)
            if p is not None:
                piers.append((w['id'], p))
        self.piers = [(i, p.difference(self.land).buffer(0)) for i, p in piers]
        self.piers = [(i, p) for i, p in self.piers if p.area > 3]
        self.pier_union = unary_union([p for _, p in self.piers]) if self.piers else Polygon()

        bl = self.areas(lambda t: 'building' in t and t.get('building') not in ('roof', 'no', 'construction', 'ruins'))
        parts = self.areas(lambda t: 'building:part' in t and t.get('building:part') not in ('roof', 'no'))
        part_tree = STRtree([p for _, _, p in parts]) if parts else None
        out = []
        for bid, t, p in bl:
            if part_tree is not None:
                cov = sum(p.intersection(parts[j][2]).area for j in part_tree.query(p))
                if cov > 0.6 * p.area:
                    continue
            out.append((bid, t, p))
        out += parts
        bld_box = self.scene.buffer(450.0)
        self.buildings = [(bid, t, p) for bid, t, p in out if p.area > 6 and self.track_line.distance(p) < BUILDING_RADIUS
                          and p.within(bld_box)]
        self.building_union = unary_union([p for _, _, p in self.buildings]).buffer(-0.4) if self.buildings else Polygon()
        self.stats['streets_km2'] = round(self.streets.area / 1e6, 3)
        self.stats['buildings_osm'] = len(self.buildings)

    def road_height_near(self, x, z):
        d, i = self.track_tree.query(np.stack([x, z], -1))
        return self.track.y[i], d, i

    def terrain_height(self, x, z, in_shell=None):
        x = np.asarray(x, float)
        z = np.asarray(z, float)
        g = self.dem.sample(x, z)
        g = np.where(np.isnan(g), 2.5, np.clip(g, 1.5, 16.0))
        ry, d, i = self.road_height_near(x, z)
        t = self.track
        rel = np.stack([x, z], -1) - t.xz[i]
        lat = (rel * t.left[i]).sum(1)
        edge = np.where(lat >= 0, t.barrier_left[i], t.barrier_right[i]) + 0.35
        dd = np.abs(lat) - edge
        w = np.clip((dd - 1.2) / 7.0, 0, 1)
        w = w * w * (3 - 2 * w)
        y = (ry - 0.06) * (1 - w) + g * w
        far = d > 40
        y = np.where(far, g, y)
        clamp = (getattr(self, 'look', None) or {}).get('ground_clamp')
        if clamp:
            S = self.street_level(x, z, clamp['sigma'])
            a = clamp['base'] + clamp['slope'] * np.maximum(dd - 1.2, 0)
            mid = S + np.clip(g - S, -a, a)
            y2 = (ry - 0.06) * (1 - w) + mid * w
            f0, f1 = clamp['far']
            wf = np.clip((d - f0) / (f1 - f0), 0, 1)
            wf = wf * wf * (3 - 2 * wf)
            y = y2 * (1 - wf) + g * wf
        plat = self.pit_platform()
        wp, yp = plat.weight(x, z)
        y = y * (1 - wp) + yp * wp
        return y

    def pit_platform(self):
        if getattr(self, '_pit_platform', None) is None:
            import singapore_pit_nov27 as pitd
            self._pit_platform = pitd.Platform(self.track)
        return self._pit_platform

    def terrain_hole(self):
        if getattr(self, '_terrain_hole', None) is None:
            import singapore_pit_nov27 as pitd
            self._terrain_hole = unary_union([self.carve, pitd.hole_polygon(self.track)]).buffer(0)
        return self._terrain_hole

    def street_level(self, x, z, sigma):
        if getattr(self, '_street_tree', None) is None:
            sub = np.arange(0, self.track.n, 5)
            self._street_tree = cKDTree(self.track.xz[sub])
            self._street_y = self.track.y[sub]
        P = np.stack([np.asarray(x, float).ravel(), np.asarray(z, float).ravel()], -1)
        d, i = self._street_tree.query(P, k=24)
        w = np.exp(-(d / sigma) ** 2)
        ws = w.sum(1)
        S = (w * self._street_y[i]).sum(1) / np.maximum(ws, 1e-12)
        S = np.where(ws > 1e-9, S, self._street_y[i[:, 0]])
        return S.reshape(np.shape(x))

    def terrain(self, bucket):
        xmin, zmin, xmax, zmax = SCENE
        pts = []
        for step, reach in ((26.0, 1e9), (10.0, 300.0), (5.0, 60.0)):
            xs = np.arange(xmin, xmax + 0.01, step)
            zs = np.arange(zmin, zmax + 0.01, step)
            gx, gz = np.meshgrid(xs, zs)
            P = np.stack([gx.ravel(), gz.ravel()], -1)
            d, _ = self.track_tree.query(P)
            if reach < 1e9:
                P = P[d < reach]
            else:
                P = P[d >= 300.0]
            if step == 10.0:
                d2, _ = self.track_tree.query(P)
                P = P[d2 >= 60.0]
            pts.append(P)
        P = np.concatenate(pts)
        hole = self.terrain_hole()
        keep = ~shapely.contains_xy(hole, P[:, 0], P[:, 1])
        keep &= shapely.contains_xy(self.land.buffer(1.5), P[:, 0], P[:, 1])
        P = P[keep]
        extra = []

        def sample_boundary(geom, spacing):
            gs = geom.geoms if hasattr(geom, 'geoms') else [geom]
            for g in gs:
                rings = [g.exterior] + list(g.interiors) if isinstance(g, Polygon) else [g]
                for r in rings:
                    L = r.length
                    if L < spacing:
                        continue
                    for s in np.arange(0, L, spacing):
                        pt = r.interpolate(s)
                        extra.append((pt.x, pt.y))

        sample_boundary(hole.intersection(self.scene), 1.8)
        sample_boundary(self.land.intersection(self.track_line.buffer(CORE + 200)), 3.5)
        sample_boundary(self.land.difference(self.track_line.buffer(CORE + 200)), 14.0)
        near = self.track_line.buffer(260)
        sample_boundary(self.streets.intersection(near), 3.5)
        for p in self.pools:
            sample_boundary(p, 1.5)
        E = np.array(extra)
        bt = cKDTree(E)
        d, _ = bt.query(P)
        P = np.concatenate([P[d > 1.0], E])
        P = np.unique(np.round(P, 3), axis=0)
        tri = Delaunay(P)
        T = tri.simplices
        C = P[T].mean(1)
        in_carve_c = shapely.contains_xy(hole, C[:, 0], C[:, 1])
        on_land = shapely.contains_xy(self.land, C[:, 0], C[:, 1])
        pool_u = unary_union(self.pools) if self.pools else Polygon()
        in_pool = shapely.contains_xy(pool_u, C[:, 0], C[:, 1]) if not pool_u.is_empty else np.zeros(len(C), bool)
        if not self.building_union.is_empty:
            vin_bld = shapely.contains_xy(self.building_union, P[:, 0], P[:, 1])
            under_bld = vin_bld[T].all(1)
            cand = np.nonzero(under_bld)[0]
            if len(cand):
                shapely.prepare(self.building_union)
                tri_polys = shapely.polygons(np.concatenate([P[T[cand]], P[T[cand]][:, :1]], 1))
                under_bld[cand] = shapely.within(tri_polys, self.building_union)
        else:
            under_bld = np.zeros(len(C), bool)
        keep = on_land & ~in_carve_c & ~in_pool & ~under_bld
        T = T[keep]
        C = C[keep]
        Y = self.terrain_height(P[:, 0], P[:, 1])
        V = np.stack([P[:, 0], Y, P[:, 1]], -1)

        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        fn = np.cross(b - a, c - a)
        fn *= np.sign(fn[:, 1:2] + 1e-12)
        axis = np.argmax(np.abs(fn), 1)
        vkey = T * 3 + axis[:, None]
        vn = np.zeros((len(V) * 3, 3))
        for k in range(3):
            np.add.at(vn, vkey[:, k], fn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        slope = np.degrees(np.arccos(np.clip(fn[:, 1] / np.maximum(np.linalg.norm(fn, axis=1), 1e-9), -1, 1)))
        dC, _ = self.track_tree.query(C)
        in_street = shapely.contains_xy(self.streets, C[:, 0], C[:, 1]) & (dC < 260)
        in_green = shapely.contains_xy(self.green, C[:, 0], C[:, 1]) if not self.green.is_empty else np.zeros(len(C), bool)
        mat = np.full(len(T), 'Monaco_Pavement', dtype=object)
        mat[in_green] = 'Monaco_Grass'
        mat[in_street] = 'Monaco_StreetAsphalt'
        mat[(slope > 38) & ~in_street] = 'Monaco_Rock'

        look = getattr(self, 'look', None) or {}
        sw = look.get('sidewalk')
        if sw:
            pav = np.nonzero(mat == 'Monaco_Pavement')[0]
            if len(pav):
                pc = shapely.points(C[pav, 0], C[pav, 1])
                near_s = shapely.dwithin(self.streets, pc, sw['within']) | shapely.dwithin(self.carve, pc, sw['within'] * 0.6)
                mat[pav[near_s]] = sw['material']
                self.stats['sidewalk_tris'] = int(near_s.sum())
        vcol = look['vertex_colours'](self, V) if look.get('vertex_colours') else None

        from monaco_materials_oct10 import MATERIALS
        materials = dict(MATERIALS)
        materials.update(look.get('materials', {}))
        tile = 160.0
        keys = {}
        for k in range(len(T)):
            keys.setdefault((mat[k], int(C[k, 0] // tile), int(C[k, 1] // tile)), []).append(k)
        for (m, _, _), ks in keys.items():
            ks = np.array(ks)
            used, inv = np.unique(vkey[ks].ravel(), return_inverse=True)
            vid, ax = used // 3, (used % 3)[:, None]
            pos = V[vid]
            ti = materials[m].get('tile', 6.0)
            uv = np.where(ax == 1, pos[:, [0, 2]],
                          np.where(ax == 0, np.stack([pos[:, 2], -pos[:, 1]], -1), np.stack([pos[:, 0], -pos[:, 1]], -1))) / ti
            bucket.add(m, pos, vn[used], uv, inv.reshape(-1, 3),
                       center=np.array([C[ks, 0].mean(), 0, C[ks, 1].mean()]),
                       col=None if vcol is None else vcol[vid])

        self.terrain_P, self.terrain_T, self.terrain_V, self.terrain_tri = P, T, V, tri
        self.stats['terrain_tris'] = int(len(T))
        self.stats['terrain_box_projected_tris'] = int((axis != 1).sum())
        self.stats['dem_cleaned_cells'] = getattr(self.dem, 'cleaned_cells', 0)

        # Granite/concrete waterfront quay walls around Marina Bay & Singapore River (outside carve)
        keep_out = self.carve.buffer(1.0)
        coast_b = self.land.boundary.intersection(self.track_line.buffer(CORE + 450)).difference(keep_out)
        lines = coast_b.geoms if hasattr(coast_b, 'geoms') else [coast_b]
        for ln in lines:
            c = np.array(ln.coords)
            if len(c) < 2:
                continue
            top = np.maximum(self.terrain_height(c[:, 0], c[:, 1]), 0.8)
            pos, nrm, uv, idx = [], [], [], []
            s = 0.0
            for k in range(len(c) - 1):
                p, q = c[k], c[k + 1]
                d = q - p
                L = float(np.hypot(*d))
                if L < 0.05:
                    continue
                n = np.array([d[1], 0, -d[0]]) / L
                mid = (p + q) * 0.5 + np.array([n[0], n[2]]) * 0.3
                if shapely.contains_xy(self.land, mid[0], mid[1]):
                    n = -n
                base = len(pos)
                pos += [(p[0], top[k], p[1]), (q[0], top[k + 1], q[1]), (q[0], -1.2, q[1]), (p[0], -1.2, p[1])]
                nrm += [n] * 4
                uv += [(s / 6, 0), ((s + L) / 6, 0), ((s + L) / 6, (top[k + 1] + 1.2) / 6), (s / 6, (top[k] + 1.2) / 6)]
                idx += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
                s += L
            if idx:
                bucket.add('Monaco_Concrete', pos, nrm, uv, idx)

    def water_surfaces(self, bucket, horizon=True):
        polygon_flat(bucket, 'Monaco_Sea', self.water, lambda x, z: np.zeros_like(x), 24.0)
        for _, p in self.piers:
            if self.track_line.distance(p) > CORE + 450:
                continue
            polygon_flat(bucket, 'Monaco_Concrete', p, lambda x, z: np.full_like(x, 1.2), 6.0)
        for p in self.pools:
            c = np.array(p.exterior.coords)
            g = self.terrain_height(c[:, 0], c[:, 1])
            level = float(np.median(g)) - 0.12
            polygon_flat(bucket, 'Monaco_PoolWater', p, lambda x, z, lv=level: np.full_like(x, lv), 6.0)
        self.stats['pools'] = len(self.pools)
        self.stats['piers'] = len(self.piers)

    def building_height(self, bid, t, area):
        def num(v):
            try:
                return float(str(v).split()[0].replace(',', '.').rstrip('m'))
            except Exception:
                return None

        h = num(t.get('height')) if 'height' in t else None
        if h is None and 'building:levels' in t:
            lv = num(t.get('building:levels'))
            if lv is not None:
                h = lv * 3.2 + (num(t.get('roof:levels')) or 0) * 2.6 + 1.0
        if h is None:
            r = rnd('h', bid)
            kind = t.get('building', t.get('building:part', 'yes'))
            if area < 40:
                h = 3 + 3 * r
            elif area < 150:
                h = 6 + 9 * r
            elif kind in ('apartments', 'residential', 'hotel', 'yes', 'commercial', 'office'):
                h = 14 + 26 * r if area < 900 else 20 + 30 * r
            else:
                h = 8 + 10 * r
        mh = num(t.get('min_height')) if 'min_height' in t else None
        if mh is None and 'building:min_level' in t:
            ml = num(t.get('building:min_level'))
            mh = ml * 3.2 if ml is not None else None
        return max(2.5, h), (mh or 0.0)
