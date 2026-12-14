#!/usr/bin/env python3
"""Marina Bay (Singapore) facades: glass CBD curtain walls, colonial Civic District cream plaster/stone,
and tropical commercial/hotel facades (November 27 2026).

Procedural + shared monaco_facade_textures_oct10 helpers. Same atlas layout (REGIONS, BAY_HOLE, RAIL_ROWS, FAR_*)
written atomically under SourceData/Singapore/build/textures/. Zero logos or real brand text.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baku_facade_textures_oct13 as BF  # noqa: E402
from monaco_facade_textures_oct10 import FAR_BAY, FAR_FLOOR, FAR_MH, FAR_MW, band, far_glass, grid, lin, mix, noise, sstep, to_srgb8  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'SourceData' / 'Singapore' / 'build' / 'textures'
BAKU_TEX = ROOT / 'SourceData' / 'Baku' / 'build' / 'textures'
MONACO_TEX = ROOT / 'SourceData' / 'Monaco' / 'build' / 'textures'

ATLAS = 'srgb_singapore_facade_trim_2k.png'
ATLAS_N = 'linear_singapore_facade_trim_n_2k.png'
RAIL = 'srgb_singapore_bld_railing.png'
FAR = {
    'classic_a': 'srgb_singapore_bld_far_classic_a.png',
    'classic_b': 'srgb_singapore_bld_far_classic_b.png',
    'modern': 'srgb_singapore_bld_far_modern.png',
}
ROOF = 'srgb_singapore_roof.png'
ROOF_METAL = 'srgb_singapore_bld_roof_metal.png'


def copy_atomic(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def far_modern_sgd(N=1024, seed=6401):
    """Singapore Marina Centre / Raffles Place curtain-wall tower: crisp silver-aluminum mullions & deep blue-slate glass."""
    X, Y = grid(N, N, FAR_MW, FAR_MH)
    aa = FAR_MW / N * 0.7
    stone_alb = lin((206, 212, 218))[None, None, :] * (1.0 + 0.03 * noise(N, N, seed + 2, beta=1.0, size=(FAR_MW, FAR_MH), hi=4))[..., None]
    img = BF.far_glass_stone(seed, X, Y, aa, stone_alb)
    return to_srgb8(img)


def far_commercial_sgd(N=1024, seed=6421):
    """Singapore modern mid-rise commercial/hotel facade: clean light architectural concrete spandrels & wide ribbon glazing."""
    X, Y = grid(N, N, FAR_MW, FAR_MH)
    aa = FAR_MW / N * 0.7
    wall_alb = lin((216, 216, 214))[None, None, :] * (1.0 + 0.035 * noise(N, N, seed + 1, beta=1.2, size=(FAR_MW, FAR_MH), hi=5))[..., None]
    fy = np.mod(Y, FAR_FLOOR)
    bx = np.mod(X, FAR_BAY)
    bi = (X // FAR_BAY).astype(int) % 4
    fi = (Y // FAR_FLOOR).astype(int) % 4
    wi = bi + 4 * fi
    from monaco_facade_textures_oct10 import box as fbox
    # Wide horizontal glass bands across each bay with narrow aluminum mullions
    opening = fbox(bx - FAR_BAY * 0.5, fy, -FAR_BAY * 0.44, FAR_BAY * 0.44, 0.78, 2.68, aa)
    glass = far_glass(bx - FAR_BAY * 0.5, fy, -FAR_BAY * 0.41, FAR_BAY * 0.41, 0.82, 2.62, wi, seed + 9)
    mull = opening * (1.0 - sstep(0.03 - aa, 0.03 + aa, np.abs(bx - FAR_BAY * 0.5)))
    mull = np.maximum(mull, opening * band(fy, 2.58, 2.68, aa))
    img = mix(wall_alb, glass, opening * 0.92)
    img = mix(img, lin((164, 168, 174)), mull * 0.85)
    spandrel = band(fy, 0.0, 0.14, aa)
    img = mix(img, wall_alb * 0.84, spandrel * 0.55)
    return to_srgb8(img)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Heritage stone/trims/roofs from Baku sources, plus crisp modern Singapore curtain-wall & commercial facades
    copies = [
        (BAKU_TEX / 'srgb_baku_facade_trim_2k.png', OUT / ATLAS),
        (BAKU_TEX / 'linear_baku_facade_trim_n_2k.png', OUT / ATLAS_N),
        (BAKU_TEX / 'srgb_baku_bld_railing.png', OUT / RAIL),
        (BAKU_TEX / 'srgb_baku_bld_far_classic_a.png', OUT / FAR['classic_a']),
        (BAKU_TEX / 'srgb_baku_roof.png', OUT / ROOF),
        (BAKU_TEX / 'srgb_baku_bld_roof_metal.png', OUT / ROOF_METAL),
    ]
    for src, dst in copies:
        if src.exists() and not dst.exists():
            copy_atomic(src, dst)
    from PIL import Image
    for fname, fn in ((FAR['modern'], far_modern_sgd), (FAR['classic_b'], far_commercial_sgd)):
        dst = OUT / fname
        tmp = dst.with_suffix('.tmp.png')
        Image.fromarray(fn(), 'RGB').save(tmp, optimize=True)
        os.replace(tmp, dst)
    print('Singapore facade textures ready in', OUT)


if __name__ == '__main__':
    main()
