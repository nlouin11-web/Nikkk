"""Pose helpers: world-space FK/IK for a Human rig, evaluated and keyed per frame."""
import math
from mathutils import Vector, Matrix, Quaternion


def smooth(x): return x * x * (3 - 2 * x)


def track(keys):
    """[(t, value), ...] -> f(t), eased between keys. value: float or tuple."""
    keys = sorted(keys, key=lambda k: k[0])
    def f(t):
        if t <= keys[0][0]: return keys[0][1]
        for (a, va), (b, vb) in zip(keys, keys[1:]):
            if t < b:
                u = smooth((t - a) / (b - a)) if b > a else 1
                return tuple(x + (y - x) * u for x, y in zip(va, vb)) if isinstance(va, tuple) else va + (vb - va) * u
        return keys[-1][1]
    return f


def frame(a, b):
    """orthonormal matrix with x=a, z ~ perpendicular to a and b"""
    a = Vector(a).normalized(); n = a.cross(Vector(b))
    n = n.normalized() if n.length > 1e-6 else a.orthogonal().normalized()
    return Matrix((a, n.cross(a), n)).transposed()


class Poser:
    def __init__(self, rig):
        self.rig = rig; self.B = rig.data.bones; self.G = {}; self.D = {}
        self.rest = {b.name: b.matrix_local.to_3x3() for b in self.B}
        self.order = [b.name for b in self.B]
        for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"

    def begin(self): self.D = {}; self.G = {}; self.P = {}

    def g(self, n):
        """global delta rotation of bone n (rest axes)"""
        if n in self.G: return self.G[n]
        p = self.B[n].parent
        r = (self.g(p.name) if p else Matrix.Identity(3)) @ self.D.get(n, Matrix.Identity(3))
        self.G[n] = r; return r

    def head(self, n):
        """posed head position in armature space"""
        if n in self.P: return self.P[n]
        b = self.B[n]; p = b.parent
        r = b.head_local.copy() if not p else self.head(p.name) + self.g(p.name) @ (b.head_local - p.head_local)
        self.P[n] = r; return r

    def rot(self, n, m): self.D[n] = m; self.G.pop(n, None)

    def set_global(self, n, m):
        p = self.B[n].parent
        self.D[n] = (self.g(p.name).transposed() if p else Matrix.Identity(3)) @ m; self.G.pop(n, None)

    def euler(self, n, x=0, y=0, z=0):
        r = math.radians
        self.rot(n, Matrix.Rotation(r(z), 3, "Z") @ Matrix.Rotation(r(y), 3, "Y") @ Matrix.Rotation(r(x), 3, "X"))

    def arm(self, s, wrist, pole, hdir, palm, curl, spread=0.0, thumb=20):
        """s: 'L'/'R'. wrist target, pole (elbow direction), hand direction, palm normal in armature space."""
        ua, la, la2, wr = f"upperarm01.{s}", f"lowerarm01.{s}", f"lowerarm02.{s}", f"wrist.{s}"
        H = lambda n: self.B[n].head_local
        u0, l0 = H(la) - H(ua), H(wr) - H(la)
        S = self.head(ua); T = Vector(wrist) - S; L1, L2 = u0.length, l0.length
        self.miss = max(0, T.length - (L1 + L2))
        d = min(max(T.length, abs(L1 - L2) + 1e-3), (L1 + L2) * 0.997); T.normalize()
        ca = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d); a = math.acos(max(-1, min(1, ca)))
        pd = Vector(pole); pd = (pd - T * pd.dot(T)).normalized()
        e = T * math.cos(a) * L1 + pd * math.sin(a) * L1; f = T * d - e
        self.set_global(ua, frame(e, f) @ frame(u0, l0).transposed())
        self.set_global(la, frame(f, e) @ frame(l0, u0).transposed())
        # hand frame
        mid, idx, pk = H(f"finger3-1.{s}"), H(f"finger2-1.{s}"), H(f"finger5-1.{s}")
        h0 = mid - H(wr); lat0 = idx - pk; p0 = h0.cross(lat0) * (1 if s == "L" else -1)   # rest palm normal
        if not hasattr(self, "_pc"): self._pc = {}
        h1 = Vector(hdir).normalized(); p1 = Vector(palm)
        Gh = frame(h1, p1) @ frame(h0, p0).transposed()
        # half of the wrist twist goes to the forearm so the skin does not candy-wrap
        rel = (self.g(la).transposed() @ Gh).to_quaternion(); ax = l0.normalized()
        tw = Quaternion((rel.w, *(ax * Vector((rel.x, rel.y, rel.z)).dot(ax))))
        if tw.magnitude > 1e-6:
            tw.normalize()
            if tw.w < 0: tw.negate()
            self.rot(la2, Quaternion().slerp(tw, 0.55).to_matrix())
        self.set_global(wr, Gh)
        latn = h0.cross(p0).normalized()      # rotating about this curls toward the palm
        for fi in range(2, 6):
            c = curl[fi - 2] if isinstance(curl, (list, tuple)) else curl
            for j, k in ((1, .9), (2, 1.1), (3, .7)):
                m = Matrix.Rotation(math.radians(c * k), 3, latn)
                if j == 1 and spread: m = Matrix.Rotation(math.radians(spread * (3.5 - fi)), 3, p0.normalized()) @ m
                self.rot(f"finger{fi}-{j}.{s}", m)
        for j, k in ((2, .6), (3, .8)): self.rot(f"finger1-{j}.{s}", Matrix.Rotation(math.radians(thumb * k), 3, latn))

    def key(self, f):
        for n, D in self.D.items():
            R = self.rest[n]; q = (R.transposed() @ D @ R).to_quaternion(); pb = self.rig.pose.bones[n]
            if pb.rotation_quaternion.dot(q) < 0: q.negate()
            pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=f)
