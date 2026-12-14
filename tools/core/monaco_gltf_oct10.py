"""Minimal glTF 2.0 binary (GLB) writer for the Monaco rebuild (October 10 2026).

Geometry is authored in Unity world space (x = east, y = up, z = north; Unity's left-handed frame). glTF is
right-handed, and glTFast imports by negating X, so the writer negates X on export: Unity coordinates survive the
round trip. Triangle winding is fixed per triangle from the supplied vertex normals (front face = counter-clockwise in
glTF space, i.e. (b-a)x(c-a) along the normal), so authoring code never has to reason about handedness.

Prop meshes from Tools/monaco_props_oct10.py are already in glTF convention: they are written unchanged and placed by
node transforms converted from Unity placements (position x negated, yaw negated).

Textures are external files (uri) so the project's MobileTextures importer applies ASTC and colour-space rules.
"""
import json
import math
import struct

import numpy as np

GL_FLOAT, GL_UINT, GL_UBYTE = 5126, 5125, 5121
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963


def fix_winding(pos, nrm, idx):
    """pos, nrm in glTF space; idx (M,3). Swaps b/c where the geometric normal opposes the vertex normals."""
    a, b, c = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    g = np.cross(b - a, c - a)
    n = nrm[idx[:, 0]] + nrm[idx[:, 1]] + nrm[idx[:, 2]]
    flip = (g * n).sum(1) < 0
    idx = idx.copy()
    idx[flip, 1], idx[flip, 2] = idx[flip, 2].copy(), idx[flip, 1].copy()
    return idx


class GLB:
    def __init__(self, generator='ApexFormula Monaco builder (original geometry, OSM ODbL / IGN Etalab data)'):
        self.gltf = {'asset': {'version': '2.0', 'generator': generator}, 'scene': 0, 'scenes': [{'nodes': []}],
                     'nodes': [], 'meshes': [], 'materials': [], 'textures': [], 'images': [], 'samplers': [
                         {'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
                     'accessors': [], 'bufferViews': [], 'buffers': []}
        self.bin = bytearray()
        self.mat_index = {}
        self.img_index = {}
        self.root = self._node({'name': 'Monaco'})
        self.gltf['scenes'][0]['nodes'].append(self.root)
        self.groups = {}

    # --- low level ------------------------------------------------------------------------------------------------
    def _node(self, node):
        self.gltf['nodes'].append(node)
        return len(self.gltf['nodes']) - 1

    def _view(self, data, target):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin.extend(data)
        self.gltf['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data), 'target': target})
        return len(self.gltf['bufferViews']) - 1

    def _accessor(self, arr, kind, target, minmax=False):
        arr = np.ascontiguousarray(arr)
        view = self._view(arr.tobytes(), target)
        ctype = {np.dtype(np.uint32): GL_UINT, np.dtype(np.uint8): GL_UBYTE}.get(arr.dtype, GL_FLOAT)
        acc = {'bufferView': view, 'componentType': ctype, 'count': int(arr.shape[0]), 'type': kind}
        if ctype == GL_UBYTE:
            acc['normalized'] = True
        if minmax:
            acc['min'] = [float(v) for v in arr.min(0)]
            acc['max'] = [float(v) for v in arr.max(0)]
        self.gltf['accessors'].append(acc)
        return len(self.gltf['accessors']) - 1

    def _image(self, uri):
        if uri not in self.img_index:
            self.gltf['images'].append({'uri': uri})
            self.gltf['textures'].append({'sampler': 0, 'source': len(self.gltf['images']) - 1})
            self.img_index[uri] = len(self.gltf['textures']) - 1
        return self.img_index[uri]

    # --- public ---------------------------------------------------------------------------------------------------
    def material(self, name, spec, texture_dir='MobileTextures/'):
        if name in self.mat_index:
            return self.mat_index[name]
        pbr = {'metallicFactor': float(spec.get('metallic', 0.0)), 'roughnessFactor': float(spec.get('roughness', .8))}
        col = spec.get('color')
        if col is not None:
            pbr['baseColorFactor'] = [float(c) for c in col]
        if spec.get('base'):
            pbr['baseColorTexture'] = {'index': self._image(texture_dir + spec['base'])}
        m = {'name': name, 'pbrMetallicRoughness': pbr}
        if spec.get('normal'):
            m['normalTexture'] = {'index': self._image(texture_dir + spec['normal']), 'scale': 1.0}
        alpha = spec.get('alpha', 'OPAQUE')
        if alpha != 'OPAQUE':
            m['alphaMode'] = alpha
            if alpha == 'MASK':
                m['alphaCutoff'] = float(spec.get('cutoff', .5))
        if spec.get('double'):
            m['doubleSided'] = True
        if spec.get('emissive'):
            e = [float(v) for v in spec['emissive']]
            peak = max(e)
            if peak > 1.0:
                m['emissiveFactor'] = [v / peak for v in e]
                m['extensions'] = {'KHR_materials_emissive_strength': {'emissiveStrength': peak}}
                self.gltf.setdefault('extensionsUsed', [])
                if 'KHR_materials_emissive_strength' not in self.gltf['extensionsUsed']:
                    self.gltf['extensionsUsed'].append('KHR_materials_emissive_strength')
            else:
                m['emissiveFactor'] = e
        self.gltf['materials'].append(m)
        self.mat_index[name] = len(self.gltf['materials']) - 1
        return self.mat_index[name]

    def mesh(self, name, parts, materials, unity_space=True):
        """parts: list of dict(material, positions, normals, uvs, indices). Returns mesh index."""
        prims = []
        for p in parts:
            pos = np.asarray(p['positions'], np.float32).reshape(-1, 3).copy()
            nrm = np.asarray(p['normals'], np.float32).reshape(-1, 3).copy()
            uv = np.asarray(p['uvs'], np.float32).reshape(-1, 2)
            idx = np.asarray(p['indices'], np.uint32).reshape(-1, 3)
            if len(idx) == 0:
                continue
            if unity_space:
                pos[:, 0] *= -1
                nrm[:, 0] *= -1
            ln = np.linalg.norm(nrm, axis=1, keepdims=True)
            nrm = nrm / np.maximum(ln, 1e-8)
            idx = fix_winding(pos.astype(np.float64), nrm.astype(np.float64), idx.astype(np.int64)).astype(np.uint32)
            mi = self.material(p['material'], materials[p['material']])
            attrs = {'POSITION': self._accessor(pos, 'VEC3', ARRAY_BUFFER, True),
                     'NORMAL': self._accessor(nrm, 'VEC3', ARRAY_BUFFER),
                     'TEXCOORD_0': self._accessor(uv, 'VEC2', ARRAY_BUFFER)}
            if p.get('colors') is not None:
                # COLOR_0 is linear RGBA; normalized bytes keep the file small (glTFast multiplies base colour by it).
                col = np.clip(np.asarray(p['colors'], np.float64).reshape(-1, 4), 0, 1)
                attrs['COLOR_0'] = self._accessor(np.round(col * 255).astype(np.uint8), 'VEC4', ARRAY_BUFFER)
            prims.append({'attributes': attrs,
                          'indices': self._accessor(idx.reshape(-1), 'SCALAR', ELEMENT_ARRAY_BUFFER), 'material': mi})
        if not prims:
            return None
        self.gltf['meshes'].append({'name': name, 'primitives': prims})
        return len(self.gltf['meshes']) - 1

    def group(self, name, parent=None):
        """A named empty node under the root (or under another group)."""
        key = (name, parent)
        if key not in self.groups:
            n = self._node({'name': name, 'children': []})
            par = self.root if parent is None else self.groups[parent]
            self.gltf['nodes'][par].setdefault('children', []).append(n)
            self.groups[key] = n
            self.groups[name] = n
        return self.groups[key]

    def add(self, name, mesh, group, position=(0, 0, 0), yaw_deg=0.0, scale=1.0, unity_space=True):
        """Instance a mesh. position/yaw are Unity-space (yaw clockwise from +Z seen from above, Unity convention)."""
        if mesh is None:
            return None
        node = {'name': name, 'mesh': mesh}
        x, y, z = position
        if unity_space:
            x = -x
            yaw = -yaw_deg
        else:
            yaw = yaw_deg
        if any(abs(v) > 0 for v in (x, y, z)):
            node['translation'] = [float(x), float(y), float(z)]
        if abs(yaw) > 1e-6:
            # Prop meshes are authored in glTF space; a Unity yaw of +t about +Y (clockwise from above in Unity's
            # left-handed frame) is a glTF rotation of -t about +Y after the X mirror.
            h = math.radians(yaw) / 2
            node['rotation'] = [0.0, math.sin(h), 0.0, math.cos(h)]
        if scale != 1.0:
            node['scale'] = [float(scale)] * 3
        n = self._node(node)
        self.gltf['nodes'][self.groups[group] if isinstance(group, str) else group].setdefault('children', []).append(n)
        return n

    def save(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.gltf['buffers'] = [{'byteLength': len(self.bin)}]
        for k in ('textures', 'images'):
            if not self.gltf[k]:
                del self.gltf[k]
        js = json.dumps(self.gltf, separators=(',', ':')).encode('utf-8')
        while len(js) % 4:
            js += b' '
        out = bytearray()
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        out += struct.pack('<III', 0x46546C67, 2, total)
        out += struct.pack('<II', len(js), 0x4E4F534A) + js
        out += struct.pack('<II', len(self.bin), 0x004E4942) + self.bin
        tmp = str(path) + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(out)
        import os
        os.replace(tmp, path)
        return total
