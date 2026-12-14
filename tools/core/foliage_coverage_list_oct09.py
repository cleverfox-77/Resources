#!/usr/bin/env python3
"""Coverage-preserving mip list for the new circuits' alpha-tested textures (October 9 2026).

Box-filtered mips average a leaf card's alpha toward grey, so at a distance more and more of each card falls below the
cutoff: distant trees and fences thin out and sparkle as the view moves. Unity can rescale each mip's alpha so the
fraction of texels passing the cutoff stays constant (TextureImporter.mipMapsPreserveCoverage). This lists, per new
circuit mobile GLB, the base-colour textures of materials that render alpha-tested at runtime (foliage converted to
cutout by F1ForestEnhancer, same name rules, and glTF MASK materials) with the cutoff they are tested against. Output:
Assets/Models/Circuits/coverage-textures.json, read by Editor/F1CircuitTextureImporter.

Usage: py Tools/foliage_coverage_list_oct09.py
"""
import json
import os
import struct
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / 'Assets' / 'Models' / 'Circuits' / 'coverage-textures.json'
CIRCUITS = {'Bahrain': 'bahrain_mobile.glb', 'COTA2012': 'cota_2012_mobile.glb', 'MarinaBay': 'marina_bay_mobile.glb',
            'Monza2020': 'monza_2020_mobile.glb', 'NurburgringGP2016': 'nurburgring_gp_2016_mobile.glb',
            'Suzuka2001': 'suzuka_2001_mobile.glb', 'YasMarina2021': 'yas_marina_2021_mobile.glb'}
KEYWORDS = ['tree', 'bush', 'maple', 'cypress', 'pine', 'palm', 'birch', 'willow', 'poplar', 'leaf', 'leaves', 'foliage',
            'shrub', 'fern', 'ivy', 'branch', 'hedge']


def is_foliage(material):
    """Mirror of F1ForestEnhancer.IsFoliageMaterial for the new circuits (renderer name = material name)."""
    m = material.lower()
    if 'ivy-wall' in m or 'ivy_wall' in m:
        return False
    if 'alfa_test' in m or 'alpha_test' in m or 'miscalpha' in m or m.startswith('logo'):
        return False
    name = m + '_' + m
    if any(k in name for k in ('grass1', 'terrain', 'green.001', 'asphalt', 'kerb', 'curb')):
        return False
    return any(k in name for k in KEYWORDS)


def main():
    entries = {}
    for circuit, file in CIRCUITS.items():
        path = PROJECT / 'Assets' / 'Models' / 'Circuits' / circuit / file
        data = path.read_bytes()
        n = struct.unpack_from('<I', data, 12)[0]
        gltf = json.loads(data[20:20 + n])
        for mat in gltf.get('materials', []):
            name = mat.get('name', '')
            mode = mat.get('alphaMode', 'OPAQUE')
            foliage = is_foliage(name) and mode != 'OPAQUE'
            if not foliage and mode != 'MASK':
                continue
            base = mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')
            if not base:
                continue
            image = gltf['images'][gltf['textures'][base['index']]['source']]
            uri = image.get('uri')
            if not uri:
                continue
            asset = (path.parent / uri).relative_to(PROJECT).as_posix()
            if mode == 'MASK':
                cutoff = float(mat.get('alphaCutoff', .5))
            else:
                low = name.lower()
                cutoff = .28 if 'treewall' in low or low.endswith('_93') else .34
            # A texture shared by several materials keeps the lowest cutoff (the most coverage).
            entries[asset] = round(min(cutoff, entries.get(asset, 1.0)), 3)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_name(OUT.name + '.tmp')
    tmp.write_text(json.dumps({'textures': [{'path': k, 'cutoff': v} for k, v in sorted(entries.items())]}, indent=1),
                   encoding='utf-8')
    os.replace(tmp, OUT)
    by = {}
    for k in entries:
        by[k.split('/')[3]] = by.get(k.split('/')[3], 0) + 1
    print(len(entries), 'textures', by)


if __name__ == '__main__':
    main()
