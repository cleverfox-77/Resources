"""Marina Bay (Singapore) pit complex (November 27 2026), modeled directly on baku_pit_nov17.py.

Pit lane runs parallel to the main Republic Boulevard straight on the LEFT side (+lateral, Marina Bay waterfront
side): flat entry/exit ribbons, outer wall splayed around the lane, nose-to-nose concrete pit wall with foam
attenuators, level terrain platform under the modern cantilevered Singapore Pit Building, muted box markings
(Singapore_PitDecals), and 3-bay per-box garage tiling (no logos, text, or team colours).
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / 'SourceData' / 'Singapore' / 'build'
TEX = BUILD / 'textures'
DESIGN_JSON = BUILD / 'pit_design.json'

# Republic Boulevard pit complex (s wraps around 0; T19 apex ~4685, T1 apex ~291)
ENTRY_REF = 4725         # entry line leaves track edge along T19 exit straight (~215 m before s=0)
EXIT_REF = 250           # exit line merges back before T1 braking zone at s=291
FAST = 3.5
MAIN_W = 8.2
TAPER_GROW = 42.0
WALL_GAP = 0.6
NOSE_CLEAR = 0.6
APRON_LINE = 7.75
EDGE_LINE = 0.3
PLATFORM_BACK = 4.0
PLATFORM_BLEND = 8.0
PLATFORM_DROP = 0.06
DECAL_DY = 0.02
GARAGE_BAYS = 3
DEFAULT_PITCH = 22.0

MATERIALS_EXTRA = {
    'Monaco_PitDecals': dict(base='srgb_singapore_pitdecals.png', roughness=0.8, alpha='BLEND', role='ignore'),
    'Monaco_PitGarage': dict(base='srgb_singapore_pit_garage.png', roughness=0.72, role='ignore'),
    'Monaco_PitBannerBack': dict(base=None, color=(0.072, 0.074, 0.076, 1.0), roughness=0.85, role='ignore'),
}
DECALS = 'Monaco_PitDecals'

UV_WHITE = (0.0, 0.0, 1.0, 1 / 16)
UV_YELLOW = (0.0, 1 / 16, 1.0, 2 / 16)
UV_RUBBER = (0.0, 0.25, 0.25, 0.5)
UV_OIL = (0.25, 0.25, 0.5, 0.5)
UV_DUST = (0.5, 0.25, 0.75, 0.5)
LINE_TILE = 8.0


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _tg():
    import singapore_trackgeo_nov27 as tg
    return tg


class Design(object):
    pass


def design(track):
    d = getattr(track, '_pit_design', None)
    if d is not None:
        return d
    tg = _tg()
    assert tg.PIT_SIDE == 1, 'Singapore pit is on the left of travel'
    n = track.n
    U0 = ENTRY_REF - n
    uF = int(tg.PIT_FROM) - n
    uT = int(tg.PIT_TO)
    U1 = EXIT_REF
    u = np.arange(U0, U1 + 1)
    i = u % n
    bar = track.barrier_left[i].astype(float)
    half = track.width[i] / 2.0
    li_rib = bar + tg.WALL_T + 0.1
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    li = np.maximum(gaussian_filter1d(maximum_filter1d(li_rib, 61, mode='nearest'), 10.0, mode='nearest'), li_rib)
    fc = li + FAST / 2.0
    ent, ext = u < uF, u > uT
    main = ~ent & ~ext
    kF, kT = uF - U0, uT - U0
    p = fc.copy()
    a0, b1 = half[0] - 2.6, half[-1] - 2.6
    p[ent] = a0 + (fc[kF] - a0) * smoothstep((u[ent] - U0) / float(uF - U0))
    p[ext] = fc[kT] + (b1 - fc[kT]) * smoothstep((u[ext] - uT) / float(U1 - uT))
    grow = np.where(ent, smoothstep((u - (uF - TAPER_GROW)) / TAPER_GROW),
                    np.where(ext, smoothstep(((uT + TAPER_GROW) - u) / TAPER_GROW), 1.0))
    eo = np.where(main, li + MAIN_W, p + 2.75 + (MAIN_W - FAST / 2.0 - 2.75) * grow)
    ow = np.maximum(bar, eo + WALL_GAP)
    rib_out = np.where(main, li + MAIN_W, ow)
    rib = rib_out > li_rib + 0.3
    clear = p - 1.0 - (bar + tg.WALL_T)
    ok = clear >= NOSE_CLEAR
    k_nose_e = kF
    for k in range(kF - 1, -1, -1):
        if not ok[k]:
            break
        k_nose_e = k
    k_nose_x = kT
    d = Design()
    d.n, d.U0, d.U1, d.uF, d.uT = n, U0, U1, uF, uT
    d.u, d.i, d.bar, d.half, d.li, d.fc, d.p = u, i, bar, half, li, fc, p
    d.li_rib = li_rib
    d.ent, d.ext, d.main, d.eo, d.ow, d.rib_out, d.rib = ent, ext, main, eo, ow, rib_out, rib
    d.y = track.y[i].astype(float)
    d.nose_e, d.nose_x = int(u[k_nose_e]), int(u[k_nose_x])
    d.wall_depart_e = int(u[np.nonzero(ent & (ow > bar + 1e-3))[0][0]]) if (ent & (ow > bar + 1e-3)).any() else uF
    lastx = np.nonzero(ext & (ow > bar + 1e-3))[0]
    d.wall_return_x = int(u[lastx[-1]]) if len(lastx) else uT
    d.span = (U0 % n, U1)
    track._pit_design = d
    return d


def left_lateral(track, base_bar):
    d = design(track)
    lat = np.asarray(base_bar, float).copy()
    exists = np.ones(track.n, bool)
    lat[d.i] = np.maximum(lat[d.i], d.ow)
    exists[d.i[d.main & (d.u > d.uF) & (d.u < d.uT)]] = False
    return lat, exists


def pit_wall_mask(track):
    d = design(track)
    m = np.zeros(track.n, bool)
    m[d.i[(d.u >= d.nose_e) & (d.u <= d.nose_x)]] = True
    return m


def design_points(track):
    d = design(track)
    return np.stack([track.xz[d.i, 0] + track.left[d.i, 0] * d.p, d.y,
                     track.xz[d.i, 1] + track.left[d.i, 1] * d.p], -1)


def write_design(track, path=DESIGN_JSON):
    d = design(track)
    pts = design_points(track)
    out = dict(
        note='Singapore pit lane design line (fast-lane centre in driving order, 1 m stations).',
        stations=dict(start=int(d.U0 % d.n), pitFrom=int(d.uF % d.n), pitTo=int(d.uT), end=int(d.U1),
                      noseEntry=int(d.nose_e % d.n), noseExit=int(d.nose_x),
                      wallDepart=int(d.wall_depart_e % d.n), wallReturn=int(d.wall_return_x)),
        pit_lane=[dict(x=round(float(q[0]), 3), y=round(float(q[1]), 3), z=round(float(q[2]), 3)) for q in pts])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(out, indent=1), encoding='ascii')
    tmp.replace(path)
    return out['stations']


def _band_polygon(track, d, mask, lo, hi):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    ks = np.nonzero(mask)[0]
    if len(ks) == 0:
        return Polygon()
    runs = np.split(ks, np.nonzero(np.diff(ks) > 1)[0] + 1)
    for r in runs:
        if len(r) < 2:
            continue
        ii = d.i[r]
        A = track.xz[ii] + track.left[ii] * lo[r][:, None]
        B = track.xz[ii] + track.left[ii] * hi[r][:, None]
        for k in range(len(r) - 1):
            q = Polygon([A[k], A[k + 1], B[k + 1], B[k]])
            if not q.is_valid:
                q = q.buffer(0)
            polys.append(q)
    return unary_union(polys).buffer(0)


def garage_back(d):
    tg = _tg()
    return d.li + MAIN_W + tg.GARAGE_D


def hole_polygon(track):
    d = design(track)
    return _band_polygon(track, d, d.rib, d.bar + 0.3, d.rib_out + 0.05)


def footprint_polygon(track, extra=1.0):
    d = design(track)
    hi = np.where(d.main, garage_back(d) + extra, np.maximum(d.ow, d.bar) + 1.0 + extra)
    return _band_polygon(track, d, np.ones(len(d.u), bool), d.bar, hi)


class Platform(object):
    def __init__(self, track):
        from scipy.spatial import cKDTree
        d = design(track)
        self.d = d
        self.track = track
        self.xz = track.xz[d.i]
        self.tree = cKDTree(self.xz)
        self.back = np.where(d.main, garage_back(d) + PLATFORM_BACK, np.maximum(d.ow, d.bar) + 1.5)

    def weight(self, x, z):
        d, t = self.d, self.track
        P = np.stack([np.asarray(x, float).ravel(), np.asarray(z, float).ravel()], -1)
        dist, k = self.tree.query(P)
        ii = d.i[k]
        rel = P - self.xz[k]
        lat = (rel * t.left[ii]).sum(1)
        along = (rel * t.fwd[ii]).sum(1)
        back = self.back[k]
        wl = np.where(lat < d.bar[k] - 0.2, 0.0,
                      np.where(lat <= back, 1.0, smoothstep((back + PLATFORM_BLEND - lat) / PLATFORM_BLEND)))
        end = (k == 0) | (k == len(d.u) - 1)
        wa = np.where(end, smoothstep((15.0 - np.abs(along)) / 15.0), 1.0)
        w = wl * wa
        w = np.where(dist > back + PLATFORM_BLEND + 5.0, 0.0, w)
        y = d.y[k] - PLATFORM_DROP
        return w.reshape(np.shape(x)), y.reshape(np.shape(x))


def load_boxes(path):
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return [dict(x=float(b['x']), y=float(b['y']), z=float(b['z']), yaw=float(b['yaw'])) for b in data.get('boxes', [])] or None


def box_stations(track, boxes):
    from scipy.spatial import cKDTree
    d = design(track)
    tree = cKDTree(track.xz[d.i])
    out = []
    for b in boxes:
        _, k = tree.query([b['x'], b['z']])
        ii = d.i[k]
        rel = np.array([b['x'], b['z']]) - track.xz[ii]
        out.append((int(k), float(rel @ track.left[ii]), float(rel @ track.fwd[ii])))
    return out


def garage_u(track, idx, seglen, boxes=None):
    if not boxes or len(boxes) < 2:
        return seglen / DEFAULT_PITCH
    d = design(track)
    st = box_stations(track, boxes)
    ks_rows = np.array([(int(s) - d.U0) % d.n for s in idx])
    kb = np.array([k + a for k, _, a in st], float)
    sb = np.interp(kb, ks_rows.astype(float), seglen)
    order = np.argsort(sb)
    sb = sb[order]
    pitch = float(np.mean(np.diff(sb))) if len(sb) > 1 else DEFAULT_PITCH
    ub = np.arange(len(sb)) + 0.5
    u = np.interp(seglen, sb, ub)
    u = np.where(seglen < sb[0], ub[0] - (sb[0] - seglen) / pitch, u)
    u = np.where(seglen > sb[-1], ub[-1] + (seglen - sb[-1]) / pitch, u)
    return u


def build_marks(track, bucket, boxes=None):
    import baku_pit_nov17 as bp
    bp._tg = _tg
    bp.DESIGN_JSON = DESIGN_JSON
    bp.ENTRY_REF, bp.EXIT_REF = ENTRY_REF, EXIT_REF
    bp.LaneHeight.track = None
    return bp.build_marks(track, bucket, boxes=boxes)


def build_noses(track, bucket):
    import baku_pit_nov17 as bp
    bp._tg = _tg
    return bp.build_noses(track, bucket)


def paint_textures(force=False):
    import baku_pit_nov17 as bp
    bp.TEX = TEX
    res = {}
    TEX.mkdir(parents=True, exist_ok=True)
    # Paint using Baku pit procedural drawer and save under Singapore filenames
    bp_map = {
        'srgb_baku_pitdecals_n17.png': 'srgb_singapore_pitdecals.png',
        'srgb_baku_pit_garage_n17.png': 'srgb_singapore_pit_garage.png',
    }
    needed = any(force or not (TEX / dst).exists() for dst in bp_map.values())
    if needed:
        bp.paint_textures(force=True)
        for src, dst in bp_map.items():
            s = TEX / src
            if s.exists():
                import os
                tmp = TEX / (dst + '.tmp')
                tmp.write_bytes(s.read_bytes())
                os.replace(tmp, TEX / dst)
                s.unlink(missing_ok=True)
                res[dst] = str(TEX / dst)
    return res
