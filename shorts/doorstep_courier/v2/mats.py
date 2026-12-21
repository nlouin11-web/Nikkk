"""Procedural + photo-texture materials (Cycles)."""
import bpy
from human import img


def hexc(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c)


class N:
    """tiny node-graph helper"""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.b = s.t.nodes["Principled BSDF"]
    def n(s, ty, inp=None, **kw):
        x = s.t.nodes.new("ShaderNode" + ty)
        for k, v in kw.items(): setattr(x, k, v)
        for k, v in (inp or {}).items(): s.put(x.inputs[k], v)
        return x
    def put(s, sock, v):
        if hasattr(v, "outputs"): v = v.outputs[0]
        if hasattr(v, "is_output"): s.t.links.new(v, sock)
        else: sock.default_value = v
    def set(s, **kw):
        nm = dict(color="Base Color", rough="Roughness", metal="Metallic", spec="Specular IOR Level", sss="Subsurface Weight", sssr="Subsurface Radius",
                  ssss="Subsurface Scale", sheen="Sheen Weight", sheenr="Sheen Roughness", coat="Coat Weight", coatr="Coat Roughness", emit="Emission Color", estr="Emission Strength", alpha="Alpha", normal="Normal", trans="Transmission Weight")
        for k, v in kw.items(): s.put(s.b.inputs[nm[k]], (*v, 1) if k in ("color", "emit") and isinstance(v, tuple) and len(v) == 3 else v)
        return s
    def coord(s, scale=(1, 1, 1), kind="Object"):
        return s.n("Mapping", {"Vector": s.n("TexCoord").outputs[kind], "Scale": scale}).outputs[0]
    def noise(s, scale, detail=4, vec=None, rough=.55, dist=0):
        i = {"Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}
        i["Vector"] = vec if vec is not None else s.coord()
        return s.n("TexNoise", i).outputs[0]
    def ramp(s, fac, stops):
        r = s.n("ValToRGB", {"Fac": fac}); e = r.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for el, (p, c) in zip(e, stops): el.position = p; el.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        return r.outputs[0]
    def bump(s, h, strength=.3, dist=.002, normal=None):
        i = {"Height": h, "Strength": strength, "Distance": dist}
        if normal is not None: i["Normal"] = normal
        return s.n("Bump", i).outputs[0]
    def math(s, op, a, b): x = s.n("Math", {0: a, 1: b}, operation=op); return x.outputs[0]
    def mix(s, f, a, b, mode="MIX"):
        x = s.n("Mix", data_type="RGBA", blend_type=mode); s.put(x.inputs[0], f)
        s.put(x.inputs[6], (*a, 1) if isinstance(a, tuple) and len(a) == 3 else a); s.put(x.inputs[7], (*b, 1) if isinstance(b, tuple) and len(b) == 3 else b)
        return x.outputs[2]
    def tex(s, image, vec=None):
        t = s.n("TexImage"); t.image = image
        if vec is not None: s.put(t.inputs[0], vec)
        return t


def plain(name, col, rough=.5, metal=0, **kw): return N(name).set(color=hexc(col), rough=rough, metal=metal, **kw).m


def worn(name, col, col2, rough=(.4, .7), scale=6, bump=.15, metal=0, fine=120):
    n = N(name); a = n.noise(scale, 6)
    return n.set(color=n.ramp(a, [(.3, hexc(col)), (.7, hexc(col2))]), rough=n.ramp(n.noise(scale * 2.3, 5), [(.3, rough[0]), (.7, rough[1])]),
                 metal=metal, normal=n.bump(n.noise(fine, 3), bump, .001)).m


def wood(name, dark, light, rough=.38, axis="Z", coat=.25, scale=1.0):
    n = N(name); s = {"Z": (14, 14, .9), "X": (.9, 14, 14), "Y": (14, .9, 14)}[axis]
    v = n.coord(tuple(x * scale for x in s)); g = n.noise(1.6, 8, v, .62, 1.2); f = n.noise(9, 4, v, .6, .3)
    h = n.math("ADD", n.math("MULTIPLY", g, .7), n.math("MULTIPLY", f, .3))
    return n.set(color=n.ramp(h, [(.32, hexc(dark)), (.5, tuple((a + b) / 2 * .8 for a, b in zip(hexc(dark), hexc(light)))), (.68, hexc(light))]),
                 rough=n.ramp(f, [(.3, rough - .08), (.7, rough + .14)]), coat=coat, coatr=.25, normal=n.bump(h, .35, .0015)).m


def fabric(name, col, col2=None, scale=900, rough=.9, sheen=.35, bump=.5):
    n = N(name); v = n.coord()
    w1 = n.n("TexWave", {"Vector": v, "Scale": scale / 6.28, "Distortion": 1.5}, bands_direction="X").outputs[1]
    w2 = n.n("TexWave", {"Vector": v, "Scale": scale / 6.28, "Distortion": 1.5}, bands_direction="Z").outputs[1]
    h = n.math("MULTIPLY", w1, w2)
    return n.set(color=n.mix(n.noise(7, 5), hexc(col), hexc(col2 or col)), rough=rough, sheen=sheen, normal=n.bump(h, bump, .0008)).m


def emit(name, col, strength): return N(name).set(color=(0., 0., 0.), emit=hexc(col), estr=strength).m


def phototex(name, fn, rough=.5, normal=None, alpha=False, image=None, **kw):
    n = N(name); t = n.tex(image or img(fn)); n.set(color=t.outputs[0], rough=rough, **kw)
    if alpha: n.set(alpha=t.outputs[1])
    if normal: n.set(normal=n.n("NormalMap", {"Color": n.tex(img(normal, True)).outputs[0], "Strength": 1.0}).outputs[0])
    return n.m


def skin(name, fn, sat=1.0, val=1.0, tint=(1, 1, 1), sockets=False, rough=.48):
    n = N(name); t = n.tex(img(fn))
    c = n.n("HueSaturation", {"Saturation": sat, "Value": val, "Color": t.outputs[0]}).outputs[0]
    c = n.mix(1.0, c, tint, "MULTIPLY")
    c = n.mix(.35, c, n.ramp(n.noise(38, 5), [(.35, (.62, .5, .5)), (.65, (1., 1., 1.))]), "MULTIPLY")   # blotches
    if sockets:
        a = n.n("Attribute", attribute_name="sock").outputs[2]
        c = n.mix(a, c, n.mix(1.0, c, (.10, .055, .06), "MULTIPLY"))
    lum = n.n("RGBToBW", {"Color": t.outputs[0]}).outputs[0]
    v = n.coord(); pores = n.n("TexVoronoi", {"Vector": v, "Scale": 620}).outputs[0]
    b = n.bump(pores, .16, .0006, n.bump(lum, .55, .004))
    return n.set(color=c, rough=n.ramp(n.noise(60, 4), [(.3, rough - .1), (.7, rough + .1)]), sss=.22, sssr=(1., .28, .16), ssss=.006, spec=.45, normal=b).m
