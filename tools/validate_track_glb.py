#!/usr/bin/env python3
"""Standalone QA checker for ApexFormula track GLB exports (Blender or Python pipeline).

Usage:
    python validate_track_glb.py path/to/track.glb [--textures-dir path/to/MobileTextures]
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image


COMP_DTYPE = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
COMP_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("File too small to be a valid GLB")
    magic, version, total_len = struct.unpack("<4sII", data[:12])
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Not a glTF 2.0 binary (magic={magic}, version={version})")
    jlen, jtype = struct.unpack("<I4s", data[12:20])
    if jtype != b"JSON":
        raise ValueError("First GLB chunk is not JSON")
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    b_off = 20 + jlen
    if b_off + 8 <= len(data):
        blen, btype = struct.unpack("<I4s", data[b_off:b_off + 8])
        if btype == b"BIN\x00":
            return gltf, data[b_off + 8:b_off + 8 + blen]
    return gltf, b""


def read_accessor(gltf: dict, bin_bytes: bytes, idx: int) -> np.ndarray:
    acc = gltf["accessors"][idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    dt = np.dtype(COMP_DTYPE[acc["componentType"]])
    n_comp = COMP_COUNT[acc["type"]]
    count = acc["count"]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", dt.itemsize * n_comp)
    if stride == dt.itemsize * n_comp:
        arr = np.frombuffer(bin_bytes, dtype=dt, count=count * n_comp, offset=offset)
        arr = arr.reshape((count, n_comp) if n_comp > 1 else (count,))
    else:
        raw = memoryview(bin_bytes)[offset:offset + stride * count]
        arr = np.empty((count, n_comp) if n_comp > 1 else (count,), dtype=dt)
        for i in range(count):
            row = np.frombuffer(raw, dtype=dt, count=n_comp, offset=i * stride)
            arr[i] = row if n_comp > 1 else row[0]
    if acc.get("normalized"):
        if dt == np.uint8:
            arr = arr.astype(np.float32) / 255.0
        elif dt == np.uint16:
            arr = arr.astype(np.float32) / 65535.0
    return np.array(arr, copy=True)


def classify_material(name: str) -> tuple[str, list[str]]:
    lo = name.lower()
    notes: list[str] = []
    if "foliage" in lo or "leaf" in lo or "leaves" in lo or "shrub" in lo or "bush" in lo or "fern" in lo or "ivy" in lo:
        if "stone" in lo:
            notes.append("TRAP: 'stone' substring inside foliage name causes Concrete PBR override")
        return "foliage", notes
    if "vegbark" in lo or "_bark" in lo or "trunk" in lo:
        return "bark", notes
    if "crowd" in lo or "spectator" in lo:
        return "crowd", notes
    if "water" in lo or "_sea" in lo:
        return "water", notes
    if "backdrop" in lo or "farcrown" in lo or "skyline" in lo:
        return "backdrop", notes
    if "pitlane" in lo or "pit_lane" in lo:
        return "pit_ground", notes
    if "kerb" in lo or "curb" in lo:
        if "road" in lo:
            notes.append("TRAP: avoid 'road' in kerb material name")
        return "road_kerb", notes
    if "asphalt" in lo or "tarmac" in lo:
        if "street" in lo and "tree" in lo:
            notes.append("INFO: ensure *_StreetAsphalt is explicitly listed in Route groundMaterials (contains 'tree' substring)")
        if "street" in lo or "runoff" in lo:
            return "ground", notes
        return "road_asphalt", notes
    if any(k in lo for k in ("armco", "barrier", "tyre", "tire", "guardrail", "retaining")):
        if "road" in lo:
            notes.append("TRAP: avoid 'road' in barrier material name")
        return "barrier", notes
    if any(k in lo for k in ("grass", "field", "gravel", "runoff", "concrete", "pavement", "rock", "soil", "sand", "dirt", "terrain")):
        return "ground", notes
    if any(k in lo for k in ("facade", "bld", "roof", "glass", "grandstand", "p2stand", "pitgarage", "pitbuilding", "tunnel", "lm")):
        return "building", notes
    if any(k in lo for k in ("banner", "sponsor", "fence", "post", "lamp", "steel", "prop", "streetkit", "startline", "startlight", "trackkit")):
        return "prop_ignore", notes
    return "unclassified", notes


def count_twin_faces(pos: np.ndarray, idx: np.ndarray) -> int:
    if len(idx) < 6:
        return 0
    tris = idx.reshape(-1, 3)
    # Quantize vertices to 0.5 mm (2000 units/m) matching Unity F1CircuitTwinFaces tolerance
    q = np.round(pos * 2000.0).astype(np.int64)
    seen = set()
    dups = 0
    for a, b, c in tris:
        if a == b or b == c or a == c:
            continue
        va, vb, vc = tuple(q[a]), tuple(q[b]), tuple(q[c])
        key = tuple(sorted((va, vb, vc)))
        if key in seen:
            dups += 1
        else:
            seen.add(key)
    return dups


def validate(glb_path: Path, tex_dir: Path | None) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not glb_path.exists():
        print(f"[FAIL] File not found: {glb_path}")
        return 1

    size_mb = glb_path.stat().st_size / (1024 * 1024)
    gltf, bin_bytes = read_glb(glb_path)

    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])
    nodes = gltf.get("nodes", [])
    images = gltf.get("images", [])

    if size_mb > 100.0:
        errors.append(f"GLB size {size_mb:.2f} MB exceeds 100 MB")
    elif size_mb > 65.0:
        warnings.append(f"GLB size {size_mb:.2f} MB exceeds 65 MB target")

    if len(materials) > 75:
        warnings.append(f"Material count {len(materials)} exceeds 75 target (hurts mobile draw calls)")

    # Texture checks
    resolved_tex_dir = tex_dir
    if resolved_tex_dir is None:
        cand = glb_path.parent / "MobileTextures"
        if cand.exists():
            resolved_tex_dir = cand

    missing_tex = 0
    for i, img in enumerate(images):
        uri = img.get("uri")
        if uri:
            fname = os.path.basename(uri)
            lo = fname.lower()
            if not (lo.startswith("srgb_") or lo.startswith("linear_")):
                warnings.append(f"Image[{i}] '{fname}' does not start with 'srgb_' or 'linear_' (required by Unity F1CircuitTextureImporter)")
            if resolved_tex_dir is not None:
                p = (glb_path.parent / uri)
                if not p.exists():
                    p = resolved_tex_dir / fname
                if p.exists():
                    with Image.open(p) as im:
                        w, h = im.size
                    if max(w, h) > 4096:
                        errors.append(f"Texture '{fname}' is {w}x{h} (> 4096)")
                    elif max(w, h) > 1024 and "_2k" not in lo:
                        warnings.append(f"Texture '{fname}' is {w}x{h} without '_2k' suffix (Unity will cap at 1024 on phones)")
                else:
                    missing_tex += 1
                    warnings.append(f"Missing external texture: {uri}")
        elif "bufferView" not in img:
            errors.append(f"Image[{i}] has neither uri nor bufferView")

    total_tris = 0
    total_verts = 0
    twin_dups_total = 0
    min_xyz = np.array([np.inf, np.inf, np.inf], dtype=np.float64)
    max_xyz = np.array([-np.inf, -np.inf, -np.inf], dtype=np.float64)
    large_edges = 0

    for mi, m in enumerate(meshes):
        mname = m.get("name", f"mesh_{mi}")
        for pi, prim in enumerate(m.get("primitives", [])):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                errors.append(f"Mesh '{mname}' prim {pi} missing POSITION")
                continue
            if "NORMAL" not in attrs:
                warnings.append(f"Mesh '{mname}' prim {pi} missing NORMAL")
            if "TEXCOORD_0" not in attrs:
                warnings.append(f"Mesh '{mname}' prim {pi} missing TEXCOORD_0")

            pos = read_accessor(gltf, bin_bytes, attrs["POSITION"])
            total_verts += len(pos)
            min_xyz = np.minimum(min_xyz, pos.min(axis=0))
            max_xyz = np.maximum(max_xyz, pos.max(axis=0))

            if "indices" in prim:
                idx = read_accessor(gltf, bin_bytes, prim["indices"]).astype(np.uint32)
                tris = len(idx) // 3
                total_tris += tris
                # Skip alpha double-sided cards/fences for opaque twin-face noise, check solid/opaque prims
                mat_idx = prim.get("material")
                alpha_mode = materials[mat_idx].get("alphaMode", "OPAQUE") if mat_idx is not None else "OPAQUE"
                if alpha_mode == "OPAQUE" and tris <= 150000:
                    dups = count_twin_faces(pos, idx)
                    twin_dups_total += dups
                if tris > 0:
                    tri_pts = pos[idx.reshape(-1, 3)]
                    e0 = np.linalg.norm(tri_pts[:, 1] - tri_pts[:, 0], axis=1)
                    e1 = np.linalg.norm(tri_pts[:, 2] - tri_pts[:, 1], axis=1)
                    e2 = np.linalg.norm(tri_pts[:, 0] - tri_pts[:, 2], axis=1)
                    if max(float(e0.max()), float(e1.max()), float(e2.max())) > 400.0:
                        large_edges += 1
            else:
                total_tris += len(pos) // 3

    if total_tris > 1200000:
        errors.append(f"Unique triangle count {total_tris:,} exceeds 1,200,000 hard budget")
    elif total_tris > 950000:
        warnings.append(f"Unique triangle count {total_tris:,} exceeds 950,000 recommended budget")

    if twin_dups_total > 0:
        warnings.append(f"Detected {twin_dups_total} duplicate coplanar opaque triangles (possible z-fighting)")

    if large_edges > 0:
        warnings.append(f"{large_edges} primitive(s) contain triangle edges > 400 m (triggers Unity collision mesh subdivision)")

    role_counts: dict[str, int] = {}
    for m in materials:
        mname = m.get("name", "<unnamed>")
        role, notes = classify_material(mname)
        role_counts[role] = role_counts.get(role, 0) + 1
        for n in notes:
            warnings.append(f"Material '{mname}': {n}")

    print("=== ApexFormula Track GLB QA Report ===")
    print(f"File:       {glb_path.name} ({size_mb:.2f} MB)")
    print(f"Nodes:      {len(nodes)} | Meshes: {len(meshes)} | Materials: {len(materials)} | Images: {len(images)}")
    print(f"Triangles:  {total_tris:,} | Vertices: {total_verts:,}")
    if np.all(np.isfinite(min_xyz)):
        span = max_xyz - min_xyz
        print(f"Bounds (m): min={np.round(min_xyz, 2).tolist()} max={np.round(max_xyz, 2).tolist()} span={np.round(span, 2).tolist()}")
    print("Material classification:", json.dumps(role_counts, sort_keys=True))

    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings[:30]:
            print(f"  [WARN] {w}")
        if len(warnings) > 30:
            print(f"  ... and {len(warnings) - 30} more warnings")

    if errors:
        print(f"\nErrors ({len(errors)}):")
        for e in errors:
            print(f"  [FAIL] {e}")
        return 1

    print("\n[PASS] GLB structure and budgets look good.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate an ApexFormula track GLB export")
    ap.add_argument("glb", type=Path, help="Path to exported .glb file")
    ap.add_argument("--textures-dir", type=Path, default=None, help="Optional MobileTextures directory")
    args = ap.parse_args()
    return validate(args.glb, args.textures_dir)


if __name__ == "__main__":
    raise SystemExit(main())
