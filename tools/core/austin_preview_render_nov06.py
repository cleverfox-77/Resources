"""Austin (USA) rebuild: Blender 3.6 preview renders of the built model (November 6 2026). Editor-free evidence only.

Copied from silverstone_preview_render_oct18.py and adapted. Two modes in one file:
  py -I Tools/austin_preview_render_nov06.py [--views eye_start,aerial] [--samples 24] [--res 960x540] [--tag x]
      Stages build/austin.glb with every texture it references (resolved exactly like the builder: build/textures/
      first, then the Monaco fallbacks) into SourceData/Austin/build/preview/stage/ (a scratch copy, safe to delete),
      writes preview/views.json (driver-eye views 1.1 m above the centreline looking 70-120 m ahead, plus an aerial),
      then takes the machine-wide Blender lock (dx25_build_oct28.acquire_lock: one Blender at a time; it waits for
      another session's Blender and only takes over a stale lock) and runs Blender headless on this same file:
        "C:/Program Files/Blender Foundation/Blender 3.6/blender.exe" -b --factory-startup --python <this file> --
            <stage glb> <views.json> <out dir> [--views a,b] [--samples N] [--res WxH] [--tag t]
      The lock is released when Blender exits (also on errors). Renders go to
      SourceData/Austin/build/preview/<view><tag>.png.
  Inside Blender (bpy importable): imports the GLB and renders the views (Cycles, CPU).

Views (s on the November 6 track, 5,505 m): eye_start (the grid), eye_climb (the climb to Turn 1), eye_t1 (Turn 1
hairpin), eye_t11 (Turn 11 hairpin), eye_t12 (braking for Turn 12 at the end of the back straight), eye_t19 (Turn 19),
eye_pit_entry (Turn 20 with the pit entry lane on the left), an aerial from the south and three low obliques over
the Turn 1, Turn 11 and Turn 12 hairpins (aerial_t1, aerial_t11, aerial_t12) for geometry checks, and (added by the
November 6 verification) eye_pit_lane along the pit lane plus aerial_pit / aerial_pit_exit from the garage side, and
(integration stage) eye_back, eye_t1crest, aerial_t17, eye_t12_tower, eye_grid_stand, aerial_stadium.

Light: a dry Texas autumn afternoon, Nishita sky (light haze, no sun disc) and a sun lamp at 40 deg elevation from the
south-west; linear haze from 600 m to 9 km through the Mist pass (as Unity's linear fog). Fix stage (November 6): sky
strength 0.2 and dust 0.3, sun 4.5 at (1.0, 0.93, 0.84), Filmic High Contrast, exposure -0.3 (the earlier cool sky
fill washed every colour blue-grey); one more view, eye_t16_tower (the tower from the Turn 16 approach). Unity coordinates
(x east, y up, z north) map to Blender as (-x, -z, y) through the glTF importer. Adapted from
baku_backdrop_render_oct13.py (vertex colours multiplied in like glTFast).
"""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

BLENDER = 'C:/Program Files/Blender Foundation/Blender 3.6/blender.exe'
SUN_AZ, SUN_EL = 220.0, 40.0
EYE_VIEWS = {             # name: (s from the start line, look-ahead m)
    'eye_start': (5490.0, 110.0), 'eye_climb': (150.0, 120.0), 'eye_t1': (305.0, 55.0), 'eye_esses': (640.0, 110.0),
    'eye_t11': (2190.0, 85.0), 'eye_t12': (3360.0, 110.0), 'eye_t19': (4650.0, 95.0),
    'eye_pit_entry': (4880.0, 120.0),
}

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ======================================================================================================================
# Outside Blender: stage and launch
# ======================================================================================================================
def stage_and_launch():
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    import numpy as np
    from austin_geo_nov06 import BUILD
    import austin_build_nov06 as sb
    from austin_track_nov06 import DEM, Track
    from dx25_build_oct28 import acquire_lock, release_lock
    argv = sys.argv[1:]
    # --out=DIR (November 6, session B): render DIR/austin.glb into DIR/preview (parallel module builds).
    out_arg = next((a.split('=', 1)[1] for a in argv if a.startswith('--out=')), None)
    argv = [a for a in argv if not a.startswith('--out=')]
    src_dir = Path(out_arg).resolve() if out_arg else BUILD
    prev = src_dir / 'preview'
    stage = prev / 'stage'
    (stage / 'MobileTextures').mkdir(parents=True, exist_ok=True)
    glb = src_dir / sb.GLB_NAME
    raw = glb.read_bytes()
    n = int.from_bytes(raw[12:16], 'little')
    gltf = json.loads(raw[20:20 + n].decode('utf-8'))
    for img in gltf.get('images', []):
        name = img['uri'].split('/')[-1]
        src = sb.texture_source(name)
        if src is None:
            print('missing texture', name)
            continue
        dst = stage / 'MobileTextures' / name
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            shutil.copyfile(src, dst.with_name(dst.name + '.tmp'))
            os.replace(dst.with_name(dst.name + '.tmp'), dst)
    shutil.copyfile(glb, stage / (sb.GLB_NAME + '.tmp'))
    os.replace(stage / (sb.GLB_NAME + '.tmp'), stage / sb.GLB_NAME)
    track = Track(DEM())
    views = {}
    for name, (s, ahead) in EYE_VIEWS.items():
        i, j = int(s) % track.n, int(s + ahead) % track.n
        p = [float(track.xz[i, 0]), float(track.y[i] + 1.1), float(track.xz[i, 1])]
        q = [float(track.xz[j, 0]), float(track.y[j] + 0.8), float(track.xz[j, 1])]
        d = np.subtract(q, p)
        views[name] = dict(pos=p, yaw=math.degrees(math.atan2(d[0], d[2])),
                           pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=75.0)
    c = track.xz.mean(0)
    pos = [float(c[0] + 250), 520.0, float(c[1] - 1350)]
    d = np.subtract([c[0], 40.0, c[1]], pos)
    views['aerial'] = dict(pos=pos, yaw=math.degrees(math.atan2(d[0], d[2])),
                           pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=60.0)
    # Low obliques over the hairpins for geometry checks (kerbs, run-off, barriers, pit exit): from 150 m south-west /
    # south-east of the apex, 110 m up.
    for name, s_apex, dx, dz in (('aerial_t1', 365, -120.0, -160.0), ('aerial_t12', 3484, 160.0, -120.0),
                                 ('aerial_t11', 2291, -160.0, -120.0)):
        i = int(s_apex) % track.n
        tgt = [float(track.xz[i, 0]), float(track.y[i]), float(track.xz[i, 1])]
        pos = [tgt[0] + dx, tgt[1] + 110.0, tgt[2] + dz]
        d = np.subtract(tgt, pos)
        views[name] = dict(pos=pos, yaw=math.degrees(math.atan2(d[0], d[2])),
                           pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=55.0)
    # Pit lane checks (verification pass, November 6): a driver-eye view along the pit lane (level platform, painted
    # line, pit wall) and two obliques from the garage side, over the main straight and over the exit beside the climb.
    import austin_trackgeo_nov06 as tg
    from scipy.spatial import cKDTree
    pr = tg.pit_lane_rows(track)
    if pr is not None:
        pc, pnl = pr['c'], pr['nl']
        _, pti = cKDTree(track.xz).query(pc)

        def pit_y(k):
            return float(track.y[pti[k]])
        k = int(len(pc) * 0.45)
        k2 = min(k + 50, len(pc) - 1)
        p = [float(pc[k, 0]), pit_y(k) + 1.1, float(pc[k, 1])]
        q = [float(pc[k2, 0]), pit_y(k2) + 0.8, float(pc[k2, 1])]
        d = np.subtract(q, p)
        views['eye_pit_lane'] = dict(pos=p, yaw=math.degrees(math.atan2(d[0], d[2])),
                                     pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=75.0)
        for name, f in (('aerial_pit', 0.5), ('aerial_pit_exit', 0.86)):
            k = int(len(pc) * f)
            tgt = [float(pc[k, 0]), pit_y(k), float(pc[k, 1])]
            off = -pnl[k] * 70.0
            pos = [tgt[0] + float(off[0]), tgt[1] + 45.0, tgt[2] + float(off[1])]
            d = np.subtract(tgt, pos)
            views[name] = dict(pos=pos, yaw=math.degrees(math.atan2(d[0], d[2])),
                               pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=60.0)
    # Integration views (November 6, integration stage; MODULE_SPECS 7 lead items and landmark checks): eye_back
    # (s 2700, the tower over the back straight), eye_t1crest (s 360, 2 m up, bearing 328 deg: the far skyline),
    # aerial_t17 (oblique over the T16-T19 run-off from the inside), eye_t12_tower (the tower from the T12 approach),
    # eye_grid_stand (the main grandstand from the grid), aerial_stadium (the T12-T15 stadium section).
    def look(name, p, q, hfov):
        d = np.subtract(q, p)
        views[name] = dict(pos=[float(v) for v in p], yaw=math.degrees(math.atan2(d[0], d[2])),
                           pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), hfov=hfov)

    def on_track(s, up, lat=0.0):
        i = int(s) % track.n
        c = track.xz[i] + track.left[i] * lat
        return [float(c[0]), float(track.y[i] + up), float(c[1])]
    look('eye_back', on_track(2700, 1.1), on_track(3000, 0.8), 75.0)
    p = on_track(360, 2.0)
    b = math.radians(328.0)
    look('eye_t1crest', p, [p[0] + math.sin(b) * 1000.0, p[1] - 12.0, p[2] + math.cos(b) * 1000.0], 75.0)
    tgt = on_track(4400, 0.0)
    off = -track.left[4400 % track.n] * 150.0
    look('aerial_t17', [tgt[0] + float(off[0]), tgt[1] + 110.0, tgt[2] + float(off[1])], tgt, 55.0)
    look('eye_t12_tower', on_track(3200, 1.1), [185.5, 62.0, 261.4], 60.0)
    look('eye_grid_stand', on_track(5470, 1.5, 2.0), on_track(5385, 9.0, -40.0), 70.0)
    c = track.xz[3480:4000].mean(0)
    tgt = [float(c[0]), 25.0, float(c[1])]
    look('aerial_stadium', [tgt[0] + 260.0, 165.0, tgt[2] - 140.0], tgt, 60.0)
    # fix stage: the tower and its red veil from the Turn 16 approach (about 200 m)
    look('eye_t16_tower', on_track(4170, 1.1), [185.5, 52.0, 261.4], 70.0)
    vf = prev / 'views.json'
    vf.write_text(json.dumps(views, indent=1), encoding='utf-8')
    cmd = [BLENDER, '-b', '--factory-startup', '--python', str(Path(__file__).resolve()), '--',
           str(stage / sb.GLB_NAME), str(vf), str(prev)] + argv
    print(' '.join(cmd), flush=True)
    if not acquire_lock():
        print('could not get the Blender lock; nothing rendered')
        return 2
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally:
        release_lock()
    for line in r.stdout.splitlines():
        if line.startswith('rendered') or 'Error' in line or 'error' in line.lower()[:20]:
            print(line)
    if r.returncode != 0:
        print(r.stderr[-3000:])
    return r.returncode


# ======================================================================================================================
# Inside Blender
# ======================================================================================================================
def unity_to_blender(p):
    from mathutils import Vector
    return Vector((-p[0], -p[2], p[1]))


def direction(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return unity_to_blender((math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)))


def blender_args():
    a = sys.argv[sys.argv.index('--') + 1:]
    opt = dict(glb=a[0], views_file=a[1], out=a[2], views=None, samples=24, res=(960, 540), tag='')
    i = 3
    while i < len(a):
        k, v = a[i], a[i + 1]
        if k == '--views':
            opt['views'] = v.split(',')
        elif k == '--samples':
            opt['samples'] = int(v)
        elif k == '--res':
            opt['res'] = tuple(int(t) for t in v.split('x'))
        elif k == '--tag':
            opt['tag'] = v
        i += 2
    return opt


def vertex_colours():
    import bpy
    names = [ob.data.color_attributes[0].name for ob in bpy.data.objects
             if ob.type == 'MESH' and ob.data.color_attributes]
    cname = names[0] if names else 'Col'
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and not ob.data.color_attributes:
            a = ob.data.color_attributes.new(cname, 'FLOAT_COLOR', 'POINT')
            a.data.foreach_set('color', [1.0] * (4 * len(a.data)))
            ob.data.color_attributes.active_color_index = 0
            ob.data.color_attributes.render_color_index = 0
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.data.color_attributes:
            continue
        name = ob.data.color_attributes[0].name
        for slot in ob.material_slots:
            m = slot.material
            if m is None or not m.use_nodes or m.get('_vc_done'):
                continue
            nodes = m.node_tree.nodes
            if any(n.type in ('VERTEX_COLOR', 'ATTRIBUTE') for n in nodes):
                continue
            bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf is None:
                continue
            inp = bsdf.inputs['Base Color']
            vc = nodes.new('ShaderNodeVertexColor')
            vc.layer_name = name
            mul = nodes.new('ShaderNodeMixRGB')
            mul.blend_type = 'MULTIPLY'
            mul.inputs[0].default_value = 1.0
            if inp.is_linked:
                m.node_tree.links.new(inp.links[0].from_socket, mul.inputs[1])
            else:
                mul.inputs[1].default_value = inp.default_value
            m.node_tree.links.new(vc.outputs['Color'], mul.inputs[2])
            m.node_tree.links.new(mul.outputs['Color'], inp)
            m['_vc_done'] = 1


def soften_water_normals(strength=.3):
    import bpy
    for m in bpy.data.materials:
        if ('_Sea' in m.name or '_PoolWater' in m.name) and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == 'NORMAL_MAP':
                    n.inputs['Strength'].default_value = strength


def setup_scene(opt):
    import bpy
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scn = bpy.context.scene
    col = bpy.data.collections.new('Circuit')
    scn.collection.children.link(col)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children['Circuit']
    bpy.ops.import_scene.gltf(filepath=opt['glb'])
    for ob in list(bpy.data.objects):
        for c in list(ob.users_collection):
            if c is not col:
                c.objects.unlink(ob)
        if col not in ob.users_collection:
            col.objects.link(ob)
    vertex_colours()
    soften_water_normals()
    world = bpy.data.worlds.new('Sky')
    scn.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'NISHITA'
    sky.sun_disc = False
    sky.sun_elevation = math.radians(SUN_EL)
    sky.sun_rotation = math.radians(SUN_AZ)
    sky.altitude = 150
    sky.air_density = 1.0
    # Fix stage (November 6): the blue sky fill (0.3, dust .7) gave every surface a cool, washed cast (blue-grey
    # asphalt, salmon-pink paint, grey straw grass); a weaker sky, a warmer and slightly stronger sun and the High
    # Contrast look bring the measured colours close to the real venue's (asphalt 109,112,118; red 164,82,76).
    sky.dust_density = 0.3
    sky.ozone_density = 1.0
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.2
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    world.mist_settings.start = 600.0
    world.mist_settings.depth = 8400.0
    world.mist_settings.falloff = 'LINEAR'
    az, el = math.radians(SUN_AZ), math.radians(SUN_EL)
    to_sun = unity_to_blender((math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)))
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = 4.5
    sun.angle = math.radians(0.6)
    sun.color = (1.0, 0.93, 0.84)
    so = bpy.data.objects.new('Sun', sun)
    scn.collection.objects.link(so)
    so.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = opt['samples']
    scn.cycles.use_denoising = True
    scn.cycles.max_bounces = 4
    scn.render.resolution_x, scn.render.resolution_y = opt['res']
    scn.render.resolution_percentage = 100
    scn.view_settings.view_transform = 'Filmic'
    scn.view_settings.look = 'High Contrast'
    scn.view_settings.exposure = -0.3
    scn.render.image_settings.file_format = 'PNG'
    geo = scn.view_layers[0]
    geo.name = 'Geo'
    geo.use_pass_mist = True
    sky_layer = scn.view_layers.new('SkyOnly')
    sky_layer.layer_collection.children['Circuit'].exclude = True
    sky_layer.samples = 4
    scn.use_nodes = True
    ct = scn.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new('CompositorNodeRLayers')
    rl.layer = 'Geo'
    rs = ct.nodes.new('CompositorNodeRLayers')
    rs.layer = 'SkyOnly'
    mix = ct.nodes.new('CompositorNodeMixRGB')
    mix.blend_type = 'MIX'
    comp = ct.nodes.new('CompositorNodeComposite')
    ct.links.new(rl.outputs['Mist'], mix.inputs[0])
    ct.links.new(rl.outputs['Image'], mix.inputs[1])
    ct.links.new(rs.outputs['Image'], mix.inputs[2])
    ct.links.new(mix.outputs['Image'], comp.inputs['Image'])
    cam_data = bpy.data.cameras.new('Cam')
    cam_data.sensor_fit = 'HORIZONTAL'
    cam_data.angle = math.radians(75.0)
    cam_data.clip_start = 0.2
    cam_data.clip_end = 30000.0
    cam = bpy.data.objects.new('Cam', cam_data)
    scn.collection.objects.link(cam)
    scn.camera = cam
    return scn, cam


def blender_main():
    import bpy
    opt = blender_args()
    views = json.load(open(opt['views_file'], encoding='utf-8'))
    scn, cam = setup_scene(opt)
    for name in (opt['views'] or list(views)):
        v = views[name]
        cam.location = unity_to_blender(v['pos'])
        cam.rotation_euler = direction(v['yaw'], v['pitch']).to_track_quat('-Z', 'Y').to_euler()
        cam.data.angle = math.radians(v.get('hfov', 75.0))
        scn.render.filepath = '%s/%s%s.png' % (opt['out'], name, opt['tag'])
        bpy.ops.render.render(write_still=True)
        print('rendered', scn.render.filepath, flush=True)


if __name__ == '__main__':
    if IN_BLENDER:
        blender_main()
    else:
        sys.exit(stage_and_launch())
