#!/usr/bin/env python3
"""Fetch public OSM & AWS Terrarium elevation data for Marina Bay, Singapore (November 27 2026).

Sources:
  - OpenStreetMap API v0.6 (ODbL 1.0):
      circuit_relation.json   relation 421263 "Marina Bay Street Circuit"
      ways.json               all ways & nodes over AREA_BBOX via tiled map.json
      multipolygons.json      multipolygon relations & member ways/nodes over AREA_BBOX
      tagged_nodes.json       tagged nodes (trees, lamps, towers, barriers)
  - AWS Open Data Terrain Tiles (Terrarium PNG):
      dem_terrarium/          z15 over AREA_BBOX
      dem_terrarium_far/      z12 over FAR_BBOX
      osm_far/                coastline & far landcover/buildings/roads for backdrop

Usage: py -I Tools/singapore_fetch_nov27.py [osm] [dem] [far]
"""
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / 'SourceData' / 'Singapore'
OSM = SOURCE / 'osm'
OSM_FAR = SOURCE / 'osm_far'
DEM_NEAR = SOURCE / 'dem_terrarium'
DEM_FAR = SOURCE / 'dem_terrarium_far'
UA = 'ApexFormula-Singapore-build/1.0 (offline game asset build)'
OSM_API = 'https://api.openstreetmap.org/api/0.6'

CIRCUIT_RELATION = 421263
AREA_BBOX = (1.2740, 103.8430, 1.3050, 103.8770)  # south, west, north, east (~3.8 x 3.4 km)
FAR_BBOX = (1.2100, 103.7500, 1.3700, 103.9700)   # ~18 x 24 km for distant backdrop & skyline
NEAR_ZOOM = 15
FAR_ZOOM = 12


def get(url, tries=6, pause=1.5):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read(), 200
        except urllib.error.HTTPError as e:
            if e.code in (400, 413, 509):
                return None, e.code
            if e.code in (429, 500, 502, 503, 504):
                wait = min(60.0, pause * (2 ** k))
                print(f'  HTTP {e.code}, retrying in {wait:.1f}s', flush=True)
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            wait = min(60.0, pause * (2 ** k))
            print(f'  network error {e}, retrying in {wait:.1f}s', flush=True)
            time.sleep(wait)
    return None, 0


def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def fetch_map_tile(s, w, n, e, parts_dir, depth=0):
    key = f'map_{s:.5f}_{w:.5f}_{n:.5f}_{e:.5f}.json'
    cached = parts_dir / key
    if cached.exists():
        return json.loads(cached.read_text(encoding='utf-8'))['elements']
    url = f'{OSM_API}/map.json?bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}'
    data, code = get(url)
    if code == 200 and data:
        js = json.loads(data.decode('utf-8'))
        atomic_write(cached, data)
        print(f'  fetched tile ({s:.4f},{w:.4f})->({n:.4f},{e:.4f}): {len(js["elements"])} els', flush=True)
        time.sleep(0.35)
        return js['elements']
    if code in (400, 413, 509) and depth < 4:
        ms, mw = (s + n) * 0.5, (w + e) * 0.5
        out = []
        for ss, ww, nn, ee in ((s, w, ms, mw), (s, mw, ms, e), (ms, w, n, mw), (ms, mw, n, e)):
            out.extend(fetch_map_tile(ss, ww, nn, ee, parts_dir, depth + 1))
        return out
    raise SystemExit(f'OSM map tile failed ({code}) at ({s},{w},{n},{e})')


def fetch_osm():
    rel_out = OSM / 'circuit_relation.json'
    if not rel_out.exists():
        data, code = get(f'{OSM_API}/relation/{CIRCUIT_RELATION}/full.json')
        if code != 200 or not data:
            raise SystemExit(f'Failed to fetch relation {CIRCUIT_RELATION}: HTTP {code}')
        atomic_write(rel_out, data)
        print('wrote circuit_relation.json', flush=True)

    ways_out = OSM / 'ways.json'
    mp_out = OSM / 'multipolygons.json'
    nodes_out = OSM / 'tagged_nodes.json'
    if ways_out.exists() and mp_out.exists() and nodes_out.exists():
        return

    s0, w0, n0, e0 = AREA_BBOX
    # Grid 6x6 (~0.0047 x 0.005 deg) keeps each call well under OSM's 50,000 node limit
    lats = [s0 + (n0 - s0) * i / 6.0 for i in range(7)]
    lons = [w0 + (e0 - w0) * j / 6.0 for j in range(7)]
    parts_dir = OSM / 'parts'
    all_nodes, all_ways, all_rels = {}, {}, {}
    for i in range(6):
        for j in range(6):
            els = fetch_map_tile(lats[i], lons[j], lats[i + 1], lons[j + 1], parts_dir)
            for el in els:
                t, eid = el['type'], el['id']
                if t == 'node':
                    all_nodes[eid] = el
                elif t == 'way':
                    all_ways[eid] = el
                elif t == 'relation':
                    all_rels[eid] = el

    # Include circuit_relation nodes/ways cleanly
    rel_js = json.loads(rel_out.read_text(encoding='utf-8'))
    for el in rel_js['elements']:
        t, eid = el['type'], el['id']
        if t == 'node':
            all_nodes[eid] = el
        elif t == 'way':
            all_ways[eid] = el

    print(f'Merged OSM core: {len(all_nodes)} nodes, {len(all_ways)} ways, {len(all_rels)} rels', flush=True)

    # Write ways.json (ways + their referenced nodes)
    way_nids = set()
    for w in all_ways.values():
        way_nids.update(w.get('nodes', []))
    ways_els = [all_nodes[nid] for nid in sorted(way_nids) if nid in all_nodes] + [all_ways[wid] for wid in sorted(all_ways)]
    atomic_write(ways_out, json.dumps({'elements': ways_els}).encode('utf-8'))

    # Write multipolygons.json (multipolygons + member ways + nodes)
    mp_rels = [r for r in all_rels.values() if r.get('tags', {}).get('type') == 'multipolygon']
    mp_wids = set()
    for r in mp_rels:
        for m in r.get('members', []):
            if m['type'] == 'way' and m['ref'] in all_ways:
                mp_wids.add(m['ref'])
    mp_nids = set()
    for wid in mp_wids:
        mp_nids.update(all_ways[wid].get('nodes', []))
    mp_els = ([all_nodes[nid] for nid in sorted(mp_nids) if nid in all_nodes] +
              [all_ways[wid] for wid in sorted(mp_wids)] +
              sorted(mp_rels, key=lambda r: r['id']))
    atomic_write(mp_out, json.dumps({'elements': mp_els}).encode('utf-8'))

    # Write tagged_nodes.json
    t_nodes = [n for n in all_nodes.values() if n.get('tags')]
    atomic_write(nodes_out, json.dumps({'elements': sorted(t_nodes, key=lambda x: x['id'])}).encode('utf-8'))
    print(f'Wrote ways.json ({len(all_ways)} ways), multipolygons.json ({len(mp_rels)} rels), tagged_nodes.json ({len(t_nodes)} nodes)', flush=True)


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def fetch_terrarium(box, zoom, folder):
    s, w, n, e = box
    x0, y0 = tile_xy(n, w, zoom)
    x1, y1 = tile_xy(s, e, zoom)
    count = 0
    for x in range(int(x0), int(x1) + 1):
        for y in range(int(y0), int(y1) + 1):
            out = folder / f't{zoom}_{x}_{y}.png'
            if out.exists():
                continue
            data, code = get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{zoom}/{x}/{y}.png')
            if code != 200 or not data or not data.startswith(b'\x89PNG'):
                raise SystemExit(f'terrarium tile {zoom}/{x}/{y} failed ({code})')
            atomic_write(out, data)
            count += 1
            time.sleep(0.2)
    print(f'terrarium z{zoom}: {count} new tiles in {folder}', flush=True)


def main():
    what = [a for a in sys.argv[1:] if not a.startswith('-')] or ['osm', 'dem', 'far']
    if 'osm' in what:
        fetch_osm()
    if 'dem' in what:
        fetch_terrarium(AREA_BBOX, NEAR_ZOOM, DEM_NEAR)
    if 'far' in what:
        fetch_terrarium(FAR_BBOX, FAR_ZOOM, DEM_FAR)


if __name__ == '__main__':
    main()
