#!/usr/bin/env python3
"""Production painter (November 9 2026) for the road layers of the six kept circuits. Offline only; writes under SourceData/Content_nov09/road/out.

    py -I -B road_layers_nov09.py shared              RoadMicro_a, RoadMicro_normal, RoadMid
    py -I -B road_layers_nov09.py lap <Circuit>...    <Circuit>_lap.png
    py -I -B road_layers_nov09.py base <Circuit>...   neutral base strips, street, run-off, pit asphalt, decals, Austin paint
    py -I -B road_layers_nov09.py all                 everything above
Started from design/road/road_proto.py (its Lap.paint), then tuned against Blender renders of the shipped GLBs.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common_nov09 as C  # noqa: E402
from common_nov09 import smooth, lum, gauss_circ, gauss2, noise, fbm, save, save_lin, save_srgb, tex_path, srgb2lin, lin2srgb  # noqa: E402
import glbgrid  # noqa: E402

OUTL = C.OUT / C.LAYERS

LOOK = {
    'Monaco':        dict(seed=11, patch_n=120, patch_len=(1.5, 9.), patch_w=(.8, 3.6), sections=(80, 240), sec_tone=.030, tar=70, rubber=.75, dust=.55, skids=1.2, seam=2, dustc=(.225, .222, .215)),
    'Baku':          dict(seed=23, patch_n=85, patch_len=(2., 14.), patch_w=(1., 5.), sections=(120, 420), sec_tone=.028, tar=45, rubber=.65, dust=.70, skids=1.0, seam=2, dustc=(.260, .245, .215)),
    'Interlagos':    dict(seed=31, patch_n=22, patch_len=(4., 18.), patch_w=(1.5, 6.), sections=(180, 600), sec_tone=.024, tar=25, rubber=.85, dust=.60, skids=1.0, seam=1, dustc=(.270, .225, .190)),
    'AustinGP':      dict(seed=41, patch_n=34, patch_len=(4., 20.), patch_w=(2., 7.), sections=(220, 700), sec_tone=.020, tar=12, rubber=.85, dust=.65, skids=1.0, seam=1, dustc=(.300, .270, .220)),
    'SilverstoneGP': dict(seed=53, patch_n=10, patch_len=(4., 16.), patch_w=(2., 6.), sections=(260, 900), sec_tone=.018, tar=8, rubber=.80, dust=.45, skids=.9, seam=1, dustc=(.230, .235, .220)),
    'MonzaGP':       dict(seed=67, patch_n=30, patch_len=(4., 24.), patch_w=(1.5, 6.), sections=(200, 620), sec_tone=.026, tar=30, rubber=.90, dust=.40, skids=1.3, seam=1, dustc=(.225, .215, .190)),
}
BASES = {
    'Monaco': ['srgb_monaco_track_asphalt_ph4.png', 'srgb_monaco_track_asphalt_b_ph4.png'],
    'Baku': ['srgb_baku_track_asphalt_ph4.png'],
    'Interlagos': ['srgb_interlagos_asphalt_albedo.png'],
    'AustinGP': ['srgb_austin_track_asphalt.png', 'srgb_austin_track_asphalt_b.png'],
    'SilverstoneGP': ['srgb_silverstone_track_asphalt.png'],
    'MonzaGP': ['srgb_monza_track_asphalt.png'],
}
STREET = {
    'Monaco': ['srgb_monaco_street_asphalt.png'],
    'Baku': ['srgb_baku_street_asphalt.png'],
    'Interlagos': ['srgb_interlagos_street_asphalt_albedo.png', 'srgb_interlagos_street_asphalt.png', 'srgb_interlagos_runoff_albedo.png'],
    'AustinGP': ['srgb_austin_street_asphalt.png', 'srgb_austin_runoff.png', 'srgb_austin_pit_asphalt.png'],
    'SilverstoneGP': ['srgb_silverstone_street_asphalt.png', 'srgb_silverstone_runoff.png'],
    'MonzaGP': ['srgb_monza_street_asphalt.png', 'srgb_monza_runoff.png'],
}


class Noise:
    def __init__(self, W, H, du, ds, seed):
        self.W, self.H, self.du, self.ds = W, H, du, ds
        self.r = np.random.default_rng(seed)

    def __call__(self, cu, cs):
        """Unit-variance band-limited noise with correlation lengths cu (across) and cs (along), in metres; wraps."""
        w = self.r.standard_normal((self.H, self.W), dtype=np.float32)
        fu = np.fft.rfftfreq(self.W, self.du)
        fs = np.fft.fftfreq(self.H, self.ds)
        F = np.fft.rfft2(w)
        fsg, fug = np.meshgrid(fs, fu, indexing='ij')
        F *= np.exp(-2 * (np.pi ** 2) * ((fug * cu) ** 2 + (fsg * cs) ** 2))
        out = np.fft.irfft2(F, s=(self.H, self.W)).astype(np.float32)
        return out / max(1e-6, out.std())


def ai_line(lap, spacing=4., margin=1.15, max_half=9.5):
    """Python port of Assets/Scripts/AI/F1RacingLine.Optimise, so the rubber is painted where the AI cars drive (review round 1, RL-2). Returns the offset along lap.lv at each 1 m station.
    The game measures each side's limit with raycasts; here the limit is the ribbon's half width on the game's 0.5 m probe grid, less its edge margin."""
    L = lap.L
    count = max(16, int(math.ceil(L / spacing)))
    si = np.arange(count) * L / count
    cx = np.interp(si, lap.s1, lap.ctr[:, 0], period=L).tolist()
    cz = np.interp(si, lap.s1, lap.ctr[:, 2], period=L).tolist()
    lvx = np.interp(si, lap.s1, lap.lv[:, 0], period=L)
    lvz = np.interp(si, lap.s1, lap.lv[:, 1], period=L)
    nrm = np.hypot(lvx, lvz)
    rx, rz = (lvx / nrm).tolist(), (lvz / nrm).tolist()
    lim = np.clip(np.floor(np.interp(si, lap.s1, lap.width1, period=L) * .5 / .5) * .5 - margin, 0., max_half).tolist()
    off = [0.] * count

    def px(i):
        i %= count
        return cx[i] + rx[i] * off[i]

    def pz(i):
        i %= count
        return cz[i] + rz[i] * off[i]

    # Coarse shape: midpoint relaxation with a long reach
    for k in (12, 8, 5):
        for _ in range(40):
            for i in range(count):
                mx = (px(i - k) + px(i + k)) * .5 - cx[i]
                mz = (pz(i - k) + pz(i + k)) * .5 - cz[i]
                t = mx * rx[i] + mz * rz[i]
                off[i] = max(-lim[i], min(lim[i], off[i] + (t - off[i]) * .6))
    # Minimum sum of squared curvature: 4-1-4 Gauss-Seidel, coarse to fine, over-relaxed
    for s, passes in zip((4, 2, 1), (120, 160, 320)):
        for _ in range(passes):
            for i in range(count):
                tx = ((px(i - s) + px(i + s)) * 4. - (px(i - 2 * s) + px(i + 2 * s))) / 6. - cx[i]
                tz = ((pz(i - s) + pz(i + s)) * 4. - (pz(i - 2 * s) + pz(i + 2 * s))) / 6. - cz[i]
                o = tx * rx[i] + tz * rz[i]
                off[i] = max(-lim[i], min(lim[i], off[i] + 1.4 * (o - off[i])))
    e = np.array(off)
    return np.interp(lap.s1, np.append(si, L), np.append(e, e[0]))


def corners_of(lap):
    """Corners of at least 40 degrees: (peak station, the 61 stations around it, inside sign, turn in degrees, radius in m), tightest first."""
    n = lap.n
    ctr = lap.ctr[:, [0, 2]]
    tan = np.roll(ctr, -1, 0) - np.roll(ctr, 1, 0)
    head = np.unwrap(np.arctan2(tan[:, 1], tan[:, 0]))
    k = np.abs(gauss_circ(lap.kappa, 3.))
    used = np.zeros(n, bool)
    out = []
    for i in np.argsort(-k):
        if used[i] or k[i] < .01 or i < 30 or i > n - 31:
            continue
        idx = np.arange(i - 30, i + 31) % n
        dth = (head[(i + 30) % n] - head[(i - 30) % n] + np.pi) % (2 * np.pi) - np.pi
        used[idx] = True
        if abs(np.degrees(dth)) >= 40:
            out.append((i, idx, float(np.sign(lap.kappa[i])), abs(np.degrees(dth)), 1 / k[i]))
    return out


def apex_pull(lap, base, target=1.8, half=38., margin=1.15):
    """The AI line stays wide of some apexes, so rubber would sit mid-road. For each corner whose closest gap to the inside edge exceeds target, adds the excess as a raised-cosine bump at the closest approach; bumps are summed, then clipped to the road."""
    n = lap.n
    add = np.zeros(n)
    for p, idx, inside, turn, radius in corners_of(lap):
        gap = lap.width1[idx] * .5 - base[idx] * inside
        j = int(np.argmin(gap))
        need = float(gap[j] - target)
        if need <= 0:
            continue
        rel = ((np.arange(n) - int(idx[j]) + n // 2) % n - n // 2).astype(float)
        hl = max(22., min(half, radius * math.radians(turn) * .5 + 12.))
        add += need * inside * np.where(np.abs(rel) < hl, .5 + .5 * np.cos(np.pi * rel / hl), 0.)
    lim = lap.width1 * .5 - margin
    return np.clip(base + add, -lim, lim)


class Lap:
    """Station table resampled at 1 m and the lap map (R rubber, G off-line signed, B tone, A patch SDF)."""

    def __init__(self, circuit, W=256, H=8192):
        self.c, self.W, self.H = circuit, W, H
        g, P, UV, _ = glbgrid.road_stations(circuit)
        st = glbgrid.stations_from(P, UV)
        self.L = float(st['s'][-1])
        n = int(round(self.L))
        self.n = n
        si = (np.arange(n) + .5) * self.L / n
        self.s1 = si
        lf = np.stack([np.interp(si, st['s'], st['left'][:, k]) for k in range(3)], -1)
        rt = np.stack([np.interp(si, st['s'], st['right'][:, k]) for k in range(3)], -1)
        self.left_edge, self.right_edge = lf, rt
        self.ctr = (lf + rt) * .5
        lv = (lf - rt)[:, [0, 2]]
        self.width1 = np.linalg.norm(lv, axis=1)
        self.lv = lv / np.maximum(self.width1, 1e-3)[:, None]
        xz = self.ctr[:, [0, 2]]
        d2 = np.roll(xz, -1, 0) + np.roll(xz, 1, 0) - 2 * xz
        ka = np.stack([gauss_circ(d2[:, k], 8.) for k in range(2)], -1)
        self.kappa = (ka * self.lv).sum(-1)     # + curves towards the left side, 1/m
        self.ai = ai_line(self)                 # where the AI cars drive
        self.rl = apex_pull(self, gauss_circ(self.ai, 5.))
        vmax = 90.
        vc = np.minimum(vmax, np.sqrt(45. / np.maximum(np.abs(self.kappa), 1e-4)))
        v = vc.copy()
        for _ in range(2):
            for k in range(n):
                v[k] = min(v[k], math.sqrt(v[k - 1] ** 2 + 2 * 11. * 1.))
            for k in range(n - 1, -1, -1):
                v[k] = min(v[k], math.sqrt(v[(k + 1) % n] ** 2 + 2 * 38. * 1.))
        self.v = v
        self.brake = np.clip(-(np.roll(v, -1) - v) * v / 38., 0, 1)
        self.corner = np.clip(np.abs(self.kappa) * v * v / 45., 0, 1)

    def at(self, a1, si):
        k = np.mod(si, self.L) * self.n / self.L - .5
        a = np.floor(k).astype(int)
        t = (k - a).reshape(-1, *([1] * (a1.ndim - 1)))
        return a1[a % self.n] * (1 - t) + a1[(a + 1) % self.n] * t

    def paint(self):
        c, W, H = self.c, self.W, self.H
        cfg = LOOK[c]
        rng = np.random.default_rng(cfg['seed'])
        ds = self.L / H
        si = (np.arange(H) + .5) * ds
        wid = self.at(self.width1, si)
        u = (np.arange(W) + .5) / W
        latf = (.5 - u)[None, :]            # + left
        lat = latf * wid[:, None]
        nz = Noise(W, H, float(wid.mean() / W), ds, cfg['seed'])
        rl = self.at(self.rl, si)[:, None]
        wander = gauss_circ(rng.standard_normal(H) * 1., 30.) * 2.5
        d = lat - (rl + .28 * wander[:, None])
        corner = gauss_circ(self.at(self.corner, si), 6. / ds)[:, None]
        brake = gauss_circ(self.at(self.brake, si), 4. / ds)[:, None]
        # R: rubber. Broad band plus the two tyre paths; more through corners and braking zones, faint and wider on straights
        sigma = (1.75 - .55 * corner) * np.clip(1. + .24 * nz(.9, 40.), .55, 1.5)     # the band edge is broken, not airbrushed
        band = np.exp(-.5 * (d / sigma) ** 2)
        paths = np.exp(-.5 * ((np.abs(d) - .82) / .22) ** 2)
        work = .42 + .55 * corner + .40 * brake
        streak = np.clip(1. + .16 * nz(.16, 7.) + .12 * nz(.45, 18.), .6, 1.4)
        patchy = np.clip(1. + .45 * nz(.9, 22.), .22, 1.75)
        R = np.clip(work * (.62 * band + .40 * paths * band) * streak * patchy * cfg['rubber'], 0, 1)
        # G: signed off-line state. 0.5 clean; down = dust and fines; up = marbles outside the line
        edge = (.5 - np.abs(latf)) * wid[:, None]
        grit = np.clip(1. + .70 * nz(1.1, 11.) + .45 * nz(.22, 3.), 0, 2.4)
        dust = np.clip(smooth(2.1, 6.0, np.abs(d)) * .50 + np.exp(-edge / .75) * .85, 0, 1) * grit * cfg['dust']
        out_sign = -np.sign(self.at(self.kappa, si))[:, None]
        dout = d * out_sign
        marble = smooth(1.9, 2.8, dout) * (1 - smooth(4.2, 6.2, dout)) * np.clip(corner * 1.6 - .25, 0, 1)
        marble *= np.clip(.8 + .55 * nz(.45, 9.), 0, 1.6)
        G = .5 + .5 * np.clip(marble * .95 - dust * .85, -1, 1)
        # B: tone. .5 neutral; darker = tar, skid, seam (and glossier in the shader)
        tone = np.zeros((H, W), np.float32)
        tone += .030 * nz(3.5, 22.) + .012 * nz(.12, 7.) + .016 * nz(.55, 2.8) + .020 * nz(1.2, 7.)
        pos = 0.
        secs = []
        while pos < self.L:
            ln = float(rng.uniform(*cfg['sections']))
            secs.append((pos, min(self.L, pos + ln)))
            pos += ln
        offs = rng.normal(0, cfg['sec_tone'] * 1.6, len(secs))
        for (a, b), o in zip(secs, offs):
            tone[int(a / ds):int(b / ds) + 1, :] += float(o)
        for k in range(cfg['seam']):
            f = rng.uniform(.26, .74)
            w_lane = .09
            dd = np.abs(lat - (f - .5) * wid[:, None] + 0.04 * nz(.02, 30.)[:, W // 2][:, None])
            tone -= .05 * np.exp(-.5 * (dd / w_lane) ** 2) * np.clip(.4 + .5 * nz(.4, 45.), 0, 1)
        for k in range(cfg['tar']):
            s0 = rng.uniform(0, self.L)
            ln = float(rng.uniform(6., 42.))
            a = int(s0 / ds)
            b = a + max(2, int(ln / ds))
            kk = np.arange(a, b) % H
            lat0 = rng.uniform(-.42, .42)
            w = gauss_circ(rng.standard_normal(len(kk)), 3.5)
            w = np.cumsum(w) * .25
            w = w - np.linspace(w[0], w[-1], len(w))
            lk = lat0 * wid[kk] + w
            for j, kj in enumerate(kk):
                jc = int((.5 - lk[j] / wid[kj]) * W)
                for ju in range(max(0, jc - 2), min(W, jc + 3)):
                    dl = (ju + .5 - (.5 - lk[j] / wid[kj]) * W) * wid[kj] / W
                    tone[kj, ju] -= .13 * math.exp(-.5 * (dl / .065) ** 2)
        zones = np.flatnonzero(gauss_circ(self.brake, 4.) > .28)
        groups = np.split(zones, np.flatnonzero(np.diff(zones) > 15) + 1) if len(zones) else []
        srng = np.random.default_rng(cfg['seed'] + 7001)      # its own stream: tuning the skids later must not move the patches
        for grp in groups:
            if len(grp) < 12:
                continue
            for k in range(int(round(srng.integers(0, 3) * cfg['skids']))):
                b0 = int(srng.uniform(grp[0], grp[-1]))
                ln = float(srng.uniform(4., 18.))
                a = int(b0 * self.L / self.n / ds)
                kk = np.arange(a, a + max(3, int(ln / ds))) % H
                off = srng.normal(0, .9)
                dark = float(srng.uniform(.03, .09))
                gauge = float(srng.uniform(.72, .90))
                yaw = float(srng.uniform(.0175, .052) * srng.choice((-1., 1.)))     # a locked car is never quite straight
                for tt, side in enumerate((-gauge, gauge)):
                    if srng.random() < .6:
                        continue
                    wob = gauss_circ(srng.standard_normal(len(kk)), 5.) * .9
                    t = np.linspace(0., 1., len(kk))
                    fade = np.minimum(t / .08, 1.) * (1. - t) ** 1.4         # bites quickly, then dies away as the tyre comes back
                    lk = rl[kk, 0] + off + side + wob * .3 + yaw * (np.arange(len(kk)) * ds)
                    for j, kj in enumerate(kk):
                        jc = (.5 - lk[j] / wid[kj]) * W
                        for ju in range(max(0, int(jc) - 7), min(W, int(jc) + 8)):
                            dl = (ju + .5 - jc) * wid[kj] / W
                            tone[kj, ju] -= dark * fade[j] * math.exp(-.5 * (dl / .13) ** 2)
        B = np.clip(.5 + tone, .08, .92)
        RANGE = 1.5
        sdf = np.full((H, W), RANGE, np.float32)
        for k in range(cfg['patch_n']):
            s0 = rng.uniform(0, self.L)
            hl = float(rng.uniform(*cfg['patch_len'])) * .5
            hw = float(rng.uniform(*cfg['patch_w'])) * .5
            f = rng.uniform(-.38, .38)
            a = int((s0 - hl - RANGE) / ds)
            b = int((s0 + hl + RANGE) / ds) + 1
            kk = np.arange(a, b) % H
            sr = (np.arange(a, b) + .5) * ds - s0
            lt = lat[kk, :] - f * wid[kk, None]
            dv = np.maximum(np.abs(sr)[:, None] - hl, np.abs(lt) - hw)
            sdf[kk, :] = np.minimum(sdf[kk, :], dv.astype(np.float32))
            B[kk, :] = np.where(dv < 0, np.clip(B[kk, :] + float(rng.normal(-.012, .03)), .08, .92), B[kk, :])
        for a, b in secs[1:]:
            ka = int(a / ds)
            for j in range(-int(RANGE / ds) - 1, int(RANGE / ds) + 2):
                d0 = abs((ka + j + .5) * ds - a) - .5 * 0.05
                sdf[(ka + j) % H, :] = np.minimum(sdf[(ka + j) % H, :], np.float32(d0))
        A = np.clip(.5 + sdf / (2 * RANGE), 0, 1)
        return np.stack([R, G, B, A], -1).astype(np.float32)


# ------------------------------------------------------------------------------------------------------------- shared
def build_shared():
    d = C.scan('asphalt_pit_lane', 'diff')
    n = C.scan('asphalt_pit_lane', 'nor')
    y = lum(d)
    low = gauss2(y, 40.)        # about 4 cm at 1 mm per texel: anything broader than the stones is removed
    rat = np.clip(y / np.maximum(low, 1e-4), .2, 3.5)
    chroma = d / np.maximum(y[..., None], 1e-4)
    chroma = 1 + (chroma - 1) * .30
    a = np.clip(rat[..., None] * chroma * .5, 0, 1)
    # The scan is a warm brown. Each channel's mean is set to exactly .5 so the map adds grain without tinting or darkening the road (it was .495 / .468 / .445).
    a = np.clip(a * (.5 / np.maximum(a.reshape(-1, 3).mean(0), 1e-4))[None, None, :], 0, 1)
    # Keep the 2.0 m tile. Resize in display-safe space, then write as data (linear).
    im = np.asarray(Image.fromarray(np.uint8(np.clip(lin2srgb(a) * 255, 0, 255))).resize((1024, 1024), Image.LANCZOS), np.float32) / 255
    micro = srgb2lin(im)
    save_lin(OUTL / 'RoadMicro_a.png', np.clip(micro * (.5 / np.maximum(micro.reshape(-1, 3).mean(0), 1e-4))[None, None, :], 0, 1))     # exact neutral after the resize
    nm = np.asarray(Image.fromarray(np.uint8(np.clip(n * 255, 0, 255))).resize((1024, 1024), Image.LANCZOS), np.float32) / 255 * 2 - 1
    nm[..., 2] = np.maximum(nm[..., 2], .05)
    nm /= np.maximum(np.linalg.norm(nm, axis=-1, keepdims=True), 1e-6)
    save_lin(OUTL / 'RoadMicro_normal.png', nm * .5 + .5)
    nz = Noise(512, 512, 6 / 512, 6 / 512, 7)
    m1 = .45 * nz(.05, .05) + .4 * nz(.14, .14) + .35 * nz(.40, .40)
    m1 = m1 / m1.std() * .075
    m2 = nz(.10, .10) * .5 + nz(.5, .5) * .5
    m2 = m2 / m2.std() * .13
    mid = np.dstack([.5 + m1, .5 + m2, np.full_like(m1, .5)])
    save_lin(OUTL / 'RoadMid.png', mid)
    print('shared layers written')


def build_lap(circuit):
    lap = Lap(circuit)
    lm = lap.paint()
    # File row 0 (top) is s = L; the bottom row is s = 0, so Unity's v = s / L with V repeat. Column j is u = (j + .5) / 256 (u = 0 is the GLB's u = 0).
    # The painter's column 0 is u = 0 and array row 0 is s = 0, so only the rows are flipped.
    save(OUTL / ('%s_lap.png' % circuit), np.uint8(np.clip(lm[::-1] * 255 + .5, 0, 255)), 'RGBA')
    print(circuit, 'lap L', lap.L, 'width', float(lap.width1.mean()), 'R mean', float(lm[..., 0].mean()))
    return lap.L


# ---------------------------------------------------------------------------------------------------------- base strips
def neutral_strip(path, desat=0.):
    base = C.load_rgb(path)
    H, W = base.shape[:2]
    y = lum(base)
    blur = gauss2(y, 1.2)
    med = float(np.median(blur))
    paint = smooth(med * 1.7, med * 2.5, blur)
    # paint can be dashed; the asphalt colour per column is taken from unpainted texels only
    wgt = (paint < .15).astype(np.float32)
    col = (base * wgt[..., None]).sum(0) / np.maximum(wgt.sum(0)[:, None], 1.)
    kw = np.maximum(wgt.sum(0), 1e-3)
    prof = np.stack([gauss_circ(np.concatenate([col[:, k] * kw, (col[:, k] * kw)[::-1]]), W * .10)[:W] /
                     np.maximum(gauss_circ(np.concatenate([kw, kw[::-1]]), W * .10)[:W], 1e-3) for k in range(3)], -1).astype(np.float32)
    if desat > 0:
        g = lum(prof)[:, None]
        prof = prof + (g - prof) * desat
    # keep only the fine grain of the old strip, at a third of its contrast
    fine = np.clip(y / np.maximum(gauss2(y, 3.), 1e-4) - 1, -.25, .25)
    neutral = prof[None, :, :] * (1 + fine[..., None] * .33)
    if desat > 0:
        g = lum(base)[..., None]
        base = base + (g - base) * desat
    out = neutral * (1 - paint[..., None]) + base * paint[..., None]
    return np.clip(out, 0, 1).astype(np.float32)


def soft_asphalt(path, seed, sat_limit=.08, contrast=1.0):
    """Street, run-off, pit: same mean colour, no hard rectangles or squiggle cracks; soft tonal patches 0.1 to 3 m on a 6 m tile."""
    src = C.load_rgb(path, (1024, 1024))
    mean = src.reshape(-1, 3).mean(0)
    H = W = 1024
    n0 = fbm(H, W, [14., 42., 110., 240.], [.25, .4, .5, .6], seed)            # 8 cm to 1.4 m features at 5.9 mm per texel
    y = 1 + .10 * contrast * n0 + .025 * contrast * noise(H, W, 2.2, 2.2, seed + 3)
    # a few very soft darker blotches where cars park or oil sits
    blot = np.clip(fbm(H, W, [70., 170.], [.5, .7], seed + 5) - 1.05, 0, 2)
    y *= 1 - .10 * contrast * blot
    out = np.clip(y[..., None] * mean, 0, 1)
    s = float(max(mean.max() - mean.min(), 1e-6) / mean.max())
    if s > sat_limit:
        out = out + (lum(out)[..., None] - out) * (1 - sat_limit / s)
    return out.astype(np.float32)


def build_decals(circuit):
    d = C.OUT / circuit
    atlas = {'Monaco': 'srgb_monaco_roadmarks_n4.png', 'Baku': 'srgb_baku_roadmarks_n4.png'}
    if circuit in atlas:
        src = C.load_rgba(tex_path(circuit, atlas[circuit]))
        H, W = src.shape[:2]
        rgb, a = src[..., :3].copy(), src[..., 3].copy()
        S = H // 16
        # skid rows go transparent: the lap map now owns the skids
        a[:4 * S] = 0.
        # crack-seal rows: soft alpha
        a[4 * S:8 * S] *= .55
        # patch cells: no dark rectangle outline: alpha fades in from the rim and the colour comes from the interior
        for x0, x1 in ((0, W // 4), (W // 4, W // 2), (W // 2, 3 * W // 4)):
            y0, y1 = H // 2, 3 * H // 4
            ch, cw = y1 - y0, x1 - x0
            yy = (np.arange(ch) + .5) / ch
            xx = (np.arange(cw) + .5) / cw
            rim = np.minimum.outer(np.minimum(yy, 1 - yy), np.minimum(xx, 1 - xx)).astype(np.float32)
            inner = rim > .12
            base_col = rgb[y0:y1, x0:x1][inner].mean(0)
            nn = noise(ch, cw, 18, 18, x0 + 3)
            rgb[y0:y1, x0:x1] = base_col * (1 + .05 * nn[..., None])
            a[y0:y1, x0:x1] = np.clip(a[y0:y1, x0:x1].max() * .55 * smooth(.05, .24, rim), 0, 1)
        save(d / atlas[circuit], np.uint8(np.clip(np.dstack([rgb, a]), 0, 1) * 255 + .5), 'RGBA')
    if circuit == 'AustinGP':
        name = 'srgb_austin_decal_road.png'
        src = C.load_rgba(tex_path(circuit, name))
        H, W = src.shape[:2]
        rgb, a = src[..., :3].copy(), src[..., 3].copy()
        y = lum(srgb2lin(rgb))
        # rows dominated by thin dark streaks (skid and crack strips), measured per row
        strip = (y < .06) & (a > .05)
        rows = strip.mean(1)
        bad = gauss_circ(np.float64(rows > .04), 2.) > .2
        bright = (y > .25) & (a > .05)
        keep_paint = gauss_circ(np.float64(bright.mean(1) > .02), 1.) > .15
        kill = bad & ~keep_paint
        a[kill] = 0.
        save(d / name, np.uint8(np.clip(np.dstack([rgb, a]), 0, 1) * 255 + .5), 'RGBA')


def muted_paint(path, sat_target, seed, tag):
    """Run-off paint: same tile; desaturated, sun-bleached and scuffed. 4 m tile, 512 px, about 7.8 mm per texel."""
    a = C.load_rgb(path)
    H, W = a.shape[:2]
    mean = a.reshape(-1, 3).mean(0)
    y = lum(mean)
    s = float((mean.max() - mean.min()) / mean.max())
    col = mean if s <= sat_target else mean + (y - mean) * (1 - sat_target / s)
    if tag == 'white':
        col = col * .62
    n = fbm(H, W, [5., 16., 48.], [.3, .5, .7], seed)
    bleach = fbm(H, W, [60., 130.], [.6, .6], seed + 7)
    grain = lum(C.tile_sample(C.scan('asphalt_pit_lane'), H, W, 2, 2))
    grain = np.clip(grain / np.maximum(gauss2(grain, 12.), 1e-4), .4, 2.)
    out = col[None, None, :] * (1 + .085 * n)[..., None] * (grain ** .55)[..., None]
    grey = lum(out)[..., None]
    out = out + (grey - out) * smooth(.2, 1.9, bleach)[..., None] * .55
    # tyre arcs and scuffs: thin dark curved streaks
    rng = np.random.default_rng(seed + 11)
    # Tyre arcs at real scale on a 4 m tile (7.8 mm per texel): pairs 1.6 m apart, each mark about 30 cm wide, soft, faint.
    arcs = np.zeros((H, W), np.float32)
    for k in range(5):
        cx, cy, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.2, 3.) * W
        t0, dt = rng.uniform(0, 6.28), rng.uniform(.12, .28)
        tt = np.linspace(t0, t0 + dt, 4000)
        px, py = cx + r * np.cos(tt), cy + r * np.sin(tt)
        nx_, ny_ = np.cos(tt), np.sin(tt)
        strength = np.sin(np.linspace(0, np.pi, len(tt))) * rng.uniform(.5, 1.)
        for sign in (-1, 1):
            xs = ((px + sign * 102 * nx_).astype(int)) % W
            ys = ((py + sign * 102 * ny_).astype(int)) % H
            np.maximum.at(arcs, (ys, xs), strength)
    arcs = np.clip(gauss2(arcs, 14.) * 34., 0, 1) * np.clip(.7 + .3 * n, 0, 1)
    out = out * (1 - arcs[..., None] * .30)
    return np.clip(out, 0, 1).astype(np.float32)


def build_base(circuit):
    d = C.OUT / circuit
    for name in BASES[circuit]:
        desat = .4 if circuit == 'AustinGP' and name == 'srgb_austin_track_asphalt.png' else 0.
        save_srgb(d / name, neutral_strip(tex_path(circuit, name), desat))
    seed0 = sum(ord(ch) for ch in circuit)
    for i, name in enumerate(STREET[circuit]):
        limit = .08
        cr = 1.0
        if name == 'srgb_interlagos_runoff_albedo.png':
            limit = .10         # was a green, blue and yellow camouflage (sat .22): now grey asphalt with only a trace of the old paint
        if name == 'srgb_austin_runoff.png':
            cr = .9
        save_srgb(d / name, soft_asphalt(tex_path(circuit, name), seed0 + i * 13, limit, cr))
    build_decals(circuit)
    if circuit == 'AustinGP':
        for i, (name, tag) in enumerate((('srgb_austin_paint_red.png', 'red'), ('srgb_austin_paint_navy.png', 'navy'), ('srgb_austin_paint_green.png', 'green'), ('srgb_austin_paint_white.png', 'white'))):
            save_srgb(d / name, muted_paint(tex_path(circuit, name), .34, 200 + i, tag))
    print(circuit, 'base, street, decals written')


def main():
    cmd = sys.argv[1]
    cs = sys.argv[2:] or C.CIRCUITS
    if cmd in ('shared', 'all'):
        build_shared()
    if cmd in ('lap', 'all'):
        for c in cs:
            build_lap(c)
    if cmd in ('base', 'all'):
        for c in cs:
            build_base(c)


if __name__ == '__main__':
    main()
