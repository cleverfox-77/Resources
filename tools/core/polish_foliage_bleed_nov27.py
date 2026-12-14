"""Clean alpha=0 foliage RGB bleed across all 7 kept circuit foliage atlases and install Singapore's equatorial atlas."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parent.parent
CIRCUITS = ROOT / 'Assets' / 'Models' / 'Circuits'

ATLASES = [
    CIRCUITS / 'MonzaGP' / 'MobileTextures' / 'srgb_monza_nature_foliage_2k.png',
    CIRCUITS / 'SilverstoneGP' / 'MobileTextures' / 'srgb_silverstone_photo_foliage_2k.png',
    CIRCUITS / 'AustinGP' / 'MobileTextures' / 'srgb_austin_photo_foliage_2k.png',
    CIRCUITS / 'Interlagos' / 'MobileTextures' / 'srgb_interlagos_trees_photo_2k.png',
    CIRCUITS / 'Baku' / 'MobileTextures' / 'srgb_baku_trees_photo_2k.png',
    CIRCUITS / 'Monaco' / 'MobileTextures' / 'srgb_monaco_photo_foliage_2k.png',
    CIRCUITS / 'SingaporeGP' / 'MobileTextures' / 'srgb_baku_trees_photo_2k.png',
]


def install_singapore_equatorial_atlas() -> None:
    src = ROOT / 'SourceData' / 'Singapore' / 'build' / 'textures' / 'srgb_singapore_trees_photo_2k.png'
    dst = CIRCUITS / 'SingaporeGP' / 'MobileTextures' / 'srgb_baku_trees_photo_2k.png'
    if not src.exists():
        raise FileNotFoundError(f'Missing Singapore equatorial atlas: {src}')
    tmp = dst.with_name(dst.name + '.tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)
    print(f'Installed equatorial foliage atlas -> {dst.relative_to(ROOT)}')


def fix_transparent_bleed(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f'Missing foliage atlas: {path}')
    arr = np.asarray(Image.open(path).convert('RGBA'), np.uint8)
    alpha = arr[..., 3]
    vis = alpha >= 8
    trans = ~vis
    vis_mean = arr[vis, :3].mean(axis=0) if vis.any() else np.zeros(3)
    old_bleed_mean = arr[trans, :3].mean(axis=0) if trans.any() else np.zeros(3)

    if trans.any() and vis.any():
        _, indices = distance_transform_edt(trans, return_indices=True)
        nearest_rgb = arr[indices[0], indices[1], :3]
        out = arr.copy()
        out[trans, :3] = nearest_rgb[trans]
    else:
        out = arr

    new_bleed_mean = out[trans, :3].mean(axis=0) if trans.any() else np.zeros(3)
    tmp = path.with_suffix('.tmp.png')
    Image.fromarray(out, 'RGBA').save(tmp, optimize=False)
    os.replace(tmp, path)
    print(
        f'{path.relative_to(ROOT)} | vis_mean={vis_mean.round(1).tolist()} | '
        f'bleed_before={old_bleed_mean.round(1).tolist()} -> bleed_after={new_bleed_mean.round(1).tolist()}'
    )


def main() -> None:
    install_singapore_equatorial_atlas()
    for p in ATLASES:
        fix_transparent_bleed(p)


if __name__ == '__main__':
    main()
