"""Marina Bay (Singapore) trackside geometry (November 27 2026): road, 6 mm kerbs, runoff, concrete walls,
catchfences, owner sponsor banners, tyre walls, start line, pit lane and modern 3-storey cantilevered Singapore F1
Pit Building (zero logos/text).
"""
import math

import numpy as np

from monaco_mesh_oct10 import box, grid_surface, ribbon
from singapore_track_nov27 import FENCE_TOP, KERB_W, STEP, gauss_circ
import singapore_pit_nov27 as pit

ROAD_COLS = 3
BANNER_ROWS = 8
BANNER_LEN = 6.0
WALL_H = 1.0
WALL_T = 0.5
BANNER_CLEAR = 25.0
# Pit complex on Republic Blvd LEFT (+1): wraps s=4825..135 (~250 m main garage straight -> 8 boxes)
PIT_FROM, PIT_TO, PIT_W, GARAGE_D, GARAGE_H = 4825.0, 135.0, 8.2, 10.5, 4.8
PIT_SIDE = +1


def banner_mask(track):
    k = np.abs(gauss_circ(track.kappa, 3.0)) > 1.0 / 120.0
    near = gauss_circ(k.astype(float), BANNER_CLEAR / STEP) > 1e-3
    return ~near


def surface_normals(track, idx):
    g = (np.roll(track.y, -1) - np.roll(track.y, 1))[idx] / (2 * STEP)
    f = track.fwd[idx]
    n = np.stack([-g * f[:, 0], np.ones_like(g), -g * f[:, 1]], -1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def s_mask(track, spans):
    m = np.zeros(track.n, bool)
    for a, b in spans:
        if a <= b:
            m[int(a):int(b) + 1] = True
        else:
            m[int(a):] = True
            m[:int(b) + 1] = True
    return m


def linear_runs(mask):
    m = np.concatenate([[False], np.asarray(mask, bool), [False]])
    d = np.diff(m.astype(int))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1))


def ribbon_vertical(bucket, material, base, height, normal, u, v_bottom, v_top):
    base = np.asarray(base, float)
    top = base + [0, height, 0]
    n = len(base)
    for a in range(0, n - 1, 120):
        b = min(n, a + 121)
        k = b - a
        pos = np.concatenate([base[a:b], top[a:b]])
        nrm = np.concatenate([np.broadcast_to(normal, base.shape)[a:b]] * 2)
        uv = np.concatenate([np.stack([u[a:b], np.full(k, v_bottom)], -1),
                             np.stack([u[a:b], np.full(k, v_top)], -1)])
        i = np.arange(k - 1)
        idx = np.concatenate([np.stack([i, i + 1, k + i], -1), np.stack([i + 1, k + i + 1, k + i], -1)])
        bucket.add(material, pos, nrm, uv, idx)


def ribbon_planar(bucket, material, A, B, N, tile, chunk=120):
    A = np.asarray(A, float)
    B = np.asarray(B, float)
    n = len(A)
    Nn = np.broadcast_to(np.asarray(N, float), A.shape) if np.asarray(N).shape[0] != n else np.asarray(N, float)
    for a in range(0, n - 1, chunk):
        b = min(n, a + chunk + 1)
        k = b - a
        pos = np.concatenate([A[a:b], B[a:b]])
        nrm = np.concatenate([Nn[a:b], Nn[a:b]])
        uv = np.stack([pos[:, 0] / tile, pos[:, 2] / tile], -1)
        i = np.arange(k - 1)
        idx = np.concatenate([np.stack([i, i + 1, k + i], -1), np.stack([i + 1, k + i + 1, k + i], -1)])
        bucket.add(material, pos, nrm, uv, idx)


def build(track, bucket, dem, boxes=None):
    stats = {}
    n = track.n
    kerb_flags = (track.kerb_left.astype(float), track.kerb_right.astype(float), track.bridge.astype(float))
    rows_k = track.adaptive(np.arange(n + 1), extra=kerb_flags)
    rows = rows_k % n
    v_road = rows_k * STEP / 8.0
    N = surface_normals(track, rows)

    # --- racing surface ---
    lat = np.linspace(0.5, -0.5, ROAD_COLS)
    pts = np.zeros((len(rows), ROAD_COLS, 3))
    for j, f in enumerate(lat):
        L = track.width[rows] * f
        pts[:, j, 0] = track.xz[rows, 0] + track.left[rows, 0] * L
        pts[:, j, 2] = track.xz[rows, 1] + track.left[rows, 1] * L
        pts[:, j, 1] = track.y[rows]
    grid_surface(bucket, 'Monaco_Asphalt', pts, np.repeat(N[:, None, :], ROAD_COLS, 1),
                 np.linspace(0, 1, ROAD_COLS), v_road, chunk=120)

    # --- kerbs (sleek 6 mm bevel, outer offset clamped to curvature) ---
    from scipy.ndimage import maximum_filter1d
    _dl = np.roll(track.left, -1, 0) - np.roll(track.left, 1, 0)
    _k_mesh = -np.sum(_dl * track.fwd, axis=1) / (2.0 * STEP)
    _k_in = {s: maximum_filter1d(np.maximum(np.maximum(s * _k_mesh, s * track.kappa), 0.0), size=5, mode='wrap')
             for s in (+1, -1)}
    kw = {+1: KERB_W * np.clip(gauss_circ(track.kerb_left.astype(float), 1.2) * 1.6 - 0.3, 0, 1),
          -1: KERB_W * np.clip(gauss_circ(track.kerb_right.astype(float), 1.2) * 1.6 - 0.3, 0, 1)}
    k_inner, k_outer = {}, {}
    for side in (+1, -1):
        hw = track.width / 2.0
        safe_off = np.where(_k_in[side] > 1e-4, 0.72 / np.maximum(_k_in[side], 1e-4), 1e9)
        k_outer[side] = np.minimum(hw + kw[side], safe_off)
        k_w_eff = np.minimum(kw[side], np.maximum(0.45, k_outer[side] - np.maximum(3.6, hw - 0.85)))
        k_inner[side] = np.minimum(hw, k_outer[side] - k_w_eff)
        kw[side] = np.where(kw[side] > 0.01, k_outer[side] - k_inner[side], 0.0)
    track.kerb_width = kw
    for side in (+1, -1):
        for a, b in track.runs(kw[side] > 0.01):
            kk = track.adaptive(np.arange(a, b + 2), max_step=2.0, ang=2.0, extra=(kw[side],), dwidth=0.1)
            idx = kk % n
            prof = [(0.0, 0.0), (0.35, 0.006), (0.65, 0.006), (1.0, 0.0)]
            rws = np.zeros((len(idx), len(prof), 3))
            base_dy = np.where(k_inner[side][idx] < track.width[idx] / 2.0 - 0.01, 0.003, 0.0)
            for j, (fr, dy) in enumerate(prof):
                off = side * (k_inner[side][idx] + kw[side][idx] * fr)
                rws[:, j, 0] = track.xz[idx, 0] + track.left[idx, 0] * off
                rws[:, j, 2] = track.xz[idx, 1] + track.left[idx, 1] * off
                rws[:, j, 1] = track.y[idx] + base_dy + dy * np.clip(kw[side][idx] / KERB_W, 0, 1)
            nn = surface_normals(track, idx)
            grid_surface(bucket, 'Monaco_Kerb', rws, np.repeat(nn[:, None, :], len(prof), 1),
                         np.array([0.0, 0.26, 0.74, 1.0]), kk * STEP / 2.0, chunk=80)
    stats['kerb_m'] = float((kw[1] > 0.01).sum() + (kw[-1] > 0.01).sum()) * STEP

    # --- run-off tarmac ---
    for side in (+1, -1):
        inner = k_inner[side][rows] + kw[side][rows]
        outer_xy, _ = track.barrier_xy(side, rows, extra=1.0)
        outer_tight, _ = track.barrier_xy(side, rows, extra=0.15)
        bar_off = (track.barrier_left if side > 0 else track.barrier_right)[rows]
        ov = track.barrier_override.get(side, {})
        in_ov = np.array([int(r) in ov for r in rows], bool)
        tight = (_k_in[side][rows] * (bar_off + 1.0) > 0.88) & ~in_ov
        outer_xy = np.where(tight[:, None], outer_tight, outer_xy)
        A = np.stack([track.xz[rows, 0] + track.left[rows, 0] * side * inner, track.y[rows],
                      track.xz[rows, 1] + track.left[rows, 1] * side * inner], -1)
        B = np.stack([outer_xy[:, 0], track.y[rows] - 0.005, outer_xy[:, 1]], -1)
        ribbon_planar(bucket, 'Monaco_RunOff', A, B, N, 6.0, chunk=120)

    # --- concrete barriers + debris catchfence + fence posts + owner sponsor banners + tyres ---
    banner_mask_ = banner_mask(track)
    tyre_masks = {+1: track.tyre_left, -1: track.tyre_right}
    stats['tyre_walls'] = len(track.runs(track.tyre_left)) + len(track.runs(track.tyre_right))
    stats['tyre_samples_dropped_no_room'] = track.tyre_dropped
    banner_count = 0
    for side in (+1, -1):
        base_bar = track.barrier_left if side > 0 else track.barrier_right
        specs = [(np.ones(n, bool), base_bar, True)]
        if side == PIT_SIDE:
            lat_l, exists_l = pit.left_lateral(track, base_bar)
            specs = [(exists_l, lat_l, False), (pit.pit_wall_mask(track), base_bar, True)]
        for run_mask, bar, use_ov in specs:
            for a, b in track.runs(run_mask):
                kk = track.adaptive(np.arange(a, b + 2), extra=(banner_mask_.astype(float), tyre_masks[side].astype(float), bar))
                idx = kk % n
                if use_ov:
                    P_xz, inw_2 = track.barrier_xy(side, idx, extra=0.0)
                    P = np.stack([P_xz[:, 0], track.y[idx], P_xz[:, 1]], -1)
                    toward = np.stack([inw_2[:, 0], np.zeros(len(idx)), inw_2[:, 1]], -1)
                else:
                    P = np.stack([track.xz[idx, 0] + track.left[idx, 0] * side * bar[idx], track.y[idx],
                                  track.xz[idx, 1] + track.left[idx, 1] * side * bar[idx]], -1)
                    toward = np.stack([-track.left[idx, 0] * side, np.zeros(len(idx)), -track.left[idx, 1] * side], -1)
                seglen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, [0, 2]], axis=0), axis=1))])
                u = seglen / 4.0
                front = P
                back = P - toward * WALL_T
                ribbon_vertical(bucket, 'Monaco_ConcreteBarrier', front, WALL_H, toward, u, 1, 0)
                ribbon_vertical(bucket, 'Monaco_ConcreteBarrier', back, WALL_H, -toward, u, 1, 0)
                ribbon(bucket, 'Monaco_Concrete', front + [0, WALL_H, 0], back + [0, WALL_H, 0], [0, 1, 0], [0, 1, 0], 0, 0.08, u)
                fence_base = P - toward * 0.25 + [0, WALL_H, 0]
                ribbon_vertical(bucket, 'Monaco_Fence', fence_base, FENCE_TOP - WALL_H, toward, seglen / 2.5, 1, 0)
                last_post_k = -1e9
                for k in np.arange(0, seglen[-1], 5.0):
                    if k - last_post_k < 3.25:
                        continue
                    last_post_k = k
                    p_k = np.array([np.interp(k, seglen, P[:, dim]) for dim in range(3)])
                    t_k = np.array([np.interp(k, seglen, toward[:, dim]) for dim in range(3)])
                    t_k /= max(float(np.linalg.norm(t_k)), 1e-9)
                    yaw = math.atan2(t_k[0], t_k[2])
                    box(bucket, 'Monaco_FencePost', p_k - t_k * 0.3 + [0, WALL_H, 0], (0.09, FENCE_TOP - WALL_H, 0.09), yaw=yaw, faces='sides')
                k = 0.0
                row = (0 if side > 0 else 3)
                while k + BANNER_LEN <= seglen[-1]:
                    ia = min(int(np.searchsorted(seglen, k)), len(idx) - 1)
                    ib = min(int(np.searchsorted(seglen, k + BANNER_LEN)), len(idx) - 1)
                    if banner_mask_[idx[ia]] and banner_mask_[idx[ib]]:
                        d = np.concatenate([[k], seglen[(seglen > k) & (seglen < k + BANNER_LEN)], [k + BANNER_LEN]])
                        bp = np.stack([np.interp(d, seglen, P[:, c]) for c in range(3)], -1)
                        bt = np.stack([np.interp(d, seglen, toward[:, c]) for c in range(3)], -1)
                        bt /= np.maximum(np.linalg.norm(bt, axis=1, keepdims=True), 1e-9)
                        r = (row + banner_count) % BANNER_ROWS
                        uu = (d - k) / BANNER_LEN if side > 0 else 1.0 - (d - k) / BANNER_LEN
                        ribbon_vertical(bucket, 'Monaco_Banner', bp + bt * 0.02 + [0, 0.12, 0], 0.75, bt, uu,
                                        (r + 1) / BANNER_ROWS, r / BANNER_ROWS)
                        banner_count += 1
                    k += BANNER_LEN + (0.0 if banner_count % 4 else 1.0)
                tm = tyre_masks[side][idx]
                for ta, tb in linear_runs(tm):
                    ti = np.arange(ta, min(tb + 2, len(idx)))
                    if len(ti) < 3:
                        continue
                    F = P[ti] + toward[ti] * 0.65
                    tl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(F[:, [0, 2]], axis=0), axis=1))])
                    ribbon_vertical(bucket, 'Monaco_Tyres', F, 1.0, toward[ti], tl / 2.4, 1, 0)
                    ribbon(bucket, 'Monaco_Tyres', F + [0, 1.0, 0], P[ti] + [0, 1.0, 0], [0, 1, 0], [0, 1, 0], 0, 0.1, tl / 2.4)
    stats['banners'] = banner_count

    # --- start line ---
    i0 = 0
    f = np.array([track.fwd[i0, 0], 0, track.fwd[i0, 1]])
    l = np.array([track.left[i0, 0], 0, track.left[i0, 1]])
    c = np.array([track.xz[i0, 0], track.y[i0] + 0.012, track.xz[i0, 1]])
    hw = track.width[i0] / 2.0
    corners = [c + l * hw - f * 0.5, c - l * hw - f * 0.5, c - l * hw + f * 0.5, c + l * hw + f * 0.5]
    bucket.add('Monaco_StartLine', corners, [[0, 1, 0]] * 4, [(0, 1), (1, 1), (1, 0), (0, 0)], [(0, 1, 2), (0, 2, 3)])

    # --- pit complex + modern 3-storey cantilevered Singapore F1 Pit Building (no logos/text) ---
    d = pit.design(track)
    ro_full = np.zeros(n)
    ro_full[d.i] = d.rib_out
    li_full = np.zeros(n)
    li_full[d.i] = d.li_rib

    def edge(k, off):
        ii = d.i[k]
        return np.stack([track.xz[ii, 0] + PIT_SIDE * track.left[ii, 0] * off, d.y[k],
                         track.xz[ii, 1] + PIT_SIDE * track.left[ii, 1] * off], -1)

    rk = np.nonzero(d.rib)[0]
    kk = track.adaptive(d.u[rk], extra=(ro_full, li_full)) - d.U0
    ribbon_planar(bucket, 'Monaco_PitLane', edge(kk, d.li_rib[kk]), edge(kk, d.rib_out[kk]),
                  surface_normals(track, d.i[kk]), 6.0, chunk=120)
    stats['pit_ribbon_m'] = float(len(rk) * STEP)

    mk = np.nonzero(d.main)[0]
    li_s = np.zeros(n)
    li_s[d.i] = d.li
    kk = track.adaptive(d.u[mk], extra=(li_s,)) - d.U0
    idx = d.i[kk]
    away = PIT_SIDE * np.stack([track.left[idx, 0], np.zeros(len(idx)), track.left[idx, 1]], -1)
    front = edge(kk, d.li[kk] + pit.MAIN_W)
    seglen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(front[:, [0, 2]], axis=0), axis=1))])
    # Level 1: 3-bay dark garage doors aligned to boxes
    ribbon_vertical(bucket, 'Monaco_PitGarage', front, GARAGE_H, -away, pit.garage_u(track, idx, seglen, boxes), 1, 0)
    back = front + away * GARAGE_D
    # Level 2 & 3: Signature Singapore Paddock Club tiered white-louvred & glazed upper superstructure + cantilevered wing roof
    upper_h = 6.2
    ribbon_vertical(bucket, 'Monaco_PitBuildingGlass', back, GARAGE_H + upper_h, away, seglen / 8.0, 1, 0)
    # Podium overhang ledge above garages + upper glass facade
    upper_front = front - away * 1.4 + [0, GARAGE_H, 0]
    ribbon_planar(bucket, 'Monaco_Concrete', upper_front, front + [0, GARAGE_H, 0],
                  np.array([[0, -1.0, 0]]), 6.0, chunk=120)
    ribbon_planar(bucket, 'Monaco_Roof', upper_front + [0, 0.35, 0], back + [0, GARAGE_H + 0.35, 0],
                  np.array([[0, 1.0, 0]]), 8.0, chunk=120)
    ribbon_vertical(bucket, 'Monaco_PitBuildingGlass', front + away * 0.8 + [0, GARAGE_H + 0.35, 0], upper_h - 0.35, -away,
                    seglen / 8.0, 1, 0)
    # Cantilevered sculpted steel roof wing over the paddock building & upper terrace
    wing_front = front - away * 2.2 + [0, GARAGE_H + upper_h, 0]
    wing_back = back + away * 1.5 + [0, GARAGE_H + upper_h + 1.2, 0]
    ribbon_planar(bucket, 'Monaco_Roof', wing_front, wing_back, np.array([[0, 1.0, 0]]), 8.0, chunk=120)
    ribbon_planar(bucket, 'Monaco_Concrete', wing_front - [0, 0.3, 0], wing_back - [0, 0.3, 0],
                  np.array([[0, -1.0, 0]]), 8.0, chunk=120)
    ribbon_vertical(bucket, 'Monaco_Concrete', wing_front - [0, 0.3, 0], 0.3, -away, seglen / 6.0, 1, 0)
    # End caps closing the pit building cleanly
    for end, sgn in ((0, -1), (len(idx) - 1, 1)):
        fwd = np.array([track.fwd[idx[end], 0], 0, track.fwd[idx[end], 1]]) * sgn
        q = [front[end], back[end], back[end] + [0, GARAGE_H + upper_h, 0], front[end] + [0, GARAGE_H + upper_h, 0]]
        bucket.add('Monaco_PitBuildingGlass', q, [fwd] * 4, [(0, 1), (1, 1), (1, 0), (0, 0)], [(0, 1, 2), (0, 2, 3)])

    stats['pit_noses'] = pit.build_noses(track, bucket)
    stats['pit_design'] = dict(split_ref=int(d.U0 % n), pit_from=int(d.uF % n), pit_to=int(d.uT), end_ref=int(d.U1),
                               nose_entry=int(d.nose_e % n), nose_exit=int(d.nose_x),
                               wall_depart=int(d.wall_depart_e % n), wall_return=int(d.wall_return_x))
    stats['pit_m'] = float(s_mask(track, [(PIT_FROM, PIT_TO)]).sum() * STEP)
    return stats
