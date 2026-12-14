#!/usr/bin/env python3
"""Road height profile corrector for the circuit track builders (November 26 2026).

Two faults in a height profile throw a fast car into the air like a speed breaker, although no single triangle of the
road is steep. Both were measured in Play with Tools/surface_step_scan_nov26.py + surface_crest_analyze_nov26.py:

1. SHARP CRESTS. The builders hold the grade under MAX_GRADE by swapping a Gaussian-smoothed profile in over a hard
   mask; the swap leaves a kink at the mask's edge. Interlagos had a crest of 111 m radius on a 300 km/h climb and one
   of 96 m; Monaco one of 84 m straight after the tunnel. A crest unloads a car by v^2 / R: several g there.
2. PINCHED APEX. Every row of the road is level from edge to edge, so in a tight corner on a climb the whole rise of
   the centre line's arc is squeezed into the much shorter inner edge. Baku turn 7 (centre radius about 7 m, 5 % grade)
   had an inside kerb climbing at 18 % for 1.5 m.

sanitize() fixes both on the centre-line profile, so every strip built from it (road, kerbs, run-off, walls) stays
consistent:
  - pinch: the centre grade is limited so the inner drivable edge stays under EDGE_GRADE; the rise that is taken out
    of the corner is handed to the 20 m either side (a level landing through a hairpin, as on a real road);
  - crests: wherever v^2 / R exceeds unload_limit(v) at the speed the plan curvature allows (60 % of the car's weight
    plus an assumed downforce), the profile is smoothed with a soft weight (no hard mask, so no new kink) until it
    does not. Gentle real hills are left alone.
The lap stays closed and the profile away from the corrected windows is unchanged to the millimetre.

Use from a Track class once self.y, self.kappa and self.width exist:
    from track_profile_sanitize_nov26 import sanitize
    self.y = sanitize(self.y, STEP, self.kappa, self.width / 2.0 + KERB_W, name='Monaco')
"""
import numpy as np
from scipy import ndimage

G = 9.81
EDGE_GRADE = 0.10      # steepest the inner drivable edge may climb through a tight corner
UNLOAD_G = 0.60        # largest crest unloading (v^2 / R, in g) left in the profile
BASE = 6.0             # m, half-baseline the crest curvature is measured over (same as the Play analyser)
MAX_SHIFT = 0.90       # m, the most a point of the profile may move; reported when reached


def _gauss(a, sigma):
    return ndimage.gaussian_filter1d(np.asarray(a, float), sigma, mode='wrap')


def speed_estimate(kappa, step, lat_g=2.5, vmax=85.0, brake_g=4.5, accel_g=1.2):
    """Speed (m/s) a car can carry at each station: lateral grip in the corners, braking before and traction after."""
    k = np.abs(_gauss(kappa, max(1.0, 4.0 / step)))
    v = np.minimum(vmax, np.sqrt(lat_g * G / np.maximum(k, 1e-4)))
    n = len(v)
    for _ in range(2):
        for i in range(2 * n - 1, -1, -1):
            j = i % n
            v[j] = min(v[j], np.sqrt(v[(j + 1) % n] ** 2 + 2 * brake_g * G * step))
        for i in range(2 * n):
            j = i % n
            v[j] = min(v[j], np.sqrt(v[(j - 1) % n] ** 2 + 2 * accel_g * G * step))
    return v


def crest_unload(y, v, step):
    """v^2 / R in g on crests (0 elsewhere), curvature over +-BASE."""
    k = max(1, int(round(BASE / step)))
    L = k * step
    curv = (np.roll(y, -k) - 2 * y + np.roll(y, k)) / (L * L)
    return np.where(curv < 0, -curv * v * v / G, 0.0)


def _pinch(y, step, g_allow, protect):
    g = np.roll(y, -1) - y
    lim = g_allow * step
    for _ in range(600):
        over = g - np.clip(g, -lim, lim)
        if protect is not None:
            over = np.where(protect, 0.0, over)
        if np.abs(over).max() < 2e-6:
            break
        g = g - over + _gauss(over, 20.0 / step)
    out = y[0] + np.concatenate([[0.0], np.cumsum(g)[:-1]])
    return out


def unload_limit(v):
    """Crest unloading (g) a car tolerates at speed v with a margin: 60 % of its weight plus downforce. The downforce
    model is an assumption for this class of car (2.5 times its weight at 306 km/h, growing with v^2), not a
    measurement of the game's aerodynamics."""
    return UNLOAD_G * (1.0 + 2.5 * (np.asarray(v, float) / 85.0) ** 2)


def edge_share(xz, left, inner_off, step):
    """Share of the corner radius under the inner drivable edge (0 on a straight, 1 where the rows meet), measured
    as how much shorter the inner edge's step is than the centre line's. A smoothed curvature misses a short sharp
    corner (Baku turn 7 read 0.35 that way and is 0.73)."""
    xz = np.asarray(xz, float)
    left = np.asarray(left, float)
    fwd = np.roll(xz, -1, 0) - xz
    worst = np.ones(len(xz))
    for side in (+1.0, -1.0):
        p = xz + left * (side * inner_off)[:, None]
        seg = np.roll(p, -1, 0) - p
        along = (seg * fwd).sum(1) / np.maximum(np.linalg.norm(fwd, axis=1), 1e-9)
        worst = np.minimum(worst, np.maximum(along, 0.0) / step)
    return 1.0 - np.clip(_gauss(worst, 1.0 / step), 0.0, 1.0)


def sanitize(y, step, kappa, inner_off, name='', protect=None, quiet=False, xz=None, left=None):
    y0 = np.asarray(y, float).copy()
    n = len(y0)
    kappa = np.asarray(kappa, float)
    inner_off = np.broadcast_to(np.asarray(inner_off, float), (n,))
    v = speed_estimate(kappa, step)
    if xz is not None and left is not None:
        used = edge_share(xz, left, inner_off, step)
    else:
        used = np.abs(_gauss(kappa, max(1.0, 2.0 / step))) * inner_off  # share of the corner radius under the inner edge
    g_allow = np.where(used > 0.33, EDGE_GRADE * np.maximum(0.12, 1.0 - used), np.inf)
    edge_before = np.abs(np.roll(y0, -1) - y0) / step / np.maximum(0.12, 1.0 - np.minimum(used, 0.999))
    unload_before = crest_unload(y0, v, step)
    allow = unload_limit(v)

    out = _pinch(y0, step, g_allow, protect)
    capped = False
    for _ in range(500):
        u = crest_unload(out, v, step)
        hot = u > allow
        if protect is not None:
            hot &= ~protect
        if not hot.any():
            break
        w = np.clip(_gauss(hot.astype(float), 10.0 / step) * 4.0, 0.0, 1.0)
        if protect is not None:
            w = np.where(protect, 0.0, w)
        trial = out + w * (_gauss(out, 4.0 / step) - out)
        if np.abs(trial - y0).max() > MAX_SHIFT:
            capped = True
            break
        out = trial
    out = _pinch(out, step, g_allow, protect)
    # the cumulative sum may carry a constant offset: most of the lap is untouched, so the median change is that offset
    out = out - np.median(out - y0)

    if not quiet:
        d = out - y0
        edge_after = np.abs(np.roll(out, -1) - out) / step / np.maximum(0.12, 1.0 - np.minimum(used, 0.999))
        unload_after = crest_unload(out, v, step)
        tight = used > 0.33
        print('[profile %s] crest unloading over the limit, worst ratio %.2f -> %.2f (1.00 = at the limit) | inner-edge grade in tight corners worst %.1f %% -> %.1f %% | '
              'largest height change %.3f m%s' % (
                  name, (unload_before / allow).max(), (unload_after / allow).max(),
                  (edge_before[tight].max() * 100 if tight.any() else 0.0),
                  (edge_after[tight].max() * 100 if tight.any() else 0.0), np.abs(d).max(),
                  ' (MAX_SHIFT reached: a crest was left partly corrected)' if capped else ''))
        moved = np.abs(d) > 0.03
        if moved.any():
            idx = np.where(moved)[0]
            runs = [[idx[0], idx[0]]]
            for i in idx[1:]:
                if i - runs[-1][1] > 15:
                    runs.append([i, i])
                else:
                    runs[-1][1] = i
            for a, b in runs:
                seg = d[a:b + 1]
                print('[profile %s]   s %5.0f..%5.0f m: height change %+.3f..%+.3f m, speed there ~%3.0f km/h, tightest share of radius %.2f'
                      % (name, a * step, b * step, seg.min(), seg.max(), v[a:b + 1].max() * 3.6, used[a:b + 1].max()))
    return out


if __name__ == '__main__':
    print(__doc__)
