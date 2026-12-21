"""Realistic human builder for headless Blender, from CC0 MakeHuman data.
ASSETS (env) must hold the unpacked npm `ara3d-data` and PyPI `anny` packages (see fetch_assets.sh).
MakeHuman space is decimetres, y-up, facing +z -> Blender metres, z-up, facing -y.
"""
import bpy, gzip, json, os, struct, glob
import numpy as np
from mathutils import Vector

A = os.environ["ASSETS"]
PK = f"{A}/npm_ara3d-data/package/assets"
TX = f"{PK}/textures"
TG = f"{A}/anny/anny/data/mpfb2/targets"
DT = dict(Uint32Array="<u4", Float32Array="<f4", Uint8Array="u1", Uint16Array="<u2", Int16Array="<i2")


def pack(path):
    b = gzip.open(path).read()
    n = struct.unpack("<I", b[4:8])[0]
    h = json.loads(b[8:8 + n]); o0 = 8 + n
    return h["meta"], {a["name"]: np.frombuffer(b, DT[a["type"]], a["length"], o0 + a["offset"]) for a in h["arrays"]}


BM, BA = pack(f"{PK}/base.pack")
BASE = BA["positions"].reshape(-1, 3).astype(np.float64)
NV = len(BASE)
_tc = {}


def target(name):
    if name not in _tc:
        d = np.zeros((NV, 3))
        with gzip.open(f"{TG}/{name}.target.gz", "rt") as f:
            for ln in f:
                p = ln.split()
                if len(p) == 4 and p[0][0] != "#":
                    d[int(p[0])] = [float(x) for x in p[1:]]
        _tc[name] = d
    return _tc[name]


def morph(tw):
    v = BASE.copy()
    for k, w in tw.items():
        if w: v += target(k) * w
    return v


def fit(meta, a, v):
    r = a["refs"].reshape(-1, 3); w = a["weights"].reshape(-1, 3).astype(float); o = a["offsets"].reshape(-1, 3).astype(float)
    s = np.array([abs(v[i][k] - v[j][k]) / d for k, (i, j, d) in enumerate(meta["scale"])])
    return (v[r] * w[..., None]).sum(1) + o * s


def conv(p):
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1) * 0.1


def mk_mesh(name, co, sizes, fv, fuv, uvs, keep_face=None):
    sizes = np.asarray(sizes).astype(int)
    starts = np.arange(len(sizes)) * 4 if len(fv) == 4 * len(sizes) else np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(int)
    faces, luv = [], []
    for i, (s, n) in enumerate(zip(starts, sizes)):
        if keep_face is not None and not keep_face[i]: continue
        f = list(fv[s:s + n]); u = list(fuv[s:s + n])
        if n == 4 and f[3] == f[0]: f, u = f[:3], u[:3]
        if len(set(f)) < 3: continue
        faces.append([int(x) for x in f]); luv += [int(x) for x in u]
    used = np.unique(np.concatenate([np.array(f) for f in faces]))
    rm = -np.ones(len(co), int); rm[used] = np.arange(len(used))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c) for c in co[used]], [], [[int(rm[x]) for x in f] for f in faces])
    ul = me.uv_layers.new(name="UVMap")
    ul.data.foreach_set("uv", uvs.reshape(-1, 2)[np.array(luv)].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o, used


def vert_weights():
    off, b, w = BA["wOff"], BA["wBone"], BA["wVal"]
    names = [x["name"] for x in BM["bones"]]
    return [[(names[b[k]], float(w[k])) for k in range(off[i], off[i + 1])] for i in range(NV)]


VW = vert_weights()


def set_weights(o, wl):
    vg = {}
    for i, l in enumerate(wl):
        t = sum(w for _, w in l) or 1
        for n, w in l:
            if n not in vg: vg[n] = o.vertex_groups.new(name=n)
            vg[n].add([i], w / t, "REPLACE")


class Human:
    """shape: neutral target weights. exprs: {key: extra target weights} -> shape keys on every part."""

    def __init__(self, name, shape, exprs, parts, body_keep=None):
        self.name = name; self.v = morph(shape); self.parts = {}; self.co = {}
        ex = {k: morph({**shape, **{t: shape.get(t, 0) + w for t, w in e.items()}}) for k, e in exprs.items()}
        # armature
        ad = bpy.data.armatures.new(name + "_rig"); self.rig = rig = bpy.data.objects.new(name + "_rig", ad)
        bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        jt = lambda k: Vector(conv(self.v[BM["joints"][k]].mean(0)[None])[0])
        for b in BM["bones"]:
            e = ad.edit_bones.new(b["name"]); e.head = jt(b["head"]); e.tail = jt(b["tail"])
            if (e.tail - e.head).length < 1e-4: e.tail = e.head + Vector((0, 0, .01))
        for b in BM["bones"]:
            if b.get("parent"): ad.edit_bones[b["name"]].parent = ad.edit_bones[b["parent"]]
        bpy.ops.object.mode_set(mode="OBJECT")
        # body, minus helpers and whatever the clothes hide
        packs = {p: pack(f"{PK}/proxies/{p}.pack") for p in parts}
        hide = np.zeros(NV, bool)
        for m, a in packs.values(): hide[a["deleteVerts"]] = True
        fv = BA["faceVerts"].reshape(-1, 4)
        keep = (fv < 13380).all(1) & ~hide[fv].all(1)
        if body_keep is not None: keep &= body_keep(conv(self.v))[fv].all(1)
        o, used = mk_mesh(name + "_body", conv(self.v), np.full(len(fv), 4), BA["faceVerts"], BA["faceUVs"], BA["uvs"], keep)
        self._finish("body", o, used, [VW[i] for i in used], {k: conv(e)[used] for k, e in ex.items()})
        for p, (m, a) in packs.items():
            o, used = mk_mesh(f"{name}_{p}", conv(fit(m, a, self.v)), a["faceSizes"], a["faceVerts"], a["faceUVs"], a["uvs"])
            r = a["refs"].reshape(-1, 3); w = a["weights"].reshape(-1, 3); wl = []
            for i in used:
                acc = {}
                for ri, wi in zip(r[i], w[i]):
                    for n, x in VW[ri]: acc[n] = acc.get(n, 0) + max(0, x * wi)
                wl.append(sorted(acc.items(), key=lambda t: -t[1])[:6] or [("head", 1)])
            self._finish(p, o, used, wl, {k: conv(fit(m, a, e))[used] for k, e in ex.items()})

    def _finish(self, key, o, used, wl, exs):
        set_weights(o, wl)
        o.shape_key_add(name="Basis")
        for k, c in exs.items():
            base = np.empty(len(used) * 3, np.float32); o.data.vertices.foreach_get("co", base)
            if np.abs(c.ravel() - base).max() > 2e-5:
                sk = o.shape_key_add(name=k); sk.data.foreach_set("co", c.astype(np.float32).ravel())
        o.parent = self.rig
        md = o.modifiers.new("arm", "ARMATURE"); md.object = self.rig; md.use_deform_preserve_volume = True
        self.parts[key] = o

    def expr(self, k, val, frame=None):
        for o in self.parts.values():
            ks = o.data.shape_keys
            if ks and k in ks.key_blocks:
                ks.key_blocks[k].value = val
                if frame is not None: ks.key_blocks[k].keyframe_insert("value", frame=frame)


def img(fn, data=False):
    f = [x for x in glob.glob(f"{TX}/{fn}.*")][0]
    i = bpy.data.images.load(f, check_existing=True)
    if data: i.colorspace_settings.name = "Non-Color"
    return i
