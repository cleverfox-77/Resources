#!/usr/bin/env python3
"""Singapore (Marina Bay) pit lane extraction (November 27 2026).

Wraps Tools/pit_lane_extract_nov05.py using the builder's design line
(SourceData/Singapore/build/pit_design.json) without touching other circuits.

Usage:
  py -I -B Tools/singapore_pit_extract_nov27.py --model Assets/Models/Circuits/SingaporeGP/singapore.glb --out Assets/Resources/ApexFormula/Circuits/Pits
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pit_lane_extract_nov05 as px  # noqa: E402

ROOT = HERE.parent
DOC = ROOT / 'Documentation' / 'Validation' / '2026-11-27' / 'singapore-pit' / 'lanes'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True, help='GLB to read (project-relative)')
    ap.add_argument('--out', required=True, help='folder for SingaporeGP.json (project-relative)')
    ap.add_argument('--verify-only', action='store_true')
    a = ap.parse_args()
    model = (ROOT / a.model).resolve()
    out = (ROOT / a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    DOC.mkdir(parents=True, exist_ok=True)

    px.MODELS = model.parent.parent if model.parent.name == 'SingaporeGP' else model.parent
    rel_glb = model.name if px.MODELS == model.parent else f'{model.parent.name}/{model.name}'
    if 'SingaporeGP' not in px.ENUM:
        px.ENUM.append('SingaporeGP')
    if 'SingaporeGP' not in px.NEW_CIRCUITS:
        px.NEW_CIRCUITS = tuple(px.NEW_CIRCUITS) + ('SingaporeGP',)
    px.CIRCUITS['SingaporeGP'] = dict(
        country='Singapore',
        glb=rel_glb,
        method='inhouse',
        prefix='Singapore',
        osm=None,
        design='SourceData/Singapore/build/pit_design.json',
        opening_corridor=1.5,
        keep_design_roads=True,
        limit=80,
        target=22.4,
        src='singapore.glb Singapore_PitLane ribbon with the built entry and exit lanes, builder design line',
    )
    px.OUT_JSON = out
    px.OUT_DOC = DOC
    px.OUT_DOC2 = DOC

    if not a.verify_only:
        data, s = px.run_circuit('SingaporeGP', False)
        print(
            'round 1+2: path %.0f m zone %.0f m boxes %d openings %d surfaces %d loss %.1f/%.1f flags %s errors %s'
            % (
                s['length'],
                s['zone'],
                s['boxes'],
                s['openings'],
                s['surfaces'],
                s['est'],
                s['target'],
                s['flags'],
                s['errors'],
            ),
            flush=True,
        )
        if s.get('probe_fails'):
            print('probe fails:', s['probe_fails'], flush=True)
        reports = px.relayout_cli(['SingaporeGP'], True)
        print(px.write_summary3(reports), flush=True)

    bad = px.verify_cli(['SingaporeGP'])
    print('verify:', 'FAIL' if bad else 'PASS', flush=True)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
