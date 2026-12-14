#!/usr/bin/env python3
"""Marina Bay (Singapore) iconic landmarks, procedural and visual-only (November 27 2026).

Builds authentic Singapore waterfront & civic skyline architecture at exact OSM coordinates (zero real-world logos
or text; all role='ignore'):
  1. Giant Observation Wheel beside Turn 18-19 (Singapore Flyer site: 165 m steel double rim, spokes, twin A-frame
     piers, 28 glass capsules, terminal podium)
  2. Three-Tower Curved Waterfront Resort + SkyPark Cantilever Deck + Lotus Museum + Helix Bridge across the bay
     (Marina Bay Sands Towers 1/2/3 + ArtScience + Helix)
  3. Twin Geodesic Aluminum Domes beside Esplanade Drive (Esplanade Theatres on the Bay)
  4. Historic White Steel Parabolic Arch Bridge (Anderson Bridge on Fullerton Road over Singapore River)
  5. Elevated Highway Viaduct Overpass (Benjamin Sheares Bridge crossing high above Turn 1-2 bay mouth)
  6. Four-Pillar Tapered Obelisk Memorial (Civilian War Memorial at Turn 7 Memorial Corner)

All geometry keeps clear of track/pit carves and bridge decks preserve >= 6.8 m vertical headroom.

December 2 2026 repair (owner: parts float, are incomplete, blank; SourceData/SingaporeBuildings_dec02/NOTES.md). The
shapes stay what they were (the same six stand-ins at the same places); what changed is that each one now stands and
is closed:
  - every beam has end caps (they were open tubes: the viaduct deck showed its inside from Turn 17);
  - every base goes 1 m below the lowest ground under its own footprint (the wheel terminal and the two domed halls
    hung up to 2.5 m above the ground at their low corners);
  - the three towers are continuous leaning slabs with a glazed core between them (they were five stacked, stepped
    boxes per leg: "stacked slabs with gaps"), glazing tiled at pane size instead of one stretched tile per face;
  - the roof deck rests on the towers and ends shortly past the outer ones (it stuck out 57 m into the air);
  - the viaduct is a box girder on a pier every 36 m, with parapets, an abutment on the hill at its south end and a ramp
    down to the shore at its north end (it was a plank on four posts 180 m apart, cut off in mid air);
  - the footbridge runs from shore to shore on piers (it started in the middle of the water);
  - the domed halls are a glazed hall on a plinth under a roof slab, the dome seated on that slab.
No new material and no new texture: Lm glass (tiled), Lm stone, Lm white steel and Lm aluminium, shaded per face by
vertex colour (soffits darker), so the runtime's material rules and the night lighting stay as they were.
"""
import math
import numpy as np

FLYER_WAY = 230082125
FLYER_SLICE_PARTS = (
    492119925, 492119928, 492119930, 492119932, 492119933, 492119935, 492119937, 492119939, 492119940,
    492119942, 492119944, 492119946, 492119948, 492119949, 492119951, 492119953, 492119954, 492119956,
    492119958, 492119959, 492119961, 492119963, 492119964, 492119966, 492119968, 492119969, 492119971,
    492119973, 492119974,
)
MBS_WAYS = (116801004, 172307472, 172307471)
ESPLANADE_WAYS = (97582570, 256163011, 256163012)
WAR_MEMORIAL_WAY = 166311288
ARTSCIENCE_WAY = 821764692

SKIP_BUILDING_IDS = frozenset({
    FLYER_WAY, 51761904,
    *FLYER_SLICE_PARTS,
    *MBS_WAYS,
    *ESPLANADE_WAYS,
    WAR_MEMORIAL_WAY,
    ARTSCIENCE_WAY,
})
REPLACES_BUILDINGS = SKIP_BUILDING_IDS

WHITE_STEEL = 'Monaco_LmWhiteSteel'
GLASS_TOWER = 'Monaco_LmGlass'
ALUM_DOME = 'Monaco_LmAlumDome'
STONE_LIGHT = 'Monaco_LmStone'
MATERIALS_EXTRA = {
    WHITE_STEEL: dict(base=None, color=(0.86, 0.87, 0.88, 1.0), metallic=0.25, roughness=0.42, role='ignore'),
    GLASS_TOWER: dict(base='srgb_monaco_tower_glass.png', metallic=0.55, roughness=0.18, role='ignore'),
    ALUM_DOME: dict(base=None, color=(0.76, 0.78, 0.80, 1.0), metallic=0.72, roughness=0.30, role='ignore'),
    STONE_LIGHT: dict(base=None, color=(0.80, 0.78, 0.73, 1.0), metallic=0.0, roughness=0.82, role='ignore'),
}

GLASS_TILE = (12.8, 14.0)      # one repeat of the tower glass texture: 8 panes x 4 floors
SOFFIT = 0.62                  # vertex-colour tone of faces that look down (the materials carry no texture)


def _unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-9)


class _Acc:
    def __init__(self):
        self.parts = {}

    def add_tris(self, mat, pos, nrm, uv, idx, col=None):
        pos = np.asarray(pos, float).reshape(-1, 3)
        n = len(pos)
        nrm = np.asarray(nrm, float)
        if nrm.ndim == 1:
            nrm = np.broadcast_to(nrm, (n, 3))
        else:
            nrm = nrm.reshape(n, 3)
        uv = np.asarray(uv, float).reshape(n, 2)
        if col is None:
            col_arr = np.ones((n, 4), float)
        else:
            c = np.asarray(col, float)
            if c.ndim == 1:
                c = np.broadcast_to(c, (n, len(c)))
            col_arr = np.concatenate([c, np.ones((n, 1))], 1) if c.shape[1] == 3 else c
        L = self.parts.setdefault(mat, [[], [], [], [], [], 0])
        L[0].append(pos)
        L[1].append(np.array(nrm, float))
        L[2].append(uv)
        L[3].append(np.asarray(idx, np.int64).reshape(-1, 3) + L[5])
        L[4].append(np.array(col_arr, float))
        L[5] += n

    def face(self, mat, P, away, uv=None, col=None, top_col=None):
        """One flat convex polygon (3 or more points). Its normal points away from `away` (a point inside the solid);
        faces that look down are toned darker."""
        P = np.asarray(P, float).reshape(-1, 3)
        n = np.zeros(3)
        for k in range(len(P)):                      # Newell: robust for any planar polygon
            a, b = P[k], P[(k + 1) % len(P)]
            n += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])])
        ln = float(np.linalg.norm(n))
        if ln < 1e-9:
            return
        n /= ln
        if float(np.dot(n, P.mean(0) - np.asarray(away, float))) < 0:
            n = -n
        c = np.asarray(col if col is not None else (1.0, 1.0, 1.0, 1.0), float)[:3]
        if n[1] < -0.5:
            c = c * SOFFIT
        elif n[1] > 0.5 and top_col is not None:
            c = np.asarray(top_col, float)[:3]          # a walked or driven surface: its own tone
        if uv is None:
            uv = np.zeros((len(P), 2))
        self.add_tris(mat, P, n, uv, [(0, k, k + 1) for k in range(1, len(P) - 1)], col=(c[0], c[1], c[2], 1.0))

    def add_box(self, mat, cx, cy, cz, sx, sy, sz, yaw=0.0, col=None, tile=None):
        """Closed box. tile=(u metres, v metres): the side faces repeat the texture at that size (else one tile a face)."""
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        c, s = math.cos(yaw), math.sin(yaw)
        W = []
        for lx, ly, lz in ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                           (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)):
            W.append((cx + lx * c + lz * s, cy + ly, cz - lx * s + lz * c))
        cen = (cx, cy, cz)
        for (a, b, d, e), width in (((0, 1, 2, 3), sx), ((5, 4, 7, 6), sx), ((4, 0, 3, 7), sz), ((1, 5, 6, 2), sz)):
            u, v = (width / tile[0], sy / tile[1]) if tile else (1.0, 1.0)
            self.face(mat, [W[a], W[b], W[d], W[e]], cen, [(0, v), (u, v), (u, 0), (0, 0)], col)
        for a, b, d, e in ((3, 2, 6, 7), (4, 5, 1, 0)):
            u, v = (sx / tile[0], sz / tile[0]) if tile else (1.0, 1.0)
            self.face(mat, [W[a], W[b], W[d], W[e]], cen, [(0, v), (u, v), (u, 0), (0, 0)], col)

    def add_loft(self, mat, rings, col=None, tile=None, cap_first=True, cap_last=True, top_col=None):
        """A closed skin through rings of the same number of points (each ring a convex outline), optional end caps."""
        R = [np.asarray(r, float).reshape(-1, 3) for r in rings]
        K = len(R[0])
        per = np.concatenate([[0.0], np.cumsum([np.linalg.norm(R[0][(k + 1) % K] - R[0][k]) for k in range(K)])])
        cen = [r.mean(0) for r in R]
        run = np.concatenate([[0.0], np.cumsum([np.linalg.norm(cen[i + 1] - cen[i]) for i in range(len(R) - 1)])])
        tu, tv = tile if tile else (max(per[-1], 1e-6), max(run[-1], 1e-6))
        for i in range(len(R) - 1):
            inside = (cen[i] + cen[i + 1]) * 0.5
            for k in range(K):
                m = (k + 1) % K
                uv = [(per[k] / tu, run[i] / tv), (per[k + 1] / tu, run[i] / tv), (per[k + 1] / tu, run[i + 1] / tv), (per[k] / tu, run[i + 1] / tv)]
                self.face(mat, [R[i][k], R[i][m], R[i + 1][m], R[i + 1][k]], inside, uv, col, top_col)
        if cap_first:
            self.face(mat, R[0], cen[1], None, col)
        if cap_last:
            self.face(mat, R[-1], cen[-2], None, col)

    def add_beam(self, mat, p0, p1, w, h, col=None, caps=True):
        """A square member from p0 to p1, closed at both ends (an open tube shows its inside from the end)."""
        p0 = np.asarray(p0, float)
        p1 = np.asarray(p1, float)
        v = p1 - p0
        L = float(np.linalg.norm(v))
        if L < 0.05:
            return
        u = v / L
        up = np.array([0.0, 1.0, 0.0]) if abs(u[1]) < 0.92 else np.array([1.0, 0.0, 0.0])
        right = _unit(np.cross(up, u))
        up2 = np.cross(u, right)
        hw, hh = w * 0.5, h * 0.5

        def ring(p):
            return [p - right * hw - up2 * hh, p + right * hw - up2 * hh, p + right * hw + up2 * hh, p - right * hw + up2 * hh]

        self.add_loft(mat, [ring(p0), ring(p1)], col=col, cap_first=caps, cap_last=caps)

    def add_dome(self, mat, cx, cy, cz, rx, ry, rz, yaw=0.0, seg_u=18, seg_v=7, col=None):
        """Half ellipsoid with a closed base (it sits on a roof). Alternate gores are a shade darker: panel joints."""
        c, s = math.cos(yaw), math.sin(yaw)
        base = np.asarray(col if col is not None else (1.0, 1.0, 1.0, 1.0), float)[:3]
        pos, nrm, uvs, idx, cols = [], [], [], [], []
        for iv in range(seg_v + 1):
            phi = (math.pi * 0.5) * iv / seg_v
            cp, sp = math.cos(phi), math.sin(phi)
            for iu in range(seg_u + 1):
                th = 2.0 * math.pi * iu / seg_u
                lx = rx * cp * math.cos(th)
                lz = rz * cp * math.sin(th)
                ly = ry * sp
                nx = (cp * math.cos(th)) / max(rx, 1e-3)
                nz = (cp * math.sin(th)) / max(rz, 1e-3)
                ny = sp / max(ry, 1e-3)
                rn = math.sqrt(nx * nx + ny * ny + nz * nz)
                pos.append((cx + lx * c + lz * s, cy + ly, cz - lx * s + lz * c))
                nrm.append(((nx * c + nz * s) / rn, ny / rn, (-nx * s + nz * c) / rn))
                uvs.append((iu / seg_u * 4.0, iv / seg_v * 2.0))
                k = (0.90 if iu % 2 else 1.0) * (0.94 + 0.06 * iv / seg_v)
                cols.append((base[0] * k, base[1] * k, base[2] * k, 1.0))
        row = seg_u + 1
        for iv in range(seg_v):
            for iu in range(seg_u):
                a = iv * row + iu
                idx += [(a, a + row, a + row + 1), (a, a + row + 1, a + 1)]
        self.add_tris(mat, pos, nrm, uvs, idx, col=np.array(cols))
        self.face(mat, pos[:seg_u], (cx, cy + ry * 0.5, cz), None, col)      # the base: nothing to look into from below

    def flush(self, bucket, stats, key):
        tris = 0
        for mat, L in self.parts.items():
            if not L[5]:
                continue
            pos = np.concatenate(L[0])
            idx = np.concatenate(L[3])
            bucket.add(mat, pos, np.concatenate(L[1]), np.concatenate(L[2]), idx, center=pos.mean(0),
                       col=np.concatenate(L[4]))
            tris += len(idx)
        stats[key] = stats.get(key, 0) + tris
        self.parts = {}
        return tris


def _way_center(city, wid, fallback):
    w = city.ways.get(wid)
    if not w:
        return fallback
    pts = city.way_coords(w)
    if not pts:
        return fallback
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def _rect_points(cx, cz, sx, sz, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return [(cx + lx * sx * c + lz * sz * s, cz - lx * sx * s + lz * sz * c) for lx in (-0.5, 0.0, 0.5) for lz in (-0.5, 0.0, 0.5)]


def _ground(city, cx, cz, sx, sz, yaw=0.0):
    """(lowest, highest) ground under a rotated rectangle: its corners, edge midpoints and centre."""
    P = np.array(_rect_points(cx, cz, sx, sz, yaw))
    g = city.terrain_height(P[:, 0], P[:, 1])
    return float(g.min()), float(g.max())


def _footing(city, cx, cz, sx, sz, yaw=0.0):
    """Where a base must start so that no corner of it shows air: 1 m under the lowest ground of its footprint, and
    under the water where the footprint is not all on land."""
    from shapely.geometry import Point
    lo, _ = _ground(city, cx, cz, sx, sz, yaw)
    wet = any(not city.land.contains(Point(x, z)) for x, z in _rect_points(cx, cz, sx, sz, yaw))
    return min(lo - 1.0, -1.0) if wet else lo - 1.0


def _wheel(acc, city):
    """1. Giant observation wheel and its terminal beside Turn 18-19."""
    fx, fz = _way_center(city, FLYER_WAY, (-133.0, -260.8))
    fy = float(city.terrain_height(np.array([fx]), np.array([fz]))[0])
    podium_h = 15.0
    yaw_w = 0.35
    cw, sw = math.cos(yaw_w), math.sin(yaw_w)
    foot = _footing(city, fx, fz, 62.0, 44.0, yaw_w)
    top_stone = fy + podium_h - 0.1
    acc.add_box(STONE_LIGHT, fx, (foot + top_stone) * 0.5, fz, 54.0, top_stone - foot, 38.0, yaw=yaw_w, col=(0.76, 0.78, 0.80, 1))
    # glazed gallery and terminal atrium around the podium, panes at pane size
    top_glass = fy + 12.75
    acc.add_box(GLASS_TOWER, fx, (foot + top_glass) * 0.5, fz, 62.0, top_glass - foot, 44.0, yaw=yaw_w, col=(0.82, 0.88, 0.94, 1), tile=GLASS_TILE)
    acc.add_box(WHITE_STEEL, fx, fy + podium_h + 0.3, fz, 58.0, 0.8, 41.0, yaw=yaw_w, col=(0.90, 0.91, 0.93, 1))
    wheel_r = 74.0
    hub_y = fy + podium_h + wheel_r + 4.0
    ax_u = np.array([cw, 0.0, -sw])    # in-wheel horizontal direction
    ax_n = np.array([sw, 0.0, cw])     # wheel axle axis
    hub_a = np.array([fx, hub_y, fz]) - ax_n * 5.0
    hub_b = np.array([fx, hub_y, fz]) + ax_n * 5.0
    for sign in (-1.0, 1.0):
        hub = hub_a if sign < 0 else hub_b
        foot1 = np.array([fx, fy + podium_h - 1.0, fz]) + ax_n * (sign * 11.0) - ax_u * 26.0
        foot2 = np.array([fx, fy + podium_h - 1.0, fz]) + ax_n * (sign * 11.0) + ax_u * 26.0
        acc.add_beam(WHITE_STEEL, foot1, hub, 2.6, 2.6)
        acc.add_beam(WHITE_STEEL, foot2, hub, 2.6, 2.6)
    acc.add_beam(WHITE_STEEL, hub_a - ax_n * 2.0, hub_b + ax_n * 2.0, 3.2, 3.2)
    n_caps = 28
    for i in range(n_caps):
        th0 = 2.0 * math.pi * i / n_caps
        th1 = 2.0 * math.pi * (i + 1) / n_caps
        p0 = np.array([0.0, math.sin(th0), 0.0]) * wheel_r + ax_u * (math.cos(th0) * wheel_r)
        p1 = np.array([0.0, math.sin(th1), 0.0]) * wheel_r + ax_u * (math.cos(th1) * wheel_r)
        for off_n, hub in ((-4.2, hub_a), (4.2, hub_b)):
            c0 = np.array([fx, hub_y, fz]) + p0 + ax_n * off_n
            c1 = np.array([fx, hub_y, fz]) + p1 + ax_n * off_n
            acc.add_beam(WHITE_STEEL, c0, c1, 1.1, 1.1)
            if i % 2 == 0:
                acc.add_beam(WHITE_STEEL, hub, c0, 0.45, 0.45, col=(0.82, 0.85, 0.88, 1))
        cap_c = np.array([fx, hub_y, fz]) + (p0 + p1) * 0.5 * 1.02
        acc.add_beam(WHITE_STEEL, cap_c - ax_n * 4.2, cap_c + ax_n * 4.2, 0.5, 0.5)
        acc.add_box(GLASS_TOWER, cap_c[0], cap_c[1], cap_c[2], 4.2, 4.0, 7.6, yaw=yaw_w, col=(0.82, 0.90, 0.96, 1))


def _towers(acc, city):
    """2. Three leaning slab towers under one roof deck, across the bay."""
    towers = [_way_center(city, w, fb) for w, fb in zip(MBS_WAYS, [(-442.3, -994.0), (-389.7, -885.9), (-355.2, -784.9)])]
    towers.sort(key=lambda p: -p[1])                       # north to south along the waterfront
    H = 194.0
    yaw = math.atan2(towers[-1][0] - towers[0][0], towers[-1][1] - towers[0][1])
    line = np.array([math.sin(yaw), math.cos(yaw)])        # along the row of towers
    perp = np.array([math.cos(yaw), -math.sin(yaw)])       # across it: the two slabs of a tower lean along this

    def spread(y):
        return 13.0 * (1.0 - 0.52 * (min(max(y / H, 0.0), 1.0) ** 1.15))

    def ring(c, half_p, half_l, y):
        return [(c[0] + perp[0] * a + line[0] * b, y, c[1] + perp[1] * a + line[1] * b)
                for a, b in ((half_p, half_l), (-half_p, half_l), (-half_p, -half_l), (half_p, -half_l))]

    for tx, tz in towers:
        foot = _footing(city, tx, tz, 40.0, 46.0, yaw)
        ys = [foot] + [H * t for t in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9)] + [H + 0.6]     # the top runs 0.6 m into the deck
        c0 = np.array([tx, tz])
        for sign in (-1.0, 1.0):
            acc.add_loft(GLASS_TOWER, [ring(c0 + perp * (sign * spread(y)), 4.75, 21.0, y) for y in ys],
                         col=(0.86, 0.90, 0.95, 1), tile=GLASS_TILE, cap_first=False, cap_last=False)
        # the glazed core between the two slabs, set back from their ends: one building, not two planks
        acc.add_loft(GLASS_TOWER, [ring(c0, max(spread(y) - 4.45, 0.8), 18.5, y) for y in ys],
                     col=(0.60, 0.68, 0.78, 1), tile=GLASS_TILE, cap_first=False, cap_last=False)

    # the roof deck: rests on all three towers and ends 12 m and 26 m past the outer ones
    mid = np.mean(np.array(towers), 0)
    fwd = _unit(np.array(towers[0]) - np.array(towers[-1]))
    side = np.array([-fwd[1], fwd[0]])
    along = [float((np.array(p) - mid) @ fwd) for p in towers]
    stern, prow = min(along) - 21.0 - 12.0, max(along) + 21.0 + 26.0
    rings = []
    for k in range(17):
        f = k / 16.0
        a = stern + (prow - stern) * f
        w = 15.0 * math.sin(math.pi * (0.14 + 0.74 * f)) + 4.0          # half width: a boat-shaped plan
        c = mid + fwd * a
        rings.append([(c[0] - side[0] * w, H, c[1] - side[1] * w), (c[0] + side[0] * w, H, c[1] + side[1] * w),
                      (c[0] + side[0] * w, H + 6.0, c[1] + side[1] * w), (c[0] - side[0] * w, H + 6.0, c[1] - side[1] * w)])
    acc.add_loft(WHITE_STEEL, rings, col=(0.84, 0.85, 0.87, 1))


def _lotus(acc, city):
    """A low drum with ten rising petals at the water's edge (visual only, more than 500 m from the track)."""
    ax, az = _way_center(city, ARTSCIENCE_WAY, (-545.0, -765.0))
    foot = _footing(city, ax, az, 44.0, 44.0)

    def drum(y):
        return [(ax + math.cos(2 * math.pi * k / 12) * 21.0, y, az + math.sin(2 * math.pi * k / 12) * 21.0) for k in range(12)]

    acc.add_loft(STONE_LIGHT, [drum(foot), drum(8.5)], cap_first=False, cap_last=True)
    for k in range(10):
        ang = 2.0 * math.pi * k / 10.0
        pet_r = 21.0 if k % 2 == 0 else 15.0
        pet_h = 34.0 if k % 2 == 0 else 25.0
        base = np.array([ax + math.cos(ang) * 7.0, 8.0, az + math.sin(ang) * 7.0])
        tip = np.array([ax + math.cos(ang) * pet_r, 8.0 + pet_h, az + math.sin(ang) * pet_r])
        u = _unit(tip - base)
        right = _unit(np.cross(np.array([0.0, 1.0, 0.0]), u))
        up2 = np.cross(u, right)

        def sec(p, w, h):
            return [p - right * w - up2 * h, p + right * w - up2 * h, p + right * w + up2 * h, p - right * w + up2 * h]

        acc.add_loft(WHITE_STEEL, [sec(base, 4.5, 2.25), sec(tip, 1.6, 0.7)], col=(0.94, 0.94, 0.93, 1))


def _footbridge(acc, city, stats):
    """A curved footbridge with two helical rails, from shore to shore on piers. The November 27 one began in the
    middle of the water and ended inside a building; the line is the same, the ends are now the two shores."""
    from shapely.geometry import Point
    p0, p1 = np.array([-435.0, -520.0]), np.array([-465.0, -695.0])
    d = _unit(p1 - p0)
    ts = np.arange(-220.0, 260.0, 2.0)
    land = np.array([city.land.contains(Point(*(p0 + d * t))) for t in ts])
    k = int(np.argmin(np.abs(ts - 30.0)))                  # 30 m along the old line: open water
    if land[k]:
        stats['footbridge'] = 'not built: no water where the bridge was'
        return
    a = k
    while a > 0 and not land[a]:
        a -= 1
    b = k
    while b < len(ts) - 1 and not land[b]:
        b += 1
    if not land[a] or not land[b]:
        stats['footbridge'] = 'not built: no shore within reach'
        return
    ta, tb = float(ts[a]) - 6.0, float(ts[b]) + 6.0        # 6 m onto each shore
    ends = [p0 + d * ta, p0 + d * tb]
    ye = [float(city.terrain_height(np.array([e[0]]), np.array([e[1]]))[0]) + 0.25 for e in ends]
    n = max(6, int(round((tb - ta) / 8.0)))
    side = np.array([-d[1], d[0]])
    deck, top = [], []
    for i in range(n + 1):
        f = i / n
        c = ends[0] + (ends[1] - ends[0]) * f
        y = ye[0] + (ye[1] - ye[0]) * f + 2.4 * math.sin(math.pi * f)
        top.append(np.array([c[0], y, c[1]]))
        deck.append([(c[0] - side[0] * 3.0, y - 0.8, c[1] - side[1] * 3.0), (c[0] + side[0] * 3.0, y - 0.8, c[1] + side[1] * 3.0),
                     (c[0] + side[0] * 3.0, y, c[1] + side[1] * 3.0), (c[0] - side[0] * 3.0, y, c[1] - side[1] * 3.0)])
    acc.add_loft(STONE_LIGHT, deck, col=(0.75, 0.76, 0.78, 1), top_col=(0.52, 0.50, 0.47))
    s3 = np.array([side[0], 0.0, side[1]])
    for phase in (0.0, math.pi):
        prev = None
        for i in range(n + 1):
            ang = 2.0 * math.pi * 2.5 * i / n + phase
            p = top[i] + s3 * (math.cos(ang) * 3.4) + np.array([0.0, 2.2 + math.sin(ang) * 1.9, 0.0])
            if prev is not None:
                acc.add_beam(ALUM_DOME, prev, p, 0.5, 0.5)
            prev = p
    piers = 0
    yaw = math.atan2(d[0], d[1])
    for i in range(1, n):
        c = ends[0] + (ends[1] - ends[0]) * (i / n)
        if i % 3 == 0 and not city.land.contains(Point(c[0], c[1])):
            yb = top[i][1] - 0.8
            acc.add_box(STONE_LIGHT, c[0], (yb - 1.0) * 0.5, c[1], 1.6, yb + 1.0, 1.6, yaw=yaw, col=(0.70, 0.71, 0.72, 1))
            piers += 1
    for e, y in zip(ends, ye):                              # a landing block on each shore
        lo = _footing(city, e[0], e[1], 8.0, 6.0, yaw)
        acc.add_box(STONE_LIGHT, e[0], (lo + y) * 0.5, e[1], 8.0, y - lo, 6.0, yaw=yaw, col=(0.72, 0.73, 0.74, 1))
    stats['footbridge'] = dict(length_m=round(tb - ta, 1), piers=piers,
                               ends=[[round(float(v), 1) for v in e] for e in ends])


def _halls(acc, city):
    """3. Two domed halls beside Esplanade Drive: a glazed hall on a stone plinth under a roof slab, the dome on it."""
    for wid, fb, yaw_d in ((256163011, (-1008.4, -264.0), -0.35), (256163012, (-966.8, -163.5), 0.25)):
        ex, ez = _way_center(city, wid, fb)
        ey = float(city.terrain_height(np.array([ex]), np.array([ez]))[0])
        foot = _footing(city, ex, ez, 48.0, 56.0, yaw_d)
        _, ghi = _ground(city, ex, ez, 48.0, 56.0, yaw_d)
        slab = ey + 11.5
        plinth = min(max(ey, ghi) + 1.0, slab - 5.0)        # the plinth rises 1 m above the highest ground around it
        acc.add_box(STONE_LIGHT, ex, (foot + plinth) * 0.5, ez, 48.0, plinth - foot, 56.0, yaw=yaw_d, col=(0.70, 0.70, 0.69, 1))
        acc.add_box(GLASS_TOWER, ex, (plinth + slab) * 0.5, ez, 46.8, slab - plinth, 54.8, yaw=yaw_d, col=(0.72, 0.78, 0.84, 1), tile=GLASS_TILE)
        acc.add_box(WHITE_STEEL, ex, slab + 0.5, ez, 48.0, 1.0, 56.0, yaw=yaw_d, col=(0.80, 0.81, 0.82, 1))
        # the dome stays inside the roof slab (24 x 30 m radii overhung the 48 x 56 m hall by 2 m at each end)
        acc.add_dome(ALUM_DOME, ex, slab + 1.0, ez, 22.5, 17.5, 26.5, yaw=yaw_d, col=(0.86, 0.88, 0.90, 1))


def _arch_bridge(acc, track):
    """4. Twin white steel arches over the first bridge of the lap (Fullerton Road), stone piers at both ends."""
    if len(np.nonzero(track.bridge)[0]) <= 10:
        return
    runs = track.runs(track.bridge)
    a_br, b_br = runs[0]
    span_len = max(b_br - a_br, 10)
    steps_a = 14

    def edge(si, side, out):
        lat = side * (track.barrier_left[si] if side > 0 else track.barrier_right[si]) + side * out
        return track.xz[si] + track.left[si] * lat

    for side in (+1.0, -1.0):
        pts_arch = []
        for k in range(steps_a + 1):
            f = k / float(steps_a)
            si = int(round(a_br + f * span_len)) % track.n
            xz = edge(si, side, 0.65)
            pts_arch.append(np.array([xz[0], track.y[si] + 1.6 + 8.8 * math.sin(math.pi * f), xz[1]]))
        for k in range(steps_a):
            acc.add_beam(WHITE_STEEL, pts_arch[k], pts_arch[k + 1], 0.55, 0.65, col=(0.94, 0.94, 0.93, 1))
        for k in range(2, steps_a - 1, 2):
            si = int(round(a_br + k / float(steps_a) * span_len)) % track.n
            xz = edge(si, side, 0.65)
            acc.add_beam(WHITE_STEEL, np.array([xz[0], track.y[si] + 0.5, xz[1]]), pts_arch[k], 0.25, 0.25, col=(0.90, 0.91, 0.92, 1))
    for k in (5, 7, 9):                                     # overhead ribs at the crest (>= 7.5 m above the road)
        f = k / 14.0
        si = int(round(a_br + f * span_len)) % track.n
        arch_y = track.y[si] + 1.6 + 8.8 * math.sin(math.pi * f)
        pL, pR = edge(si, +1.0, 0.65), edge(si, -1.0, 0.65)
        acc.add_beam(WHITE_STEEL, np.array([pL[0], arch_y, pL[1]]), np.array([pR[0], arch_y, pR[1]]), 0.45, 0.50, col=(0.94, 0.94, 0.93, 1))
    for end_s in (a_br, b_br):
        si = end_s % track.n
        for side in (+1.0, -1.0):
            xz = edge(si, side, 1.6)
            acc.add_box(STONE_LIGHT, xz[0], track.y[si] * 0.5 + 1.2, xz[1], 2.2, track.y[si] + 3.2, 2.4)


def _viaduct(acc, city, stats):
    """5. Elevated highway viaduct across the bay mouth south of Turn 17: a box girder with parapets on a pier every
    36 m, an abutment on the hill at the south end, and at the north end a ramp down to the shore where it meets the
    circuit's fence line (the carriageway is closed for the race). Same line and deck level as the November 27 plank."""
    from shapely.geometry import Point
    nodes = np.array([(-310.0, -860.0), (-295.0, -680.0), (-292.0, -500.0), (-302.0, -340.0)])
    seg = np.linalg.norm(np.diff(nodes, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])

    def at(s):
        return np.array([np.interp(s, cum, nodes[:, 0]), np.interp(s, cum, nodes[:, 1])])

    TOP, DEPTH, HALF, GRADE, KEEP = 22.3, 2.6, 10.0, 0.11, 18.0
    # the north end: the last place on the line whose deck stays KEEP m from the track's barrier line
    s_end = float(cum[-1])
    while s_end > cum[-1] - 120.0 and city.carve.distance(Point(*at(s_end))) < KEEP + HALF:
        s_end -= 2.0
    e = at(s_end)
    y_end = float(city.terrain_height(np.array([e[0]]), np.array([e[1]]))[0]) + 0.35
    ramp = (TOP - y_end) / GRADE

    def top_y(s):
        f = min(max((s_end - s) / ramp, 0.0), 1.0)
        return y_end + (TOP - y_end) * (f * f * (3.0 - 2.0 * f))           # eased at both ends: a vertical curve

    def frame(s):
        a, b = at(max(s - 1.0, 0.0)), at(min(s + 1.0, float(cum[-1])))
        d = _unit(b - a)
        return at(s), d, np.array([d[1], -d[0]])                           # centre, along, across

    stations = [float(s) for s in np.arange(0.0, s_end - 3.0, 6.0)] + [s_end]
    girder, rail_l, rail_r = [], [], []
    for s in stations:
        c, d, x = frame(s)
        y = top_y(s)

        def P(off, dy):
            return (c[0] + x[0] * off, y + dy, c[1] + x[1] * off)

        girder.append([P(-HALF, 0.0), P(HALF, 0.0), P(HALF, -0.6), P(4.6, -DEPTH), P(-4.6, -DEPTH), P(-HALF, -0.6)])
        rail_l.append([P(-HALF, 0.0), P(-HALF + 0.35, 0.0), P(-HALF + 0.35, 1.05), P(-HALF, 1.05)])
        rail_r.append([P(HALF - 0.35, 0.0), P(HALF, 0.0), P(HALF, 1.05), P(HALF - 0.35, 1.05)])
    # the carriageway is worn asphalt (the stone material is light: the tone comes from the vertex colour)
    acc.add_loft(STONE_LIGHT, girder, col=(0.74, 0.74, 0.73, 1), top_col=(0.30, 0.30, 0.31))
    acc.add_loft(STONE_LIGHT, rail_l, col=(0.82, 0.82, 0.80, 1))
    acc.add_loft(STONE_LIGHT, rail_r, col=(0.82, 0.82, 0.80, 1))
    piers = 0
    for s in np.arange(30.0, s_end - 6.0, 36.0):
        c, d, x = frame(float(s))
        under = top_y(float(s)) - DEPTH
        wet = not city.land.contains(Point(c[0], c[1]))
        g = float(city.terrain_height(np.array([c[0]]), np.array([c[1]]))[0])
        lo = -1.0 if wet else g - 1.0
        if under - (0.0 if wet else g) < 2.0:
            continue                                                       # the ramp is at the ground here
        yaw = math.atan2(d[0], d[1])
        acc.add_box(STONE_LIGHT, c[0], (lo + under) * 0.5, c[1], 6.4, under - lo, 1.8, yaw=yaw, col=(0.68, 0.69, 0.70, 1))
        acc.add_box(STONE_LIGHT, c[0], under - 0.2, c[1], 9.6, 1.4, 2.4, yaw=yaw, col=(0.72, 0.73, 0.73, 1))
        piers += 1
    for s in (0.0, s_end):                                                  # abutments: the deck ends ON something
        c, d, x = frame(float(s))
        yt = top_y(float(s))
        yaw = math.atan2(d[0], d[1])
        lo = _footing(city, c[0], c[1], 2 * HALF, 7.0, yaw)
        acc.add_box(STONE_LIGHT, c[0], (lo + yt) * 0.5, c[1], 2 * HALF + 1.2, yt - lo, 7.0, yaw=yaw, col=(0.70, 0.70, 0.69, 1))
    stats['viaduct'] = dict(length_m=round(s_end, 1), piers=piers, ramp_m=round(float(ramp), 1),
                            north_end=[round(float(e[0]), 1), round(float(e[1]), 1)], north_end_y=round(y_end, 2),
                            north_end_to_barrier_m=round(float(city.carve.distance(Point(e[0], e[1]))), 1))


def _memorial(acc, city):
    """6. Four slender white shafts on a stone base overlooking Turn 7."""
    mx, mz = _way_center(city, WAR_MEMORIAL_WAY, (-1058.2, 133.0))
    my = float(city.terrain_height(np.array([mx]), np.array([mz]))[0])
    foot = _footing(city, mx, mz, 22.0, 22.0)
    _, ghi = _ground(city, mx, mz, 22.0, 22.0)
    top = max(my, ghi) + 1.7
    acc.add_box(STONE_LIGHT, mx, (foot + top) * 0.5, mz, 22.0, top - foot, 22.0)
    for ox in (-3.2, 3.2):
        for oz in (-3.2, 3.2):
            acc.add_beam(WHITE_STEEL, (mx + ox, top - 0.4, mz + oz), (mx + ox * 0.55, my + 67.0, mz + oz * 0.55),
                         2.4, 2.4, col=(0.92, 0.92, 0.90, 1))


def build_landmarks(city, bucket, track):
    acc = _Acc()
    stats = {}
    _wheel(acc, city)
    _towers(acc, city)
    _lotus(acc, city)
    _footbridge(acc, city, stats)
    _halls(acc, city)
    _arch_bridge(acc, track)
    _viaduct(acc, city, stats)
    _memorial(acc, city)
    acc.flush(bucket, stats, 'landmark_tris')
    print('landmarks built:', stats, flush=True)
    return stats
