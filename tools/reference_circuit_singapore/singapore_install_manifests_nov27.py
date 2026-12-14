#!/usr/bin/env python3
"""SingaporeGP manifest & road-layer installer (November 27 2026).

Registers Singapore_* materials in:
- Assets/Resources/ApexFormula/Graphics/RoadDetail/manifest.json
- Assets/Models/Circuits/coverage-textures.json
- Assets/Resources/ApexFormula/Graphics/RoadLayers/SingaporeGP_lap.png (256x8192)
- Assets/Resources/ApexFormula/Graphics/RoadLayers/SingaporeGP_{kerb,wall,foam}_{normal,mask}.png
- Assets/Resources/ApexFormula/Graphics/RoadLayers/layers.json

Idempotent and uses atomic writes. Run after singapore_build_nov27.py --install.
Usage: py -I Tools/singapore_install_manifests_nov27.py
"""
import json
import os
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
TOOLS = PROJECT / 'Tools'
ROAD_DIR = PROJECT / 'SourceData' / 'Content_nov09' / 'road'
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROAD_DIR))

ROAD = PROJECT / 'Assets/Resources/ApexFormula/Graphics/RoadDetail/manifest.json'
COVER = PROJECT / 'Assets/Models/Circuits/coverage-textures.json'
LAYERS_DIR = PROJECT / 'Assets/Resources/ApexFormula/Graphics/RoadLayers'
LAYERS_JSON = LAYERS_DIR / 'layers.json'
TEX = PROJECT / 'Assets/Models/Circuits/SingaporeGP/MobileTextures'
GLB_PATH = PROJECT / 'Assets/Models/Circuits/SingaporeGP/singapore.glb'

ROAD_ENTRIES_REALISM = {
    'Singapore_Asphalt': 14.0,
    'Singapore_AsphaltB': 14.0,
    'Singapore_RunOff': 8.0,
    'Singapore_StreetAsphalt': 8.0,
    'Singapore_PitLane': 8.0,
}
ROAD_ENTRIES = {
    'Singapore_Asphalt': 6.4,
    'Singapore_AsphaltB': 6.4,
    'Singapore_RunOff': 3.75,
    'Singapore_StreetAsphalt': 3.75,
    'Singapore_PitLane': 3.75,
}
DUST_COLOR = [0.235, 0.240, 0.225]
ROAD_LAYER_DEFAULTS = dict(
    smoothness=0.18,
    microNormal=0.95,
    microTile=2.0,
    microTile2=7.34,
    midTile=6.0,
    midAlbedo=0.38,
    rubberDark=0.64,
    dustAmount=0.45,
    marbleDark=0.62,
    patchDark=0.18,
    seamDark=0.52,
    paintWear=0.38,
)


def write_json(path: Path, obj, indent=1, ascii_only=False):
    tmp = path.with_name(path.name + '.tmp')
    text = json.dumps(obj, indent=indent, ensure_ascii=ascii_only)
    tmp.write_text(text, encoding='ascii' if ascii_only else 'utf-8')
    os.replace(tmp, path)


def copy_atomic(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def mean_srgb(path: Path) -> float:
    a = np.asarray(Image.open(path).convert('RGB'), np.float64) / 255.0
    return float((a @ [0.2126, 0.7152, 0.0722]).mean())


def glb_materials(path: Path):
    raw = path.read_bytes()
    n = struct.unpack_from('<I', raw, 12)[0]
    gltf = json.loads(raw[20:20 + n].decode('utf-8'))
    uris = [img['uri'].split('/')[-1] for img in gltf.get('images', [])]
    tex = gltf.get('textures', [])
    out = {}
    for m in gltf.get('materials', []):
        b = m.get('pbrMetallicRoughness', {}).get('baseColorTexture')
        base = uris[tex[b['index']]['source']] if b is not None else None
        out[m['name']] = (base, m.get('alphaMode', 'OPAQUE'), float(m.get('alphaCutoff', 0.5)))
    return out


def install_road_detail_and_coverage(mats):
    realism = 'Singapore_RoadMarks' in mats
    entries = ROAD_ENTRIES_REALISM if realism else ROAD_ENTRIES
    strength = 0.36 if realism else 0.55

    road = json.loads(ROAD.read_text(encoding='utf-8'))
    road['entries'] = [e for e in road['entries'] if e.get('circuit') != 'SingaporeGP']
    added_road = []
    for name, tiling in entries.items():
        if name not in mats or mats[name][0] is None:
            if name == 'Singapore_AsphaltB':
                continue
            raise SystemExit('road material missing from installed singapore.glb: ' + name)
        mean = mean_srgb(TEX / mats[name][0])
        entry = {
            'circuit': 'SingaporeGP',
            'material': name,
            'mode': 'detail',
            'tint': round(min(1.0, 0.4 / max(mean, 1e-4)), 3),
            'detailTiling': tiling,
            'normalStrength': strength,
            'meanBefore': round(mean, 3),
            'target': 0.4,
            'solid': False,
        }
        road['entries'].append(entry)
        added_road.append(entry)
    write_json(ROAD, road, indent=1)

    cover = json.loads(COVER.read_text(encoding='utf-8'))
    prefix = 'Assets/Models/Circuits/SingaporeGP/'
    cover['textures'] = [e for e in cover['textures'] if not e['path'].startswith(prefix)]
    seen = set()
    for name, (base, alpha, cutoff) in sorted(mats.items()):
        if alpha == 'MASK' and base and base not in seen:
            seen.add(base)
            cover['textures'].append({'path': prefix + 'MobileTextures/' + base, 'cutoff': cutoff})
    write_json(COVER, cover, indent=1)
    return added_road, sorted(seen)


def install_road_layers(mats):
    import common_nov09 as C
    import glbgrid
    import road_layers_nov09 as rl

    if 'SingaporeGP' not in C.CIRCUITS:
        C.CIRCUITS.append('SingaporeGP')
    glbgrid.GLB['SingaporeGP'] = 'singapore.glb'
    glbgrid.PREFIX['SingaporeGP'] = 'Singapore'
    rl.LOOK['SingaporeGP'] = dict(
        seed=79,
        patch_n=75,
        patch_len=(2.0, 15.0),
        patch_w=(1.0, 4.5),
        sections=(110, 320),
        sec_tone=0.032,
        tar=42,
        rubber=0.92,
        dust=0.42,
        skids=1.35,
        seam=2,
        dustc=tuple(DUST_COLOR),
    )
    rl.OUTL = LAYERS_DIR
    lap_len = float(rl.build_lap('SingaporeGP'))

    # Copy street-circuit barrier/kerb/foam normal+mask maps from Baku for SingaporeGP
    for kind in ('kerb', 'wall', 'foam'):
        for ch in ('normal', 'mask'):
            src = LAYERS_DIR / f'Baku_{kind}_{ch}.png'
            dst = LAYERS_DIR / f'SingaporeGP_{kind}_{ch}.png'
            if not src.exists():
                raise SystemExit(f'Missing template texture: {src}')
            copy_atomic(src, dst)

    gain = 0.980
    for e in json.loads(ROAD.read_text(encoding='utf-8'))['entries']:
        if e.get('circuit') == 'SingaporeGP' and e.get('material') == 'Singapore_Asphalt':
            # Calibration matches Baku/Interlagos range near ~0.975-0.985
            gain = round(float(e.get('tint', 0.980)), 3)
            break

    def layer_entry(material, kind, g=gain, **kw):
        d = {'circuit': 'SingaporeGP', 'material': material, 'kind': kind, 'gain': g, 'dustColor': list(DUST_COLOR)}
        if kind in ('lap', 'nolap'):
            d.update(ROAD_LAYER_DEFAULTS)
        d.update(kw)
        return d

    layers = json.loads(LAYERS_JSON.read_text(encoding='utf-8'))
    layers['circuits'] = [c for c in layers['circuits'] if c.get('circuit') != 'SingaporeGP']
    layers['circuits'].append({
        'circuit': 'SingaporeGP',
        'lapLength': round(lap_len, 1),
        'gain': gain,
        'dustColor': list(DUST_COLOR),
    })

    layers['entries'] = [e for e in layers['entries'] if e.get('circuit') != 'SingaporeGP']
    new_entries = []
    if 'Singapore_Asphalt' in mats:
        new_entries.append(layer_entry('Singapore_Asphalt', 'lap'))
    if 'Singapore_AsphaltB' in mats:
        new_entries.append(layer_entry('Singapore_AsphaltB', 'lap'))
    for mat in ('Singapore_RunOff', 'Singapore_StreetAsphalt', 'Singapore_PitLane'):
        if mat in mats:
            new_entries.append(layer_entry(mat, 'nolap'))

    if 'Singapore_Kerb' in mats:
        new_entries.append(layer_entry(
            'Singapore_Kerb', 'kerb', g=1.0,
            normal='SingaporeGP_kerb_normal.png', mask='SingaporeGP_kerb_mask.png',
            baseTileV=0.25, smoothness=0.4, metallic=0.0, normalScale=1.0, grimeAmount=0.3, grimeTile=3.7, kerbRubber=0.55,
        ))
    if 'Singapore_ConcreteBarrier' in mats:
        new_entries.append(layer_entry(
            'Singapore_ConcreteBarrier', 'wall', g=1.0,
            normal='SingaporeGP_wall_normal.png', mask='SingaporeGP_wall_mask.png',
            baseTileV=1.0, smoothness=0.2, metallic=0.0, normalScale=1.0, grimeAmount=0.3, grimeTile=3.7, kerbRubber=0.0,
        ))
    if 'Singapore_Tyres' in mats:
        new_entries.append(layer_entry(
            'Singapore_Tyres', 'foam', g=1.0,
            normal='SingaporeGP_foam_normal.png', mask='SingaporeGP_foam_mask.png',
            baseTileV=1.0, smoothness=0.4, metallic=0.0, normalScale=1.0, grimeAmount=0.25, grimeTile=3.7, kerbRubber=0.0,
        ))
    if 'Singapore_BarrierPost' in mats:
        new_entries.append(layer_entry(
            'Singapore_BarrierPost', 'post', g=1.0,
            normal='', mask='Zinc_mask.png',
            baseTileV=1.0, smoothness=0.4, metallic=1.0, normalScale=0.0, grimeAmount=0.22, grimeTile=3.7, kerbRubber=0.0,
        ))

    layers['entries'].extend(new_entries)
    write_json(LAYERS_JSON, layers, indent=1, ascii_only=True)
    return lap_len, len(new_entries)


def main():
    if not GLB_PATH.exists():
        raise SystemExit(f'Missing installed GLB: {GLB_PATH}. Run singapore_build_nov27.py --install first.')
    mats = glb_materials(GLB_PATH)
    added_road, cov = install_road_detail_and_coverage(mats)
    lap_len, n_layer_entries = install_road_layers(mats)
    print('road detail entries:', [f"{e['material']} tint {e['tint']}" for e in added_road])
    print('coverage textures:', cov)
    print(f'road layers: SingaporeGP_lap.png L={lap_len:.1f} m, {n_layer_entries} entries in layers.json')


if __name__ == '__main__':
    main()
