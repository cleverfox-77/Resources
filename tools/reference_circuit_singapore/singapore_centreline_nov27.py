#!/usr/bin/env python3
"""Marina Bay (Singapore) step 1: racing line centreline from OSM relation 421263 (November 27 2026).

Chains relation 421263 members (excluding pitlane) into one closed counter-clockwise loop starting at START_NODE
leaving north-northwest toward Turn 1 (Sheares). Bridges any tiny node gaps along drivable OSM streets.
Writes SourceData/Singapore/build/centreline_osm.json.

Usage: py -I Tools/singapore_centreline_nov27.py
"""
import heapq
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from singapore_geo_nov27 import (BUILD, CIRCUIT_RELATION, FINISH_NODE, START_NODE, load_osm, projection_for,  # noqa: E402
                                 write_json)

DRIVABLE = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'service',
            'raceway', 'living_street', 'primary_link', 'secondary_link', 'tertiary_link'}


def main():
    nodes, ways, rels = load_osm('ways.json', 'circuit_relation.json')
    proj = projection_for(nodes)
    rel = rels[CIRCUIT_RELATION]
    members = [m for m in rel['members'] if m['type'] == 'way' and m.get('role', '') != 'pitlane']
    xy = {}

    def p(n):
        if n not in xy:
            lat, lon, _ = nodes[n]
            xy[n] = proj.en(lat, lon)
        return xy[n]

    def dist(a, b):
        pa, pb = p(a), p(b)
        return math.hypot(pa[0] - pb[0], pa[1] - pb[1])

    adj = {}
    for m in members:
        nd = ways[m['ref']]['nodes']
        for a, b in zip(nd, nd[1:]):
            adj.setdefault(a, []).append((b, m['ref']))
            adj.setdefault(b, []).append((a, m['ref']))
    ends = [n for n, lst in adj.items() if len(lst) == 1]
    branch = [n for n, lst in adj.items() if len(lst) > 2]
    print('member ways', len(members), 'nodes', len(adj), 'dangling ends', len(ends), 'branch nodes', len(branch))

    # Prune tiny overlap stubs
    def stub_keep_score(n):
        others = [m for m in ends if m != n and m in adj and adj[m][0][0] != adj[n][0][0]]
        return -min((dist(n, m) for m in others), default=0.0)

    for n in sorted(ends, key=stub_keep_score):
        if n not in adj or len(adj[n]) != 1:
            continue
        (b, _), = adj[n]
        if len(adj[b]) > 2 and dist(n, b) < 15.0:
            print(f'pruned stub {n} ({dist(n, b):.1f} m off branch {b})')
            adj[b] = [(v, w) for v, w in adj[b] if v != n]
            del adj[n]
    ends = [n for n, lst in adj.items() if len(lst) == 1]

    # Street graph for gap bridging
    g = {}
    for w in ways.values():
        if w.get('tags', {}).get('highway') not in DRIVABLE:
            continue
        nd = w['nodes']
        for a, b in zip(nd, nd[1:]):
            if a in nodes and b in nodes:
                g.setdefault(a, []).append((b, w['id']))
                g.setdefault(b, []).append((a, w['id']))

    def shortest(a, b):
        best = {a: 0.0}
        prev = {}
        q = [(0.0, a)]
        while q:
            d, u = heapq.heappop(q)
            if u == b:
                break
            if d > best[u]:
                continue
            for v, wid in g.get(u, []):
                nd = d + dist(u, v)
                if nd < best.get(v, 1e18):
                    best[v] = nd
                    prev[v] = (u, wid)
                    heapq.heappush(q, (nd, v))
        if b not in prev:
            return None, None
        path, ws = [b], []
        while path[-1] != a:
            u, wid = prev[path[-1]]
            path.append(u)
            ws.append(wid)
        return path[::-1], ws[::-1]

    bridges = []
    unused = set(ends)
    while unused:
        a = unused.pop()
        b = min(unused, key=lambda n: dist(a, n)) if unused else None
        if b is None:
            break
        unused.discard(b)
        path, ws = shortest(a, b)
        gap = dist(a, b)
        if path is None:
            print(f'no street path between {a} and {b} gap {gap:.1f} m -> straight')
            adj.setdefault(a, []).append((b, 0))
            adj.setdefault(b, []).append((a, 0))
            bridges.append({'from': a, 'to': b, 'gap': gap, 'via': 'straight'})
            continue
        for u, v, wid in zip(path, path[1:], ws):
            adj.setdefault(u, []).append((v, wid))
            adj.setdefault(v, []).append((u, wid))
        length = sum(dist(u, v) for u, v in zip(path, path[1:]))
        print(f'bridged {a} -> {b}: straight {gap:.1f} m, street {length:.1f} m')
        bridges.append({'from': a, 'to': b, 'gap': gap, 'pathLength': length, 'ways': sorted(set(ws))})

    start = START_NODE if START_NODE in adj else min(adj, key=lambda n: dist(n, START_NODE))
    finish = FINISH_NODE if FINISH_NODE in adj else min(adj, key=lambda n: dist(n, FINISH_NODE))
    print(f'start node {start} snap {dist(start, START_NODE):.2f} m; finish node {finish} snap {dist(finish, FINISH_NODE):.2f} m')
    # Counter-clockwise race direction leaves Start_Node heading roughly north (+Z) toward Republic Blvd T1
    loop, wayseq = [start], []
    prev = None
    cur = start
    for _ in range(100000):
        options = [(v, w) for v, w in adj[cur] if v != prev]
        if prev is None:
            # Prefer leaving north-northwest (+Z) along Republic Boulevard toward T1 Sheares
            options.sort(key=lambda o: -(p(o[0])[1] - p(cur)[1]))
        elif len(options) != 1:
            hx = p(cur)[0] - p(prev)[0]
            hz = p(cur)[1] - p(prev)[1]
            options.sort(key=lambda o: -((p(o[0])[0] - p(cur)[0]) * hx + (p(o[0])[1] - p(cur)[1]) * hz) /
                         max(1e-6, math.hypot(p(o[0])[0] - p(cur)[0], p(o[0])[1] - p(cur)[1])))
        if not options:
            print('dead end at', cur)
            break
        nxt, w = options[0]
        prev, cur = cur, nxt
        wayseq.append(w)
        if cur == start:
            break
        loop.append(cur)

    length = sum(dist(a, b) for a, b in zip(loop, loop[1:] + loop[:1]))
    # Compute signed area to verify counter-clockwise loop (positive area in ENU = counter-clockwise)
    xs_l = [p(n)[0] for n in loop]
    zs_l = [p(n)[1] for n in loop]
    area2 = sum(xs_l[i] * zs_l[(i + 1) % len(loop)] - xs_l[(i + 1) % len(loop)] * zs_l[i] for i in range(len(loop)))
    print(f'loop nodes {len(loop)}, length {length:.1f} m (official 2023+ lap ~4940 m), area2={area2:.0f} (CCW={area2 > 0})')

    pts = []
    s_acc = 0.0
    for i, n in enumerate(loop):
        lat, lon, _ = nodes[n]
        x, z = p(n)
        w = ways.get(wayseq[i]) if i < len(wayseq) else None
        tags = w.get('tags', {}) if w else {}
        is_bridge = tags.get('bridge', 'no') not in ('no', '')
        pts.append({
            'id': n,
            'lat': lat,
            'lon': lon,
            'x': x,
            'z': z,
            's': s_acc,
            'way': wayseq[i],
            'name': tags.get('name', ''),
            'highway': tags.get('highway', ''),
            'tunnel': False,
            'bridge': is_bridge,
            'layer': int(tags.get('layer', '0')) if str(tags.get('layer', '0')).lstrip('-').isdigit() else 0,
        })
        nxt = loop[(i + 1) % len(loop)]
        s_acc += dist(n, nxt)

    write_json(BUILD / 'centreline_osm.json', {
        'relation': CIRCUIT_RELATION,
        'startNode': START_NODE,
        'length2d': length,
        'bridges': bridges,
        'points': pts,
    })
    print('wrote centreline_osm.json')


if __name__ == '__main__':
    main()
