"""Marina Bay (Singapore) racing surface, kerbs, escape bays and barriers from public data (November 27 2026).

Adapted from baku_track_oct13.py (keeping identical Track interface). Counter-clockwise 4.94 km layout from OSM
relation 421263 with smoothed F1 apex radii, flat coastal terrain + subtle Anderson Bridge rise, Nov 26 profile
sanitizer, sleek 6 mm kerbs, outside tyre barriers where street width permits, and authentic corner escape bays.
"""
import json
import math

import numpy as np

from singapore_geo_nov27 import BUILD

STEP = 1.0

WIDTHS = {
    'Republic Boulevard': 13.5,
    'Raffles Boulevard': 13.0,
    'Bras Basah Road': 12.5,
    'Nicoll Highway': 13.0,
    'Stamford Road': 12.0,
    "Saint Andrew's Road": 12.0,
    'Connaught Drive': 12.0,
    'Fullerton Road': 10.4,
    'Esplanade Drive': 13.0,
    'Raffles Avenue': 13.5,
    'Marina Bay Street Circuit': 13.5,
}
DEFAULT_WIDTH = 12.5
MIN_WIDTH = 9.6
MEDIAN = 1.4
SHARED_RANGE = 24.0
HEIGHT_SIGMA = 22.0
TYRE_RADIUS = 32.0
TYRE_DEPTH = 0.65
TYRE_CLEAR = 0.50
ENVELOPE_WINDOW = 161.0
SIDEWALK = 1.0
KERB_W = 1.2
BARRIER_GAP = 0.8
ARMCO_H = 0.75
FENCE_TOP = 3.95
TUNNEL_CLEAR = 6.0
TUNNEL_SIDE = 1.0
MAX_GRADE = 0.06


def gauss_circ(a, sigma):
    """Circular Gaussian smoothing along axis 0 (sigma in samples)."""
    if sigma <= 0:
        return a.copy()
    r = int(math.ceil(sigma * 3))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    n = len(a)
    pad = np.concatenate([a[-r:], a, a[:r]], axis=0)
    if a.ndim == 1:
        return np.convolve(pad, k, mode='valid')
    return np.stack([np.convolve(pad[:, j], k, mode='valid') for j in range(a.shape[1])], -1)[:n]


class DEM:
    def __init__(self):
        g = np.load(BUILD / 'dem_local.npz')
        self.h = g['height'].astype(np.float64)
        self.x0, self.z0, self.st = float(g['x0']), float(g['z0']), float(g['step'])

    def sample(self, x, z):
        x = np.asarray(x, np.float64)
        z = np.asarray(z, np.float64)
        fx = np.clip((x - self.x0) / self.st, 0, self.h.shape[1] - 1.001)
        fz = np.clip((z - self.z0) / self.st, 0, self.h.shape[0] - 1.001)
        i, j = fx.astype(int), fz.astype(int)
        a, b = fx - i, fz - j
        H = self.h
        v = (H[j, i] * (1 - a) * (1 - b) + H[j, i + 1] * a * (1 - b) +
             H[j + 1, i] * (1 - a) * b + H[j + 1, i + 1] * a * b)
        near = np.where(a < 0.5, np.where(b < 0.5, H[j, i], H[j + 1, i]),
                        np.where(b < 0.5, H[j, i + 1], H[j + 1, i + 1]))
        return np.where(np.isnan(v), near, v)


class Track:
    def __init__(self, dem):
        cl = json.loads((BUILD / 'centreline_osm.json').read_text(encoding='utf-8'))
        corridor = json.loads((BUILD / 'corridor.json').read_text(encoding='utf-8'))
        pts = cl['points']
        P = np.array([[q['x'], q['z']] for q in pts])
        closed = np.vstack([P, P[:1]])
        seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
        s_osm = np.concatenate([[0], np.cumsum(seg)])
        self.osm_length = float(s_osm[-1])
        n = int(round(self.osm_length / STEP))
        ss = np.linspace(0, self.osm_length, n, endpoint=False)
        xy = np.stack([np.interp(ss, s_osm, closed[:, 0]), np.interp(ss, s_osm, closed[:, 1])], -1)
        seg_idx = np.clip(np.searchsorted(s_osm, ss, side='right') - 1, 0, len(pts) - 1)
        # 4.0 m smoothing gives crisp F1 street corner apex radii without losing straight alignment,
        # then locally relax any tight hairpins (e.g. T8/T15) so R >= ~11.2 m everywhere and inner barriers never fold.
        xy = gauss_circ(xy, 4.0 / STEP)
        for _ in range(16):
            d_xy = np.roll(xy, -1, 0) - np.roll(xy, 1, 0)
            f_xy = d_xy / np.maximum(np.linalg.norm(d_xy, axis=1, keepdims=True), 1e-9)
            k_xy = np.abs(f_xy[:, 0] * np.roll(f_xy, -1, 0)[:, 1] - f_xy[:, 1] * np.roll(f_xy, -1, 0)[:, 0]) / STEP
            if k_xy.max() <= 0.088:
                break
            w_tight = np.clip(gauss_circ((k_xy > 0.080).astype(float), 11.0 / STEP) * 2.5, 0.0, 1.0)[:, None]
            xy = xy * (1.0 - w_tight) + gauss_circ(xy, 10.0 / STEP) * w_tight

        cl2 = np.vstack([xy, xy[:1]])
        s2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(cl2, axis=0), axis=1))])
        self.length2d = float(s2[-1])
        n = int(round(self.length2d / STEP))
        self.s = np.linspace(0, self.length2d, n, endpoint=False)
        self.xz = np.stack([np.interp(self.s, s2, cl2[:, 0]), np.interp(self.s, s2, cl2[:, 1])], -1)
        src_idx = seg_idx[np.clip(np.round(self.s / self.length2d * len(seg_idx)).astype(int), 0, len(seg_idx) - 1)]
        self.street = [pts[i]['name'] for i in src_idx]
        self.highway = [pts[i]['highway'] for i in src_idx]
        self.bridge = np.array([bool(pts[i].get('bridge', False)) for i in src_idx])
        tunnel = np.zeros(self.n if hasattr(self, 'n') else n, bool)
        self.n = len(self.s)
        tunnel = self._separate_carriageways(tunnel)
        # Re-map street/bridge onto post-separation n
        pick = np.clip(np.round(self.s / self.length2d * len(src_idx)).astype(int), 0, len(src_idx) - 1)
        self.bridge = np.array([bool(pts[src_idx[k]].get('bridge', False)) for k in pick])

        d = np.roll(self.xz, -1, 0) - np.roll(self.xz, 1, 0)
        self.fwd = d / np.linalg.norm(d, axis=1, keepdims=True)
        self.left = np.stack([-self.fwd[:, 1], self.fwd[:, 0]], -1)
        fs = gauss_circ(self.fwd, 4.0 / STEP)
        fs /= np.linalg.norm(fs, axis=1, keepdims=True)
        fn = np.roll(fs, -1, 0)
        self.kappa = (fs[:, 0] * fn[:, 1] - fs[:, 1] * fn[:, 0]) / STEP

        # --- height (smooth coastal bay terrain + slight bridge decks) ---
        raw = dem.sample(self.xz[:, 0], self.xz[:, 1])
        raw = np.where(np.isfinite(raw), raw, 3.0)
        # Keep reclaimed bayfront roads near 2.8..5.5 m and bridges cleanly above bay water y = 0
        raw = np.clip(raw, 2.8, 6.5)
        from scipy import ndimage
        win = int(ENVELOPE_WINDOW / STEP) | 1
        opened = ndimage.maximum_filter1d(ndimage.minimum_filter1d(raw, win, mode='wrap'), win, mode='wrap')
        fit = gauss_circ(opened, HEIGHT_SIGMA / STEP)
        fit = np.maximum(fit, 3.0)
        # Subtle deck arch on Anderson Bridge & Esplanade Bridge so river passes cleanly underneath
        br_rise = np.where(self.bridge, 1.3, 0.0)
        fit = fit + gauss_circ(br_rise, 18.0 / STEP)
        self.y_raw = raw
        for _ in range(30):
            g = np.abs(np.roll(fit, -1) - np.roll(fit, 1)) / (2 * STEP)
            if g.max() <= MAX_GRADE:
                break
            hot = gauss_circ((g > MAX_GRADE).astype(float), 8.0) > 1e-3
            fit = np.where(hot, gauss_circ(fit, 4.0), fit)
        self.y = fit
        self.tunnel = np.zeros(self.n, bool)
        self.structure_samples = 0

        # --- width ---
        w = np.array([WIDTHS.get(nm, DEFAULT_WIDTH) for nm in self.street])
        cs = corridor['samples']
        cs_s = np.array([q['s'] for q in cs]) / corridor['total'] * self.length2d
        cl_ = np.array([q['left'] for q in cs])
        cr_ = np.array([q['right'] for q in cs])
        cap_l = np.interp(self.s, cs_s, cl_, period=self.length2d)
        cap_r = np.interp(self.s, cs_s, cr_, period=self.length2d)
        med = self.shared_gap / 2.0 - MEDIAN / 2.0 + SIDEWALK
        cap_l = np.where(self.shared_side > 0, np.minimum(cap_l, med), cap_l)
        cap_r = np.where(self.shared_side < 0, np.minimum(cap_r, med), cap_r)
        cap = np.minimum(cap_l, cap_r) - SIDEWALK - 0.3
        w = np.minimum(w, 2.0 * np.maximum(cap, MIN_WIDTH / 2.0))
        w = np.maximum(w, MIN_WIDTH)
        self.width = gauss_circ(w, 8.0 / STEP)

        from track_profile_sanitize_nov26 import sanitize
        self.y_unsanitized = self.y.copy()
        self.y = sanitize(self.y, STEP, self.kappa, self.width / 2.0 + 0.5 * KERB_W,
                          name='Singapore', xz=self.xz, left=self.left)
        self.cap_left, self.cap_right = cap_l, cap_r

        # --- kerbs ---
        self.kerb_left = np.zeros(self.n, bool)
        self.kerb_right = np.zeros(self.n, bool)
        k = self.kappa
        corner = np.abs(k) > 1.0 / 135.0
        for a, b in self.runs(corner):
            if b - a < 4:
                continue
            seg_k = k[np.arange(a, b + 1) % self.n]
            kmax = np.abs(seg_k).max()
            left_turn = seg_k.mean() > 0
            inner = self.kerb_left if left_turn else self.kerb_right
            outer = self.kerb_right if left_turn else self.kerb_left
            for i in range(a - 4, b + 5):
                inner[i % self.n] = True
            if kmax > 1.0 / 68.0:
                start = a + int((b - a) * 0.55)
                for i in range(start, b + 12):
                    outer[i % self.n] = True
        for arr, capside in ((self.kerb_left, cap_l), (self.kerb_right, cap_r)):
            arr &= (capside - SIDEWALK - 0.3 - self.width / 2.0) > KERB_W + 0.35

        # --- barrier offsets (authentic Marina Bay street boulevards + wide corner escape bays) ---
        br_runs = self.runs(self.bridge)
        anderson_core = np.zeros(self.n, bool)
        anderson_mask = np.zeros(self.n, bool)
        if br_runs:
            a_ab, b_ab = br_runs[0]
            for i_ab in range(a_ab, b_ab + 1):
                anderson_core[i_ab % self.n] = True
            for i_ab in range(a_ab - 8, b_ab + 9):
                anderson_mask[i_ab % self.n] = True

        STREET_GAP_L = {
            'Marina Bay Street Circuit': 3.2,
            'Republic Boulevard': 3.4,
            'Raffles Boulevard': 3.6,
            'Bras Basah Road': 3.2,
            'Nicoll Highway': 3.2,
            'Stamford Road': 2.6,
            "Saint Andrew's Road": 3.6,
            'Connaught Drive': 2.6,
            'Fullerton Road': 2.0,
            'Esplanade Drive': 3.2,
            'Raffles Avenue': 3.8,
        }
        STREET_GAP_R = {
            'Marina Bay Street Circuit': 3.2,
            'Republic Boulevard': 3.4,
            'Raffles Boulevard': 3.0,
            'Bras Basah Road': 3.2,
            'Nicoll Highway': 3.2,
            'Stamford Road': 2.6,
            "Saint Andrew's Road": 3.0,
            'Connaught Drive': 3.2,
            'Fullerton Road': 2.2,
            'Esplanade Drive': 3.0,
            'Raffles Avenue': 3.0,
        }
        gap_l = np.array([STREET_GAP_L.get(nm, 3.0) for nm in self.street], float)
        gap_r = np.array([STREET_GAP_R.get(nm, 3.0) for nm in self.street], float)
        # Wide 6-lane Esplanade Bridge deck keeps generous verge; narrow historic Anderson Bridge stays tight.
        esplanade_br = self.bridge & ~anderson_core
        gap_l = np.where(esplanade_br, 2.8, gap_l)
        gap_r = np.where(esplanade_br, 2.8, gap_r)
        # Keep pit-complex left edge tight so pit entry/exit and pit garages remain undisturbed.
        pit_span_pad = (self.s >= 4705.0) | (self.s <= 265.0)
        pit_span_core = (self.s >= 4718.0) | (self.s <= 255.0)
        gap_l = np.where(pit_span_pad, 0.85, gap_l)
        gap_l = np.where(anderson_mask, 0.85, gap_l)
        gap_r = np.where(anderson_mask, 0.85, gap_r)
        gap_l = gauss_circ(gap_l, 10.0)
        gap_r = gauss_circ(gap_r, 10.0)
        gap_l = np.where(pit_span_core, np.minimum(gap_l, 0.85), gap_l)
        gap_l = np.where(anderson_core, np.minimum(gap_l, 0.88), gap_l)
        gap_r = np.where(anderson_core, np.minimum(gap_r, 0.88), gap_r)
        gap_l = gauss_circ(gap_l, 3.0)
        gap_r = gauss_circ(gap_r, 3.0)

        MAX_BARRIER_HALF = 27.0

        def offs(kerb, capside, gap_arr):
            o = self.width / 2.0 + np.where(kerb, KERB_W, 0.0) + gap_arr
            o = np.minimum(o, np.minimum(capside - SIDEWALK, MAX_BARRIER_HALF))
            o = np.maximum(o, self.width / 2.0 + np.where(kerb, KERB_W, 0.0) + 0.35)
            return gauss_circ(o, 3.0)

        self.barrier_left = offs(self.kerb_left, cap_l, gap_l)
        self.barrier_right = offs(self.kerb_right, cap_r, gap_r)
        self.barrier_left = gauss_circ(self.barrier_left, 2.0)
        self.barrier_right = gauss_circ(self.barrier_right, 2.0)

        # Authentic Marina Bay corner escape bays / runoff pockets on outside of heavy-braking & fast turns.
        # Tuple format: (s_center, extra_m, sigma_m). Outer turns use RIGHT for left bends (+k) and LEFT for right bends (-k).
        scale_s = self.length2d / 4901.0
        pocket_r = np.zeros(self.n)
        for s_c, extra_m, sig_m in (
            (285.0, 12.5, 24.0),   # T01 Sheares straight-ahead Republic Blvd escape
            (445.0, 4.5, 16.0),    # T03 exit runoff
            (1658.0, 13.0, 24.0),  # T07 Memorial heavy-braking escape road
            (2060.0, 7.5, 20.0),   # T09 St Andrew's outside runoff
            (2520.0, 8.5, 19.0),   # T10 Padang outside runoff
            (2710.0, 3.5, 12.0),   # T12 approach runoff before Anderson Bridge
            (2903.0, 11.5, 19.0),  # T13 Fullerton / Merlion hairpin escape bay
            (4265.0, 6.5, 18.0),   # T17 outside runoff
            (4552.0, 8.5, 20.0),   # T18 bayfront outside runoff
            (4648.0, 6.0, 18.0),   # T19 final corner exit runoff
        ):
            ds = np.abs(self.s - s_c * scale_s)
            ds = np.minimum(ds, self.length2d - ds)
            pocket_r = np.maximum(pocket_r, extra_m * np.exp(-0.5 * (ds / sig_m) ** 2))
        esplanade_deck_body = esplanade_br & (self.s > 2945.0 * scale_s)
        pocket_r = np.where((self.shared_side != -1) & ~anderson_mask & ~esplanade_deck_body, pocket_r, 0.0)
        cap_r_max = np.minimum(cap_r - SIDEWALK - 0.5, MAX_BARRIER_HALF)
        self.barrier_right = np.minimum(self.barrier_right + pocket_r, np.maximum(self.barrier_right, cap_r_max))
        self.barrier_right = gauss_circ(self.barrier_right, 2.0)

        pocket_l = np.zeros(self.n)
        for s_c, extra_m, sig_m in (
            (378.0, 7.5, 19.0),    # T02 outside runoff
            (815.0, 8.0, 20.0),    # T05 Raffles Blvd entry runoff
            (892.0, 7.0, 18.0),    # T06 outside runoff
            (1874.0, 7.0, 19.0),   # T08 Stamford outside runoff (clamped clear of T14)
            (2654.0, 6.0, 16.0),   # T11 Connaught outside runoff
            (3455.0, 9.5, 21.0),   # T14 Esplanade heavy-braking escape (clamped clear of T8)
            (4198.0, 12.5, 24.0),  # T16 Raffles Ave back-straight heavy-braking escape (outside LEFT)
        ):
            ds = np.abs(self.s - s_c * scale_s)
            ds = np.minimum(ds, self.length2d - ds)
            pocket_l = np.maximum(pocket_l, extra_m * np.exp(-0.5 * (ds / sig_m) ** 2))
        pocket_l = np.where((self.shared_side != +1) & ~anderson_mask & ~esplanade_br & ~pit_span_pad, pocket_l, 0.0)
        cap_l_max = np.minimum(cap_l - SIDEWALK - 0.5, MAX_BARRIER_HALF)
        self.barrier_left = np.minimum(self.barrier_left + pocket_l, np.maximum(self.barrier_left, cap_l_max))
        self.barrier_left = gauss_circ(self.barrier_left, 2.0)

        # Global non-adjacent centerline separation clamp (keeps back-to-back T8/T14 walls >= 3.0 m apart)
        from scipy.spatial import cKDTree
        _tree = cKDTree(self.xz)
        sep_cap_l = np.full(self.n, MAX_BARRIER_HALF, float)
        sep_cap_r = np.full(self.n, MAX_BARRIER_HALF, float)
        for i_s, cand in enumerate(_tree.query_ball_point(self.xz, 48.0)):
            if not cand:
                continue
            j_arr = np.asarray(cand, int)
            along = np.abs(self.s[j_arr] - self.s[i_s])
            along = np.minimum(along, self.length2d - along)
            j_arr = j_arr[along > 60.0]
            if len(j_arr) == 0:
                continue
            vecs = self.xz[j_arr] - self.xz[i_s]
            dists = np.linalg.norm(vecs, axis=1)
            dots = np.sum((vecs / np.maximum(dists[:, None], 1e-6)) * self.left[i_s], axis=1)
            for _side, _cap_arr in ((+1.0, sep_cap_l), (-1.0, sep_cap_r)):
                m_side = _side * dots > 0.25
                if m_side.any():
                    lim_s = float(np.min(np.maximum(self.width[i_s] / 2.0 + 0.9, dists[m_side] * 0.5 - 1.5)))
                    if lim_s < _cap_arr[i_s]:
                        _cap_arr[i_s] = lim_s
        self.barrier_left = np.minimum(self.barrier_left, sep_cap_l)
        self.barrier_right = np.minimum(self.barrier_right, sep_cap_r)
        self.barrier_left = np.minimum(gauss_circ(self.barrier_left, 2.0), sep_cap_l)
        self.barrier_right = np.minimum(gauss_circ(self.barrier_right, 2.0), sep_cap_r)

        # Clamp inner-bend barrier radius to avoid inner perimeter folding on tight corners
        from scipy.ndimage import maximum_filter1d
        _dl = np.roll(self.left, -1, 0) - np.roll(self.left, 1, 0)
        _k_mesh = -np.sum(_dl * self.fwd, axis=1) / (2.0 * STEP)
        for _side, _attr, _sep in ((+1, 'barrier_left', sep_cap_l), (-1, 'barrier_right', sep_cap_r)):
            _kin = maximum_filter1d(np.maximum(np.maximum(_side * _k_mesh, _side * self.kappa), 0.0), size=5, mode='wrap')
            _bar = getattr(self, _attr)
            _lim = np.maximum(5.0, 0.84 / np.maximum(_kin, 1e-4))
            _bar = np.minimum(_bar, _lim)
            _bar = np.minimum(gauss_circ(_bar, 1.0), np.minimum(np.maximum(5.0, 0.86 / np.maximum(_kin, 1e-4)), _sep))
            setattr(self, _attr, np.minimum(_bar, MAX_BARRIER_HALF))

        self._tyre_walls()
        self.barrier_left = np.minimum(self.barrier_left, sep_cap_l)
        self.barrier_right = np.minimum(self.barrier_right, sep_cap_r)
        self.barrier_override = {}
        self.barrier_override_n = {}
        self.length3d = float(np.sum(np.sqrt(np.sum(np.diff(np.vstack([self.xz, self.xz[:1]]), axis=0) ** 2, 1) +
                                             np.diff(np.concatenate([self.y, self.y[:1]])) ** 2)))

    def _tyre_walls(self):
        k = gauss_circ(self.kappa, 2.0)
        want = {+1: np.zeros(self.n, bool), -1: np.zeros(self.n, bool)}
        for a, b in self.runs(np.abs(k) > 1.0 / TYRE_RADIUS):
            seg = k[np.arange(a, b + 1) % self.n]
            side = -1 if seg.mean() > 0 else +1
            want[side][np.arange(a - 15, b + 13) % self.n] = True
        for side in (+1, -1):
            bar = self.barrier_left if side > 0 else self.barrier_right
            kerb = (self.kerb_left if side > 0 else self.kerb_right) * KERB_W
            cap = (self.cap_left if side > 0 else self.cap_right) - SIDEWALK
            need = self.width / 2.0 + kerb + TYRE_CLEAR + TYRE_DEPTH
            ok = want[side] & (cap >= need) & (self.shared_side != side) & ~self.bridge
            target = np.where(ok, np.maximum(bar, need), bar)
            moved = np.minimum(np.maximum(gauss_circ(target, 3.0), np.where(ok, need, bar)), np.maximum(cap, bar))
            moved = np.maximum(moved, bar)
            tyres = ok & (moved - self.width / 2.0 - kerb >= TYRE_DEPTH + TYRE_CLEAR - 0.02)
            if side > 0:
                self.barrier_left, self.tyre_left = moved, tyres
            else:
                self.barrier_right, self.tyre_right = moved, tyres
        self.tyre_dropped = int((want[+1] & ~self.tyre_left).sum() + (want[-1] & ~self.tyre_right).sum())

    def _nearest_other(self, k=60):
        from scipy.spatial import cKDTree
        d, j = cKDTree(self.xz).query(self.xz, k=k, distance_upper_bound=SHARED_RANGE + 6)
        along = np.abs(self.s[np.minimum(j, self.n - 1)] - self.s[:, None])
        along = np.minimum(along, self.length2d - along)
        d = np.where(np.isfinite(d) & (along > 120), d, np.inf)
        best = np.argmin(d, 1)
        dist = d[np.arange(self.n), best]
        idx = np.where(np.isfinite(dist), j[np.arange(self.n), best], -1)
        return dist, idx

    def _separate_carriageways(self, tunnel):
        nominal = np.array([WIDTHS.get(nm, DEFAULT_WIDTH) for nm in self.street])
        self.separation_push = 0.0
        for _ in range(4):
            dist, idx = self._nearest_other()
            has = idx >= 0
            if not has.any():
                break
            need = np.where(has, np.maximum(nominal, nominal[np.maximum(idx, 0)]) + 0.6 + MEDIAN, 0.0)
            short = np.where(has, np.maximum(need - dist, 0.0), 0.0)
            if short.max() < 0.05:
                break
            away = np.where(has[:, None], self.xz - self.xz[np.maximum(idx, 0)], 0.0)
            away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-6)
            push = gauss_circ(away * (short / 2.0)[:, None], 6.0 / STEP)
            self.separation_push = max(self.separation_push, float(np.linalg.norm(push, axis=1).max()))
            xy = self.xz + push
            cl2 = np.vstack([xy, xy[:1]])
            s2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(cl2, axis=0), axis=1))])
            frac_old = s2[:-1] / s2[-1]
            self.length2d = float(s2[-1])
            n = int(round(self.length2d / STEP))
            self.s = np.linspace(0, self.length2d, n, endpoint=False)
            self.xz = np.stack([np.interp(self.s, s2, cl2[:, 0]), np.interp(self.s, s2, cl2[:, 1])], -1)
            pick = np.clip(np.searchsorted(frac_old, self.s / self.length2d, side='right') - 1, 0, len(frac_old) - 1)
            self.street = [self.street[k] for k in pick]
            self.highway = [self.highway[k] for k in pick]
            tunnel = tunnel[pick]
            nominal = nominal[pick]
            self.n = n
        dist, idx = self._nearest_other()
        d0 = np.roll(self.xz, -1, 0) - np.roll(self.xz, 1, 0)
        left = np.stack([-d0[:, 1], d0[:, 0]], -1) / np.linalg.norm(d0, axis=1, keepdims=True)
        has = (idx >= 0) & (dist <= SHARED_RANGE)
        self.shared_gap = np.where(has, dist, np.inf)
        rel = self.xz[np.maximum(idx, 0)] - self.xz
        self.shared_side = np.where(has, np.where((rel * left).sum(1) > 0, 1, -1), 0)
        return tunnel

    def runs(self, mask):
        m = np.asarray(mask, bool)
        n = len(m)
        if m.all():
            return [(0, n - 1)]
        if not m.any():
            return []
        start = int(np.argmin(m))
        out, i = [], 0
        while i < n:
            if m[(start + i) % n]:
                a = start + i
                while i < n and m[(start + i) % n]:
                    i += 1
                b = start + i - 1
                out.append((a % n, a % n + (b - a)))
            else:
                i += 1
        return out

    def adaptive(self, idx, max_step=4.0, ang=1.5, dgrade=0.012, dwidth=0.06, extra=()):
        idx = [int(k) for k in idx]
        if len(idx) <= 2:
            return np.array(idx)
        g = (np.roll(self.y, -1) - np.roll(self.y, 1)) / (2 * STEP)
        arrays = [self.width, self.barrier_left, self.barrier_right] + list(extra)
        keep = [idx[0]]
        last = idx[0]
        for k in idx[1:-1]:
            i, j = k % self.n, last % self.n
            if ((k - last) * STEP >= max_step or
                    math.degrees(math.acos(max(-1.0, min(1.0, float(self.fwd[i] @ self.fwd[j]))))) >= ang or
                    abs(g[i] - g[j]) >= dgrade or any(abs(float(a[i]) - float(a[j])) >= dwidth for a in arrays)):
                keep.append(k)
                last = k
        keep.append(idx[-1])
        return np.array(keep)

    def point(self, i, lateral, dy=0.0):
        i %= self.n
        p = self.xz[i] + self.left[i] * lateral
        return np.array([p[0], self.y[i] + dy, p[1]])

    def route_points(self, spacing=8.0, start_offset=0.0):
        out = []
        m = int(self.length2d // spacing)
        for k in range(m):
            s = (start_offset + k * spacing) % self.length2d
            i = int(s / STEP) % self.n
            f = s / STEP - int(s / STEP)
            a, b = self.point(i, 0), self.point(i + 1, 0)
            out.append(a + (b - a) * f)
        return np.array(out)

    def barrier_xy(self, side, idx, extra=0.0):
        idx = np.asarray(idx, int) % self.n
        bar = self.barrier_left if side > 0 else self.barrier_right
        inward = -self.left[idx] * side
        xy = self.xz[idx] - inward * (bar[idx] + extra)[:, None]
        ov = self.barrier_override.get(side)
        ovn = self.barrier_override_n.get(side)
        if ov:
            for k, i in enumerate(idx):
                ii = int(i)
                if ii in ov:
                    n2 = ovn[ii]
                    inward[k] = n2
                    xy[k] = ov[ii] - n2 * extra
        return xy, inward

    def footprint(self, which='barrier', extra=0.0):
        if which == 'road':
            lo, ro = self.width / 2 + extra, self.width / 2 + extra
            L = self.xz + self.left * lo[:, None]
            R = self.xz - self.left * ro[:, None]
        elif which == 'surface':
            lo = self.width / 2 + np.where(self.kerb_left, KERB_W, 0) + extra
            ro = self.width / 2 + np.where(self.kerb_right, KERB_W, 0) + extra
            L = self.xz + self.left * lo[:, None]
            R = self.xz - self.left * ro[:, None]
        else:
            all_i = np.arange(self.n)
            L, _ = self.barrier_xy(+1, all_i, extra)
            R, _ = self.barrier_xy(-1, all_i, extra)
        import shapely
        L2, R2 = np.roll(L, -1, 0), np.roll(R, -1, 0)
        quads = shapely.polygons(np.stack([L, L2, R2, R, L], 1))
        quads = shapely.make_valid(quads)
        return shapely.union_all(quads).buffer(0)
