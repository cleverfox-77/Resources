"""Shared helpers for the Monaco rebuild from public data (October 10 2026).

Projection: local east-north-up tangent plane on the WGS84 ellipsoid, origin at the OSM start-finish node of relation
148194. Unity world: x = east, y = up, z = north (metres). Over the 2 km area the tangent-plane error is far below
the accuracy of the source data (centimetres versus about a metre).
"""
import json
import math
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / 'SourceData' / 'Monaco'
OSM_DIR = SOURCE / 'osm'
DEM_DIR = SOURCE / 'dem'
BUILD = SOURCE / 'build'

A = 6378137.0
F = 1 / 298.257223563
E2 = F * (2 - F)

CIRCUIT_RELATION = 148194
START_FINISH_NODE = 4937755860


def ecef(lat, lon, h=0.0):
    la, lo = math.radians(lat), math.radians(lon)
    n = A / math.sqrt(1 - E2 * math.sin(la) ** 2)
    return ((n + h) * math.cos(la) * math.cos(lo), (n + h) * math.cos(la) * math.sin(lo), (n * (1 - E2) + h) * math.sin(la))


class Projection:
    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0
        self.o = ecef(lat0, lon0)
        la, lo = math.radians(lat0), math.radians(lon0)
        self.e = (-math.sin(lo), math.cos(lo), 0.0)
        self.n = (-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la))
        self.u = (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))

    def en(self, lat, lon):
        """(east, north) metres of a point on the ellipsoid, tangent plane at the origin."""
        p = ecef(lat, lon)
        d = (p[0] - self.o[0], p[1] - self.o[1], p[2] - self.o[2])
        return (d[0] * self.e[0] + d[1] * self.e[1] + d[2] * self.e[2],
                d[0] * self.n[0] + d[1] * self.n[1] + d[2] * self.n[2])

    def latlon(self, east, north):
        """Inverse by Newton iteration (sub-millimetre after three steps here)."""
        lat, lon = self.lat0, self.lon0
        for _ in range(4):
            e0, n0 = self.en(lat, lon)
            lat += (north - n0) / 111132.0
            lon += (east - e0) / (111320.0 * math.cos(math.radians(lat)))
        return lat, lon


def load_osm(*names):
    """Merge Overpass JSON files: returns (nodes {id: (lat, lon, tags)}, ways {id: way}, relations {id: rel})."""
    nodes, ways, rels = {}, {}, {}
    for name in names:
        p = OSM_DIR / name
        if not p.exists():
            continue
        for e in json.loads(p.read_text(encoding='utf-8'))['elements']:
            if e['type'] == 'node':
                old = nodes.get(e['id'])
                tags = e.get('tags') or (old[2] if old else {})
                nodes[e['id']] = (e['lat'], e['lon'], tags)
            elif e['type'] == 'way':
                ways[e['id']] = e
            else:
                rels[e['id']] = e
    return nodes, ways, rels


def projection_for(nodes):
    lat, lon, _ = nodes[START_FINISH_NODE]
    return Projection(lat, lon)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1), encoding='utf-8')
    tmp.replace(path)
