"""Monaco rebuild: mesh accumulation helpers (October 10 2026). Unity world space, metres (x east, y up, z north).

A Bucket gathers triangles per (material, tile) so large surfaces are split into ~TILE m pieces for culling.
Normals are authored explicitly; the GLB writer fixes winding from them, so callers never worry about handedness.
"""
from collections import defaultdict

import numpy as np

TILE = 160.0


class Bucket:
    def __init__(self, tile=TILE):
        self.tile = tile
        # key -> [pos chunks, nrm chunks, uv chunks, idx chunks, count, colour chunks (None = white)]
        self.data = defaultdict(lambda: [[], [], [], [], 0, []])

    def key(self, material, center):
        if self.tile is None:
            return (material, 0, 0)
        return (material, int(np.floor(center[0] / self.tile)), int(np.floor(center[2] / self.tile)))

    def add(self, material, pos, nrm, uv, idx, center=None, col=None):
        """col: optional vertex colours, linear RGBA in 0..1, (N, 4) or one (4,) for every vertex. glTFast multiplies
        the base colour by COLOR_0 (tint, baked occlusion). Chunks without colours are written white."""
        pos = np.asarray(pos, np.float64).reshape(-1, 3)
        if len(pos) == 0:
            return
        nrm = np.asarray(nrm, np.float64).reshape(-1, 3)
        uv = np.asarray(uv, np.float64).reshape(-1, 2)
        idx = np.asarray(idx, np.int64).reshape(-1, 3)
        if center is None:
            center = pos.mean(0)
        d = self.data[self.key(material, center)]
        d[0].append(pos)
        d[1].append(nrm)
        d[2].append(uv)
        d[3].append(idx + d[4])
        d[5].append(None if col is None else np.broadcast_to(np.asarray(col, np.float64).reshape(-1, 4), (len(pos), 4)))
        d[4] += len(pos)

    def parts(self):
        """Yields (name, [part]) per tile, one part per material."""
        by_tile = defaultdict(list)
        for (mat, tx, tz), d in self.data.items():
            if d[4] == 0:
                continue
            part = dict(material=mat, positions=np.concatenate(d[0]), normals=np.concatenate(d[1]),
                        uvs=np.concatenate(d[2]), indices=np.concatenate(d[3]))
            if any(c is not None for c in d[5]):
                part['colors'] = np.concatenate([np.ones((len(p), 4)) if c is None else c for p, c in zip(d[0], d[5])])
            by_tile[(tx, tz)].append(part)
        for (tx, tz), parts in sorted(by_tile.items()):
            # Unity meshes from glTFast handle 32-bit indices, but keep pieces moderate for culling.
            yield '%d_%d' % (tx, tz), parts

    def triangle_count(self):
        return sum(sum(len(i) for i in d[3]) for d in self.data.values())


def ribbon(bucket, material, A, B, nA, nB, uA, uB, v, chunk=None):
    """Quad strip between polylines A and B (each (N,3)); per-row normals nA/nB (N,3) or (3,); u scalars, v (N,)."""
    A = np.asarray(A, float)
    B = np.asarray(B, float)
    n = len(A)
    if n < 2:
        return
    nA = np.broadcast_to(np.asarray(nA, float), A.shape)
    nB = np.broadcast_to(np.asarray(nB, float), B.shape)
    v = np.asarray(v, float)
    step = chunk or n
    for a in range(0, n - 1, step):
        b = min(n, a + step + 1)
        k = b - a
        pos = np.concatenate([A[a:b], B[a:b]])
        nrm = np.concatenate([nA[a:b], nB[a:b]])
        uv = np.concatenate([np.stack([np.full(k, uA), v[a:b]], -1), np.stack([np.full(k, uB), v[a:b]], -1)])
        i = np.arange(k - 1)
        idx = np.concatenate([np.stack([i, i + 1, k + i], -1), np.stack([i + 1, k + i + 1, k + i], -1)])
        bucket.add(material, pos, nrm, uv, idx)


def grid_surface(bucket, material, rows, normals, us, v, chunk=None):
    """rows: (N, M, 3) points (N along, M across), normals (N, M, 3), us (M,), v (N,). Quads between neighbours."""
    rows = np.asarray(rows, float)
    N, M, _ = rows.shape
    step = chunk or N
    for a in range(0, N - 1, step):
        b = min(N, a + step + 1)
        k = b - a
        pos = rows[a:b].reshape(-1, 3)
        nrm = np.asarray(normals, float)[a:b].reshape(-1, 3)
        uu, vv = np.meshgrid(us, v[a:b])
        uv = np.stack([uu.ravel(), vv.ravel()], -1)
        ii, jj = np.meshgrid(np.arange(k - 1), np.arange(M - 1), indexing='ij')
        p0 = (ii * M + jj).ravel()
        idx = np.concatenate([np.stack([p0, p0 + M, p0 + 1], -1), np.stack([p0 + 1, p0 + M, p0 + M + 1], -1)])
        bucket.add(material, pos, nrm, uv, idx)


def box(bucket, material, center, size, yaw=0.0, uv_scale=1.0, faces='all'):
    """Axis box rotated by yaw (radians, Unity yaw: clockwise from +z). size = (sx, sy, sz). center = bottom centre."""
    cx, cy, cz = center
    sx, sy, sz = size
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    hx, hz = sx / 2, sz / 2
    corners = np.array([[-hx, 0, -hz], [hx, 0, -hz], [hx, 0, hz], [-hx, 0, hz]])
    quads = []
    if faces in ('all', 'sides', 'no_bottom'):
        for k in range(4):
            a, b = corners[k], corners[(k + 1) % 4]
            mid = (a + b) / 2
            n = mid / np.linalg.norm(mid) if np.linalg.norm(mid) > 0 else np.array([0, 0, 1.0])
            n = np.array([n[0], 0, n[2]])
            n = n / np.linalg.norm(n)
            L = np.linalg.norm(b - a)
            quads.append(([a, b, b + [0, sy, 0], a + [0, sy, 0]], n, [(0, sy), (L, sy), (L, 0), (0, 0)]))
    if faces in ('all', 'no_bottom', 'top'):
        quads.append(([corners[0] + [0, sy, 0], corners[1] + [0, sy, 0], corners[2] + [0, sy, 0], corners[3] + [0, sy, 0]],
                      np.array([0, 1.0, 0]), [(0, 0), (sx, 0), (sx, sz), (0, sz)]))
    if faces == 'all':
        quads.append(([corners[0], corners[3], corners[2], corners[1]], np.array([0, -1.0, 0]),
                      [(0, 0), (0, sz), (sx, sz), (sx, 0)]))
    pos, nrm, uv, idx = [], [], [], []
    for q, n, quv in quads:
        base = len(pos)
        for p, t in zip(q, quv):
            pos.append(R @ np.asarray(p, float) + [cx, cy, cz])
            nrm.append(R @ n)
            uv.append((t[0] / uv_scale, t[1] / uv_scale))
        idx += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    bucket.add(material, pos, nrm, uv, idx)


def polygon_flat(bucket, material, poly, height_fn, tile, normal=(0, 1, 0), flip=False):
    """Triangulate a shapely Polygon (constrained Delaunay) at heights height_fn(x, z) -> y; planar UV / tile."""
    import shapely
    from shapely.geometry import Polygon, MultiPolygon
    geoms = poly.geoms if isinstance(poly, MultiPolygon) else [poly]
    for g in geoms:
        if g.is_empty or g.area < .05:
            continue
        tris = shapely.constrained_delaunay_triangles(g)
        pts, idx = [], []
        index = {}
        for t in tris.geoms:
            c = list(t.exterior.coords)[:3]
            tri = []
            for x, z in c:
                k = (round(x, 4), round(z, 4))
                if k not in index:
                    index[k] = len(pts)
                    pts.append((x, z))
                tri.append(index[k])
            idx.append(tri)
        if not idx:
            continue
        P = np.array(pts)
        Y = np.asarray(height_fn(P[:, 0], P[:, 1]), float)
        pos = np.stack([P[:, 0], Y, P[:, 1]], -1)
        nrm = np.broadcast_to(np.asarray(normal, float), pos.shape)
        uv = np.stack([P[:, 0] / tile, P[:, 1] / tile], -1)
        bucket.add(material, pos, nrm, uv, np.array(idx))
