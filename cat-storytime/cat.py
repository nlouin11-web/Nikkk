"""Procedural pixel cat: every pose is built from shaded, outlined parts in local units."""
import math
import numpy as np
from PIL import Image, ImageDraw
W, H = 360, 640
OUT = (58, 28, 30)
ORG, ORG_S, ORG_H, STR = (238, 148, 62), (204, 108, 46), (255, 188, 104), (190, 90, 38)
CRM, CRM_S = (255, 234, 206), (232, 198, 168)
PNK, EYE, EYE_D = (240, 142, 146), (176, 222, 92), (112, 168, 60)

def ell(cx, cy, rx, ry, rot=0, n=30):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + rx * math.cos(a) * c - ry * math.sin(a) * s, cy + rx * math.cos(a) * s + ry * math.sin(a) * c)
            for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]

def bez(p0, p1, p2, n=10):
    return [((1-u)**2*p0[0]+2*u*(1-u)*p1[0]+u*u*p2[0], (1-u)**2*p0[1]+2*u*(1-u)*p1[1]+u*u*p2[1]) for u in np.linspace(0, 1, n)]

TINT = [1.0, 1.0, 1.0]
def tn(c): return tuple(int(min(255, v * t)) for v, t in zip(c, TINT)) if c else c

class Pen:
    """Transforms local units -> pixels and paints outlined, cel-shaded parts."""
    def __init__(s, img, x, y, sc=1.0, rot=0.0, sx=1.0, sy=1.0, flip=False):
        s.img, s.x, s.y, s.sc, s.rot, s.sx, s.sy, s.f = img, x, y, sc, rot, sx, sy, -1 if flip else 1
    def T(s, p):
        x, y = p[0] * s.sc * s.sx * s.f, p[1] * s.sc * s.sy
        c, k = math.cos(s.rot), math.sin(s.rot)
        return (s.x + x * c - y * k, s.y + x * k + y * c)
    def sub(s, x, y, rot=0, sc=1.0):
        X, Y = s.T((x, y)); return Pen(s.img, X, Y, s.sc * sc, s.rot + rot * s.f, s.sx, s.sy, s.f < 0)
    def _mask(s, polys, circles=()):
        P = [[s.T(p) for p in q] for q in polys]; C = [(*s.T((x, y)), r * s.sc) for x, y, r in circles]
        xs = [p[0] for q in P for p in q] + [c[0] + d for c in C for d in (-c[2], c[2])]
        ys = [p[1] for q in P for p in q] + [c[1] + d for c in C for d in (-c[2], c[2])]
        x0, y0, x1, y1 = int(max(-4, min(xs) - 4)), int(max(-4, min(ys) - 4)), int(min(W + 4, max(xs) + 5)), int(min(H + 4, max(ys) + 5))
        if x1 <= x0 or y1 <= y0: return None
        m = Image.new("L", (x1 - x0, y1 - y0), 0); d = ImageDraw.Draw(m)
        for q in P:
            if len(q) > 2: d.polygon([(a - x0, b - y0) for a, b in q], fill=255)
        for a, b, r in C: d.ellipse([a - r - x0, b - r - y0, a + r - x0, b + r - y0], fill=255)
        return np.asarray(m) > 0, x0, y0
    def part(s, polys=(), col=ORG, sh=None, hi=None, circles=(), out=OUT, w=1, marks=(), mcol=STR, depth=None, raw=False):
        if not raw: col, sh, hi, out, mcol = tn(col), tn(sh), tn(hi), tn(out), tn(mcol)
        r = s._mask(polys, circles)
        if r is None: return
        m, x0, y0 = r; h, wd = m.shape
        def shift(a, dx, dy):
            b = np.zeros_like(a)
            if abs(dx) >= wd or abs(dy) >= h: return b
            b[max(0, dy):h + min(0, dy), max(0, dx):wd + min(0, dx)] = a[max(0, -dy):h - max(0, dy), max(0, -dx):wd - max(0, dx)]; return b
        o = m.copy()
        if out:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): o |= shift(m, dx * w, dy * w)
            if w > 1:
                for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)): o |= shift(m, dx, dy)
        rgb = np.zeros((h, wd, 3), np.uint8); rgb[:] = out or col; rgb[m] = col
        k = depth or max(2, int(4 * s.sc))
        if hi is not None: rgb[m & ~shift(m, 0, max(1, k // 2))] = hi
        if sh is not None: rgb[m & ~shift(m, -max(1, k // 2), -k)] = sh
        for q in marks:
            r2 = s._mask([q]); 
            if r2 is None: continue
            mm, a0, b0 = r2; t = np.zeros_like(m)
            X0, Y0 = max(x0, a0), max(y0, b0); X1, Y1 = min(x0 + wd, a0 + mm.shape[1]), min(y0 + h, b0 + mm.shape[0])
            if X1 > X0 and Y1 > Y0: t[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] = mm[Y0 - b0:Y1 - b0, X0 - a0:X1 - a0]
            rgb[t & m] = mcol
        s.img.paste(Image.fromarray(rgb), (x0, y0), Image.fromarray((o * 255).astype(np.uint8)))
    def limb(s, pts, radii, **k):
        n = len(pts); rr = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii); C = []
        for i in range(n - 1):
            m = max(5, int(math.hypot(pts[i+1][0] - pts[i][0], pts[i+1][1] - pts[i][1]) / 1.5))
            for u in np.linspace(0, 1, m, endpoint=False): C.append((pts[i][0] + (pts[i+1][0] - pts[i][0]) * u, pts[i][1] + (pts[i+1][1] - pts[i][1]) * u, rr[i] + (rr[i+1] - rr[i]) * u))
        C.append((*pts[-1], rr[-1])); s.part(circles=C, **k)
    def line(s, pts, col=OUT, w=1.5):
        ImageDraw.Draw(s.img).line([s.T(p) for p in pts], fill=tn(col), width=max(1, int(round(w * s.sc))), joint="curve")

F = dict(col=ORG, sh=ORG_S, hi=ORG_H)
C = dict(col=CRM, sh=CRM_S)

def stripe(x, y, w, h, rot=0): return ell(x, y, w, h, rot, 10)

def eye(p, cx, op=1.0, pupil=.5, look=(0, 0), slant=0.0, happy=False, wide=1.0, glow=None, lid=ORG_S):
    """op 0..1 how open; slant>0 = angry, <0 = sad; pupil 0 slit .. 1 huge."""
    if op < .12:
        s = -1 if happy else 1
        p.line([(cx - 11, 1), (cx - 6, 1 + 4 * s), (cx, 1 + 5.5 * s), (cx + 6, 1 + 4 * s), (cx + 11, 1)], w=2.6); return
    rx, ry = 12.5 * wide, 13.5 * wide
    side = -1 if cx < 0 else 1
    ytop = -ry + (1 - op) * ry * 1.75
    E = [(cx + rx * math.cos(a), ry * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 34, endpoint=False)]
    lidy = lambda x: ytop + slant * (-(x - cx) * side) * .55
    E = [(x, max(y, min(lidy(x), ry))) for x, y in E]
    base = glow or EYE
    p.part([E], raw=glow is not None, col=base, sh=None, hi=tuple(int(v * .72) for v in base), w=2 if p.sc > 1.2 else 1)
    prx = 2.2 + 8.6 * pupil * wide; pry = 9.5 * wide if pupil < .75 else 10.4 * wide
    Lx, Ly = cx + look[0] * 5, look[1] * 4.5
    pu = [(x, max(y, min(lidy(x) + 1, ry))) for x, y in ell(Lx, Ly, prx, pry)]
    pu = [(x, y) for x, y in pu]
    p.part([pu], col=(26, 18, 34), out=None)
    if op > .45:
        q = (Lx - 3.6, max(Ly - 4.5, lidy(Lx) + 3)); p.part([ell(*q, 3.2, 3.4)], col=(255, 255, 255), out=None, raw=True)
        p.part([ell(Lx + 3.6, Ly + 4.5, 1.6, 1.6)], col=(230, 244, 255), out=None)

def ears(p, l=0.0, r=0.0, back=False):
    for sd, a in ((-1, l), (1, r)):
        q = p.sub(sd * 27, -24, sd * a)
        tri = [(-15 if sd < 0 else -13, 10), (sd * 9 - 2, -30), (sd * 9 + 2, -30), (13 if sd < 0 else 15, 10)]
        q.part([tri], **F)
        if not back: q.part([[(-8, 7), (sd * 7, -19), (8, 7)]], col=PNK, sh=(206, 104, 116), out=None)

TALK = [0.0, 1.0]   # openness, width of the narrator's mouth for this frame
# mood: (corner lift L, corner lift R, half width, lip-dip, resting openness, speech amount)
MOUTHS = {"w": (3.5, 3.5, 13, 3.2, 0, .62), "flat": (0, 0, 9, 0, 0, .34), "sad": (-5, -5, 11, -.8, 0, .55), "smirk": (.5, 5.5, 11.5, 1.6, 0, .42),
          "open": (4.5, 4.5, 14.5, 3.2, .16, .74), "yell": (4, 4, 15.5, 2.6, .5, .6), "chatter": (-1, -1, 13.5, 1.6, .10, .62)}

def jaw_open(mouth, mo, talk):
    base = MOUTHS[mouth][4]; return min(1.1, base * (.3 + .7 * mo) + MOUTHS[mouth][5] * TALK[0] * talk)

def draw_mouth(p, mouth, o):
    """Muzzle, jaw and lips as one piece: the lip line itself parts, the chin travels with it."""
    cl, cr, hw, dip, _, _ = MOUTHS[mouth]; k = min(1, o * 2.5)
    hw *= 1 + (TALK[1] - 1) * k * .9; drop = 17 * o; y0 = 17.5
    dip *= 1 - .35 * k; L, R = (-hw, y0 - cl), (hw, y0 - cr)
    p.part([ell(0, 21.5 + drop * .92, max(9, hw * .82), 6.5 + o * 2)], out=None, **C)                       # chin
    p.part([ell(-9.5, 15, 12.5, 8.4), ell(9.5, 15, 12.5, 8.4)], out=None, **C)                              # whisker pads
    q = lambda a, c, b, n=7: bez(a, c, b, n)
    top = q(L, (-hw * .62, y0 + dip * 2), (0, y0)) + q((0, y0), (hw * .62, y0 + dip * 2), R)[1:]
    if o > .07:
        low = q(R, (hw * .92, y0 + dip + drop * 1.12), (0, y0 + dip * .6 + drop)) + q((0, y0 + dip * .6 + drop), (-hw * .92, y0 + dip + drop * 1.12), L)[1:]
        p.part([top + low], col=(112, 26, 44), sh=None, w=2 if p.sc > 1.6 else 1, mcol=(242, 122, 134),
               marks=[ell(0, y0 + drop * 1.12 + 1, hw * .62, drop * .50)] if o > .2 else [])
        if o > .16:
            f = min(6, 2 + drop * .32)
            for s in (-1, 1): p.part([[(s * hw * .62 - 2.4, y0 + dip * .75), (s * hw * .62 + 2.4, y0 + dip * .75), (s * hw * .60, y0 + dip * .75 + f)]], col=(255, 255, 250), out=None)
    p.line(top, w=1.8)
    p.line([(0, 10), (0, y0)], w=1.5)
    p.part([[(-5.5, 5.5), (5.5, 5.5), (2, 10.5), (0, 11.5), (-2, 10.5)]], col=PNK, sh=(210, 100, 112))

def head(p, op=1.0, pupil=.5, look=(0, 0), mouth="w", mo=0.0, slant=0.0, ear=(0, 0), happy=False, wide=1.0, puff=0.0, glow=None, whisk=0.0, sweat=False, blush=False, op2=None, talk=1.0):
    o = jaw_open(mouth, mo, talk)
    ears(p, *ear)
    sil = [(-44, 8), (-52, 16), (-43, 17), (-49, 25), (-36, 24), (-22, 33), (0, 36), (22, 33), (36, 24), (49, 25), (43, 17), (52, 16), (44, 8), (43, -8), (34, -24), (18, -33), (0, -35), (-18, -33), (-34, -24), (-43, -8)]
    sil = [(x, y + (o * 13 * max(0, 1 - abs(x) / 40) ** .6 if y > 23 and abs(x) < 40 else 0)) for x, y in sil]
    if puff: sil = [(x * (1 + puff * .12), y * (1 + puff * .06)) for x, y in sil]
    M = [stripe(0, -29, 2.8, 10), stripe(-10, -28, 2.6, 8, -.2), stripe(10, -28, 2.6, 8, .2),
         stripe(-44, 4, 9, 2.4, .15), stripe(44, 4, 9, 2.4, -.15), stripe(-43, 13, 7, 2.2, -.1), stripe(43, 13, 7, 2.2, .1)]
    p.part([sil], marks=M, w=2 if p.sc > 1.2 else 1, **F)
    draw_mouth(p, mouth, o)
    for sd in (-1, 1):
        for k, a in enumerate((-.16, .02, .2)):
            a += whisk * (.08 * k + .05); p.line([(sd * 21, 14 + k * 3), (sd * 62, 14 + k * 3 + math.sin(a) * 40)], col=(255, 248, 236), w=1.0)
    if blush:
        for sd in (-1, 1): p.part([ell(sd * 32, 13, 7, 3.6)], col=(250, 120, 110), out=None)
    q = p.sub(0, -3)
    eye(q, -20, op, pupil, look, slant, happy, wide, glow); eye(q, 20, op if op2 is None else op2, pupil, look, slant, happy, wide, glow)
    if sweat: p.part([[(40, -30), (45, -20), (43, -15), (37, -15), (35, -20)]], col=(150, 214, 255), hi=(230, 248, 255))

def tail(p, x, y, phase=0.0, side=1, ln=1.0, up=1.0, r=7):
    pts = [(x, y)]; a = (0.1 if up > 0 else .15) * side
    for i in range(11):
        u = i / 10; ang = (1 - u) * 0.15 + u * 1.35 * up + math.sin(phase + u * 3.2) * .5 * u
        pts.append((pts[-1][0] + side * math.cos(ang) * 8 * ln, pts[-1][1] - math.sin(ang) * 8 * ln))
    p.limb(pts, [r, r, r * .8], **F)
    p.limb(pts[-3:], [r * .85, r * .8], col=CRM, sh=CRM_S)

def paw(p, x, y, r=9, toes=True, pads=False):
    p.part([ell(x, y, r * 1.12, r * .82)], **C)
    if pads:
        p.part([ell(x, y + 1.5, r * .5, r * .36)], col=PNK, out=None)
        for k in (-1, 0, 1): p.part([ell(x + k * r * .55, y - r * .42 + abs(k) * 1.4, r * .2, r * .2)], col=PNK, out=None)
    elif toes:
        for k in (-1, 1): p.line([(x + k * r * .35, y + r * .1), (x + k * r * .35, y + r * .7)], w=1)

def sit(p, tph=0.0, breath=0.0, headkw=None, hx=0, hy=0, hr=0.0, lift=0.0, reach=(0, 0), tside=1, neck=0.0):
    """Front-facing sit. Origin = floor centre. lift raises the +x paw towards reach."""
    tail(p, tside * 26, -12, tph, tside)
    b = 1 + breath * .02
    p.part([ell(-26, -18, 19, 17), ell(26, -18, 19, 17)], **F)
    for s in (-1, 1): paw(p, s * 31, -5, 9)
    body = [(-20, -92 - neck), (20, -92 - neck), (29 * b, -62), (33 * b, -34), (28, -6), (-28, -6), (-33 * b, -34), (-29 * b, -62)]
    p.part([body], marks=[stripe(s * 30, y, 9, 2.6, s * .25) for s in (-1, 1) for y in (-66, -52, -38)], **F)
    p.part([[(-13, -92), (13, -92), (17, -70), (11, -54), (4, -58), (0, -48), (-4, -58), (-11, -54), (-17, -70)]], out=None, **C)
    p.limb([(-11, -48), (-12, -8)], [9, 8], **F); paw(p, -12, -5, 9.5)
    if lift > 0:
        ex, ey = 11 + (reach[0] - 11) * lift, -8 + (reach[1] + 8) * lift
        p.limb(bez((12, -52), (16 + 14 * lift, -40 + 8 * lift), (ex, ey), 8), [9, 7.5], **F); paw(p, ex, ey + 2, 9)
    else: p.limb([(11, -48), (12, -8)], [9, 8], **F); paw(p, 12, -5, 9.5)
    head(p.sub(hx, -112 - neck + hy + breath, hr), **(headkw or {}))

def loaf(p, breath=0.0, headkw=None, hx=0, hy=0, tph=0, hr=0.0):
    b = 1 + breath * .025
    tail(p, 44, -8, tph, 1, .9, .25)
    p.part([[(-54, -4), (-58, -24), (-46, -50 * b), (-20, -60 * b), (20, -60 * b), (46, -50 * b), (58, -24), (54, -4), (40, 0), (-40, 0)]],
           marks=[stripe(s * 48, y, 11, 2.8, s * .5) for s in (-1, 1) for y in (-40, -28, -16)], **F)
    p.part([[(-22, -34), (22, -34), (26, -14), (14, -4), (-14, -4), (-26, -14)]], out=None, **C)
    paw(p, -13, -5, 9, False); paw(p, 13, -5, 9, False)
    head(p.sub(hx, -64 + hy + breath, hr), **(headkw or {}))

def curl(p, breath=0.0, headkw=None, tph=0.0):
    b = 1 + breath * .035
    p.part([[(x, -30 * b + y * b) for x, y in ell(6, 0, 62, 31)]],
           marks=[stripe(x, -46 + abs(x - 10) * .12, 3, 15, (x - 6) * .012) for x in (-8, 8, 24, 40, 54)], **F)
    p.part([ell(38, -18, 26, 17)], **F)
    head(p.sub(-36, -25 + breath, -.16, .8), **{**dict(op=0, talk=0), **(headkw or {})})
    pts = [(62, -20), (56, -6), (36, 0), (10, 0), (-12, -2 + math.sin(tph) * 2), (-26, -5 + math.sin(tph) * 3)]
    p.limb(pts, [8, 8, 6], **F); p.limb(pts[-2:], [6.4, 6], **C); paw(p, 2, -8, 7.5)

def flop(p, breath=0.0, headkw=None, leg=0.0):
    """Dramatic collapse on the side, belly to camera."""
    tail(p, 66, -10, 0.4, 1, .9, .1)
    p.limb([(48, -22), (74, -34 - leg * 4)], [11, 7], **F); paw(p, 77, -36 - leg * 4, 7.5, pads=True)
    p.part([[(-40, -4), (-46, -26), (-28, -42 - breath), (10, -44 - breath * 1.5), (50, -40), (66, -20), (58, -2), (10, 0)]],
           marks=[stripe(x, -41, 3, 9, .1) for x in (-14, 2, 18, 34, 48)], **F)
    p.part([[(-32, -4), (-30, -22), (10, -25 - breath), (46, -20), (52, -4), (10, -1)]], out=None, **C)
    p.limb([(-22, -20), (0, -32 - leg * 5)], [9, 7], **F); paw(p, 3, -33 - leg * 5, 8, pads=True)
    head(p.sub(-50, -26, -1.12, .92), **(headkw or {}))

def run(p, ph=0.0, headkw=None, stretch=1.0, tph=0.0, walk=False):
    """Side body, facing +x (use flip). Bounding gallop, or walk."""
    amp = .55 if walk else 1.0; bob = -abs(math.sin(ph)) * (2 if walk else 9); st = 1 + (.0 if walk else .16) * math.sin(ph) * stretch
    tl = [(-44 * st, -46 + bob)] ; 
    for i in range(9): tl.append((tl[-1][0] - 6.5, tl[-1][1] - (6 if walk else 2.5) + math.sin(tph + i * .7) * 2.6))
    p.limb(tl, [7, 6.5, 5.5], **F); p.limb(tl[-2:], [6, 5.5], **C)
    def leg(x, a, far):
        k = dict(col=ORG_S, sh=STR) if far else F
        fx = x + math.sin(a) * 23 * amp; fy = -5 - max(0, math.cos(a)) * 13 * amp
        p.limb([(x, -34 + bob), (x + (fx - x) * .3 + 3, -20), (fx, fy)], [11, 7.5, 6.5], **k); paw(p, fx + 3, fy + 1, 7.5, False)
    off = math.pi if walk else .55
    leg(-28 * st, ph + off + (math.pi / 2 if walk else 2.6), True); leg(27 * st, ph + off, True)
    p.part([[(-48 * st, -42 + bob), (-42 * st, -58 + bob), (-10, -63 + bob * 1.2), (24 * st, -62 + bob), (42 * st, -52 + bob), (40 * st, -32 + bob), (16, -25 + bob), (-28 * st, -26 + bob)]],
           marks=[stripe(x, -56 + bob, 3, 13, .12) for x in (-32, -18, -4, 10, 24)], **F)
    leg(-31 * st, ph + (math.pi / 2 if walk else 2.6), False); leg(25 * st, ph, False)
    head(p.sub(45 * st, -70 + bob * 1.1, .04, .86), **(headkw or {}))

def back(p, tph=0.0, breath=0.0, turn=0.0, shake=0.0):
    b = 1 + breath * .02
    p.part([[(-22, -90), (22, -90), (32 * b, -58), (39 * b, -28), (34, -2), (-34, -2), (-39 * b, -28), (-32 * b, -58)]],
           marks=[stripe(s * 24, y, 15, 3, s * .22) for s in (-1, 1) for y in (-74, -60, -46, -32, -18)] + [stripe(0, -46, 3, 40)], **F)
    q = p.sub(shake, -108 + breath, turn); ears(q, back=False)
    q.part([[(-42, 6), (-38, 22), (-20, 32), (20, 32), (38, 22), (42, 6), (42, -10), (32, -26), (16, -34), (-16, -34), (-32, -26), (-42, -10)]],
           marks=[stripe(0, -22, 3, 16), stripe(-13, -24, 3, 12, -.15), stripe(13, -24, 3, 12, .15), stripe(-36, 6, 10, 2.6), stripe(36, 6, 10, 2.6)], **F)
    for sd in (-1, 1):
        for k in range(3): q.line([(sd * 40, 8 + k * 4), (sd * 60, 6 + k * 7)], col=(255, 248, 236), w=1)
    pts = [(0, -8)]
    for i in range(10): u = i / 9; pts.append((pts[-1][0] + math.sin(tph + u * 2.6) * 7 * u + 1.5, pts[-1][1] + 6.5))
    p.limb(pts, [8, 7.5, 6], **F); p.limb(pts[-3:], [6.4, 6], **C)
