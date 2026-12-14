"""Marina Bay (Singapore) buildings: modern CBD/Marina Centre glass towers, colonial Civic District stone,
and near-track driver-sightline urban infill with mobile triangle budgeting (November 27 2026).

Subclasses/wraps baku_buildings_oct13 without touching shared Baku/Monaco modules. Honours SKIP_BUILDING_IDS /
REPLACES_BUILDINGS from singapore_landmarks_nov27 (including all OSM Flyer wheel-slice parts) and updates
city.building_union with infill footprints so downstream trees/lamps/grandstands never clip new buildings.

December 2 2026 repair (owner: buildings float, are incomplete, blank; SourceData/SingaporeBuildings_dec02/NOTES.md).
Measured first with SourceData/SingaporeBuildings_dec02/probe_dec02.py; four causes, all fixed here:

  1. HANGING PARTS. OpenStreetMap maps many towers as parts with a min_height (an upper block, a canopy, a sky bridge)
     and the collector drops the outline once parts cover it, so an upper part often had nothing under it: a stack of
     slabs in the air with daylight below. plan_city() now measures what every such part rests on. A part with nothing
     under it is built from the ground; a part that rests on a lower one but hangs out over the street gets the same
     building carried down to the ground under the overhang (a "filler" footprint with the parent's look). Overhangs
     narrower than 1.5 m stay overhangs (they have a closed soffit).
  2. BLANK END WALLS. A wall whose outside is another footprint was a "party" wall: plain stucco, no windows. That is
     right between equal neighbours, but a tower standing on (or beside) a lower block showed 30 storeys of blank white
     wall above it. SingaporeBuilder.classify() now compares heights: a wall that rises more than 3 m above the
     neighbour it stands against is a facade (windows, parapet).
  3. A BAND OF WALL MISSING UNDER THE ROOF. Shared generator: when the storey above the ground floor comes out lower
     than 2.4 m it is dropped, but the ground floor kept its own height, so the band up to the roof was never built
     on near walls (you saw the underside of the roof through it). ground_piece() closes it.
  4. PLAIN BOXES BESIDE DETAILED BUILDINGS. The 115 near-track infill blocks were textured prisms (no ground floor, no
     parapet, no roof plant; the crown box was untextured trim). They are now footprints handed to the same builder as
     every OSM building, so they get the same street level, parapets and roof plant, and the tower on a podium is a
     real part standing on it. Their placement (random sequence) is unchanged.

Every footprint built is recorded (city.sg_records; the build writes it to building_records.json).
"""
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baku_buildings_oct13 as BB  # noqa: E402
import monaco_buildings2_oct10 as M  # noqa: E402
from monaco_buildings2_oct10 import col4, uv_strip, splits  # noqa: E402
from monaco_city_oct10 import rnd  # noqa: E402

MATERIALS_EXTRA = {
    'Monaco_BldRoofMetal': dict(base='srgb_monaco_bld_roof_metal.png', metallic=0.35, roughness=0.55, role='ignore'),
}

BB.OLD_CITY_WAY = -1

# Modern cool-neutral Singapore architectural curtain-wall & limestone palettes (against FT.STUCCO_BASE / ASHlAR)
WALL_SG_MODERN = [
    ((226, 232, 238), 16), ((214, 222, 230), 14), ((234, 236, 240), 14),
    ((198, 208, 218), 10), ((208, 218, 222), 10), ((224, 226, 228), 12),
    ((186, 198, 210), 8), ((238, 236, 230), 8), ((210, 214, 212), 8),
]
WALL_SG_CIVIC = [
    ((236, 232, 220), 18), ((232, 224, 206), 14), ((228, 218, 194), 12),
    ((240, 238, 232), 12), ((220, 210, 190), 8),
]
SG_CIVIC_KINDS = frozenset({
    'cathedral', 'church', 'chapel', 'temple', 'mosque', 'synagogue',
    'museum', 'theatre', 'civic', 'government', 'public', 'courthouse',
})

# --- December 2 2026: grounding and facades -----------------------------------------------------------------------
HANG_TOL = 1.5          # an underside within this of the top of the part below rests on it
HANG_LOW = 4.0          # an underside lower than this above the ground: the part is simply built from the ground
HANG_SLIVER = 0.75      # an overhang narrower than 2 x this stays an overhang (closed soffit)
HANG_MIN_AREA = 12.0    # m2 of overhang before anything is built under it
HANG_BARE = 0.15        # less than this share of the footprint resting on something: the part itself goes to the ground
EXPOSED = 1.5           # a wall against a neighbour becomes a facade when it rises this far above that neighbour
EXPOSED_FOOT = 3.0      # ... or when the neighbour starts this far above the wall's own foot (a canopy, a hanging part)
FILLER_ID0 = -20000000  # synthetic footprint ids: fillers count down from here, infill from INFILL_ID0
INFILL_ID0 = -10000000

HEIGHTS = {}            # bid -> (height, min_height): fillers, infill and parts built from the ground
STYLE_OF = {}           # filler bid -> (parent bid, parent tags, parent height, parent area): same look as the parent
KIND = {}               # bid -> 'filler' | 'infill'  (absent: OSM)


def replaced_ids(city=None):
    out = set()
    try:
        import singapore_landmarks_nov27 as lm
        for attr in ('SKIP_BUILDING_IDS', 'REPLACES_BUILDINGS'):
            out.update(getattr(lm, attr, ()))
    except ImportError:
        pass
    if city is not None:
        # Guard against any uncatalogued OSM building:part wheel slices around the Singapore Flyer (-121, -252)
        for bid, tags, p in city.buildings:
            if 'building:part' in tags and p.area < 85.0:
                cx, cz = p.centroid.x, p.centroid.y
                if math.hypot(cx - (-121.0), cz - (-252.0)) < 85.0:
                    h, _ = city.building_height(bid, tags, p.area)
                    if h > 70.0:
                        out.add(bid)
    return out


def osm_height(city, bid, tags, area, old):
    """Height calibration favouring realistic Marina Centre / CBD high-rises for untagged large footprints."""
    h, minh = city.building_height(bid, tags, area)
    tagged = 'height' in tags or 'building:levels' in tags
    if tagged:
        return h, minh, tagged
    r, r2 = rnd('sg', bid, 'lv'), rnd('sg', bid, 'lv2')
    kind = tags.get('building', tags.get('building:part', 'yes'))
    if kind in BB.LOW_KINDS or area < 25:
        lv = 1
    elif area < 80:
        lv = 2 + int(r * 2)
    elif area < 240:
        lv = 3 + int(r * 4)
    elif area < 650:
        lv = 5 + int(r * 7) if r2 > 0.25 else (11 + int(r * 7))
    else:
        lv = 8 + int(r * 9) if r2 > 0.30 else (15 + int(r * 11))
    if kind in ('office', 'commercial', 'hotel') and area >= 400:
        lv = max(lv, 10 + int(r * 10))
    return lv * 3.5 + 1.5, minh, tagged


def singapore_height(city, bid, tags, area, old):
    """(height, min_height, tagged) as the builder uses it: the OSM estimate, unless plan_city() decided otherwise."""
    if bid in HEIGHTS:
        h, minh = HEIGHTS[bid]
        return h, minh, True
    return osm_height(city, bid, tags, area, old)


def make_singapore_style_cls(city):
    # Track centroid coords for district lookup via spatial map on poly/bid when called from BB.BakuBuilder
    coord_map = {bid: (p.centroid.x, p.centroid.y) for bid, _, p in city.buildings}

    class SingaporeStyle(BB.BakuStyle):
        def __init__(self, bid, tags, h, area, old, monument):
            own = bid
            if bid in STYLE_OF:                     # a filler looks like the part it carries
                bid, tags, h, area = STYLE_OF[bid]
            super().__init__(bid, tags, h, area, old, monument)
            kind = tags.get('building', tags.get('building:part', 'yes'))
            cx, cz = coord_map.get(own, coord_map.get(bid, (0.0, 0.0)))
            in_civic = (cx < -1020.0 and cz > -620.0 and h < 34.0) or (kind in SG_CIVIC_KINDS)
            R = self.R
            if monument:
                return
            if in_civic:
                self.fam = 'oilboom'
                self.far = BB.FAR_A
                self.wall = BB.tint(M.pick(WALL_SG_CIVIC, R('sgw')))
                self.trim = np.clip(self.wall * 1.04, 0, 1)
                self.trim_c = self.trim
                self.ground = np.clip(self.wall * 0.94, 0, 1)
                self.plinth = np.clip(self.wall * 0.86, 0, 1)
            else:
                # Marina Bay modern steel & glass cityscape (high-rises -> office curtain wall, mid-rise -> modern/commercial)
                if h >= 22.0 or area >= 550.0:
                    self.fam = 'office' if R('sgf') < 0.65 else 'modern'
                    self.far = BB.FAR_M
                else:
                    self.fam = 'modern' if R('sgf') < 0.55 else 'soviet'
                    self.far = BB.FAR_M if self.fam == 'modern' else BB.FAR_B
                self.wall = BB.tint(M.pick(WALL_SG_MODERN, R('sgw')))
                self.trim = np.clip(self.wall * 1.03, 0, 1)
                self.trim_c = self.trim
                self.ground = np.clip(self.wall * 0.90, 0, 1)
                self.plinth = np.clip(self.wall * 0.82, 0, 1)
                self.bays = (2, 2, 2)
                self.win_set = [8, 9]
                self.D = 1.0 + 0.5 * R('D') if self.fam == 'modern' else 0.25
                self.hood_floors = ()
                self.bal = 'none'
                self.cornice_h, self.cornice_d = 0.0, 0.0
                self.parapet = 'solid'
                self.parapet_h = 1.0
                self.metal_roof = False
                self.rustic = False

    return SingaporeStyle


# ======================================================================================================================
def _poly(p):
    """The polygon the builder builds for a footprint (the largest piece of a multipolygon), or None."""
    if isinstance(p, Polygon):
        return p
    if isinstance(p, MultiPolygon):
        return max(p.geoms, key=lambda g: g.area)
    return None


def _levels(city, bid, tags, poly):
    """ref, ground min / max, underside and top of a footprint: the formulas of BakuBuilder.building()."""
    h, minh, _ = singapore_height(city, bid, tags, poly.area, False)
    c = np.array(poly.exterior.coords)
    gnd = city.terrain_height(c[:, 0], c[:, 1])
    ref = float(np.mean(gnd))
    top = max(ref + h, float(gnd.max()) + 2.5)
    under = ref + minh if minh > 0 else float(gnd.min()) - .8
    return dict(h=h, minh=minh, ref=ref, gmin=float(gnd.min()), gmax=float(gnd.max()), under=under, top=top)


def _pieces(g):
    if g.is_empty:
        return []
    return [p for p in (g.geoms if hasattr(g, 'geoms') else [g]) if isinstance(p, Polygon) and not p.is_empty]


def plan_city(city, skip):
    """Decide what every hanging part stands on (see the module text, cause 1). Adds the filler footprints to
    city.buildings, fills HEIGHTS / STYLE_OF / KIND and returns {bid: levels dict} for every footprint to be built."""
    items = []
    for bid, tags, p in city.buildings:
        poly = _poly(p)
        if bid in skip or poly is None:
            continue
        items.append((bid, tags, poly))
    lv = {bid: _levels(city, bid, tags, poly) for bid, tags, poly in items}
    polys = [poly for _, _, poly in items]
    tree = STRtree(polys)
    stats = dict(hanging=0, resting=0, sunk=0, grounded=0, bridges=0, carried=0, fillers=0, filler_m2=0.0)
    fillers = []
    relevel = []
    order = sorted(range(len(items)), key=lambda i: lv[items[i][0]]['under'])
    for i in order:
        bid, tags, poly = items[i]
        a = lv[bid]
        if not (a['minh'] > 0 and a['under'] > a['gmin'] + 1.5):
            continue
        stats['hanging'] += 1
        if a['under'] - a['gmin'] < HANG_LOW:
            HEIGHTS[bid] = (a['h'], 0.0)
            relevel.append(i)
            stats['grounded'] += 1
            continue
        below, beside = [], 0
        for j in tree.query(poly.buffer(.5)):
            j = int(j)
            if j == i:
                continue
            b = lv[items[j][0]]
            if b['under'] < a['under'] - .5 and b['top'] >= a['under'] - HANG_TOL and polys[j].intersects(poly):
                below.append(polys[j])
            elif b['under'] < a['top'] - 1.0 and b['top'] > a['under'] + 1.0 and polys[j].distance(poly) < .5:
                beside += 1
        lower = unary_union(below) if below else Polygon()
        support = lower.buffer(.3).intersection(poly) if below else Polygon()
        hang = poly.difference(support) if not support.is_empty else poly
        hang = hang.buffer(-HANG_SLIVER).buffer(HANG_SLIVER).intersection(poly)
        over = [g for g in _pieces(hang) if g.area >= HANG_MIN_AREA]
        if not over:
            stats['resting'] += 1
            # a part that stands well inside the roof below (no wall of it on a wall of the part below) is sunk 1.3 m
            # into that roof: the roof of a detailed building lies 1 m below its parapet top, where the part starts
            if a['minh'] > 2.0 and poly.buffer(.6).within(lower):
                HEIGHTS[bid] = (a['h'], a['minh'] - 1.3)
                relevel.append(i)
                stats['sunk'] += 1
            continue
        if support.area < HANG_BARE * poly.area:
            mrr = poly.minimum_rotated_rectangle
            c = np.array(mrr.exterior.coords)
            width = min(float(np.hypot(*(c[1] - c[0]))), float(np.hypot(*(c[2] - c[1]))))
            if width <= 9.0 and beside >= 2:
                stats['bridges'] += 1                # a link between two taller neighbours: held at both ends
                continue
            HEIGHTS[bid] = (a['h'], 0.0)
            relevel.append(i)
            stats['grounded'] += 1
            continue
        stats['carried'] += 1
        for g in over:
            g = g.simplify(.2)
            if g.is_empty or not isinstance(g, Polygon) or g.area < HANG_MIN_AREA:
                continue
            c = np.array(g.exterior.coords)
            ref = float(np.mean(city.terrain_height(c[:, 0], c[:, 1])))
            if a['under'] - ref < 3.0:
                continue
            fid = FILLER_ID0 - len(fillers)
            ftags = {k: v for k, v in tags.items() if k not in ('min_height', 'building:min_level', 'height', 'building:levels')}
            ftags.setdefault('building:part', 'yes')
            HEIGHTS[fid] = (a['under'] - ref, 0.0)
            STYLE_OF[fid] = (bid, tags, a['h'], poly.area)
            KIND[fid] = 'filler'
            fillers.append((fid, ftags, g))
            stats['fillers'] += 1
            stats['filler_m2'] += g.area
    for fid, ftags, g in fillers:
        city.buildings.append((fid, ftags, g))
        lv[fid] = _levels(city, fid, ftags, g)
    for i in relevel:
        bid, tags, poly = items[i]
        lv[bid] = _levels(city, bid, tags, poly)
    stats['filler_m2'] = round(stats['filler_m2'], 1)
    return lv, stats


def plan_singapore_infill(city, track):
    """Fill bare near-track Marina Bay sightline blocks (Pit/T1-T6, Nicoll Hwy, Esplanade/Raffles Ave) with
    authentic modern Singapore commercial podiums & glass curtain-wall towers, strictly clear of track/stands/water.

    Placement is the November 27 one (same random sequence, same footprints). December 2 2026: the blocks are no longer
    textured prisms; each becomes a footprint for the builder: (id, tags, polygon), heights in HEIGHTS."""
    import singapore_place_nov27 as sp
    import singapore_landmarks_nov27 as sl

    pit_fp = sp.pit_footprint(track)
    fx, fz = sl._way_center(city, sl.FLYER_WAY, (-133.0, -260.8))
    flyer_keep = Point(fx, fz).buffer(56.0)
    blocked = unary_union([
        city.carve.buffer(17.5),
        pit_fp.buffer(6.0),
        city.building_union.buffer(3.5) if not city.building_union.is_empty else Polygon(),
        city.water.buffer(2.5),
        flyer_keep,
    ]).buffer(0)
    shapely.prepare(blocked)

    # Sightline corridors: (s_start, s_end, step_m, sides, near_height_range, add_tower_prob)
    zones = [
        (4760, 4900, 44.0, (-1,), (18.0, 42.0), 0.70),      # Opposite pit building (high glass skyline backdrop)
        (0, 1020, 42.0, (+1, -1), (18.0, 56.0), 0.75),        # Pit/T1 Sheares/T3/Republic Blvd/T5-T6 Marina Centre
        (1580, 2120, 46.0, (+1, -1), (16.0, 46.0), 0.65),     # Nicoll Hwy / Stamford Rd commercial frontage
        (3220, 4460, 42.0, (+1, -1), (20.0, 62.0), 0.80),     # Esplanade / Raffles Ave / Marina Promenade waterfront
        (4460, 4760, 46.0, (+1, -1), (18.0, 48.0), 0.70),     # T18-T19 Flyer / Bayfront avenue towers
    ]

    placed_polys = []
    out = []
    blocks = 0
    scale_s = track.length2d / 4901.0
    rng = np.random.default_rng(20261127)

    def emit(pts, top_abs, under_abs=None, kind='office'):
        poly = Polygon(pts)
        c = np.array(poly.exterior.coords)
        ref = float(np.mean(city.terrain_height(c[:, 0], c[:, 1])))
        bid = INFILL_ID0 - len(out)
        HEIGHTS[bid] = (top_abs - ref, 0.0 if under_abs is None else max(0.0, under_abs - ref))
        KIND[bid] = 'infill'
        out.append((bid, {'building': kind, 'sg:infill': 'yes'}, poly))

    for s0, s1, step_m, sides, h_rng, tower_p in zones:
        for s_raw in np.arange(s0, s1, step_m):
            i = int(round(s_raw * scale_s)) % track.n
            if track.bridge[i]:
                continue
            fwd = track.fwd[i]
            lft = track.left[i]
            for side in sides:
                if track.shared_side[i] == side:
                    continue
                bar = float(track.barrier_left[i] if side > 0 else track.barrier_right[i])
                L = float(rng.uniform(22.0, 36.0))
                D = float(rng.uniform(16.0, 24.0))
                for extra_off in (20.0, 27.0, 36.0, 48.0, 64.0):
                    c = track.xz[i] + lft * side * (bar + extra_off + D * 0.5)
                    hw, hd = L * 0.5, D * 0.5
                    pts = np.array([
                        c + fwd * hw + lft * side * hd,
                        c - fwd * hw + lft * side * hd,
                        c - fwd * hw - lft * side * hd,
                        c + fwd * hw - lft * side * hd,
                    ])
                    fp = Polygon(pts)
                    if not city.land.contains(fp) or fp.intersects(blocked):
                        continue
                    if any(fp.intersects(u) for u in placed_polys):
                        continue

                    g_arr = city.terrain_height(pts[:, 0], pts[:, 1])
                    gnd_top = float(max(g_arr.max(), track.y[i]))
                    h_total = float(rng.uniform(*h_rng))
                    rng.random()                          # (November 27: tint; the style now picks it per footprint)
                    rng.uniform(0.84, 0.98)               # (tint shade)
                    rng.random()                          # (far material choice)

                    if rng.random() < tower_p and h_total >= 24.0:
                        # Stepped commercial podium + modern glass curtain-wall tower shaft standing on it
                        h_pod = gnd_top + float(rng.uniform(8.5, 14.0))
                        emit(pts, h_pod, kind='commercial')
                        pts_tw = c + (pts - c) * 0.72
                        emit(pts_tw, gnd_top + h_total, under_abs=h_pod)
                        rng.uniform(2.5, 4.5)             # (the old untextured crown box; the builder adds roof plant)
                    else:
                        emit(pts, gnd_top + h_total)

                    placed_polys.append(fp.buffer(3.5))
                    blocks += 1
                    # Also try placing a taller second-row tower deeper behind this block for multi-depth city feel!
                    if extra_off <= 28.0 and rng.random() < 0.75:
                        c2 = track.xz[i] + lft * side * (bar + extra_off + D + 14.0 + hd)
                        pts2 = np.array([
                            c2 + fwd * hw + lft * side * hd,
                            c2 - fwd * hw + lft * side * hd,
                            c2 - fwd * hw - lft * side * hd,
                            c2 + fwd * hw - lft * side * hd,
                        ])
                        fp2 = Polygon(pts2)
                        if city.land.contains(fp2) and not fp2.intersects(blocked) and not any(fp2.intersects(u) for u in placed_polys):
                            g2 = city.terrain_height(pts2[:, 0], pts2[:, 1])
                            h2 = float(max(g2.max(), track.y[i])) + float(rng.uniform(34.0, 86.0))
                            rng.random()                  # (tint)
                            rng.uniform(0.82, 0.96)       # (tint shade)
                            emit(pts2, h2)
                            placed_polys.append(fp2.buffer(3.5))
                            blocks += 1
                    break
    return out, blocks


# ======================================================================================================================
class SingaporeBuilder(BB.BakuBuilder):
    """BakuBuilder with the December 2 2026 repairs (module text, causes 2 to 4) and a record of every footprint."""

    levels = {}         # set by build_buildings(): {bid: levels dict} from plan_city()

    def __init__(self, city, track, bucket):
        super().__init__(city, track, bucket)
        self.records = city.sg_records = []
        ids = [bid for bid in self.levels]
        by_id = {bid: _poly(p) for bid, _, p in city.buildings}
        self.nb_ids = [bid for bid in ids if by_id.get(bid) is not None]
        self.nb_polys = [by_id[bid] for bid in self.nb_ids]
        self.nb_top = np.array([self.levels[bid]['top'] for bid in self.nb_ids])
        self.nb_under = np.array([self.levels[bid]['under'] for bid in self.nb_ids])
        self.nb_tree = STRtree(self.nb_polys)
        self.cur_bid, self.cur_top, self.cur_under, self.cur_rec = None, 1e9, -1e9, None
        self.land = city.land
        shapely.prepare(self.land)
        self.no_go_prep = self.no_go.buffer(0)
        shapely.prepare(self.no_go_prep)
        # The map has blocks that span the road (a mall bridging the boulevard). The builder cuts them at the barrier
        # line, but its two unions of footprints (the "is there a neighbour" test and the "is it hidden from the track"
        # test) were the uncut outlines, so the road itself counted as a building: the cut faces were blank party
        # walls, and every wall that looks across the road there was "hidden". Both unions now end at the cut.
        self.bunion = self.bunion.difference(self.no_go).buffer(0)
        shapely.prepare(self.bunion)
        self.occ = self.occ.difference(self.no_go).buffer(0)
        self.occ_low = self.occ_low.difference(self.no_go).buffer(0)
        shapely.prepare(self.occ)
        shapely.prepare(self.occ_low)

    # --- a wall against a neighbour: blank only where the neighbour really covers it ---------------------------------
    def neighbour_span(self, pts):
        """Per point: (underside, top) of the OTHER footprint over it that covers most height (inf, -inf: open air)."""
        lo = np.full(len(pts), np.inf)
        hi = np.full(len(pts), -np.inf)
        for k, p in enumerate(pts):
            for j in self.nb_tree.query(Point(p[0], p[1])):
                j = int(j)
                if self.nb_ids[j] != self.cur_bid and self.nb_top[j] - self.nb_under[j] > hi[k] - lo[k]                         and shapely.contains_xy(self.nb_polys[j], p[0], p[1]):
                    lo[k], hi[k] = self.nb_under[j], self.nb_top[j]
        return lo, hi

    def classify(self, seg, poly_all, inner):
        tier, d = super().classify(seg, poly_all, inner)
        if tier == 'party':
            probe = [seg.mid + seg.n * .8]
            if seg.L > 4:
                probe += [seg.a + seg.t * seg.L * .25 + seg.n * .8, seg.a + seg.t * seg.L * .75 + seg.n * .8]
            lo, hi = self.neighbour_span(probe)
            d = self.track_dist(seg.mid)
            P = np.array(probe)
            cut = shapely.contains_xy(self.no_go_prep, P[:, 0], P[:, 1]).sum() * 2 > len(P)
            if cut:
                # a face where the footprint was cut at the track's barrier line (a block that spans the road in the
                # map data): what lies beyond it is the circuit, not a neighbour. It was a blank "party" wall, 20 m high
                # right behind the fence, because the uncut outlines still cover the road
                self.stats['party_cut_at_track'] += 1
            if cut or float(lo.max()) - self.cur_under > EXPOSED_FOOT:
                # the neighbour hangs above the wall's foot (a canopy, an upper part): the wall stands in the open
                # from the ground up, so it is classified like any free wall (it may be a near wall)
                if not cut:
                    self.stats['party_open_below'] += 1
                tier = 'mid' if d < BB.MID else 'far'
                if d < BB.NEAR_GROUND:
                    idx = np.array(self.city.track_tree.query_ball_point(seg.mid + seg.n * 1.0, BB.NEAR_GROUND), int)
                    if len(idx):
                        v = self.track.xz[idx] - seg.mid
                        front = idx[(v @ seg.n) > 1.5]
                        if len(front) and self.visible(seg, self.track.xz[front]):
                            tier = 'near'
            elif self.cur_top - float(hi.min()) > EXPOSED:
                # it rises above the neighbour: a facade (painted, with a parapet), never street-level detail
                self.stats['party_exposed'] += 1
                tier = 'mid' if d < BB.MID else 'far'
            else:
                d = 1e9
        if self.cur_rec is not None:
            self.cur_rec['walls'][tier] = round(self.cur_rec['walls'].get(tier, 0.0) + seg.L, 1)
        return tier, d

    # --- a wall in the water, or past the edge of the modelled ground, goes down under the water ------------------
    def mesh_floor(self, s, bottom, s0=0.0, s1=None):
        lo = super().mesh_floor(s, bottom, s0, s1)
        e = s.L if s1 is None else s1
        mid = s.a + s.t * ((s0 + e) * 0.5)
        if lo > -1.0 and not shapely.contains_xy(self.land, mid[0], mid[1]):
            # the height model says "ground" here but the scene has water (a pavilion in the bay), or nothing at all
            # (footprints up to 450 m outside the terrain): the wall used to stop in mid air above it
            lo = -1.0
            self.stats['walls_to_water'] += 1
        return lo

    # --- the band the shared generator leaves open under the roof (module text, cause 3) -----------------------------
    def ground_piece(self, acc, st, s, j, s0, s1, f0, f1, window_bay, nb, full=True):
        super().ground_piece(acc, st, s, j, s0, s1, f0, f1, window_bay, nb, full)
        if getattr(st, 'nup', 1) == 0 and f1 < st.yc - .02:
            for ya, yn, Y0 in splits(f1, st.yc, 0.0, 3.5):
                acc.quad(BB.TRIM, s.quad(s0, s1, ya, yn), s.n3, uv_strip('stucco', s, s0, s1, Y0, Y0 + yn - ya, st.xoff),
                         col4(st.wall, 1.0))
            self.stats['band_closed'] += 1

    def near_wall(self, acc, st, s, base, top_wall):
        # A footprint on sloping ground: the builder's `base` is the MEAN ground of the whole footprint less 0.8 m, and
        # a near wall draws no storey that starts below base + 0.8 m. On the downhill side (the road at 6.5 m, the mean
        # ground at 11.3 m) that left the street-level storey out and a blank wall 7 m high behind the fence. The wall's
        # own ground decides instead (only for walls that stand on the ground; a raised part keeps its underside).
        if getattr(s, 'ext', False):
            g = self.ground([s.a + s.t * (s.L * f) + s.n * .6 for f in (.05, .25, .5, .75, .95)])
            low = float(np.min(g)) - .8
            if low < base - .3:
                base = low
                self.stats['near_wall_downhill'] += 1
        # infill blocks: street level in real geometry, upper floors painted (never the per-floor recessed glazing:
        # 115 blocks of it would cost more triangles than the rest of the near city)
        if KIND.get(self.cur_bid) == 'infill':
            keep = s.dist
            s.dist = max(s.dist, BB.NEAR_FULL + 1.0)
            try:
                super().near_wall(acc, st, s, base, top_wall)
            finally:
                s.dist = keep
            return
        super().near_wall(acc, st, s, base, top_wall)

    # --- the slot under the roof of a building with a cornice ---------------------------------------------------------------
    def wall(self, acc, st, s, base, detailed):
        super().wall(acc, st, s, base, detailed)
        # shared generator: a detailed building's roof lies one cornice height above its wall tops, and the cornice band
        # that covers the difference is only built on near and mid walls. On its party, internal and far walls the
        # strip between wall top and roof stayed open (the roof's underside showed through it)
        if detailed and st.roof_y > st.yc + .02 and s.tier in ('party', 'internal', 'far'):
            acc.quad(BB.TRIM, s.quad(0, s.L, st.yc, st.roof_y), s.n3,
                     uv_strip('stucco', s, 0, s.L, 0, st.roof_y - st.yc, st.xoff), col4(st.wall, 1.0))
            self.stats['slot_closed'] += 1

    # --- a cornice that stops is closed at its end ---------------------------------------------------------------------
    def ring_top(self, acc, st, ring, base):
        super().ring_top(acc, st, ring, base)
        ch = st.cornice_h
        n = len(ring)
        if ch <= 0 or n < 3:
            return
        # the same run of walls, the same mitres and overhang as BakuBuilder.ring_top: where a wall with a cornice
        # meets one without (a party, internal or far wall) the box of front, soffit and top used to end open
        drawn = [not (s.tier in ('party', 'internal', 'far') or s.L < .3) for s in ring]
        M_ = []
        for i, s in enumerate(ring):
            prev = ring[i - 1]
            M_.append(BB.mitre(prev.n, s.n) if np.allclose(prev.b, s.a, atol=1e-6) else s.n.copy())
        M_.append(M_[0])
        yc = st.yc
        for i, s in enumerate(ring):
            if not drawn[i]:
                continue
            nxt = ring[(i + 1) % n]
            joined_a = np.allclose(ring[i - 1].b, s.a, atol=1e-6)
            joined_b = np.allclose(s.b, nxt.a, atol=1e-6)
            ma, mb = M_[i], (M_[i + 1] if joined_b else s.n.copy())
            room = min(s.room, ring[i - 1].room, nxt.room)
            cd = min(st.cornice_d, room / max(1.0, float(np.hypot(*ma)), float(np.hypot(*mb))))
            if cd <= .08:
                continue
            for end, m, joined, other, sign in ((s.a, ma, joined_a, drawn[i - 1], -1.0), (s.b, mb, joined_b, drawn[(i + 1) % n], 1.0)):
                if joined and other:
                    continue
                o = end + m * cd
                P = [(end[0], yc, end[1]), (o[0], yc, o[1]), (o[0], yc + ch, o[1]), (end[0], yc + ch, end[1])]
                acc.quad(BB.TRIM, P, (s.t[0] * sign, 0, s.t[1] * sign), uv_strip('stucco', s, 0, cd, 0, ch, st.xoff), col4(st.trim_c, .9))
                self.stats['cornice_ends_closed'] += 1

    # --- string courses and window hoods are closed at their ends -------------------------------------------------------
    def _ends(self, acc, st, s, x0, x1, y0, y1, dep):
        if dep < .06:
            return
        for xs, sg in ((x0, -1.0), (x1, 1.0)):
            P = [s.P(xs, y0, 0), s.P(xs, y0, dep), s.P(xs, y1, dep), s.P(xs, y1, 0)]
            acc.quad(BB.TRIM, P, (s.t[0] * sg, 0, s.t[1] * sg), uv_strip('stucco', s, xs, xs + dep, 0, y1 - y0, st.xoff), col4(st.trim_c, .8))

    def course(self, acc, st, s, x0, x1, y0, y1, dep, reg):
        # the shared generator builds front, soffit and top of a projecting band and leaves both ends open: where a
        # wall ends at a corner or a recess one looked into the band from the side
        super().course(acc, st, s, x0, x1, y0, y1, dep, reg)
        self._ends(acc, st, s, x0, x1, y0, y1, dep)

    def hood(self, acc, st, s, x0, x1, y0):
        super().hood(acc, st, s, x0, x1, y0)
        self._ends(acc, st, s, x0, x1, y0, y0 + .2, .16)

    # --- roof plant stays on its roof ------------------------------------------------------------------------------------
    def roof(self, acc, st, p, base, detailed, nearest):
        self.cur_roof = p.buffer(-.3)
        super().roof(acc, st, p, base, detailed, nearest)

    def rbox(self, acc, st, c, t, n, sx, sz, y0, sy, kind):
        # the shared generator drops plant rooms and air-conditioning units anywhere 2 m inside the roof outline, so a
        # 4 m housing could hang over the edge; the boxes have no underside, and from the street one looked into them
        if getattr(st, 'metal_roof', False):
            return                      # a pitched metal roof: the boxes stood on a level that is not there
        hx, hz = sx / 2, sz / 2
        corners = np.array([c - t * hx - n * hz, c + t * hx - n * hz, c + t * hx + n * hz, c - t * hx + n * hz])
        if not shapely.contains_xy(self.cur_roof, corners[:, 0], corners[:, 1]).all():
            self.stats['roof_plant_dropped'] += 1
            return
        super().rbox(acc, st, c, t, n, sx, sz, y0, sy, kind)

    # --- one footprint ------------------------------------------------------------------------------------------------
    def building(self, bid, tags, poly):
        a = self.levels.get(bid)
        self.cur_bid = bid
        self.cur_top = a['top'] if a else 1e9
        self.cur_under = a['under'] if a else -1e9
        before = sum(self.tris.values())
        built = self.stats['buildings']
        rec = None
        if a is not None:
            cen = poly.centroid
            rec = dict(id=int(bid), kind=KIND.get(bid, 'osm'), x=round(cen.x, 1), z=round(cen.y, 1), area=round(poly.area, 1),
                       track_m=round(self.track_dist(np.array([cen.x, cen.y])), 1),
                       ground_min=round(a['gmin'], 2), ground_max=round(a['gmax'], 2), ref=round(a['ref'], 2),
                       underside=round(a['under'], 2), top=round(a['top'], 2), min_height=round(a['minh'], 2),
                       osm_min_height=round(float(self.city.building_height(bid, tags, poly.area)[1]), 2) if bid > 0 else round(a['minh'], 2),
                       walls={})
            if bid in STYLE_OF:
                rec['carries'] = int(STYLE_OF[bid][0])
        self.cur_rec = rec
        super().building(bid, tags, poly)
        self.cur_rec = None
        if rec is not None and self.stats['buildings'] > built:
            rec['triangles'] = int(sum(self.tris.values()) - before)
            self.records.append(rec)


def build_buildings(city, bucket, track):
    import singapore_facade_textures_nov27 as sft
    sft.main()

    HEIGHTS.clear()
    STYLE_OF.clear()
    KIND.clear()
    keep_ng, keep_nf, keep_mid, keep_bg = BB.NEAR_GROUND, BB.NEAR_FULL, BB.MID, BB.BUDGET
    keep_rep, keep_h, keep_st = BB.replaced_ids, BB.baku_height, BB.BakuStyle
    skip_ids = replaced_ids(city)

    # the near-track infill first (placed against the OSM footprints only, as on November 27), then everything is one
    # city: the builder sees the infill as neighbours (walls hidden behind it are not detailed) and so do the planners
    infill, infill_cnt = plan_singapore_infill(city, track)
    city.buildings = list(city.buildings) + infill
    levels, plan_stats = plan_city(city, skip_ids)
    city.building_union = unary_union([p for _, _, p in city.buildings]).buffer(-0.4)
    try:
        BB.NEAR_GROUND = 95.0
        BB.NEAR_FULL = 52.0
        BB.MID = 340.0
        BB.BUDGET = 420000
        BB.replaced_ids = lambda: skip_ids
        BB.baku_height = singapore_height
        BB.BakuStyle = make_singapore_style_cls(city)
        SingaporeBuilder.levels = levels
        stats = BB.build_buildings(city, bucket, track, SingaporeBuilder)
    finally:
        BB.NEAR_GROUND, BB.NEAR_FULL, BB.MID, BB.BUDGET = keep_ng, keep_nf, keep_mid, keep_bg
        BB.replaced_ids, BB.baku_height, BB.BakuStyle = keep_rep, keep_h, keep_st

    recs = getattr(city, 'sg_records', [])
    stats['infill_buildings'] = infill_cnt
    stats['infill_footprints'] = len(infill)
    stats['infill_tris'] = int(sum(r.get('triangles', 0) for r in recs if r['kind'] == 'infill'))
    stats['filler_tris'] = int(sum(r.get('triangles', 0) for r in recs if r['kind'] == 'filler'))
    stats['grounding'] = plan_stats
    city.stats['building_tris'] = stats['building_tris']
    try:
        import json
        from singapore_geo_nov27 import BUILD
        (BUILD / 'building_records.json').write_text(json.dumps(recs, separators=(',', ':')), encoding='utf-8')
    except OSError as exc:
        print('building_records.json not written:', exc, flush=True)
    print('Singapore buildings stats:', stats, flush=True)
    return stats
