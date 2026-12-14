"""Shared helpers for the Marina Bay (Singapore) circuit build from public data (November 27 2026).

Local east-north-up tangent plane on the WGS84 ellipsoid, origin at the OSM start node of relation 421263
("Marina Bay Street Circuit", role 'start'). Unity world: x = east, y = up, z = north (metres).
Sea level sits at y = 0.
"""
import json
from pathlib import Path

from monaco_geo_oct10 import Projection, write_json  # noqa: F401

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / 'SourceData' / 'Singapore'
OSM_DIR = SOURCE / 'osm'
BUILD = SOURCE / 'build'

CIRCUIT_RELATION = 421263
START_NODE = 4281759834      # role 'start' on Republic Boulevard
FINISH_NODE = 13826310653    # role 'finish' south of start on Republic Boulevard
PIT_LANE_WAY = 100484287     # role 'pitlane' (west/bay side of Republic Boulevard)
DATUM_LIFT = 0.0


def load_osm(*names):
    """Merge OSM JSON files: returns (nodes {id: (lat, lon, tags)}, ways {id: way}, relations {id: rel})."""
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
            elif e['type'] == 'relation':
                rels[e['id']] = e
    return nodes, ways, rels


def projection_for(nodes):
    lat, lon, _ = nodes[START_NODE]
    return Projection(lat, lon)
