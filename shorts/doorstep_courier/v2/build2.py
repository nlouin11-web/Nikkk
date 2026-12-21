"""'The Courier' v2 - realistic rebuild. ASSETS=<dir> python build2.py <durations.json> <out.blend> [frame ...only key these]
Same timeline as v1, so the sound mix and overlays still line up."""
import bpy, bmesh, math, os, sys, random, wave
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import timeline
bpy.ops.wm.read_factory_settings(use_empty=True)
from human import *
from pose import *
from mats import *
from PIL import Image, ImageDraw, ImageFont

DUR, OUT = sys.argv[1], sys.argv[2]
ONLY = [int(x) for x in sys.argv[3:]]
WORK = os.path.join(os.path.dirname(os.path.abspath(OUT)), "tex"); os.makedirs(WORK, exist_ok=True)
lines, EV, TOTAL = timeline.build(DUR); L = {l["id"]: l for l in lines}
FPS = timeline.FPS; LAST = int(round(EV["choice"][1] * FPS))
sc = bpy.context.scene; sc.render.fps = FPS; sc.frame_start, sc.frame_end = 0, LAST
random.seed(7); rng = np.random.default_rng(7)


# ------------------------------------------------------------------ mesh helpers
def link(o, parent=None):
    if o.name not in sc.collection.objects: sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def empty(n, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(n, None); o.location = loc; return link(o, parent)


def box(n, size, loc, m, parent=None, bevel=.004, seg=3, rot=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * .45), segments=seg, affect="EDGES", profile=.5)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(n, me); o.location = loc
    if rot: o.rotation_euler = [math.radians(a) for a in rot]
    if bevel: o.modifiers.new("wn", "WEIGHTED_NORMAL")
    return link(o, parent)


def lathe(n, prof, loc, m, parent=None, rot=None, seg=48):
    vs, fs = [], []
    for r, z in prof: vs += [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    for j in range(len(prof) - 1): fs += [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for i in range(seg)]
    me = bpy.data.meshes.new(n); me.from_pydata(vs, [], fs); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(fs))
    o = bpy.data.objects.new(n, me); o.location = loc
    if rot: o.rotation_euler = [math.radians(a) for a in rot]
    return link(o, parent)


def plane(n, w, h, loc, m, parent=None, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(n); me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    u = me.uv_layers.new(); u.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); me.materials.append(m)
    o = bpy.data.objects.new(n, me); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; return link(o, parent)


def light(n, ty, loc, e, col, size=.3, aim=None, parent=None, **kw):
    d = bpy.data.lights.new(n, ty); d.energy = e; d.color = hexc(col)
    if ty == "AREA": d.size = size
    else: d.shadow_soft_size = size
    for k, v in kw.items(): setattr(d, k, v)
    o = bpy.data.objects.new(n, d); o.location = loc
    if aim: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return link(o, parent)


def pil_mat(name, im, rough=.6, **kw):
    p = f"{WORK}/{name}.png"; im.save(p); return phototex(name, None, rough, image=bpy.data.images.load(p), **kw)


FT = lambda s, f="Inter-ExtraBold": ImageFont.truetype(f"/usr/share/fonts/opentype/inter/{f}.otf", s)

# ------------------------------------------------------------------ materials
DOOR = wood("door_wood", "#1d0d07", "#55301a", .32, coat=.4)
TRIM = wood("trim", "#160b06", "#38200f", .42)
FLOORM = wood("floor", "#24140b", "#6b4326", .3, "X", .35)
BRASS = worn("brass", "#8f6a26", "#c79a45", (.18, .4), 30, .06, 1.0)
STEEL = worn("steel", "#3c4044", "#5a5f63", (.3, .55), 20, .1, 1.0)
LEATHER = worn("leather", "#0c0907", "#1d140e", (.32, .55), 25, .5, 0, 260)
PLASTER = worn("plaster", "#5a3b28", "#6d4a33", (.75, .9), 2.2, .25, 0, 70)
WAINS = worn("wains", "#2b1a11", "#3a2417", (.35, .55), 3, .1)
SOOT = worn("porch_ceiling", "#141b1e", "#222b2f", (.6, .85), 4, .3)
DECK = wood("deck", "#0c1012", "#2b3335", .22, "X", .5)
n = N("wetroad"); p = n.noise(.55, 5)
ROAD = n.set(color=n.ramp(n.noise(5, 6), [(.3, .008), (.7, .022)]), rough=n.ramp(p, [(.42, .04), (.58, .38)]), normal=n.bump(n.noise(160, 3), .25, .004)).m

# ------------------------------------------------------------------ house
for nm, s, l in [("wall_L", (4.0, .14, 2.8), (-2.52, 0, 1.4)), ("wall_R", (2.5, .14, 2.8), (1.77, 0, 1.4)), ("wall_T", (1.1, .14, .7), (0, 0, 2.5))]: box(nm, s, l, PLASTER, bevel=0)
for sx in (-1, 1):
    box("jamb", (.05, .2, 2.12), (sx * .475, 0, 1.06), TRIM, bevel=.004)
    box("arch", (.11, .03, 2.2), (sx * .545, -.085, 1.1), TRIM, bevel=.01); box("arch2", (.03, .045, 2.2), (sx * .585, -.09, 1.1), TRIM, bevel=.01)
    box("stop", (.02, .03, 2.1), (sx * .44, .02, 1.05), TRIM, bevel=.004)
box("head", (1.0, .2, .05), (0, 0, 2.125), TRIM); box("headarch", (1.2, .03, .11), (0, -.085, 2.2), TRIM, bevel=.01)
box("sill", (.92, .24, .03), (0, 0, .012), TRIM, bevel=.008)
for i in range(46): box("fl", (9.2, .118, .03), (-3.2 + random.uniform(-.5, .5), -.13 - i * .12, -.016 + random.uniform(-.0008, .0008)), FLOORM, bevel=.003, seg=2)
box("fbase", (14, 9, .05), (-3, -4.2, -.06), FLOORM, bevel=0)
box("ceil", (8, 7, .1), (-1.6, -3.4, 2.85), PLASTER, bevel=0); box("wr", (.1, 7, 2.8), (1.3, -3.4, 1.4), PLASTER, bevel=0); box("wb", (8, .1, 2.8), (-1.6, -5.4, 1.4), PLASTER, bevel=0)
# far-left living-room wall with a black hallway opening
XW = -4.3
box("wl1", (.12, 3.7, 2.8), (XW, -3.55, 1.4), PLASTER, bevel=0); box("wl2", (.12, .5, 2.8), (XW, -.3, 1.4), PLASTER, bevel=0); box("wl3", (.12, 1.2, .7), (XW, -1.12, 2.5), PLASTER, bevel=0)
for y in (-1.7, -.55): box("harch", (.16, .1, 2.2), (XW + .01, y, 1.1), TRIM, bevel=.01)
box("harchT", (.16, 1.25, .1), (XW + .01, -1.12, 2.2), TRIM, bevel=.01)
box("hall", (.05, 2.4, 3), (XW - 2.6, -1.1, 1.4), plain("hallw", "#0a0706", .9), bevel=0)
box("wains", (.03, 3.6, .95), (XW + .07, -3.55, .5), WAINS, bevel=.004); box("rail", (.05, 3.6, .05), (XW + .08, -3.55, 1.0), TRIM, bevel=.012)
for i in range(7): box("wpan", (.02, .4, .62), (XW + .09, -2.0 - i * .5, .55), WAINS, bevel=.009)
# sofa
SF = fabric("sofa_fabric", "#1f2a26", "#2c3a34", 500, .95, .6)
so = empty("sofa", (XW + .62, -2.75, 0))
def cushion(n, s, l, m, r=(0, 0, 0), sq=.35):
    o = box(n, s, l, m, so, 0, rot=r); o.modifiers.clear(); a = o.modifiers.new("b", "BEVEL"); a.width = min(s) * sq; a.segments = 5
    b = o.modifiers.new("s", "SUBSURF"); b.render_levels = b.levels = 2
    d = o.modifiers.new("d", "DISPLACE"); t = bpy.data.textures.new("cl", "CLOUDS"); t.noise_scale = .22; d.texture = t; d.strength = .025; d.mid_level = .5
    return o
cushion("base", (.95, 1.9, .3), (0, 0, .25), SF); cushion("back", (.26, 1.9, .62), (-.38, 0, .68), SF, (0, -8, 0))
for y in (-.46, .46): cushion("seat", (.72, .9, .2), (.08, y, .47), SF, sq=.45)
for y in (-1.02, 1.02): cushion("arm", (.92, .22, .5), (0, y, .42), SF, sq=.45)
cushion("pillow", (.16, .44, .42), (-.12, .62, .74), fabric("pil", "#4e1d16", "#6b2c1e", 420, .95, .4), (0, -20, 12), .5)
cushion("throw", (.06, .5, .6), (-.2, -.5, .84), fabric("thr", "#8b7a5c", "#6e5f45", 300, .95, .5), (0, -10, 0), .4)
# lamp + side table
ty = -1.62 - .22; lx = XW + .5
box("stable", (.44, .3, .03), (lx, ty, .58), TRIM, bevel=.006)
for a in (-1, 1):
    for b in (-1, 1): box("leg", (.03, .03, .57), (lx + a * .18, ty + b * .11, .285), TRIM)
lathe("lbase", [(0, 0), (.075, 0), (.08, .015), (.03, .03), (.055, .1), (.07, .17), (.045, .25), (.013, .28), (.011, .42)], (lx, ty, .595), worn("ceramic", "#28413c", "#36564f", (.08, .2), 9, .02))
nn = N("shade"); nn.set(color=hexc("#e8c78c"), rough=.8, emit=hexc("#ff9b45"), estr=nn.ramp(nn.n("SeparateXYZ", {0: nn.coord(kind="Generated")}).outputs[2], [(0, 1.0), (.55, .75), (1, .3)]))
nn.b.inputs["Emission Strength"].default_value = 1
mu = nn.n("Math", {0: nn.b.inputs["Emission Strength"].links[0].from_socket, 1: 3.2}, operation="MULTIPLY"); nn.t.links.new(mu.outputs[0], nn.b.inputs["Emission Strength"])
lathe("shade", [(.17, 0), (.105, .23)], (lx, ty, .98), nn.m)
light("lamp", "POINT", (lx + .02, ty, 1.08), 48, "#ff9c4e", .1)
# painting: a small storm seascape, painted in numpy
h_, w_ = 420, 620; yy, xx = np.mgrid[0:h_, 0:w_] / np.array([h_, w_])[:, None, None]
def fbm(s, seed):
    r = np.random.default_rng(seed); o = np.zeros((h_, w_))
    for k in range(5):
        g = r.random((2 + s * 2 ** k, 2 + s * 2 ** k)); o += np.asarray(Image.fromarray((g * 255).astype("uint8")).resize((w_, h_), Image.BICUBIC)) / 255 / 2 ** k
    return o / 1.94
sky = np.stack([.45 + .4 * fbm(2, 1), .38 + .34 * fbm(2, 1), .26 + .3 * fbm(2, 2)], -1); sea = np.stack([.08 + .16 * fbm(6, 3), .14 + .18 * fbm(6, 3), .15 + .18 * fbm(6, 4)], -1)
im = np.where((yy > .6 + .02 * np.sin(xx * 9))[..., None], sea, sky); boat = (abs(xx - .62) < .035 * (1 - (yy - .4) / .2).clip(0, 9) * 0 + .004 + .03 * ((yy - .36) / .22).clip(0, 1)) & (yy > .36) & (yy < .6); im[boat] = (.05, .04, .04)
PAINT = pil_mat("painting", Image.fromarray((im.clip(0, 1) * 255).astype("uint8")), .45)
pa = empty("paint", (XW + .08, -2.75, 1.68)); plane("canvas", .92, .62, (.02, 0, 0), PAINT, pa, (0, 0, 90))
for s_, l_ in (((.05, 1.04, .06), (.02, 0, .34)), ((.05, 1.04, .06), (.02, 0, -.34)), ((.05, .06, .74), (.02, .49, 0)), ((.05, .06, .74), (.02, -.49, 0))): box("pf", s_, l_, BRASS if 0 else TRIM, pa, .012)
box("rug", (2.0, 2.6, .015), (XW + 1.7, -2.7, .008), fabric("rug", "#4a1712", "#2a120e", 260, 1, .3), bevel=.005)
box("ctable", (.55, 1.0, .04), (XW + 1.75, -2.75, .4), DOOR, bevel=.008)
for a in (-1, 1):
    for b in (-1, 1): box("cl", (.045, .045, .38), (XW + 1.75 + a * .22, -2.75 + b * .44, .19), TRIM)
lathe("mug", [(0, 0), (.036, 0), (.04, .01), (.04, .09), (.036, .09), (.035, .012)], (XW + 1.8, -2.45, .42), plain("mug", "#b9b2a4", .25))
light("roomfill", "AREA", (-2.6, -2.6, 2.7), 16, "#ff9a5a", 2)

# ------------------------------------------------------------------ door (hinge on the right, opens inward)
hinge = empty("hinge", (.447, -.03, 0)); W_ = .89
box("slab", (W_, .044, 2.09), (-W_ / 2, 0, 1.055), DOOR, hinge, .004)
for z, h in ((.52, .72), (1.5, .86)):
    for x in (-.245, -.645):
        for y in (-1, 1):
            box("mould", (.31, .012, h), (x, y * .024, z), TRIM, hinge, .006); box("field", (.25, .02, h - .06), (x, y * .026, z), DOOR, hinge, .01)
for y in (-1, 1):
    lathe("rose", [(0, 0), (.033, 0), (.033, .004), (.026, .01), (.012, .014), (.011, .04), (.02, .048), (.029, .06), (.03, .072), (.024, .084), (.01, .09), (0, .0905)], (-W_ + .065, y * .022, 1.02), BRASS, hinge, (90 if y < 0 else -90, 0, 0))
lathe("bolt", [(0, 0), (.027, 0), (.027, .008), (.02, .014), (0, .015)], (-W_ + .065, -.022, 1.2), BRASS, hinge, (90, 0, 0)); box("turn", (.012, .02, .04), (-W_ + .065, -.045, 1.2), BRASS, hinge)
# ------------------------------------------------------------------ porch + street
for i in range(26): box("deck", (6, .115, .03), (0, .13 + i * .12, -.03), DECK, bevel=.003, seg=2)
box("pceil", (6, 2.6, .06), (0, 1.35, 2.62), SOOT, bevel=0)
for i in range(16): box("pbead", (6, .012, .012), (0, .15 + i * .16, 2.585), SOOT, bevel=.004)
box("beam", (6, .14, .2), (0, 2.6, 2.5), SOOT, bevel=.01)
for x in (-1.55, 1.5): box("post", (.11, .11, 2.6), (x, 2.6, 1.25), SOOT, bevel=.012)
WET = worn("wetrail", "#11181a", "#1f2a2d", (.08, .35), 9, .2)
box("rail", (6, .09, .05), (0, 2.6, .98), WET, bevel=.015); box("rail2", (6, .05, .04), (0, 2.6, .16), WET, bevel=.01)
for i in range(38): box("bal", (.03, .03, .8), (-2.9 + i * .155, 2.6, .57), WET, bevel=.006, seg=2)
# caged porch light
PG = emit("bulb", "#dcefff", 28); fx, fy = -.34, 1.05
lathe("fix", [(0, 0), (.11, 0), (.11, -.03), (.095, -.04)], (fx, fy, 2.59), STEEL); lathe("globe", [(.085, -.04), (.085, -.09), (.06, -.125), (0, -.135)], (fx, fy, 2.59), PG)
for k in range(4): box("cage", (.006, .006, .13), (fx + .1 * math.cos(k * 1.57 + .7), fy + .1 * math.sin(k * 1.57 + .7), 2.5), STEEL, bevel=0)
porch = light("porchlight", "POINT", (fx, fy, 2.40), 62, "#d3e8ff", .09)
box("ground", (80, 60, .1), (0, 34, -.6), ROAD, bevel=0); box("walk", (80, 2, .16), (0, 6.2, -.52), worn("walk", "#15181a", "#24282a", (.2, .6), 2, .3), bevel=.02)
def bmat(i):
    n = N(f"bld{i}"); v = n.coord(kind="Object"); s = n.n("SeparateXYZ", {0: v}); X, Z = s.outputs[0], s.outputs[2]; pw, ph = random.choice([(.95, 1.6), (1.2, 1.9), (.8, 1.7)])
    fr = lambda q, p: n.math("FRACT", n.math("DIVIDE", n.math("ADD", q, 50.0), p), 0.)
    fl = lambda q, p: n.math("FLOOR", n.math("DIVIDE", n.math("ADD", q, 50.0), p), 0.)
    fy = n.math("GREATER_THAN", n.math("ABSOLUTE", n.n("SeparateXYZ", {0: n.n("NewGeometry").outputs[1]}).outputs[1], 0.), .5)
    ins = n.math("MULTIPLY", n.math("MULTIPLY", fy, n.math("MULTIPLY", n.math("GREATER_THAN", fr(X, pw), .3), n.math("LESS_THAN", fr(X, pw), .72))), n.math("MULTIPLY", n.math("GREATER_THAN", fr(Z, ph), .28), n.math("LESS_THAN", fr(Z, ph), .78)))
    c = n.n("CombineXYZ", {0: fl(X, pw), 1: fl(Z, ph), 2: float(i * 7.3)}); r = n.n("TexWhiteNoise", {"Vector": c}); lit = n.math("GREATER_THAN", r.outputs[0], .8)
    col = n.ramp(n.n("SeparateColor", {0: r.outputs[1]}).outputs[1], [(0, hexc("#ff7f28")), (.6, hexc("#ffb45e")), (.9, hexc("#a9d2ff"))])
    return n.set(color=n.mix(n.noise(.8, 6), hexc("#12181b"), hexc("#232a2c")), rough=.7, emit=col, estr=n.math("MULTIPLY", n.math("MULTIPLY", ins, lit), n.math("MULTIPLY", r.outputs[0], 1.5))).m
x = -26
for i in range(11):
    w = random.uniform(4, 7); h = random.uniform(9, 24); box("bld", (w, 6, h), (x + w / 2, 22 + random.uniform(-2, 5), h / 2 - .6), bmat(i), bevel=0); x += w + random.choice([.1, .1, 1.2])
for x, y, c, e in ((-6.5, 11, "#ffab57", 700), (5.2, 13, "#ffab57", 700), (-1.4, 17, "#ff9a4a", 500)):
    lathe("lampost", [(.06, 0), (.045, 5)], (x, y, -.5), STEEL); lathe("lh", [(0, .12), (.2, 0), (0, -.1)], (x, y, 4.5), emit("sl" + str(x), c, 60)); light("street", "POINT", (x, y, 4.2), e, c, .2)
for x, c in ((2.2, "#ff2a1c"), (2.75, "#ff2a1c"), (-3.6, "#38ff9c")): lathe("tl", [(0, .07), (.07, 0), (0, -.07)], (x, 14, .35 if c == "#ff2a1c" else 2.6), emit("tl" + str(x), c, 40))
light("rim", "AREA", (1.7, 3.6, 2.9), 60, "#7fb4d8", .9, aim=(0, .5, 1.5))
light("rimL", "AREA", (-2.2, 3.0, 2.2), 22, "#ffb070", .7, aim=(0, .5, 1.4))
# rain: thin streaks, two looping copies, only beyond the porch roof
n = N("rain"); RAIN = n.set(color=(.75, .85, .95), rough=.1, alpha=.34, emit=hexc("#a9c4d6"), estr=.22).m
FALL = 14; vs, fs = [], []
for k in range(2600):
    y = 2.75 + 9 * random.random() ** 1.6; x = random.uniform(-1, 1) * (1.6 + y * .55); z = random.uniform(0, 7); l = random.uniform(.16, .34); w = .0011 + .0003 * y
    b = len(vs); vs += [(x - w, y, z), (x + w, y, z), (x + w + .03 * l, y, z + l), (x - w + .03 * l, y, z + l)]; fs.append((b, b + 1, b + 2, b + 3))
me = bpy.data.meshes.new("rain"); me.from_pydata(vs, [], fs); me.materials.append(RAIN)
rains = [link(bpy.data.objects.new(f"rain{k}", me)) for k in range(2)]
for r in rains: r.visible_shadow = False; r.visible_diffuse = False; r.visible_glossy = False

# ------------------------------------------------------------------ THE COURIER
E = "expression/units/caucasian/"
shape = {"macrodetails/caucasian-male-old": 1, "macrodetails/universal-male-old-averagemuscle-minweight": 1, "macrodetails/height/male-old-averagemuscle-minweight-maxheight": .35,
         "head/head-fat-decr": 1, "head/head-scale-vert-incr": .7, "head/head-scale-horiz-decr": .3, "cheek/l-cheek-volume-decr": 1, "cheek/r-cheek-volume-decr": 1, "cheek/l-cheek-bones-incr": .8, "cheek/r-cheek-bones-incr": .8,
         "chin/chin-height-incr": .5, "chin/chin-prominent-incr": .4, "mouth/mouth-scale-horiz-incr": .9, "eyes/l-eye-scale-incr": .6, "eyes/r-eye-scale-incr": .6, "eyes/l-eye-bag-incr": .7, "eyes/r-eye-bag-incr": .7,
         "forehead/forehead-temple-decr": .8, **{f"arms/{q}-{w_}-scale-vert-incr": 1 for q in "lr" for w_ in ("upperarm", "lowerarm")}, "neck/neck-scale-vert-incr": .7, "neck/neck-scale-horiz-decr": .4,
         "hands/l-hand-fingers-length-incr": 1, "hands/r-hand-fingers-length-incr": 1, "hands/l-hand-fingers-diameter-decr": .5, "hands/r-hand-fingers-diameter-decr": .5,
         # always smiling
         E + "mouth-corner-puller": .85, E + "mouth-retraction": .5, E + "mouth-part-later": .5}
exprs = {"grin": {E + "mouth-upward-retraction": .55, E + "mouth-depression-retraction": .45, E + "mouth-retraction": .35, E + "mouth-corner-puller": .25},
         "open": {E + "mouth-open": .55}, "browup": {E + "eyebrows-left-inner-up": .8, E + "eyebrows-right-inner-up": .8, E + "eyebrows-left-up": .4, E + "eyebrows-right-up": .4},
         "browdown": {E + "eyebrows-left-down": .9, E + "eyebrows-right-down": .9}, "wide": {E + "eye-left-opened-up": 1, E + "eye-right-opened-up": 1}}
SUIT = "outfit_toigo_male_double-breasted_suit"
C = Human("courier", shape, exprs, ["eyes_high-poly", "teeth_teeth_base", "eyebrows_eyebrow001", "eyelashes_eyelashes01", "tongue_tongue01", SUIT, "shoes_shoes01"])
body, suit, eyes = C.parts["body"], C.parts[SUIT], C.parts["eyes_high-poly"]
zmin = min(v.co.z for v in C.parts["shoes_shoes01"].data.vertices)
ec = np.array([v.co for v in eyes.data.vertices]); EYE = [Vector(ec[ec[:, 0] * s > 0].mean(0)) for s in (1, -1)]
print("courier height", max(v.co.z for v in body.data.vertices) - zmin, "eyes", EYE)
at = body.data.attributes.new("sock", "FLOAT", "POINT")
sk = []
for v in body.data.vertices:
    d = min(math.sqrt((v.co.x - e.x) ** 2 + ((v.co.z - e.z + .002) * 1.25) ** 2 + ((v.co.y - e.y) * .3) ** 2) for e in EYE); sk.append(max(0, min(1, (.034 - d) / .019)) * .92 if v.co.y < EYE[0].y + .02 else 0)
at.data.foreach_set("value", sk)
body.data.materials.append(skin("c_skin", "skin_old_caucasian_male", .5, .8, (.86, .93, .95), True))
# eyes: black, wet, with a pin-prick of light
n = N("c_eye"); v = n.n("Attribute", attribute_name="pup").outputs[2]
C_EYE = n.set(color=n.ramp(v, [(0, (.05, .03, .03)), (.45, (.006, .005, .005))]), rough=.07, coat=1.0, coatr=.02, emit=(1., .97, .88), estr=n.math("MULTIPLY", n.math("GREATER_THAN", v, .885), 14.0)).m
pa_ = eyes.data.attributes.new("pup", "FLOAT", "POINT"); vals = []
for v in eyes.data.vertices:
    e = EYE[0] if v.co.x > 0 else EYE[1]; d = (v.co - e).normalized(); vals.append(max(0, 1 - math.acos(max(-1, min(1, -d.y))) / 1.3))
pa_.data.foreach_set("value", vals)
eyes.data.materials.append(C_EYE)
n = N("teeth"); t = n.tex(img("teeth_teeth_base")); C.parts["teeth_teeth_base"].data.materials.append(n.set(color=n.mix(1.0, n.n("HueSaturation", {"Saturation": .8, "Value": 1.05, "Color": t.outputs[0]}).outputs[0], n.ramp(n.noise(90, 4), [(.35, (.62, .5, .3)), (.7, (.98, .9, .7))]), "MULTIPLY"), rough=.16, coat=.6, sss=.1, ssss=.002).m)
C.parts["eyebrows_eyebrow001"].data.materials.append(phototex("brow", "eyebrows_eyebrow001", .8, alpha=True)); C.parts["eyelashes_eyelashes01"].data.materials.append(phototex("lash", "eyelashes_eyelashes01", .8, alpha=True))
C.parts["tongue_tongue01"].data.materials.append(phototex("tongue", "tongue_tongue01", .3)); C.parts["shoes_shoes01"].data.materials.append(phototex("shoe", "outfit_shoes01", .3, "outfit_shoes01_normal"))
# uniform: recolour the suit (dirty white shirt, black tie, deep navy wool), brass buttons
im = np.asarray(Image.open(f"{TX}/{SUIT}.jpg").convert("RGB")).astype(float) / 255; H_, W2 = im.shape[:2]; g = im.mean(2, keepdims=True)
o_ = im * np.array([.34, .60, 1.02]) * .85; yy, xx = np.mgrid[0:H_, 0:W2] / np.array([H_, W2])[:, None, None]
sh = (yy < .3) & (xx > .42) & (xx < .77); tie = sh & (xx > .47) & (xx < .57) & (yy > .17)
o_[sh] = (g ** .6 * np.array([.80, .78, .70]))[sh]; o_[tie] = (g * .12 * np.array([1, 1, 1.15]) + .012)[tie]
Image.fromarray((o_.clip(0, 1) * 255).astype("uint8")).save(f"{WORK}/uniform.png")
n = N("uniform"); t = n.tex(bpy.data.images.load(f"{WORK}/uniform.png")); nm = n.n("NormalMap", {"Color": n.tex(img(SUIT + "_normal", True)).outputs[0], "Strength": 1.3}).outputs[0]
wet = n.ramp(n.noise(5.5, 5), [(.42, 0.), (.62, 1.)]); fold = n.noise(9, 3, n.coord((1, 1, .45)), .5, 1.0)
UNI = n.set(color=n.mix(n.math("MULTIPLY", wet, .45), t.outputs[0], n.mix(1.0, t.outputs[0], (.35, .38, .45), "MULTIPLY")), rough=n.ramp(wet, [(0, .85), (1, .48)]), sheen=.25, spec=.35, normal=n.bump(n.noise(700, 2), .3, .0006, n.bump(fold, .55, .012, nm))).m
suit.data.materials.append(UNI); suit.data.materials.append(BRASS); uv = suit.data.uv_layers[0].data
for p in suit.data.polygons:
    u = sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / p.loop_total
    if .8 < u.x < .96 and u.y > .8: p.material_index = 1
for o in (body, suit): m = o.modifiers.new("ss", "SUBSURF"); m.levels = 0; m.render_levels = 1
CAPM = fabric("cap_wool", "#0a1124", "#101a34", 900, .8, .05); PATENT = plain("patent", "#050505", .12, 0, coat=1.0, coatr=.05); CORD = worn("gold_cord", "#8a6a28", "#b8923f", (.3, .5), 60, .5, .85, 300)


def rigid(o, bone="head"):
    """skin a rest-pose object to one bone of the courier"""
    g = o.vertex_groups.new(name=bone); g.add(range(len(o.data.vertices)), 1, "REPLACE"); o.parent = C.rig; m = o.modifiers.new("arm", "ARMATURE"); m.object = C.rig; return o


# peaked cap, sized from the actual skull
hv = np.array([v.co for v in body.data.vertices]); top = hv[:, 2].max(); bz = EYE[0].z + .045
band = hv[(abs(hv[:, 2] - bz - .012) < .02) & (hv[:, 1] < .2)]; a_ = np.abs(band[:, 0]).max() + .007; y0, y1 = band[:, 1].min() - .007, band[:, 1].max() + .007; cy, b_ = (y0 + y1) / 2, (y1 - y0) / 2
print("skull", a_, b_, cy, "top", top - bz); S = 72
def ring(sa, sb, z, front=0, tilt=.10): return [(a_ * sa * math.cos(t), cy + b_ * sb * math.sin(t), bz + z + front * max(0, -math.sin(t)) ** 1.5 + tilt * -(b_ * math.sin(t)) * .9) for t in (2 * math.pi * i / S for i in range(S))]
ch = .074
for o_ in (body,):
    for blk in o_.data.shape_keys.key_blocks:
        for q in blk.data:
            if q.co.z > bz + .02 and q.co.y < .25: q.co.z = bz + .02 + (q.co.z - bz - .02) * .5
rows = [ring(1.0, 1.0, 0), ring(1.0, 1.0, .004), ring(1.005, 1.005, .04), ring(1.02, 1.02, .044), ring(1.2, 1.12, ch * .74, .020), ring(1.36, 1.22, ch * .93, .030), ring(1.385, 1.235, ch * .985, .032), ring(1.34, 1.2, ch * 1.04, .033), ring(1.0, .95, ch * 1.06, .02), ring(.6, .57, ch * 1.05, .008), ring(.2, .19, ch * 1.04, 0), ring(.01, .01, ch * 1.04, 0)]
def strip(n_, rows, m, closed=True):
    q = len(rows[0]); vs = [p for r in rows for p in r]; fs = [(j * q + i, j * q + (i + 1) % q, (j + 1) * q + (i + 1) % q, (j + 1) * q + i) for j in range(len(rows) - 1) for i in range(q if closed else q - 1)]
    me = bpy.data.meshes.new(n_); me.from_pydata(vs, [], fs); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(fs)); return link(bpy.data.objects.new(n_, me))
cap = strip("cap", rows, CAPM); m = cap.modifiers.new("d", "DISPLACE"); t = bpy.data.textures.new("capn", "CLOUDS"); t.noise_scale = .05; m.texture = t; m.strength = .004; rigid(cap)
capb = strip("capband", [ring(1.018, 1.018, .003), ring(1.03, 1.03, .006), ring(1.03, 1.03, .036), ring(1.018, 1.018, .039)], fabric("band", "#07080c", "#0b0d13", 700, .8, .2)); rigid(capb)
def vis(r): 
    out = []
    for i in range(41):
        t = -math.pi / 2 + math.radians(-68 + 136 * i / 40); w = math.cos((i / 40 - .5) * math.pi) ** .55 if 0 < i < 40 else 0
        out.append((a_ * 1.02 * math.cos(t) * (1 + .10 * r * w), cy + b_ * 1.02 * math.sin(t) - .058 * r * w, bz + .006 + .1 * b_ * .9 - .036 * r ** 1.3 * w - .012 * abs(math.cos(t)) - .004))
    return out
vz = strip("visor", [vis(r) for r in (0, .25, .5, .75, .92, 1)], PATENT, False); m = vz.modifiers.new("s", "SOLIDIFY"); m.thickness = .0035; m = vz.modifiers.new("b", "SUBSURF"); m.render_levels = 1; rigid(vz)
def tube(n_, pts, r, m, res=6):
    cu = bpy.data.curves.new(n_, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = res; s = cu.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True
    for q, p in zip(s.points, pts): q.co = (*p, 1)
    cu.materials.append(m); return link(bpy.data.objects.new(n_, cu))
def tomesh(o):
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); q = link(bpy.data.objects.new(o.name + "m", me)); bpy.data.objects.remove(o); return q
f0 = ring(1.05, 1.05, .009); fr_ = [f0[i] for i in range(S) if math.sin(2 * math.pi * i / S) < -.1]; bpy.context.view_layer.update()
rigid(tomesh(tube("cord", fr_, .0032, CORD)))
for p in (fr_[0], fr_[-1]):
    b = lathe("capbtn", [(0, .004), (.005, .003), (.007, 0), (.007, -.003)], p, BRASS, None, (0, 90 if p[0] > 0 else -90, 0)); b.data.transform(Matrix.LocRotScale(Vector(p), b.rotation_euler, None)); b.location = (0, 0, 0); b.rotation_euler = (0, 0, 0); rigid(b)
# cap badge: shield with an envelope
bp = Vector(((0), min(q[1] for q in rows[4]) - .004, bz + ch * .60 + .030)); bm = bmesh.new()
sh_ = [(-.019, .018), (0, .023), (.019, .018), (.018, -.004), (.011, -.017), (0, -.025), (-.011, -.017), (-.018, -.004)]; f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in sh_]); r = bmesh.ops.extrude_face_region(bm, geom=[f]); bmesh.ops.translate(bm, vec=(0, -.004, 0), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("badge"); bm.to_mesh(me); me.materials.append(BRASS); bd = link(bpy.data.objects.new("badge", me)); M_ = Matrix.Translation(bp) @ Matrix.Rotation(math.radians(24), 4, "X"); bd.data.transform(M_); m = bd.modifiers.new("b", "BEVEL"); m.width = .0012; rigid(bd)
for s_, l_, r_ in (((.024, .002, .0015), (0, -.0045, .008), 0), ((.024, .002, .0015), (0, -.0045, -.008), 0), ((.0015, .002, .016), (.012, -.0045, 0), 0), ((.0015, .002, .016), (-.012, -.0045, 0), 0), ((.0148, .002, .0014), (.006, -.0045, .0035), -34), ((.0148, .002, .0014), (-.006, -.0045, .0035), 34)):
    q = box("env", s_, (0, 0, 0), LEATHER, None, 0); q.data.transform(M_ @ Matrix.Translation(l_) @ Matrix.Rotation(math.radians(-r_), 4, "Y")); rigid(q)

# satchel strap laid over the coat by ray-casting, skinned from the nearest coat vertices
sv = [v.co.copy() for v in suit.data.vertices]; bvh = BVHTree.FromPolygons(sv, [tuple(p.vertices) for p in suit.data.polygons])
sw = [[(suit.vertex_groups[g.group].name, g.weight) for g in v.groups] for v in suit.data.vertices]; from mathutils.kdtree import KDTree
kd = KDTree(len(sv)); [kd.insert(c, i) for i, c in enumerate(sv)]; kd.balance()
def skinlike(o):
    set_weights(o, [sw[kd.find(v.co)[1]] for v in o.data.vertices]); o.parent = C.rig; m = o.modifiers.new("arm", "ARMATURE"); m.object = C.rig; return o
shd = C.rig.data.bones["upperarm01.R"].head_local; hipz = C.rig.data.bones["upperleg01.L"].head_local.z
xs_ = shd.x * .60; ztop = max(z for z in np.arange(shd.z - .1, shd.z + .16, .002) if bvh.ray_cast(Vector((xs_, -1, z)), Vector((0, 1, 0)))[0])
pA, pB = Vector((xs_, 0, ztop - .001)), Vector((.15, 0, hipz + .03)); dv = (pB - pA).normalized(); sd = Vector((-dv.z, 0, dv.x)); rowsS = []
for i in range(61):
    c = pA.lerp(pB, i / 60); r = []
    for u in (-1.0, -.9, -.3, .3, .9, 1.0):
        q = c + sd * u * .017; hit = bvh.ray_cast(Vector((q.x, -1, q.z)), Vector((0, 1, 0)))[0]
        r.append(hit.y if hit else None)
    rowsS.append((c, r))
ys = np.array([[y if y is not None else np.nan for y in r] for _, r in rowsS]); base = np.nanmin(ys, 1); idx = np.arange(61); ok = ~np.isnan(base); base = np.interp(idx, idx[ok], base[ok]); base = np.array([base[max(0, i - 3):i + 4].min() * .5 + base[max(0, i - 3):i + 4].mean() * .5 for i in idx])
st = strip("strap", [[tuple(Vector((c.x, base[i] - (.007 if abs(u) < .95 else .003) - .010 * max(0, 1 - i / 22), c.z)) + sd * u * .017) for u in (-1, -.9, -.3, .3, .9, 1)] for i, (c, _) in enumerate(rowsS)], LEATHER, False); skinlike(st); m = st.modifiers.new("w", "SHRINKWRAP"); m.target = suit; m.wrap_method = "NEAREST_SURFACEPOINT"; m.wrap_mode = "OUTSIDE_SURFACE"; m.offset = .008; m = st.modifiers.new("cs", "CORRECTIVE_SMOOTH"); m.iterations = 12; m.use_only_smooth = True; m = st.modifiers.new("s", "SOLIDIFY"); m.thickness = .004
sat = []
for s_, l_ in (((.10, .25, .20), (.212, .02, hipz - .085)), ((.108, .256, .12), (.214, .02, hipz - .035)), ((.012, .03, .05), (.272, -.03, hipz - .10)), ((.012, .03, .05), (.272, .07, hipz - .10))):
    q = box("satchel", s_, (0, 0, 0), LEATHER if s_[1] > .1 else BRASS, None, .014 if s_[1] > .1 else .003, 4); q.data.transform(Matrix.Translation(l_)); skinlike(q); g_ = q.vertex_groups
    for x_ in list(g_): g_.remove(x_)
    g_.new(name="spine05").add(range(len(q.data.vertices)), 1, "REPLACE")
def on_coat(x, z): h = bvh.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0))); return h[0], h[1]
c_, n_ = on_coat(.105, shd.z - .13)
bg = box("nameplate", (.062, .004, .018), (0, 0, 0), BRASS, None, .0015); bg.data.transform(Matrix.Translation(c_ + n_ * .004) @ (n_ * -1).to_track_quat("Y", "Z").to_matrix().to_4x4()); skinlike(bg)
i60 = 24; c = rowsS[i60][0]; bk = box("buckle", (.058, .006, .036), (0, 0, 0), BRASS, None, .002); bk.data.transform(Matrix.Translation((c.x, base[i60] - .012, c.z)) @ Matrix.Rotation(-math.atan2(sd.z, sd.x), 4, "Y")); skinlike(bk)

# ------------------------------------------------------------------ parcel + clipboard (one prop, clipboard on top)
pkg = empty("pkg"); n = N("card"); v = n.coord(); fib = n.noise(90, 5, n.coord((1, 1, 6))); dmp = n.ramp(n.noise(7, 5), [(.45, 0.), (.62, 1.)])
flute = n.n("TexWave", {"Vector": v, "Scale": 38, "Distortion": .6}, bands_direction="X").outputs[1]
CARD = n.set(color=n.mix(n.math("MULTIPLY", dmp, .5), n.mix(fib, hexc("#8a5f38"), hexc("#a97a4b")), hexc("#5a3b20")), rough=.82, normal=n.bump(fib, .25, .001, n.bump(flute, .1, .0012, n.bump(n.noise(6, 3), .5, .008)))).m
PW, PD, PH = .36, .27, .21
o = box("pbox", (PW, PD, PH), (0, 0, 0), CARD, pkg, .006, 3); o.modifiers.clear(); m = o.modifiers.new("s", "SUBSURF"); m.subdivision_type = "SIMPLE"; m.render_levels = m.levels = 4; m = o.modifiers.new("d", "DISPLACE"); t = bpy.data.textures.new("dent", "CLOUDS"); t.noise_scale = .12; m.texture = t; m.strength = .012
TAPE = N("tape").set(color=hexc("#9b7440"), rough=.18, alpha=.86, coat=.6).m
box("tape", (.05, PD + .008, PH + .008), (-.02, 0, 0), TAPE, pkg, .003)
im = Image.new("RGB", (900, 620), (226, 220, 204)); d = ImageDraw.Draw(im); d.rectangle((14, 14, 886, 606), outline=(25, 25, 25), width=5); d.rectangle((14, 14, 886, 120), fill=(150, 28, 24)); d.text((40, 30), "FRAGILE", font=FT(72), fill=(235, 228, 212)); d.text((610, 42), "NIGHT POST", font=FT(42), fill=(235, 228, 212))
for i, tt in enumerate(("TO:  THE OCCUPANT", "        14 ALDER ROW", "        FLAT 3")): d.text((40, 145 + i * 54), tt, font=FT(40), fill=(28, 28, 32))
x = 44
while x < 840: w = random.choice((3, 3, 5, 8, 11)); d.rectangle((x, 400, x + w, 560), fill=(18, 18, 18)); x += w + random.choice((4, 5, 8, 10))
plane("label", .17, .117, (.075, -PD / 2 - .0075, -.012), pil_mat("label", im, .5), pkg, (0, 2, 0))
clip = empty("clip", (.0, -.02, PH / 2 + .012), pkg); clip.rotation_euler = (math.radians(14), 0, math.radians(-3)); clip.location = (.02, -.01, PH / 2 + .045)
box("cb", (.215, .3, .004), (0, 0, 0), wood("hardboard", "#2c180c", "#4a2c17", .4, "Y"), clip, .0018)
im = Image.new("RGB", (840, 1188), (232, 228, 216)); d = ImageDraw.Draw(im); d.text((60, 60), "PROOF OF DELIVERY", font=FT(58), fill=(25, 25, 30)); d.line((60, 145, 780, 145), fill=(30, 30, 30), width=5)
for i in range(11): d.line((60, 230 + i * 58, 780, 230 + i * 58), fill=(120, 120, 125), width=2); d.text((60, 192 + i * 58), "%s   ALDER ROW %d" % ("%02d:%02d" % (18 + i // 3, i * 17 % 60), 3 + i), font=FT(28), fill=(60, 60, 70))
d.text((60, 1010), "SIGN HERE  X", font=FT(38), fill=(150, 28, 24)); d.line((330, 1056, 780, 1056), fill=(25, 25, 25), width=4)
pm = pil_mat("form", im, .6); q = plane("form", .195, .276, (0, -.006, .0032), pm, clip, (-90, 0, 0))
lathe("clipm", [(0, .012), (.03, .01), (.036, 0)], (0, .132, .003), STEEL, clip); box("clipbar", (.11, .022, .006), (0, .13, .006), STEEL, clip, .002)
INK = plain("ink", "#0a1030", .3); sig = tube("sig", [(-.012 + .1 * i / 15, -.109 + .011 * math.sin(i * 2.1) * (1 - i / 22) + .003 * math.cos(i * 5), .0036) for i in range(16)], .0007, INK, 2); sig.parent = clip

# ------------------------------------------------------------------ POV camera + arm (same human, different person)
rig = empty("camrig"); cd = bpy.data.cameras.new("pov"); cam = link(bpy.data.objects.new("pov", cd), rig); sc.camera = cam; cam.rotation_mode = "QUATERNION"; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24; cd.clip_start = .02; cd.dof.use_dof = True; cd.dof.aperture_fstop = 1.6
VFOV = 53; cd.lens = 12 / math.tan(math.radians(VFOV / 2))
wsh = {"macrodetails/caucasian-female-young": 1, "macrodetails/universal-female-young-averagemuscle-averageweight": 1}
tmp = morph(wsh)
P = Human("pov", wsh, {}, [], body_keep=lambda c: c[:, 0] < -.20)
pb = P.parts["body"]; pb.data.materials.append(skin("p_skin", "skin_young_caucasian_female", .95, .95, (1, .97, .95), False, .42)); m = pb.modifiers.new("ss", "SUBSURF"); m.levels = 0; m.render_levels = 1
wrx = P.rig.data.bones["wrist.R"].head_local; elx = P.rig.data.bones["lowerarm01.R"].head_local; ax = (wrx - elx).normalized()
slv = pb.copy(); slv.data = pb.data.copy(); slv.name = "sleeve"; link(slv); slv.data.materials.clear(); slv.data.materials.append(fabric("knit", "#5a1f27", "#74303a", 260, .95, .5, 1.0))
bm = bmesh.new(); bm.from_mesh(slv.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co - wrx).dot(ax) > -.012], context="VERTS"); bm.normal_update()
if bm.verts.layers.shape: [bm.verts.layers.shape.remove(l) for l in list(bm.verts.layers.shape.values())]
for v in bm.verts: d = -(v.co - wrx).dot(ax); v.co += v.normal * (.0095 + .003 * math.sin(d * 90) * math.exp(-d * 6) + (.002 if d < .05 else 0))
slv.shape_key_clear(); bm.to_mesh(slv.data); bm.free(); m = slv.modifiers.new("so", "SOLIDIFY"); m.thickness = .004
pen = lathe("pen", [(0, -.075), (.0012, -.07), (.004, -.058), (.0048, -.05), (.0048, .06), (.004, .066), (0, .067)], (0, 0, 0), plain("penb", "#0d0d10", .2, 0, coat=1), None); pen.rotation_mode = "QUATERNION"
keyl = light("facekey", "AREA", (0, 0, 0), 1, "#fff0dc", .35)
warm = light("doorspill", "AREA", (-.25, -1.75, 2.25), 13, "#ffb673", .7, aim=(0, .4, 1.4))

# ------------------------------------------------------------------ performance
def env(path):
    w = wave.open(path); d = np.frombuffer(w.readframes(w.getnframes()), {2: "<i2", 4: "<i4"}[w.getsampwidth()])[::w.getnchannels()].astype(float); st = w.getframerate() // FPS; e = np.array([np.sqrt((d[i:i + st] ** 2).mean()) for i in range(0, len(d), st)]); e /= e.max() + 1e-9
    return np.convolve(np.pad(e, 1, mode="edge"), [.25, .5, .25], "valid")
talk = np.zeros(LAST + 40)
for l in lines:
    if l["sp"] == "C": e = env(f"{os.path.dirname(os.path.abspath(DUR))}/audio/{l['id']}.wav"); i = int(round(l["start"] * FPS)); talk[i:i + len(e)] = np.maximum(talk[i:i + len(e)], e[:len(talk) - i])
def wob(t, s, k): return sum(math.sin(t * f * k + s * p) * a for f, p, a in ((1.0, 1.7, .5), (2.3, 4.1, .3), (4.1, 2.9, .2)))

s0, s1 = EV["sign"]; g0 = s1 + .1; g1 = s1 + .75; v0, v1 = EV["shiver"]; c0, c1 = EV["door_close"]; g = EV["grab"]; f0, f1 = EV["force_open"]; t0, t1 = EV["tilt"]; p0, p1 = EV["pan_out"]; b0, b1 = EV["pan_back"]; d0, d1 = EV["door_open"]; h0, h1 = EV["hand_knob"]; END = LAST / FPS; y4 = L["y4"]["start"]; c9 = L["c9"]["start"]
DOOR_A = track([(0, 0.), (d0, 0.), (d1 + .12, 84.), (c0, 84.), (c1, 15.), (g, 15.), (g + .12, 18.), (f0 - .12, 18.), (f0, 22.), (f1, 88.)])
CAMP = track([(0, (-.16, -.95, 1.56)), (d0, (-.16, -.95, 1.56)), (d1, (-.10, -1.22, 1.56)), (s0 - .1, (-.10, -1.2, 1.56)), (s0 + .4, (-.08, -.98, 1.55)), (g1, (-.08, -1.0, 1.55)), (v0 + .4, (-.1, -1.2, 1.56)), (p0, (-.09, -1.02, 1.57)), (b1, (-.09, -1.12, 1.57)), (c0, (-.1, -1.04, 1.57)), (c1, (-.18, -1.12, 1.54)), (f0, (-.18, -1.1, 1.54)), (f1, (-.08, -1.24, 1.52)), (t0, (-.07, -1.04, 1.54)), (END, (-.06, -.90, 1.56))])
CAMR = track([(0, (-11., 13.)), (d0, (-11., 13.)), (d1, (-3.5, 0.)), (s0, (-3.5, 0.)), (s0 + .4, (-8., -3.)), (s1 - .1, (-7.6, -3.)), (g1, (-7., -1.)), (v0 + .4, (-3.5, 0.)), (p0, (-3.5, 0.)), (p1, (-8., 97.)), (b0, (-8., 104.)), (b1, (-3.5, 0.)), (c0, (-3.5, 0.)), (c1, (-4., 9.)), (f0, (-4., 10.)), (f1, (2.5, 3.5)), (t0, (6.2, 2.4)), (END, (9., -1.))])   # pitch, yaw
FOC = track([(0, .9), (d0, .95), (d1, 1.5), (s0, 1.45), (s0 + .4, .88), (s1, .9), (g1, 1.5), (p0, 1.46), (p1, 3.9), (b0, 3.9), (b1, 1.56), (c0, 1.48), (c1, .92), (f0, .92), (f1, 1.0), (t0, .78), (END, .62)])
ROOT = track([(0, (0., .50)), (s0, (0., .50)), (s0 + .4, (0., .44)), (g1 + .3, (0., .50)), (c0, (0., .50)), (g, (-.16, .22)), (f0, (-.16, .20)), (f1, (-.05, -.02)), (END, (-.05, -.10))])
LEAN = track([(0, 2.), (v0, 3.), (v0 + .4, 9.), (v1, 9.), (v1 + .6, 3.), (g, 6.), (f0, 8.), (f1, 13.), (END, 15.)])
ROLL = track([(0, 0.), (v1 + .6, 0.), (v1 + 1.4, 5.), (y4 - .4, 5.), (y4, -9.), (b1 - .1, -9.), (b1 + .5, 0.), (f1, 0.), (c9, 3.), (t0, 6.), (t1, 37.), (END, 41.)])
PEEK = track([(0, 0.), (y4 - .4, 0.), (y4, 22.), (b1 - .15, 22.), (b1 + .15, 0.)])           # looks past you into the house
GRIN = track([(0, .25), (s0, .3), (v0, .1), (v0 + .3, .0), (v1, .2), (y4 - .2, .35), (c0, .45), (f0, .5), (f1, .85), (t0, .85), (t1, 1.0)])
BROW = track([(0, .3), (v0, .8), (v1, .7), (v1 + .8, .2), (y4, .3), (f0, .1), (f1, 0.), (t0, .1), (t1, .9)]); BDN = track([(0, 0.), (f0, 0.), (f1, .7), (t0, .6), (t1, 0.)]); WIDE = track([(0, .15), (y4 - .2, .3), (f1, .9), (END, 1.)])
PK_ = track([(0, (0., -.36, 1.19)), (s0 - .1, (0., -.36, 1.19)), (s0 + .4, (.0, -.47, 1.21)), (g0, (.0, -.47, 1.21)), (g1, (.10, -.98, .88)), (g1 + .3, (.12, -1.3, .5))])  # relative to root at start
# courier wrists, world space: right hand (screen left) / left hand
sg = 1
def hands(t, rx, ry):
    p = Vector(PK_(t)) + Vector((0, .50, 0)); k = track([(0, 0.), (g0 + .25, 0.), (g1 + .25, 1.)])(t)      # k: released
    hold = lambda s: (p + Vector((s * (PW / 2 + .017), .155, -.045)), Vector((-s * .06, -1, -.06)), Vector((-s, 0, .12)), 12., Vector((s * .75, .5, -1)))
    z = 1.0
    hang = lambda s: (Vector((rx + s * (.275 if s < 0 else .33), ry - (.05 if s < 0 else .14), 1.06)), Vector((s * .02, -.10, -1)), Vector((-s, -.1, 0)), 24., Vector((s * .35, 1, 0)))
    hug = lambda s: (Vector((rx - s * .085, ry - (.255 if s > 0 else .20) , 1.30 if s > 0 else 1.22)), Vector((-s * .95, .22, .32)), Vector((s * .15, 1, 0)), 22., Vector((s * .8, -.3, -1)))
    jamb = lambda s: (Vector((-.415, .115, 1.44)), Vector((-.42, -1, .12)), Vector((-1, .28, 0)), 46., Vector((-.5, .4, -1)))
    da = math.radians(DOOR_A(t)); ex, ey = .447 - W_ * math.cos(da), -.03 - W_ * math.sin(da); nx, ny = -math.sin(da), math.cos(da)
    dirx, diry = -math.cos(da), -math.sin(da)
    edge = lambda s: (Vector((ex + nx * .085 + dirx * .028, ey + ny * .085 + diry * .028, 1.44)), Vector((-nx * .98 + dirx * .05, -ny * .98 + diry * .05, .16)), Vector((-dirx, -diry, 0)), 84., Vector((-.4, .5, -1)))
    push = lambda s: (Vector((.447 - .40 * math.cos(da) - nx * -.10, -.03 - .40 * math.sin(da) + ny * .10, 1.36)), Vector((-nx * .2 + .1, -ny * .5, .85)), Vector((-nx, -ny, 0)), 8., Vector((.7, .3, -1)))
    def bl(a, b, u):
        u = max(0, min(1, u)); u = smooth(u)
        return tuple(x.lerp(y, u) if isinstance(x, Vector) else x + (y - x) * u for x, y in zip(a, b))
    seg = lambda a, b: (t - a) / (b - a); out = {}
    for s, nme in ((-1, "R"), (1, "L")):
        q = hold(s); q = bl(q, hang(s), seg(g0 + .03, g0 + .6)); q = bl(q, hug(s), seg(v0 - .05, v0 + .4)); q = bl(q, hang(s), seg(v1 - .05, v1 + .65))
        if s < 0: q = bl(q, edge(s), seg(g - .22, g)); q = bl(q, jamb(s), seg(f0 + .02, f1 + .05))
        else: q = bl(q, push(s), seg(f0 - .1, f0 + .02)); q = bl(q, hang(s), seg(f1 + .5, f1 + 1.3))
        if v0 + .3 < t < v1: q = (q[0] + Vector((.004 * math.sin(t * 71 + s), 0, .003 * math.sin(t * 63))),) + q[1:]
        out[nme] = q
    return out, p

cp, pp = Poser(C.rig), Poser(P.rig); C.rig.rotation_mode = "XYZ"; P.rig.rotation_mode = "QUATERNION"
hb = C.rig.data.bones["head"].head_local; eyemid = (EYE[0] + EYE[1]) / 2; shP = P.rig.data.bones["upperarm01.R"].head_local.copy()
OFFH = ((.24, -.62, -.30), (0, .3, -1), (0, -1, 0), 30.)
def povhand(t, M, clipM):
    """camera-space (x right, y up, -z fwd) wrist, hand dir, palm normal, curl; world targets converted via M^-1"""
    Mi = M.inverted(); R = Mi.to_3x3(); da = math.radians(DOOR_A(t))
    kx, ky = .447 - (W_ - .065) * math.cos(da), -.03 - (W_ - .065) * math.sin(da); fx_, fy_ = math.sin(da) * -1, -math.cos(da) * 1
    # inside face normal of the door
    nrm = Vector((math.sin(da) * 1, -math.cos(da), 0)); al = Vector((-math.cos(da), -math.sin(da), 0)); kn = Vector((kx, ky, 1.02)) + nrm * .07
    knob = (Mi @ (kn + nrm * .105 + Vector((0, 0, -.03)) - al * .0), R @ (-nrm + al * .05 + Vector((0, 0, .22))), R @ (Vector((0, 0, -1)) * .5 + al * -.55), 52.)
    u = max(0, min(1, (t - s0 - .5) / max(.2, s1 - s0 - .8))); sx = -.012 + .1 * u; nib = Vector((sx, -.109 + (.011 * math.sin(u * 31) if 0 < u < 1 else 0), .004))
    sn = (Mi @ (clipM @ (nib + Vector((.055, -.115, .062)))), R @ (clipM.to_3x3() @ Vector((-.42, .9, -.22))), R @ (clipM.to_3x3() @ Vector((-.62, -.12, -.78))), 44.)
    pkw = pkg_loc(t); take = (Mi @ (pkw + Vector((.13, -.21, -.10))), R @ Vector((-.35, 1, .05)), R @ Vector((-.25, 0, 1)), 16.)
    dn = Vector((.447 - .60 * math.cos(da), -.03 - .60 * math.sin(da), 1.28)) + nrm * .035; doorp = (Mi @ (dn + nrm * .055 + Vector((0, 0, -.135)) - al * .02), R @ (Vector((0, 0, 1)) + al * .15 - nrm * .1), R @ (-nrm), 7.)
    off = tuple(Vector(x) if isinstance(x, tuple) else x for x in OFFH)
    def bl(a, b, a0, a1):
        u = max(0, min(1, (t - a0) / (a1 - a0))); u = smooth(u); return tuple(x.lerp(y, u) if isinstance(x, Vector) else x + (y - x) * u for x, y in zip(a, b))
    q = bl(off, knob, 0, h1 - .05); q = bl(q, off, d0 + .3, d1 + .1); q = bl(q, sn, s0, s0 + .45); q = bl(q, take, s1 - .1, g0 + .22); q = bl(q, off, g1, g1 + .4); q = bl(q, doorp, c0 - .22, c0 + .05); q = bl(q, off, f1 - .1, f1 + .2)
    return q, nib
def pkg_loc(t): return Vector(PK_(t)) + Vector((0, .50, 0))

SHO = track([(0, (.14, -.40, -.45)), (d0, (.14, -.40, -.45)), (d1, (.20, -.36, -.2)), (s0, (.22, -.36, -.2)), (s0 + .4, (.26, -.38, -.46)), (g1, (.26, -.44, -.34)), (g1 + .5, (.2, -.3, 0.)), (c0 - .3, (.2, -.4, -.3)), (c1, (.24, -.36, -.42)), (f0, (.24, -.36, -.42)), (f1 + .2, (.24, -.4, -.1))])
MISS = []
frames = ONLY or range(0, LAST + 1)
FLK = {}; r_ = random.Random(3)
for f in range(LAST + 1):
    t = f / FPS; k = 1 + .03 * math.sin(t * 31)
    if g <= t < g + .5 or f1 + .1 < t < f1 + .45 or t0 - .1 < t < t0 + .25: k = r_.choice((.12, .9, .35, 1.0, .2))
    FLK[f] = k
for f in frames:
    t = f / FPS; K = dict(frame=f)
    # camera
    sh = math.exp(-max(0, t - g) * 5) * (t >= g) + math.exp(-max(0, t - f0) * 4) * (t >= f0) * 1.6
    c = Vector(CAMP(t)); c += Vector((.005 * wob(t, 1, 1.3), .004 * wob(t, 2, 1.1), .006 * wob(t, 3, 1.5))); pi_, ya = CAMR(t); pi_ += .35 * wob(t, 4, 1.2) + sh * 1.6 * math.sin(t * 60); ya += .45 * wob(t, 5, 1.0) + sh * 1.2 * math.sin(t * 47)
    q = (Matrix.Rotation(math.radians(ya), 3, "Z") @ Matrix.Rotation(math.radians(90 + pi_), 3, "X") @ Matrix.Rotation(math.radians(.5 * wob(t, 6, .9)), 3, "Z")).to_quaternion()
    cam.location = c; cam.rotation_quaternion = q; cam.keyframe_insert("location", **K); cam.keyframe_insert("rotation_quaternion", **K); cd.dof.focus_distance = FOC(t); cd.dof.keyframe_insert("focus_distance", **K)
    M = Matrix.LocRotScale(c, q, None)
    hinge.rotation_euler.z = math.radians(DOOR_A(t)); hinge.keyframe_insert("rotation_euler", index=2, **K)
    porch.data.energy = 62 * FLK[f]; porch.data.keyframe_insert("energy", **K)
    s_ = PG.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; s_.default_value = 28 * FLK[f]; s_.keyframe_insert("default_value", **K)
    for k, r in enumerate(rains): r.location.z = -((t * FALL / 2) % 7) + 7 * k - .6; r.keyframe_insert("location", index=2, **K)
    # courier
    rx, ry = ROOT(t); rx += .004 * wob(t, 7, .7); C.rig.location = (rx, ry, -zmin); C.rig.keyframe_insert("location", **K); H, pk = hands(t, rx, ry)
    cp.begin(); ln = LEAN(t); shv = 1.6 * math.sin(t * 66) if v0 + .3 < t < v1 else 0; br = .5 * math.sin(t * 1.6)
    for b, w in (("spine05", .1), ("spine04", .2), ("spine03", .25), ("spine02", .25), ("spine01", .2)): cp.euler(b, x=ln * w + (br * .5 if b == "spine02" else 0), z=shv * w)
    up = max(0, min(1, (t - f0) / .3)); cp.euler("clavicle.R", y=6 * up); cp.euler("clavicle.L", y=-6 * up)
    for s, q in (("L", 1), ("R", -1)): cp.euler("upperleg01." + s, x=-ln * .1, y=q * 7.5)
    org = C.rig.location
    for s in "LR": w, hd, pn, cu, po = H[s]; cp.arm(s, w - org, po, hd, pn, [cu * x for x in (.9, 1, 1.08, 1.15)], 2.5); MISS.append((round(cp.miss, 3), f, s))
    # head: always aims at the lens (or past it), neck craning with the lean
    for b, x in (("neck01", 5), ("neck02", 4), ("neck03", 2)): cp.euler(b, x=x + ln * .35)
    e_w = cp.head("head") + cp.g("neck03") @ (eyemid - hb); d = (c - org) - e_w; yaw = math.atan2(d.x, -d.y) + math.radians(PEEK(t)); pit = -math.atan2(d.z, math.hypot(d.x, d.y)); tk = float(talk[f])
    yaw += math.radians(1.2 * wob(t, 8, .6)); pit += math.radians(1.0 * wob(t, 9, .7) + 2.6 * tk - 1)
    Hm = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pit * .92 + math.radians(4), 3, "X") @ Matrix.Rotation(math.radians(ROLL(t) + 1.5 * wob(t, 10, .5)), 3, "Y"); cp.set_global("head", Hm)
    for s in "LR":
        ep = cp.head("eye." + s); dd = (c - org) - ep; y_ = math.atan2(dd.x, -dd.y) + math.radians(PEEK(t) * 1.25); p_ = -math.atan2(dd.z, math.hypot(dd.x, dd.y)); cp.set_global("eye." + s, Matrix.Rotation(y_, 3, "Z") @ Matrix.Rotation(p_, 3, "X"))
    cp.key(f)
    C.expr("grin", GRIN(t) * (1 - .25 * tk), f); C.expr("open", min(1, tk * 1.0), f); C.expr("browup", BROW(t), f); C.expr("browdown", BDN(t), f); C.expr("wide", WIDE(t), f)
    hw = org + e_w; keyl.location = hw + Vector((-.30, -.62, .30)) if t < f0 else hw + Vector((-.36, -.42, -.34)); keyl.rotation_euler = (hw - keyl.location).to_track_quat("-Z", "Y").to_euler(); keyl.data.energy = track([(0, 1.6), (c0, 1.6), (f0, .6), (f1, 1.5)])(t)
    for x in ("location", "rotation_euler"): keyl.keyframe_insert(x, **K)
    keyl.data.keyframe_insert("energy", **K)
    # props
    pkg.location = pk; pkg.rotation_euler = (math.radians(4 + 14 * smooth(max(0, min(1, (t - g0) / .65)))), 0, 0); pkg.keyframe_insert("location", **K); pkg.keyframe_insert("rotation_euler", **K)
    PM = Matrix.LocRotScale(pkg.location, pkg.rotation_euler, None); CM = PM @ Matrix.LocRotScale(clip.location, clip.rotation_euler, None)
    # POV arm: rig hangs off the camera so the shoulder is just below-right of the lens
    sP = M @ Vector(SHO(t)); yR = Matrix.Rotation(math.radians(ya + 180), 3, "Z"); P.rig.rotation_quaternion = yR.to_quaternion(); P.rig.location = sP - yR @ shP; P.rig.keyframe_insert("location", **K); P.rig.keyframe_insert("rotation_quaternion", **K)
    (w, hd, pn, cu), nib = povhand(t, M, CM); W = lambda v: yR.transposed() @ v; R3 = M.to_3x3(); pp.begin()
    tgt = W(M @ w - P.rig.location); pp.arm("R", tgt, W(R3 @ Vector((.6, -1, .3))), W(R3 @ hd), W(R3 @ pn), [cu * .75, cu, cu * 1.1, cu * 1.15] if s0 < t < s1 else cu, 1.5, 34 if s0 < t < s1 else 18); pp.key(f); MISS.append((round(pp.miss, 3), f, 'pov'))
    vis_ = s0 + .02 < t < g0 + .1; 
    # pen: nib on the paper, barrel resting through the web of the hand
    nw = CM @ nib; hw_ = P.rig.location + yR @ pp.head("finger2-1.R"); ax_ = (hw_ + Vector((0, 0, .012)) - nw).normalized(); lift = 0 if s0 + .45 < t < s1 - .1 else 1
    base_ = nw if not lift else hw_ - ax_ * .085; pen.location = base_ + ax_ * .075; pen.rotation_quaternion = ax_.to_track_quat("Z", "Y"); pen.keyframe_insert("location", **K); pen.keyframe_insert("rotation_quaternion", **K)
    pen.hide_render = not vis_; pen.keyframe_insert("hide_render", **K)
    u = max(0, min(1, (t - s0 - .5) / max(.2, s1 - s0 - .8))); sig.data.bevel_factor_end = u; sig.data.keyframe_insert("bevel_factor_end", **K); sig.hide_render = u <= 0; sig.keyframe_insert("hide_render", **K)
    for o in list(pkg.children_recursive): 
        if o is not sig: o.hide_render = t > g1 + .3; o.keyframe_insert("hide_render", **K)

# ------------------------------------------------------------------ render settings
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*hexc("#1b2a38"), 1); w.node_tree.nodes["Background"].inputs[1].default_value = .22
sc.render.engine = "CYCLES"; cy_ = sc.cycles; cy_.device = "CPU"; cy_.samples = int(os.environ.get("SPP", 20)); cy_.use_adaptive_sampling = True; cy_.adaptive_threshold = .03; cy_.use_denoising = True; cy_.denoiser = "OPENIMAGEDENOISE"; cy_.denoising_input_passes = "RGB_ALBEDO_NORMAL"
cy_.max_bounces = 3; cy_.diffuse_bounces = 1; cy_.glossy_bounces = 2; cy_.transparent_max_bounces = 6; cy_.sample_clamp_indirect = 3; cy_.caustics_reflective = cy_.caustics_refractive = False; cy_.use_animated_seed = True; cy_.use_light_tree = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .4; sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = 720, 1280; sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .6
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT)); print("SAVED", OUT, LAST)

for k in ("L", "R", "pov"):
    q = [(m, f) for m, f, z in MISS if z == k and m > .01]; runs = []
    for m, f in q:
        if runs and f - runs[-1][1] <= 1: runs[-1][1] = f; runs[-1][2] = max(runs[-1][2], m)
        else: runs.append([f, f, m])
    print("REACH", k, runs)
