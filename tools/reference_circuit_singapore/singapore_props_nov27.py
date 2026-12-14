"""Marina Bay (Singapore) trees, tropical palms, bark and moored bay boats (November 27 2026).

Uses AC/iRacing-calibrated tropical chlorophyll foliage (single-sided upright flat cards with double=True,
MAX_CARD_TILT=0.38, ny >= 0.08, canopy AO in COLOR_0, zero crossed Z-fighting cards) and keeps bark strictly
inside Trunks_* so MobileFoliage never grabs trunks. Places harbour yachts/boats in Marina Reservoir.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import monaco_vegetation_oct10 as mv  # noqa: E402
import baku_props_oct13 as bp  # noqa: E402

TEX_OUT = ROOT / 'SourceData' / 'Singapore' / 'build' / 'textures'
BAKU_TEX = ROOT / 'SourceData' / 'Baku' / 'build' / 'textures'
BAKU_IMP = ROOT / 'SourceData' / 'Baku' / 'nature_nov18' / 'cells' / 'photo_imp.json'

FOLIAGE_MAT = 'Monaco_NatureFoliage'
BARK_MAT = mv.BARK_MAT
PHOTO_FOLIAGE_TEX = 'srgb_monaco_trees_photo_2k.png'
PHOTO_FOLIAGE_FILE = 'srgb_singapore_trees_photo_2k.png'
PHOTO_BARK_TEX = 'srgb_monaco_bark_photo_2k.png'
PHOTO_BARK_N_TEX = 'linear_monaco_bark_photo_n_2k.png'
PHOTO_BARK_FILE = 'srgb_singapore_bark_photo_2k.png'
PHOTO_BARK_N_FILE = 'linear_singapore_bark_photo_n_2k.png'

MATERIALS_EXTRA = {
    FOLIAGE_MAT: dict(base=PHOTO_FOLIAGE_TEX, normal=None, color=(1, 1, 1, 1), metallic=0.0,
                      roughness=0.85, alpha='MASK', cutoff=0.5, double=True, emissive=None, role='ignore'),
    BARK_MAT: dict(mv.VEG_MATERIALS[BARK_MAT], base=PHOTO_BARK_TEX, normal=PHOTO_BARK_N_TEX),
}


def _srgb_to_lin(u8):
    c = np.asarray(u8, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


def _lin_to_srgb(lin):
    lin = np.clip(lin, 0.0, 1.0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055)


def ensure_textures(force=False):
    """Calibrate Baku/PolyHaven photographic foliage atlas to restrained equatorial Singapore AC/iRacing green."""
    TEX_OUT.mkdir(parents=True, exist_ok=True)
    fol_dst = TEX_OUT / PHOTO_FOLIAGE_FILE
    if force or not fol_dst.exists():
        src = BAKU_TEX / 'srgb_baku_trees_photo_2k.png'
        im = Image.open(src).convert('RGBA')
        arr = np.asarray(im, np.uint8)
        rgb_lin = _srgb_to_lin(arr[..., :3])
        alpha = arr[..., 3]
        # Recalibrate chlorophyll green subtly warmer/richer equatorial without touching bark/neutral pixels
        r, g, b = rgb_lin[..., 0], rgb_lin[..., 1], rgb_lin[..., 2]
        chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        mask_chl = (alpha > 15) & (g >= r * 0.96) & (g >= b * 0.98) & (chroma > 0.015)
        tgt = _srgb_to_lin(np.array([48.0, 74.0, 39.0], np.float32))
        cur = rgb_lin[mask_chl].mean(0) if mask_chl.any() else tgt
        gain = tgt / np.maximum(cur, 1e-4)
        # Keep gain natural and bounded
        gain = np.clip(gain, 0.72, 1.38)
        w = gaussian_filter(mask_chl.astype(np.float32), 1.0)[..., None]
        adj = np.clip(rgb_lin * (1.0 - w + w * gain[None, None, :]), 0.0, 0.72)
        out_rgb = np.clip(_lin_to_srgb(adj) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        out = np.dstack([out_rgb, alpha])
        tmp = fol_dst.with_suffix('.tmp.png')
        Image.fromarray(out, 'RGBA').save(tmp, optimize=True)
        os.replace(tmp, fol_dst)

    for src_n, dst_n in (('srgb_baku_bark_photo_2k.png', PHOTO_BARK_FILE),
                         ('linear_baku_bark_photo_n_2k.png', PHOTO_BARK_N_FILE)):
        src = BAKU_TEX / src_n
        dst = TEX_OUT / dst_n
        if src.exists() and (force or not dst.exists()):
            tmp = dst.with_name(dst.name + '.tmp')
            shutil.copyfile(src, tmp)
            os.replace(tmp, dst)


def adapt_props(props):
    adapted = bp.adapt_props(props)
    ensure_textures()
    adapted.PROP_MATERIALS[FOLIAGE_MAT] = dict(
        adapted.PROP_MATERIALS[FOLIAGE_MAT],
        base=PHOTO_FOLIAGE_FILE,
    )
    adapted.PROP_MATERIALS[BARK_MAT] = dict(
        adapted.PROP_MATERIALS[BARK_MAT],
        base=PHOTO_BARK_FILE,
        normal=PHOTO_BARK_N_FILE,
    )
    return adapted


def place_trees(bucket, lib, city, track, props):
    ensure_textures()
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    orig_shell = city.shell
    br_polys = []
    if hasattr(track, 'bridge') and np.any(track.bridge):
        for a, b in track.runs(track.bridge):
            idx = np.arange(max(0, a - 8), min(track.n, b + 9)) % track.n
            if len(idx) >= 2:
                br_polys.append(LineString(track.xz[idx]).buffer(15.0))
    if br_polys:
        extra = unary_union(br_polys)
        city.shell = extra if orig_shell.is_empty else unary_union([orig_shell, extra])
    try:
        return bp.place_trees(bucket, lib, city, track, props)
    finally:
        city.shell = orig_shell


def place_boats(bucket, lib, city, track, props):
    if hasattr(bp, 'place_boats'):
        return bp.place_boats(bucket, lib, city, track, props)
    return 0
