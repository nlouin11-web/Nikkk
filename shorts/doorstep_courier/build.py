"""Blender scene build + animation for 'The Courier' doorstep POV short.
Run: python build.py <durations.json> <out.blend> [render_dir] [frame_start frame_end]
"""
import bpy, bmesh, math, sys, os, json, random, wave, struct
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline

DUR, OUT = sys.argv[1], sys.argv[2]
RENDER_DIR = sys.argv[3] if len(sys.argv) > 3 else None
FS = int(sys.argv[4]) if len(sys.argv) > 4 else None
FE = int(sys.argv[5]) if len(sys.argv) > 5 else None
TTS_DIR = os.path.join(os.path.dirname(os.path.abspath(DUR)), "audio")

lines, EV, TOTAL = timeline.build(DUR)
FPS = timeline.FPS
fr = lambda s: int(round(s * FPS))
LAST = fr(EV["choice"][1])

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 0, LAST
random.seed(7)


def mat(name, color, rough=0.6, metal=0.0, emit=None, estr=1.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = estr
    return m


def hexc(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def box(name, size, loc, m, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new("bev", "BEVEL"); bv.width = bevel; bv.segments = 3
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def sphere(name, scale, loc, m, parent=None, seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def cyl(name, r1, r2, depth, loc, m, parent=None, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    sc.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def key(o, path, f, val, interp="BEZIER"):
    setattr(o, path, val) if not isinstance(val, (list, tuple)) else None
    if isinstance(val, (list, tuple)):
        getattr(o, path)[:] = val
    o.keyframe_insert(path, frame=f)


def tube_curve(name, pts, bevel, m, parent=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for p, c in zip(sp.bezier_points, pts):
        p.co = c
        p.handle_left_type = p.handle_right_type = "AUTO"
    cu.bevel_depth = bevel
    cu.bevel_resolution = 4
    o = bpy.data.objects.new(name, cu)
    sc.collection.objects.link(o)
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


# ---------------------------------------------------------------- materials
M = dict(
    navy=mat("navy", hexc("#18213b"), 0.8),
    navy2=mat("navy_dark", hexc("#141c33"), 0.8),
    brass=mat("brass", hexc("#c9a046"), 0.35, 0.9),
    porcelain=mat("porcelain", hexc("#e9e4da"), 0.25),
    black=mat("void", (0.0, 0.0, 0.0), 1.0),
    socket=mat("socket", (0.0, 0.0, 0.0), 1.0),
    ink=mat("ink", hexc("#120808"), 0.5),
    pupil=mat("pupil", (1, 1, 1), 0.4, emit=(1, 1, 1), estr=6.0),
    glove=mat("glove", hexc("#d8d4cc"), 0.7),
    card=mat("cardboard", hexc("#9a6a3c"), 0.85),
    tape=mat("tape", hexc("#c9b27a"), 0.4),
    label=mat("label", hexc("#efeae0"), 0.6),
    red=mat("red", hexc("#a3262a"), 0.5),
    clip=mat("clipboard", hexc("#5a3b22"), 0.5),
    paper=mat("paper", hexc("#f3f0e6"), 0.7),
    wood=mat("wood_door", hexc("#4a2c1a"), 0.55),
    wood2=mat("wood_frame", hexc("#2e1a10"), 0.6),
    wall_in=mat("wall_in", hexc("#6b4a33"), 0.85),
    floor_in=mat("floor_in", hexc("#3a2416"), 0.6),
    porch=mat("porch", hexc("#2c3a40"), 0.8),
    wall_out=mat("wall_out", hexc("#1d2a30"), 0.9),
    skin=mat("skin", hexc("#e8b48f"), 0.6),
    sleeve=mat("sleeve", hexc("#7a2e3a"), 0.85),
    lamp=mat("lampshade", hexc("#f2d9a0"), 0.6, emit=hexc("#ffcf80"), estr=4.0),
    sofa=mat("sofa", hexc("#2a2a2e"), 0.7),
    pillow=mat("pillow", hexc("#a8452c"), 0.8),
    panel=mat("ceiling_light", (1, 1, 1), 0.5, emit=hexc("#d8f0ff"), estr=6.0),
    window=mat("window_glow", (0, 0, 0), 1.0, emit=hexc("#ffd27a"), estr=3.0),
    bldg=mat("bldg", hexc("#0b1418"), 0.9),
    sky=mat("sky", (0, 0, 0), 1.0, emit=hexc("#0e2230"), estr=1.0),
    rain=mat("rain", (0.7, 0.8, 0.9), 0.2, emit=hexc("#9fb8c8"), estr=0.6),
    art1=mat("art_sky", hexc("#d9c6a0"), 0.7),
    art2=mat("art_sun", hexc("#b8332a"), 0.7),
    art3=mat("art_hill", hexc("#1f3d5c"), 0.7),
    tv=mat("tv", hexc("#050505"), 0.2),
)

M["socket"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0

# ---------------------------------------------------------------- house shell
# doorway in plane y=0, opening x in [-0.45,0.45], z in [0,2.1]; inside is y<0
box("wall_L", (2.5, 0.15, 2.8), (-1.7, 0, 1.4), M["wall_in"])
box("wall_R", (2.5, 0.15, 2.8), (1.7, 0, 1.4), M["wall_in"])
box("wall_T", (0.9, 0.15, 0.7), (0, 0, 2.45), M["wall_in"])
for nm, s, l in [("jamb_L", (0.08, 0.2, 2.18), (-0.49, -0.02, 1.09)),
                 ("jamb_R", (0.08, 0.2, 2.18), (0.49, -0.02, 1.09)),
                 ("jamb_T", (1.06, 0.2, 0.08), (0, -0.02, 2.14))]:
    box(nm, s, l, M["wood2"], bevel=0.01)
box("floor_in", (8, 8, 0.1), (0, -4, -0.05), M["floor_in"])
box("ceiling_in", (8, 8, 0.1), (0, -4, 2.85), M["wall_in"])
# interior walls (room to the camera's left = -x)
box("wall_back_in", (0.15, 8, 2.8), (-3.6, -4, 1.4), M["wall_in"])
box("wall_side_in", (8, 0.15, 2.8), (0, -4.5, 1.4), M["wall_in"])
box("wall_rgt_in", (0.15, 8, 2.8), (1.4, -4, 1.4), M["wall_in"])

# door: hinge at x=+0.45, swings toward -y
hinge = empty("door_hinge", (0.45, 0, 0))
door = box("door", (0.9, 0.05, 2.08), (-0.45, -0.035, 1.04), M["wood"], hinge, bevel=0.008)
for z in (0.45, 1.55):  # raised panels (inside face)
    box("door_panel", (0.62, 0.012, 0.7 if z < 1 else 0.6), (-0.45, -0.066, z), M["wood"], hinge, bevel=0.006)
knob_plate = cyl("knob_rose", 0.035, 0.035, 0.02, (-0.82, -0.07, 1.0), M["brass"], hinge, rot=(math.pi / 2, 0, 0))
knob = sphere("knob", (0.035, 0.03, 0.035), (-0.82, -0.105, 1.0), M["brass"], hinge)
cyl("knob_neck", 0.012, 0.012, 0.05, (-0.82, -0.08, 1.0), M["brass"], hinge, rot=(math.pi / 2, 0, 0))
cyl("deadbolt", 0.03, 0.03, 0.03, (-0.82, -0.07, 1.25), M["brass"], hinge, rot=(math.pi / 2, 0, 0))

# ---------------------------------------------------------------- interior dressing (left of camera)
sofa = empty("sofa_root", (-2.6, -2.2, 0))
box("sofa_base", (0.9, 2.0, 0.42), (0, 0, 0.21), M["sofa"], sofa, bevel=0.06)
box("sofa_back", (0.25, 2.0, 0.55), (-0.35, 0, 0.65), M["sofa"], sofa, bevel=0.08)
box("sofa_armL", (0.9, 0.2, 0.3), (0, 1.0, 0.55), M["sofa"], sofa, bevel=0.06)
box("sofa_armR", (0.9, 0.2, 0.3), (0, -1.0, 0.55), M["sofa"], sofa, bevel=0.06)
for y in (0.55, -0.55):
    box("pillow", (0.15, 0.4, 0.38), (-0.18, y, 0.65), M["pillow"], sofa, bevel=0.06).rotation_euler = (0, -0.25, 0)
box("table", (0.6, 1.1, 0.05), (-1.6, -2.2, 0.42), M["wood"], bevel=0.01)
for dx in (-0.25, 0.25):
    for dy in (-0.5, 0.5):
        box("tleg", (0.04, 0.04, 0.4), (-1.6 + dx, -2.2 + dy, 0.2), M["wood2"])
# lamp
cyl("lamp_stem", 0.015, 0.015, 1.3, (-3.2, -3.6, 0.65), M["brass"])
cyl("lamp_shade", 0.22, 0.14, 0.3, (-3.2, -3.6, 1.4), M["lamp"])
bpy.ops.object.light_add(type="POINT", location=(-3.2, -3.6, 1.35))
L = bpy.context.object; L.data.energy = 220; L.data.color = hexc("#ffb866"); L.data.shadow_soft_size = 0.2
# painting
art = empty("art", (-3.5, -2.2, 1.6))
box("frame", (0.04, 1.0, 0.7), (0, 0, 0), M["wood2"], art)
box("canvas", (0.02, 0.9, 0.6), (0.02, 0, 0), M["art1"], art)
s = sphere("sun", (0.01, 0.12, 0.12), (0.035, 0.15, 0.08), M["art2"], art)
box("hill", (0.01, 0.9, 0.2), (0.035, 0, -0.2), M["art3"], art)
# dark hallway opening + coat rack
box("hall_void", (0.02, 0.9, 2.1), (1.38, -2.6, 1.05), M["black"])
box("shoe_mat", (0.7, 0.5, 0.01), (-0.1, -0.5, 0.005), M["red"])
# warm fill so the room reads
bpy.ops.object.light_add(type="AREA", location=(-1.5, -2.5, 2.7))
L = bpy.context.object; L.data.energy = 90; L.data.size = 2.5; L.data.color = hexc("#ff9e5c"); L.data.spread = math.radians(70)

# ---------------------------------------------------------------- exterior: porch at night
box("porch_floor", (5, 4, 0.1), (0, 2, -0.05), M["porch"])
box("porch_ceiling", (5, 2.2, 0.08), (0, 1.1, 2.75), M["wall_out"])
box("ext_wall_L", (2.1, 0.1, 2.8), (-1.5, 0.12, 1.4), M["wall_out"])
box("ext_wall_R", (2.1, 0.1, 2.8), (1.5, 0.12, 1.4), M["wall_out"])
box("rail", (5, 0.08, 0.08), (0, 2.6, 0.95), M["wood2"])
for x in [-2.2 + i * 0.4 for i in range(12)]:
    box("baluster", (0.04, 0.04, 0.9), (x, 2.6, 0.45), M["wood2"])
panel = box("ceiling_panel", (0.9, 0.25, 0.03), (0, 1.0, 2.7), M["panel"])
bpy.ops.object.light_add(type="AREA", location=(0, 1.0, 2.62))
L = bpy.context.object; L.data.energy = 220; L.data.size = 1.0; L.data.color = hexc("#cfe8ff")
L.rotation_euler = (0, 0, 0)
bpy.ops.object.light_add(type="AREA", location=(-0.1, 0.18, 2.05))
L = bpy.context.object; L.data.energy = 30; L.data.size = 0.8; L.data.color = hexc("#f2ecdf")
L.rotation_euler = Euler((math.radians(62), 0, 0))
# city backdrop
box("sky", (40, 0.1, 30), (0, 22, 8), M["sky"])
for i in range(18):
    w = random.uniform(1.5, 4); h = random.uniform(4, 14); x = -16 + i * 1.9 + random.uniform(-0.5, 0.5)
    y = random.uniform(10, 16)
    box("bldg", (w, 1.5, h), (x, y, h / 2 - 1), M["bldg"])
    for _ in range(int(h * 1.3)):
        if random.random() < 0.55:
            box("win", (0.25, 0.02, 0.3),
                (x + random.uniform(-w / 2 + 0.3, w / 2 - 0.3), y - 0.76, random.uniform(0.5, h - 1.5)), M["window"])
# moon-ish rim light from behind for courier silhouette
bpy.ops.object.light_add(type="SPOT", location=(1.5, 4.5, 3.2))
L = bpy.context.object; L.data.energy = 120; L.data.color = hexc("#6fa8c8"); L.data.spot_size = 0.8
L.rotation_euler = Euler((math.radians(-110), 0, math.radians(160)))

# rain: streak meshes falling with a cyclic offset
rain_root = empty("rain_root", (0, 0, 0))
bm = bmesh.new()
for _ in range(500):
    x = random.uniform(-3, 3); y = random.uniform(1.8, 7); z = random.uniform(0, 8)
    v = [bm.verts.new((x, y, z)), bm.verts.new((x + 0.004, y, z)), bm.verts.new((x + 0.004, y, z + 0.28)), bm.verts.new((x, y, z + 0.28))]
    bm.faces.new(v)
me = bpy.data.meshes.new("rain"); bm.to_mesh(me)
for k in range(2):
    r = bpy.data.objects.new(f"rain{k}", me); sc.collection.objects.link(r); r.parent = rain_root
    r.data.materials.append(M["rain"]) if k == 0 else None
    r.location.z = 8 * k - 1
    r.keyframe_insert("location", index=2, frame=0)
    r.location.z = 8 * k - 1 - 8
    r.keyframe_insert("location", index=2, frame=int(FPS * 0.55))

# ---------------------------------------------------------------- THE COURIER (original character)
C = empty("courier_root", (0, 1.35, 0))
hips = empty("hips", (0, 0, 0.82), C)
# legs + shoes
for sx in (-0.12, 0.12):
    cyl("leg", 0.06, 0.055, 0.82, (sx * 0.8, 0, -0.41), M["navy2"], hips)
    box("shoe", (0.1, 0.24, 0.07), (sx * 0.8, -0.05, -0.79), M["black"], hips, bevel=0.03)
torso = empty("torso", (0, 0, 0.05), hips)
coat = cyl("coat", 0.27, 0.2, 1.15, (0, 0, 0.13), M["navy"], torso, verts=40)
coat.scale = (1.0, 0.72, 1.0)
box("coat_seam", (0.012, 0.01, 1.0), (0.0, -0.175, 0.08), M["navy2"], torso)
box("belt", (0.48, 0.34, 0.05), (0, 0, 0.18), M["black"], torso)
box("buckle", (0.06, 0.01, 0.045), (0, -0.172, 0.18), M["brass"], torso)
for z in (0.3, 0.42, 0.54, 0.66):
    sphere("button", (0.016, 0.01, 0.016), (0.035, -0.165 + (z - 0.3) * 0.04, z), M["brass"], torso, 12)
box("satchel_strap", (0.04, 0.02, 0.75), (0, -0.16, 0.4), M["ink"], torso).rotation_euler = (0, 0.6, 0)
box("badge", (0.06, 0.01, 0.045), (-0.1, -0.16, 0.6), M["brass"], torso)
sphere("shoulders", (0.26, 0.15, 0.08), (0, 0, 0.69), M["navy"], torso)
cyl("collar", 0.12, 0.09, 0.1, (0, 0, 0.76), M["navy2"], torso)
neck_j = empty("neck", (0, 0, 0.79), torso)
cyl("neck_cloth", 0.05, 0.045, 0.2, (0, 0, 0.08), M["black"], neck_j)  # unnaturally long neck
head = empty("head", (0, 0, 0.17), neck_j)
head.scale = (0.8, 0.8, 0.8)
# mask: tall egg, porcelain
mask = sphere("mask", (0.135, 0.13, 0.19), (0, 0, 0.14), M["porcelain"], head, 48)
hood = sphere("hood", (0.175, 0.16, 0.23), (0, 0.05, 0.15), M["navy2"], head, 40)
sphere("hood_in", (0.155, 0.14, 0.205), (0, 0.025, 0.15), M["black"], head, 32)
# eyes: deep black sockets with tiny glowing pupils
pupils = []
for sx in (-0.05, 0.05):
    sock = sphere("socket", (0.04, 0.014, 0.05), (sx, -0.112, 0.19), M["socket"], head, 24)
    sock.rotation_euler = (0, math.copysign(0.25, sx), 0)
    p = sphere("pupil", (0.011, 0.006, 0.011), (sx * 0.95, -0.137, 0.19), M["pupil"], head, 12)
    bpy.ops.object.select_all(action="DESELECT"); p.select_set(True); bpy.context.view_layer.objects.active = p
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    pupils.append(p)
# painted grin: too wide, with stitch ticks
grin_pts = [(-0.11, -0.07, 0.11), (-0.07, -0.118, 0.065), (0, -0.131, 0.05), (0.07, -0.118, 0.065), (0.11, -0.07, 0.11)]
tube_curve("grin", grin_pts, 0.0045, M["ink"], head)
for i in range(9):
    t = (i + 1) / 10
    x = -0.1 + 0.2 * t
    zc = 0.05 + 0.25 * (x ** 2) / 0.012 * 0.012 * 4.5
    y = -0.131 + 0.55 * x * x
    box("stitch", (0.003, 0.004, 0.026), (x, y - 0.002, zc), M["ink"], head).rotation_euler = (0, -x * 3.0, 0)
# little painted tear line under left eye (makes it creepier)
tube_curve("tear", [(0.05, -0.123, 0.145), (0.052, -0.127, 0.12), (0.05, -0.128, 0.095)], 0.002, M["ink"], head)
# courier cap
cap = empty("cap", (0, 0.0, 0.31), head)
cyl("cap_crown", 0.13, 0.15, 0.08, (0, 0, 0.0), M["navy"], cap)
cyl("cap_band", 0.135, 0.135, 0.025, (0, 0, -0.035), M["black"], cap)
cyl("cap_brim", 0.11, 0.11, 0.01, (0, -0.1, -0.045), M["black"], cap).scale = (1.0, 0.7, 1)
box("cap_badge", (0.045, 0.005, 0.03), (0, -0.142, 0.0), M["brass"], cap)
cap.rotation_euler = (math.radians(-6), 0, 0)


def arm(side):
    sx = 0.25 * side
    sh = empty(f"shoulder_{side}", (sx, 0, 0.68), torso)
    sphere("delt", (0.065, 0.065, 0.065), (0, 0, 0), M["navy"], sh, 16)
    cyl("upper_arm", 0.06, 0.052, 0.34, (0, 0, -0.17), M["navy"], sh)
    el = empty(f"elbow_{side}", (0, 0, -0.34), sh)
    sphere("elb", (0.052, 0.052, 0.052), (0, 0, 0), M["navy"], el, 16)
    cyl("fore_arm", 0.052, 0.045, 0.36, (0, 0, -0.18), M["navy"], el)
    cyl("cuff", 0.052, 0.052, 0.05, (0, 0, -0.34), M["navy2"], el)
    wr = empty(f"wrist_{side}", (0, 0, -0.37), el)
    sphere("palm", (0.055, 0.03, 0.07), (0, 0, -0.06), M["glove"], wr)
    for i, fx in enumerate((-0.035, -0.012, 0.012, 0.035)):
        cyl("finger", 0.011, 0.009, 0.09 + (0.02 if i in (1, 2) else 0), (fx, 0, -0.14), M["glove"], wr)  # long fingers
    cyl("thumb", 0.012, 0.01, 0.06, (-0.05 * side, -0.02, -0.06), M["glove"], wr, rot=(0.4, 0.6 * side, 0))
    return sh, el, wr


shL, elL, wrL = arm(-1)
shR, elR, wrR = arm(1)

# package (held by left arm) + clipboard (right arm)
pkg = empty("package", (0, 0, 0))
box("pkg_box", (0.34, 0.26, 0.24), (0, 0, 0), M["card"], pkg, bevel=0.01)
box("pkg_tape", (0.345, 0.06, 0.245), (0, 0, 0), M["tape"], pkg)
box("pkg_label", (0.12, 0.002, 0.08), (0.06, -0.131, 0.03), M["label"], pkg)
box("pkg_label_bar", (0.09, 0.003, 0.012), (0.06, -0.132, 0.05), M["red"], pkg)
clipb = empty("clipboard", (0, 0, 0))
box("cb_board", (0.24, 0.012, 0.32), (0, 0, 0), M["clip"], clipb, bevel=0.004)
box("cb_paper", (0.21, 0.004, 0.27), (0, -0.008, -0.01), M["paper"], clipb)
box("cb_clip", (0.08, 0.02, 0.03), (0, -0.01, 0.15), M["brass"], clipb)
for i in range(6):
    box("cb_line", (0.16, 0.002, 0.003), (0, -0.011, 0.08 - i * 0.035), M["ink"], clipb)
box("cb_signline", (0.14, 0.002, 0.002), (0, -0.011, -0.11), M["ink"], clipb)
pen_ = cyl("pen", 0.006, 0.006, 0.13, (0.09, -0.014, -0.08), M["ink"], clipb, rot=(0, math.radians(70), 0))
sig = tube_curve("signature", [(-0.06, -0.012, -0.10), (-0.03, -0.012, -0.08), (0.0, -0.012, -0.105), (0.03, -0.012, -0.085), (0.06, -0.012, -0.1)], 0.0018, M["ink"], clipb)
sig.data.bevel_factor_end = 0.0

# ---------------------------------------------------------------- POV camera + arm
cam_rig = empty("cam_rig", (-0.22, -0.66, 1.58))
cam_d = bpy.data.cameras.new("pov"); cam_d.lens = 24; cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 24 * 16 / 9 * 0.5
cam_d.clip_start = 0.03
cam = bpy.data.objects.new("pov", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.parent = cam_rig
cam.rotation_euler = (math.radians(90), 0, 0)  # looks +y
bpy.ops.object.light_add(type="AREA", location=(0.25, 0.35, 0.0))
keyL = bpy.context.object; keyL.parent = cam; keyL.data.energy = 6; keyL.data.size = 0.4; keyL.data.color = hexc("#e8eeff")
keyL.data.spread = math.radians(60)
pov_arm = empty("pov_arm", (0, 0, 0), cam)  # in camera space: x right, y up, -z forward
pa_sleeve = cyl("pov_sleeve", 0.06, 0.055, 0.45, (0, 0, 0.18), M["sleeve"], pov_arm)
pa_hand = sphere("pov_hand", (0.05, 0.035, 0.065), (0, 0, -0.08), M["skin"], pov_arm)
for fx in (-0.03, -0.01, 0.01, 0.03):
    cyl("pov_finger", 0.011, 0.01, 0.07, (fx, 0.0, -0.16), M["skin"], pov_arm)
pov_pen = cyl("pov_pen", 0.006, 0.006, 0.13, (0.0, 0.02, -0.17), M["ink"], pov_arm, rot=(0.5, 0, 0))
pov_pen.hide_render = True


# ---------------------------------------------------------------- animation helpers
def kloc(o, t, loc):
    o.location = loc; o.keyframe_insert("location", frame=fr(t))


def krot(o, t, rot_deg):
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg); o.keyframe_insert("rotation_euler", frame=fr(t))


def kvis(o, t, show):
    for c in [o] + list(o.children_recursive):
        c.hide_render = not show; c.keyframe_insert("hide_render", frame=fr(t))
        fc_set_constant(c)


def fc_set_constant(o):
    ad = o.animation_data
    if not ad or not ad.action: return
    act = ad.action
    fcs = []
    try:
        fcs = list(act.fcurves)
    except AttributeError:
        for layer in act.layers:
            for strip in layer.strips:
                fcs += list(strip.channelbag(ad.action_slot).fcurves)
    for fc in fcs:
        if fc.data_path == "hide_render":
            for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"


def courier_lines():
    return [l for l in lines if l["sp"] == "C"]


def env(path):
    """RMS envelope per video frame for a wav."""
    w = wave.open(path); n = w.getnframes(); sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth()
    data = w.readframes(n); w.close()
    fmt = {2: "h", 4: "i"}[sw]
    vals = struct.unpack("<%d%s" % (n * ch, fmt), data)[::ch]
    peak = float(2 ** (8 * sw - 1))
    step = sr // FPS
    out = []
    for i in range(0, len(vals), step):
        seg = vals[i:i + step]
        out.append((sum(v * v for v in seg) / max(1, len(seg))) ** 0.5 / peak)
    m = max(out) or 1
    return [v / m for v in out]


# ---- door
d0, d1 = EV["door_open"]
krot(hinge, 0, (0, 0, 0)); krot(hinge, d0, (0, 0, 0)); krot(hinge, d1, (0, 0, 62))
c0, c1 = EV["door_close"]
krot(hinge, c0, (0, 0, 62)); krot(hinge, c1, (0, 0, 9)); krot(hinge, EV["grab"], (0, 0, 9)); krot(hinge, EV["grab"] + 0.12, (0, 0, 11))
f0, f1 = EV["force_open"]
krot(hinge, f0 - 0.15, (0, 0, 11)); krot(hinge, f0, (0, 0, 13)); krot(hinge, f1, (0, 0, 58))

# ---- POV arm (camera space). Rest pose = off-screen low.
OFF = (0.25, -0.75, -0.45)
krot(pov_arm, 0, (60, 0, 15)); kloc(pov_arm, 0, OFF)
h0, h1 = EV["hand_knob"]
kloc(pov_arm, h1, (0.02, -0.32, -0.55)); krot(pov_arm, h1, (75, 0, 25))  # on knob
kloc(pov_arm, d0 + 0.15, (0.12, -0.31, -0.6))  # pulls with door
kloc(pov_arm, d1 + 0.1, OFF)
# signing
s0, s1 = EV["sign"]
kloc(pov_arm, s0, OFF); krot(pov_arm, s0, (60, 0, 15))
kvis(pov_pen, s0, False)
kloc(pov_arm, s0 + 0.3, (0.07, -0.22, -0.7)); krot(pov_arm, s0 + 0.3, (70, 0, 10)); kvis(pov_pen, s0 + 0.2, True)
for i in range(6):
    t = s0 + 0.35 + i * 0.18
    kloc(pov_arm, t, (0.03 + i * 0.012, -0.22 + (0.012 if i % 2 else -0.008), -0.7))
kloc(pov_arm, s1, OFF); kvis(pov_pen, s1, False)
# closing door: push with hand
kloc(pov_arm, c0 - 0.15, OFF); krot(pov_arm, c0 - 0.15, (60, 0, 15))
kloc(pov_arm, c0 + 0.1, (0.18, -0.18, -0.55)); krot(pov_arm, c0 + 0.1, (80, 0, -20))
kloc(pov_arm, c1, (0.2, -0.16, -0.5))
kloc(pov_arm, f1, (0.25, -0.2, -0.4))
kloc(pov_arm, f1 + 0.4, OFF)

# signature draws on while signing
sig.data.bevel_factor_end = 0.0; sig.data.keyframe_insert("bevel_factor_end", frame=fr(s0 + 0.35))
sig.data.bevel_factor_end = 1.0; sig.data.keyframe_insert("bevel_factor_end", frame=fr(s0 + 1.35))

# ---- camera: breathing handheld + pan into house + shake on grab
krot(cam_rig, 0, (0, 0, 0))
p0, p1 = EV["pan_out"]; b0, b1 = EV["pan_back"]
krot(cam_rig, p0, (0, 0, 0)); krot(cam_rig, p1, (-6, 0, 105)); krot(cam_rig, b0, (-6, 0, 108)); krot(cam_rig, b1, (0, 0, 0))
kloc(cam_rig, 0, (-0.22, -0.66, 1.58)); kloc(cam_rig, EV["grab"], (-0.22, -0.66, 1.58))
kloc(cam_rig, f1, (-0.27, -0.8, 1.55))  # flinch back
# look slightly up at him for the menace beat
krot(cam_rig, c0, (0, 0, 0)); krot(cam_rig, c1, (-2, 0, 17)); krot(cam_rig, EV["grab"], (-2, 0, 17)); krot(cam_rig, EV["grab"] + 0.25, (-1, 0, 19)); krot(cam_rig, f0, (-1, 0, 19)); krot(cam_rig, f1, (6, 0, 2))
krot(cam_rig, LAST / FPS, (7, 0, 2))
for idx in range(3):
    cam.keyframe_insert("rotation_euler", index=idx, frame=0)
    cam.keyframe_insert("location", index=idx, frame=0)


def add_noise(obj, path, idx, strength, scale):
    ad = obj.animation_data
    act = ad.action
    fc = None
    try:
        fc = act.fcurves.find(path, index=idx)
    except AttributeError:  # Blender 5 layered actions
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                fc = bag.fcurves.find(path, index=idx)
    m = fc.modifiers.new("NOISE"); m.strength = strength; m.scale = scale; m.phase = random.uniform(0, 100)


for i in range(3):
    add_noise(cam, "rotation_euler", i, 0.006, 40)
    add_noise(cam, "location", i, 0.006, 50)

# ---- courier: idle + held props
hips.keyframe_insert("location", frame=0)
for i in range(3):
    add_noise(hips, "location", i, 0.004, 60)
neck_j.keyframe_insert("rotation_euler", frame=0)
# held props: package in left hand at chest, clipboard offered in right hand
pkg.parent = torso; pkg.location = (-0.25, -0.5, 0.30)
pkg.rotation_euler = (0, 0, math.radians(8))
clipb.parent = torso
# arms pose
krot(shL, 0, (-30, 0, 0)); krot(elL, 0, (-60, 0, 0)); krot(wrL, 0, (70, 0, 0)); krot(wrL, EV["sign"][1] + 0.7, (70, 0, 0)); krot(wrL, EV["sign"][1] + 1.1, (0, 0, 0))
krot(shR, 0, (-45, 0, 0)); krot(elR, 0, (-40, 0, 0))
kloc(clipb, 0, (0.2, -0.64, 0.44)); krot(clipb, 0, (-25, 0, 0))
# after signing: take clipboard back, tuck
t_tuck = EV["sign"][1] + 0.3
kloc(clipb, t_tuck - 0.3, (0.2, -0.64, 0.44)); kloc(clipb, t_tuck + 0.4, (0.22, -0.4, 0.42)); krot(clipb, t_tuck + 0.4, (-10, 0, 0))
krot(shR, t_tuck - 0.3, (-45, 0, 0)); krot(shR, t_tuck + 0.4, (-15, 0, 0)); krot(elR, t_tuck + 0.4, (-75, 0, 0))
# package: hand it over during "thank you", disappears (taken into house off-screen)
kloc(pkg, EV["sign"][1], (-0.25, -0.5, 0.30))
kloc(pkg, EV["sign"][1] + 0.6, (-0.12, -0.8, 0.45))
kvis(pkg, 0, True); kvis(pkg, EV["sign"][1] + 0.75, False)
krot(shL, EV["sign"][1], (-30, 0, 0)); krot(shL, EV["sign"][1] + 0.6, (-55, 0, 0)); krot(elL, EV["sign"][1] + 0.6, (-35, 0, 0))
# shiver: hug self
sv0, sv1 = EV["shiver"]
for o, a in ((shL, (-45, 0, 38)), (shR, (-45, 0, -38)), (elL, (-80, 0, 0)), (elR, (-80, 0, 0))):
    krot(o, sv0, o.rotation_euler and tuple(math.degrees(x) for x in o.rotation_euler)); krot(o, sv0 + 0.4, a)
kvis(clipb, sv0 + 0.1, False)
for i in range(int((sv1 - sv0) / 0.09)):
    t = sv0 + 0.4 + i * 0.09
    if t > sv1: break
    krot(torso, t, (0, 0, 2.5 if i % 2 else -2.5))
krot(torso, sv1 + 0.1, (0, 0, 0))
# arms back to hanging (long dangly arms) after shiver
for o, a in ((shL, (-5, 0, -6)), (shR, (-5, 0, 6)), (elL, (-12, 0, 0)), (elR, (-12, 0, 0))):
    krot(o, sv1 + 0.6, a)
# head: slow creepy tilt while talking, quick snap on "Honey" moment (he leans to look past you)
krot(head, 0, (0, 0, 0))
krot(head, sv1 + 0.6, (0, -8, 0))
y4 = [l for l in lines if l["id"] == "y4"][0]
krot(head, y4["start"] - 0.4, (0, -8, 0)); krot(head, y4["start"], (5, 18, -12))  # peers into house
krot(head, EV["pan_back"][1] - 0.1, (5, 18, -12)); krot(head, EV["pan_back"][1] + 0.2, (0, 4, 0))
# pupils shrink at "Nobody answered you"
c9 = [l for l in lines if l["id"] == "c9"][0]
for p in pupils:
    p.scale = (1, 1, 1); p.keyframe_insert("scale", frame=fr(c9["start"] - 0.1))
    p.scale = (0.75, 0.75, 0.75); p.keyframe_insert("scale", frame=fr(c9["start"] + 0.1))

# grab: right glove appears on door edge, courier steps in close
g = EV["grab"]
kloc(C, 0, (0, 1.35, 0)); kloc(C, c0, (0, 1.35, 0)); kloc(C, g, (-0.12, 0.55, 0))
kloc(C, f1, (-0.3, 0.42, -0.2)); kloc(C, LAST / FPS, (-0.3, 0.38, -0.22))
krot(hips, g, (0, 0, 0)); krot(hips, f1, (15, 0, 0))
krot(shR, g - 0.25, (-5, 0, 6)); krot(elR, g - 0.25, (-12, 0, 0))
krot(shR, g, (-70, 0, -33)); krot(elR, g, (-10, 0, 0))
krot(shR, f1, (-78, 0, 8)); krot(elR, f1, (-5, 0, 0))
krot(neck_j, g - 0.2, (0, 0, 0)); krot(neck_j, f1, (35, 0, 0))  # neck pushes forward
krot(head, g - 0.1, (0, 4, 0)); krot(head, f1, (-12, 0, 0))
# final "Okay?" — extreme head tilt
t0, t1 = EV["tilt"]
krot(head, t0, (-12, 0, 0)); krot(head, t1, (-10, 38, 6))
krot(head, LAST / FPS, (-10, 42, 8))

# grip hand: gloved fingers curl around the door edge in the gap
grip = empty("grip", (-0.9, 0.0, 1.5), hinge)
for i, dz in enumerate((0.045, 0.015, -0.015, -0.045)):
    ln = 0.075 + (0.015 if i in (1, 2) else 0)
    ln += 0.04
    f = cyl("grip_finger", 0.009, 0.0035, ln, (ln / 2 - 0.01, -0.075, dz), M["glove"], grip, rot=(0, math.pi / 2, 0))
    f.rotation_euler = (0, math.pi / 2, 0.12 * (1.5 - i))
    cyl("grip_knuckle", 0.013, 0.013, 0.08, (-0.012, -0.012, dz), M["glove"], grip, rot=(math.pi / 2, 0, 0))
sphere("grip_palm", (0.03, 0.06, 0.07), (-0.04, 0.05, 0), M["glove"], grip)
kvis(grip, 0, False); kvis(grip, EV["grab"], True); kvis(grip, f1 - 0.05, False)
kloc(grip, EV["grab"], (-0.96, 0.0, 1.5)); kloc(grip, EV["grab"] + 0.15, (-0.9, 0.0, 1.5))

# speech: subtle head bob from voice envelope (mask has no mouth -> creepier)
bob = empty("bob", (0, 0, 0), neck_j)
head.parent = bob; head.location = (0, 0, 0.2)
for l in courier_lines():
    p = os.path.join(TTS_DIR, l["id"] + ".wav")
    if not os.path.exists(p):
        continue
    e = env(p)
    f0 = fr(l["start"])
    krot(bob, l["start"] - 0.05, (0, 0, 0))
    for i in range(0, len(e), 2):
        bob.rotation_euler = (math.radians(-e[i] * 4.5), 0, math.radians(e[i] * 1.5 * (1 if (i // 6) % 2 else -1)))
        bob.keyframe_insert("rotation_euler", frame=f0 + i)
    krot(bob, l["end"] + 0.1, (0, 0, 0))

# ---------------------------------------------------------------- render settings
sc.render.engine = "BLENDER_EEVEE"
ee = sc.eevee
ee.taa_render_samples = int(os.environ.get("EEVEE_SAMPLES", "16"))
for attr, val in (("use_shadows", True), ("use_raytracing", False), ("use_gtao", True)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)
sc.render.resolution_x, sc.render.resolution_y = 720, 1280
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else "None"
sc.view_settings.exposure = 0.3
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (*hexc("#05090c"), 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.5
sc.render.film_transparent = False

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
print("SAVED", OUT, "frames", sc.frame_start, sc.frame_end)

if RENDER_DIR:
    os.makedirs(RENDER_DIR, exist_ok=True)
    sc.frame_start = FS if FS is not None else 0
    sc.frame_end = FE if FE is not None else LAST
    sc.render.filepath = os.path.join(RENDER_DIR, "f_")
    bpy.ops.render.render(animation=True)
