"""A Day in the Life of My Cat - pixel storytime. python3 render.py contact [T..] | video"""
import sys, os, json, math, random, subprocess
from functools import lru_cache
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw
import cat as K
from cat import Pen, ell, bez, sit, loaf, curl, flop, run, back, head, paw, W, H
from font import text, tw, ctext
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, "build")
N = json.load(open(f"{HERE}/narration.json")); LN = {l["id"]: l for l in N["lines"]}
FPS = 60; TOTAL = N["total"]
S = lambda i: LN[i]["start"]
E = lambda i: LN[i]["end"]
def wd(i, k): return LN[i]["words"][k][1]
clamp = lambda x, a=0., b=1.: max(a, min(b, x))
def ph(t, a, b): return clamp((t - a) / (b - a))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def pop(t, a, d=.25):
    x = clamp((t - a) / d); return 0 if t < a else 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2
lerp = lambda a, b, u: a + (b - a) * u
NIGHT = (.46, .52, .88); DAY = (1, 1, 1); EVE = (1.0, .84, .72)
def tint(c): K.TINT[:] = c
def grade(img, c): return Image.fromarray((np.asarray(img, np.float32) * np.array(c, np.float32)).clip(0, 255).astype(np.uint8))
def shake(img, a, t):
    if a <= .3: return img
    dx, dy = int(round(a * math.sin(t * 91))), int(round(a * math.cos(t * 77))); o = Image.new("RGB", (W, H)); o.paste(img, (0, 0)); o.paste(img, (dx, dy)); return o
def push(img, z, cx=180, cy=320):
    if z <= 1.002: return img
    w, h = W / z, H / z; x, y = clamp(cx - w / 2, 0, W - w), clamp(cy - h / 2, 0, H - h)
    return img.resize((W, H), Image.NEAREST, (x, y, x + w, y + h))
def heart(img, x, y, r, col=(255, 92, 120)):
    if r < 1: return
    p = Pen(img, x, y, r / 10); p.part([[(-10, -2), (0, 11), (10, -2)]], col=col, hi=None, circles=[(-5, -4, 5.6), (5, -4, 5.6)]); p.part([ell(-5, -6, 2, 2)], col=(255, 214, 222), out=None)
def box(d, x0, y0, x1, y1, f, o=(46, 30, 40), w=2, hi=None, sh=None):
    d.rectangle([x0, y0, x1, y1], fill=f, outline=o, width=w)
    if hi: d.rectangle([x0 + w, y0 + w, x1 - w, y0 + w + 1], fill=hi)
    if sh: d.rectangle([x0 + w, y1 - w - 2, x1 - w, y1 - w], fill=sh)

# ------------------------------------------------ sets
def wallfloor(wall, stripe, fl, fl2, y):
    im = Image.new("RGB", (W, H), wall); d = ImageDraw.Draw(im)
    for x in range(0, W, 24): d.rectangle([x, 0, x + 11, y], fill=stripe)
    d.rectangle([0, y - 14, W, y], fill=(238, 226, 208), outline=(120, 90, 80)); d.rectangle([0, y, W, H], fill=fl)
    k = 0; yy = y; h = 12
    while yy < H:
        d.line([0, yy, W, yy], fill=fl2)
        for x in range((k * 53) % 90 - 90, W, 90 + k * 8): d.line([x, yy, x, yy + h], fill=fl2)
        yy += h; h += 5; k += 1
    return im
@lru_cache(None)
def set_bed():     # headboard wall
    im = wallfloor((150, 160, 196), (142, 152, 188), (150, 106, 84), (128, 88, 70), 470); d = ImageDraw.Draw(im)
    box(d, 228, 96, 330, 230, (240, 236, 224)); box(d, 236, 104, 322, 222, (36, 44, 92))
    r = random.Random(4)
    for _ in range(22): x, y = r.randint(240, 318), r.randint(108, 218); d.point([x, y], fill=(255, 255, 230))
    d.ellipse([284, 116, 308, 140], fill=(255, 246, 200)); d.ellipse([278, 112, 300, 134], fill=(36, 44, 92))
    d.rectangle([277, 104, 280, 222], fill=(240, 236, 224)); d.rectangle([236, 160, 322, 163], fill=(240, 236, 224))
    box(d, 40, 120, 110, 200, (222, 190, 140)); box(d, 48, 128, 102, 192, (250, 240, 220)); heart(im, 75, 160, 14, (230, 130, 120))
    return im
@lru_cache(None)
def set_kitchen(night=False):
    im = wallfloor((255, 226, 170), (252, 218, 156), (236, 226, 214), (204, 192, 186), 380); d = ImageDraw.Draw(im)
    d.rectangle([0, 380, W, H], fill=(238, 230, 220))
    for r in range(0, 8):
        for c in range(-1, 7):
            if (r + c) % 2: d.rectangle([c * 62, 380 + r * 36, c * 62 + 61, 380 + r * 36 + 35], fill=(196, 214, 214))
    box(d, 0, 220, W, 372, (92, 160, 160)); box(d, -4, 206, W + 4, 224, (250, 244, 232))
    for x in (10, 128, 246): box(d, x, 236, x + 104, 360, (110, 180, 178), hi=(150, 210, 204)); d.ellipse([x + 88, 290, x + 96, 298], fill=(250, 220, 130), outline=(46, 30, 40))
    box(d, 120, 60 + 60, 240, 206, (255, 255, 255)); box(d, 128, 128, 232, 200, (160, 220, 250)); d.ellipse([190, 134, 222, 166], fill=(255, 240, 150)); d.rectangle([178, 128, 182, 200], fill=(255, 255, 255))
    if night: d.rectangle([128, 128, 232, 200], fill=(60, 70, 130)); d.ellipse([196, 138, 216, 158], fill=(255, 250, 225)); d.rectangle([178, 128, 182, 200], fill=(255, 255, 255))
    return im
@lru_cache(None)
def set_hall():
    im = wallfloor((226, 196, 178), (220, 188, 170), (176, 124, 88), (150, 102, 72), 430); d = ImageDraw.Draw(im)
    box(d, 20, 170, 84, 236, (110, 70, 56)); box(d, 28, 178, 76, 228, (180, 220, 230)); Pen(im, 52, 212, .5)
    return im
def door(im, op=0.0, x0=118, y0=130, x1=262, y1=430, glow=(255, 240, 190)):
    d = ImageDraw.Draw(im); box(d, x0 - 12, y0 - 12, x1 + 12, y1, (244, 234, 218), w=3); d.rectangle([x0, y0, x1, y1], fill=glow)
    xe = lerp(x1, x0 + 22, op); s = op * 22
    d.polygon([(x0, y0), (xe, y0 - s * .5), (xe, y1 + s), (x0, y1)], fill=(170, 66, 62), outline=(46, 30, 40))
    if op < .5:
        for a, b in ((.1, .45), (.52, .92)): box(d, x0 + 16, int(lerp(y0, y1, a)), int(xe) - 16, int(lerp(y0, y1, b)), (190, 84, 74))
    d.ellipse([xe - 14, 285, xe - 4, 295], fill=(250, 214, 110), outline=(46, 30, 40))
@lru_cache(None)
def set_window():
    im = Image.new("RGB", (W, H), (150, 214, 246)); d = ImageDraw.Draw(im)
    for x, y, r in ((60, 180, 26), (90, 172, 32), (124, 184, 22), (262, 240, 20), (286, 232, 26), (312, 242, 18)): d.ellipse([x - r, y - r * .7, x + r, y + r * .7], fill=(248, 252, 255))
    for x, r in ((0, 90), (110, 70), (230, 100), (350, 80)): d.ellipse([x - r, 470 - r, x + r, 470 + r], fill=(108, 184, 96))
    d.rectangle([0, 440, W, H], fill=(108, 184, 96))
    d.line([(W, 268), (240, 300), (30, 308)], fill=(112, 74, 54), width=11); d.line([(230, 301), (190, 336)], fill=(112, 74, 54), width=6)
    r = random.Random(2)
    for _ in range(26): x, y = r.randint(265, 356), r.randint(238, 316); d.ellipse([x - 9, y - 6, x + 9, y + 6], fill=r.choice([(84, 160, 80), (112, 190, 92), (66, 138, 74)]))
    return im
def frame_window(im):
    d = ImageDraw.Draw(im); wl = (232, 196, 176)
    d.rectangle([0, 0, W, 118], fill=wl); d.rectangle([0, 0, 18, H], fill=wl); d.rectangle([W - 18, 0, W, H], fill=wl); d.rectangle([0, 470, W, H], fill=wl)
    d.rectangle([18, 118, W - 18, 470], outline=(46, 30, 40), width=2)
    for r in ([20, 120, W - 20, 130], [20, 120, 30, 470], [W - 30, 120, W - 20, 470]): d.rectangle(r, fill=(250, 244, 234))
    box(d, 4, 458, W - 4, 480, (250, 244, 234), sh=(214, 200, 190))
@lru_cache(None)
def set_living():
    im = wallfloor((186, 206, 190), (178, 199, 183), (196, 148, 104), (172, 126, 88), 330); d = ImageDraw.Draw(im)
    box(d, 36, 130, 156, 250, (250, 244, 234)); box(d, 44, 138, 148, 242, (170, 224, 250)); d.rectangle([94, 138, 98, 242], fill=(250, 244, 234)); d.rectangle([44, 188, 148, 191], fill=(250, 244, 234))
    box(d, 206, 222, 372, 322, (196, 92, 96), hi=(224, 128, 126)); box(d, 196, 256, 224, 332, (206, 104, 106), hi=(230, 138, 134)); box(d, 224, 276, 372, 326, (216, 112, 112), hi=(238, 150, 146))
    return im
def rays(t, c0, c1, cx=180, cy=300, n=14):
    im = Image.new("RGB", (W, H), c0); d = ImageDraw.Draw(im)
    for i in range(n):
        a = i * 2 * math.pi / n + t * .5; b = a + math.pi / n
        d.polygon([(cx, cy), (cx + 700 * math.cos(a), cy + 700 * math.sin(a)), (cx + 700 * math.cos(b), cy + 700 * math.sin(b))], fill=c1)
    return im

# ------------------------------------------------ human & props
SK, SK_S, HR, HR_S = (244, 196, 160), (218, 158, 128), (86, 54, 60), (62, 38, 48)
def hface(p, op=1.0, mouth="smile", brow=0.0, look=(0, 0), happy=False, blush=False, messy=False):
    p.part([ell(0, -38, 15, 14)], col=HR, sh=HR_S, hi=(120, 78, 80))
    p.part([[(-29, 23), (-36, 12), (-37, -4), (-30, -28), (0, -38), (30, -28), (37, -4), (36, 12), (29, 23)]], col=HR, sh=HR_S)
    if messy:
        for a, b, c in ((-36, -10, -52), (-30, -26, -44), (30, -26, 46), (36, -6, 52)): p.part([[(a, b), (c, b - 12), (a, b + 10)]], col=HR, sh=None)
    p.part([[(-27, -14), (-28, 10), (-18, 28), (0, 35), (18, 28), (28, 10), (27, -14), (0, -22)]], col=SK, sh=SK_S)
    p.part([[(-30, -8), (-28, -28), (0, -36), (28, -28), (30, -8), (18, -16), (2, -20), (-14, -12)]], col=HR, sh=None, hi=(120, 78, 80))
    for s in (-1, 1):
        x = s * 12
        if op < .15:
            k = -1 if happy else 1; p.line([(x - 6, 4), (x, 4 + 3 * k), (x + 6, 4)], w=2)
        else:
            p.part([ell(x, 3, 6.5, 7.5 * op)], col=(255, 255, 255), out=None); p.part([ell(x + look[0] * 2.5, 3 + look[1] * 2.5, 3.6, 5.4 * op)], col=(60, 40, 60), out=None); p.part([ell(x - 1.2 + look[0] * 2.5, 1, 1.3, 1.5)], col=(255, 255, 255), out=None)
        p.line([(x - 6, -8 - brow * 3 * s * (1 if s > 0 else -1) * 0 - brow * 3), (x + 6, -8 - brow * 3)], col=HR, w=2)
        if blush: p.part([ell(s * 20, 14, 5, 3)], col=(240, 140, 130), out=None)
    if mouth == "smile": p.line([(-7, 19), (-3, 22), (3, 22), (7, 19)], w=1.8)
    elif mouth == "flat": p.line([(-7, 21), (7, 21)], w=1.8)
    elif mouth == "grin": p.part([[(-9, 17), (9, 17), (5, 26), (-5, 26)]], col=(150, 50, 60))
    elif mouth == "o": p.part([ell(0, 22, 4, 5)], col=(120, 40, 50))
def hbody(p, arms=0.0, shirt=(98, 140, 200), wave=0.0, legs=True):
    """standing; origin floor"""
    sh = tuple(int(v * .78) for v in shirt)
    if legs:
        for s in (-1, 1): p.limb([(s * 12, -92), (s * 13, -8)], [12, 9], col=(74, 84, 130), sh=(56, 62, 104)); p.part([ell(s * 16, -4, 14, 7)], col=(238, 88, 80), sh=(196, 60, 60))
    for s in (-1, 1):
        a = lerp(1.35, -.7, arms) + (math.sin(wave) * .25 if arms else 0); ex, ey = s * (28 + math.cos(a) * 26), -160 + math.sin(a) * 34; hx, hy = ex + s * math.cos(a - .25) * 24, ey + math.sin(a - .25) * 34
        p.limb([(s * 24, -166), (ex, ey), (hx, hy)], [10, 8.5, 7.5], col=shirt, sh=sh); p.part([ell(hx, hy, 8, 8)], col=SK, sh=SK_S)
    p.part([[(-28, -176), (28, -176), (30, -88), (-30, -88)]], col=shirt, sh=sh); p.part([[(-9, -186), (9, -186), (9, -174), (0, -166), (-9, -174)]], col=SK, sh=SK_S)
def bowl(im, x, y, sc=1.0, fill=1.0, r=None):
    p = Pen(im, x, y, sc); p.part([ell(0, -26, 44, 10)], col=(120, 40, 46))
    if fill > 0:
        q = random.Random(5); C = []
        for i in range(int(46 * fill)): a = q.uniform(0, 6.28); u = math.sqrt(q.random()); C.append((math.cos(a) * 35 * u, -25 + math.sin(a) * 6 * u - q.random() * 12 * fill * (1 - u), 4))
        for i, c in enumerate(sorted(C, key=lambda c: c[1])): p.part(circles=[c], col=[(176, 110, 60), (198, 130, 74), (150, 90, 52)][i % 3], out=(92, 52, 40))
    p.part([[(-46, -24), (-30, -17), (0, -15), (30, -17), (46, -24), (38, 0), (-38, 0)]], col=(228, 72, 78), sh=(178, 44, 58), hi=(255, 130, 126)); 
    d = ImageDraw.Draw(im); k = 2 if sc > 1.4 else 1; X, Y = p.T((0, -8)); text(d, int(X - tw("CAT", k) / 2), int(Y - 3.5 * k), "CAT", k, K.tn((255, 236, 220)), None)
def glass(im, x, y, sc=1.0, rot=0.0, lev=.7):
    p = Pen(im, x, y, sc, rot); p.part([[(-13, -40), (13, -40), (10, 0), (-10, 0)]], col=(196, 226, 240), sh=(150, 190, 214)); p.part([[(-11.5, -40 * lev), (11.5, -40 * lev), (9, -3), (-9, -3)]], col=(84, 160, 226), hi=(170, 220, 255), out=None); p.line([(-8, -35), (-6, -8)], (255, 255, 255), 1.4)
def birdy(im, x, y, sc=1.0, hop=0.0, tilt=0.0, sing=0.0):
    p = Pen(im, x, y - hop, sc, tilt); B = dict(col=(86, 150, 226), sh=(58, 110, 188), hi=(140, 196, 250))
    p.part([[(16, -14), (40, -22), (38, -12)]], **B); p.line([(-3, -2), (-4, 6)], w=1.6); p.line([(4, -2), (5, 6)], w=1.6); p.part([ell(0, -16, 21, 17)], **B); p.part([ell(-6, -11, 12, 10)], col=(255, 230, 190), sh=None, out=None)
    p.part([[(-19, -22), (-31, -18 - sing * 3), (-18, -16)]], col=(250, 180, 60)); 
    if sing > .3: p.part([[(-19, -17), (-28, -12), (-17, -13)]], col=(230, 150, 50))
    p.part([ell(-10, -23, 3.6, 3.8)], col=(24, 20, 36), out=None); p.part([ell(-11, -24.5, 1.4, 1.4)], col=(255, 255, 255), out=None); p.part([ell(8, -15, 10, 7, .2)], col=(64, 120, 200), sh=None)
def bedset(im, legs=0.0, asleep=True):
    """bed in profile-ish: pillow left, blanket"""
    p = Pen(im, 0, 0); box(ImageDraw.Draw(im), -6, 250, 26, 470, K.tn((124, 78, 60)), K.tn((46, 30, 40)))
    p.part([[(20, 380), (366, 380), (366, 452), (20, 452)]], col=(240, 236, 240), sh=(206, 200, 214)); p.part([ell(78, 366, 56, 22)], col=(255, 255, 255), sh=(214, 212, 232))

# ------------------------------------------------ scenes: f(t) -> image ; t absolute
def hug_eyes(t, z, op=1.0, op2=None):
    tint(NIGHT); im = grade(set_bed(), NIGHT); im = push(im, 1.5, 200, 260)
    head(Pen(im, 180, 298 + math.sin(t * 2.4) * 3, z, math.sin(t * 1.1) * .03), op=op, op2=op2, pupil=.92, wide=1.12, glow=(214, 255, 120), ear=(.06 * math.sin(t * 5), 0), whisk=math.sin(t * 9)); return im
def s_hook(t):
    im = hug_eyes(t, 2.75 + .3 * ease(t / 2.1), 1 if not .95 < t < 1.07 else 0); return im
def s_bowl(t):
    t0 = S("bowl"); tint((.62, .66, .95)); im = grade(set_kitchen(True), (.55, .6, .92)); fa = wd("bowl", 5) - .05
    bowl(im, 78, 440, 1.4, .5)
    if t < fa: sit(Pen(im, 240, 446, 1.45), tph=t * 3, headkw=dict(op=1, pupil=.7, look=(-1, .8), mouth="sad", slant=-.35, mo=1), hr=-.08)
    else:
        u = ph(t, fa, fa + .28)
        if u < 1: sit(Pen(im, 240 + 8 * u, 446, 1.45, 1.1 * u * u), headkw=dict(op=.5, pupil=.7, slant=-.4, mouth="open", mo=1))
        else: flop(Pen(im, 268, 462 - 7 * abs(math.sin(ph(t, fa + .28, fa + .6) * math.pi)), 1.45), math.sin(t * 5), dict(op=.62 if t < fa + 1.0 else .3, slant=-.4, pupil=.7, mouth="open", mo=.6), leg=math.sin(t * 14) * (t < fa + .8))
    return push(im, 1 + .1 * ph(t, t0, E("bowl")), 160, 400)
def s_glass(t):
    t0 = S("glass"); edge = E("glass") + .12; tint((.66, .7, .98)); im = grade(set_bed(), (.55, .6, .92))
    u = ease(ph(t, wd("glass", 2), edge)); u = u * .75 + .25 * ph(t, wd("glass", 2), edge); gx = lerp(196, 311, u)
    look = (1, .5) if t < wd("glass", 6) else (0, 0)
    pw = Pen(im, 150, 418, 1.75); lift = ease(ph(t, t0 + .1, wd("glass", 2)))
    p = Pen(im, 0, 0)
    sit(pw, tph=t * 2.4, tside=-1, headkw=dict(op=.6, pupil=.35, look=look, mouth="smirk"), hr=.05)
    p.part([[(0, 420), (314, 420), (314, 438), (0, 438)]], col=(190, 128, 84), hi=(226, 168, 116), sh=(150, 94, 66)); p.part([[(8, 438), (296, 438), (296, 660), (8, 660)]], col=(164, 104, 72), sh=None); p.part([[(26, 462), (278, 462), (278, 540), (26, 540)]], col=(180, 118, 80), hi=(206, 146, 100)); p.part([ell(152, 500, 9, 9)], col=(250, 214, 110))
    if t < edge: glass(im, gx, 420, 1.35, .05 * math.sin(t * 25) * (u < 1 and u > 0) * .6)
    else:
        f = t - edge; glass(im, 313 + 40 * f, 420 + 900 * f * f, 1.35, f * 5)
    if lift > 0:
        ex = lerp(190, gx - 27, lift); ey = lerp(414, 392, lift); p.limb(bez((165, 372), (180, 352), (ex, ey)), [15, 13], **K.F); paw(p, ex + 3, ey + 2, 15)
    hit = edge + .5
    if t > hit:
        q = random.Random(1); a = t - hit
        for i in range(26):
            an = q.uniform(-2.9, -.7); v = q.uniform(260, 560); x = 330 + math.cos(an) * v * a; y = 640 + math.sin(an) * v * a + 700 * a * a
            p.part(circles=[(x, y, q.uniform(2, 5))], col=[(120, 190, 250), (200, 236, 255)][i % 2], out=None)
        im = shake(im, 9 * math.exp(-a * 9), t)
    return push(im, 1 + .06 * ph(t, t0, edge), 220, 380)
def s_up(t):
    a = t - S("up"); tint((.8, .82, 1)); im = grade(set_bed(), (.7, .74, .98)); bedset(im); y = lerp(420, 300, clamp(pop(t, S("up") - .12, .3), 0, 1.1)); p = Pen(im, 104, y, 1.45)
    p.part([[(-34, 120), (-32, 50), (-14, 40), (14, 40), (32, 50), (34, 120)]], col=(230, 170, 190), sh=(196, 130, 156)); hface(p, 1.15, "flat" if a > .5 else "o", 1, (1, .2), messy=True)
    q = Pen(im, 0, 0); q.part([[(10, 412), (120, 398), (250, 412), (366, 404), (366, 640), (10, 640)]], col=(120, 134, 206), sh=None, hi=(160, 172, 232))
    for i in range(9): q.part([ell(30 + i * 44, 452 + (i % 2) * 50, 8, 8)], col=(150, 162, 226), out=None)
    k = clamp(pop(t, wd("up", 1) - .1, .3), 0, 1.15)
    sit(Pen(im, 256, 440, 1.5, sy=max(.3, k)), tph=t * 5, headkw=dict(op=1 if a < 1.0 else 0, happy=True, pupil=1, look=(-.6, 0), blush=True), hr=-.1)
    return im
def s_food(t):
    b = wd("food", 6) - .08
    if t < b:
        tint(DAY); im = set_kitchen().copy(); u = ph(t, wd("food", 2) - .1, b); p = Pen(im, 0, 0)
        jump = abs(math.sin(t * 9)) * 26 * (t > wd("food", 2) - .1)
        sit(Pen(im, 246, 452 - jump, 1.5, sy=1 - .06 * (jump < 4)), tph=t * 9, headkw=dict(op=1, wide=1.08, pupil=1, look=(-.8, -.3 + u), mouth="open", mo=1), hr=-.06)
        bowl(im, 98, 458, 1.55, u)
        bx, by = 86, 250 + 4 * math.sin(t * 20); q = Pen(im, bx, by, 1.2, 2.25)
        p.limb([(-10, 200), (58, 232)], [17, 14], col=(98, 140, 200), sh=(70, 104, 160)); q.part([[(-30, -44), (30, -44), (30, 40), (-30, 40)]], col=(80, 176, 120), sh=(52, 134, 92), hi=(130, 214, 160)); q.part([ell(0, 0, 18, 18)], col=(255, 240, 210)); head(q.sub(0, 3, math.pi, .3), talk=0); p.part([ell(62, 240, 14, 12)], col=SK, sh=SK_S)
        if u > 0:
            for i in range(26):
                z = (t * 2.6 + i / 26) % 1; p.part(circles=[(100 + math.sin(i * 7) * 13, 290 + z * z * 130, 4.5)], col=[(176, 110, 60), (198, 130, 74)][i % 2], out=(92, 52, 40))
        for i in range(5):
            z = ph(t, wd("food", 4) + i * .12, wd("food", 4) + i * .12 + 1.1)
            if 0 < z < 1: heart(im, 190 + i * 32 + 8 * math.sin(z * 7 + i), 250 - z * 90, 11 * math.sin(math.pi * min(1, z * 1.4 + .1)))
        return im
    tint(DAY); im = rays(t, (255, 206, 92), (255, 226, 130)); a = t - b
    head(Pen(im, 180, 296 - abs(math.sin(t * 8)) * 10, lerp(1.9, 2.55, clamp(pop(t, b, .3), 0, 1.05)), .07 * math.sin(t * 8)), op=1 if t < wd("food", 10) else 0, happy=True, pupil=1, wide=1.14, mouth="open", mo=1, blush=True)
    for i in range(14):
        z = (a * .7 + i * .37) % 1; heart(im, (i * 83) % 350 + 6, 620 - z * 560, 6 + i % 3 * 4, [(255, 92, 120), (255, 140, 160), (240, 70, 90)][i % 3])
    return im
def s_bites(t):
    t0 = S("bites"); d0 = wd("bites", 2) - .12; tint(DAY); im = set_kitchen().copy()
    if t < d0:
        k = (t - t0 + .1) * 3.6; n = min(3, int(k) + 1); dip = abs(math.sin(k * math.pi)); 
        sit(Pen(im, 180, 400, 1.7), tph=t * 3, headkw=dict(op=.35, pupil=.6, look=(0, 1), mouth="open", mo=3.2 * dip, talk=.25), hy=36 + 14 * dip); bowl(im, 180, 462, 1.6, .97)
        q = random.Random(int(k * 6))
        for _ in range(5): Pen(im, 0, 0).part(circles=[(180 + q.uniform(-70, 70), 400 + q.uniform(-20, 30), 3)], col=(198, 130, 74), out=(92, 52, 40))
        s = f"{n}"; outlined(ImageDraw.Draw(im), 288, 170, s, 9, (255, 220, 70))
    else:
        u = ease(ph(t, d0, d0 + .3)); sit(Pen(im, 180 + 72 * u, 410, 1.7), tph=t * 5, headkw=dict(op=.5, pupil=.2, look=(1, -.3), mouth="flat"), hr=.1 * u); bowl(im, 112, 462, 1.5, .95)
        im = push(im, 1 + .03 * u + .07 * ph(t, d0, S("shoes")), 230, 420)
    return im
def shoe(p, x, y, s=1.0):
    p = p.sub(x, y, 0, s); p.part([[(-30, -40), (4, -40), (10, -24), (44, -14), (52, -2), (50, 6), (-32, 6)]], col=(238, 88, 80), sh=(190, 58, 62), hi=(255, 140, 126)); p.part([[(-34, 4), (52, 4), (52, 12), (-34, 12)]], col=(255, 250, 240))
    for i in range(3): p.line([(4 + i * 9, -28 + i * 5), (12 + i * 9, -20 + i * 5)], (255, 255, 255), 2.2)
def s_shoes(t):
    t0 = S("shoes"); tint(DAY); im = set_hall().copy(); p = Pen(im, 0, 0); a = t - t0
    sit(Pen(im, 262, 432, 1.35), tph=t * 6, headkw=dict(op=1, wide=1.1, pupil=.12 + .5 * ph(t, t0, t0 + .8), look=(-1, .4), mouth="sad" if a > .7 else "w", slant=-.3 * (a > .7), sweat=a > .8), hr=-.1)
    d1 = 60 * (1 - ease(ph(t, t0, t0 + .45))); d2 = 60 * (1 - ease(ph(t, t0 + .75, t0 + 1.15)))
    for x, dd in ((64, d1), (156, d2)):
        p.limb([(x - 12, -60), (x - 10, 470 - dd)], [34, 23], col=(74, 84, 130), sh=(56, 62, 104)); p.part([ell(x, 498 - dd, 34, 14)], col=(250, 250, 250), sh=(210, 210, 224)); 
        if dd < 30: shoe(p, x - 4, 500 - dd * .3, 1.2)
        else: shoe(p, x + 14, 500, 1.2)
    return shake(push(im, 1 + .07 * ph(t, t0, S("leave")), 230, 330), 5 * math.exp(-max(0, t - t0 - .45) * 14) * (t > t0 + .45), t)
def s_leave(t):
    t0 = S("leave"); c = wd("leave", 4) - .1
    if t < c:
        u = 1 - ease(ph(t, t0 - .1, wd("leave", 3) - .05)); g = .55 + .45 * u; gg = (g * .95, g, min(1, g * 1.2)); im = set_hall().copy(); 
        d = ImageDraw.Draw(im); tint(DAY); door(im, u); 
        if u > .1: 
            keep = im.copy(); hbody(Pen(im, 178 + 30 * (1 - u), 424, 1.1), .85, wave=t * 14); hface(Pen(im, 178 + 30 * (1 - u), 204, 1.1), 1, "smile"); xe = lerp(262, 140, u); crop = im.crop((119, 131, 262, 430)); im = keep; im.paste(crop, (119, 131)); d = ImageDraw.Draw(im); s = u * 22
            d.polygon([(118, 130), (xe, 130 - s * .5), (xe, 430 + s), (118, 430)], fill=(170, 66, 62), outline=(46, 30, 40)); d.rectangle([262, 130, 274, 430], fill=(244, 234, 218))
        im = grade(im, gg); tint(gg); back(Pen(im, 180, 520, 1.35), tph=t * 1.5, breath=math.sin(t * 3)); return push(im, 1 + .08 * (1 - u), 180, 380)
    tint((.62, .7, 1)); im = Image.new("RGB", (W, H), (44, 56, 96)); d = ImageDraw.Draw(im)
    q = random.Random(9)
    for i in range(70): x = q.randint(0, W); y = (q.randint(0, H) + t * 620) % H; d.line([x, y, x - 3, y + 16], fill=(84, 104, 160))
    head(Pen(im, 180, 316, 2.35 + .12 * ph(t, c, E("leave"))), op=.62, slant=-.55, pupil=.85, mouth="sad", look=(0, .5), ear=(.5, .5))
    n = 1204 if t < wd("leave", 6) else 1205
    k = 2 if n == 1204 else 2; box(d, 62, 178, 298, 204, (24, 30, 58), (150, 170, 230)); ctext(d, 180, 184, f"TIMES LEFT ME: {n}", 2, (255, 255, 255) if n == 1204 else (255, 120, 120)); return im
def s_bird(t):
    c = wd("bird", 3) - .06; tint(DAY); hop = abs(math.sin(t * 7)) * 7; sing = (math.sin(t * 17) > 0) * 1.0
    if t < c:
        im = set_window().copy(); birdy(im, 92, 299, 1.7, hop, 0, sing); frame_window(im); back(Pen(im, 226, 478, 1.35), tph=t * (3 if t < wd("bird", 2) else 14), breath=math.sin(t * 3), turn=.05 * math.sin(t * 2)); return push(im, 1 + .1 * ph(t, S("bird"), c), 180, 320)
    im = rays(t * .3, (150, 26, 44), (176, 38, 54), 180, 300, 18); r = 1.5 * math.sin(t * 80)
    head(Pen(im, 180 + r, 306, 2.45 + .4 * ease(ph(t, c, E("bird")))), op=.72, slant=.62, pupil=.08, mouth="chatter", mo=.7 + .9 * (math.sin(t * 60) > 0), ear=(-.25, -.25)); return im
def s_glass2(t):
    t0 = S("glass2"); tint(DAY); im = set_window().copy(); u = ease(ph(t, t0 - .15, t0 + .1)); hit = t0 + .1; sq = 1 + .16 * math.exp(-max(0, t - hit) * 5) * (t > hit)
    birdy(im, 100, 296, 1.5, 0, .25 * ease(ph(t, t0 + .5, t0 + .8)), 0)
    z = lerp(1.3, 2.2, u); y = 330 + 26 * ease(ph(t, hit + .4, hit + 1.6)); p = Pen(im, 214, y, z, .08, sx=sq, sy=2 - sq)
    head(p, op=1 if t < t0 + .55 else .55, pupil=.6, look=(-.9, 0) if t < t0 + .5 else (0, .2), mouth="flat")
    for s in (-1, 1): paw(p, s * 48, 38, 15, pads=True)
    d = ImageDraw.Draw(im, "RGBA")
    for x in (40, 80, 250): d.polygon([(x, 0), (x + 24, 0), (x - 130, H), (x - 154, H)], fill=(255, 255, 255, 46))
    for i in range(3): d.ellipse([214 - 22 - i * 5, y + 38 - i * 3, 214 + 22 + i * 5, y + 60 + i * 3], fill=(255, 255, 255, 26))
    return shake(im, 7 * math.exp(-max(0, t - hit) * 12) * (t > hit), t)
def s_sun(t):
    t0, t1 = S("sun"), S("door") - .35; j = wd("sun", 7) - .08; u = ph(t, t0 + .5, j); im = set_living().copy(); d = ImageDraw.Draw(im)
    hops = u * 4; v = (int(hops) + ease(clamp((hops % 1) * 2.4 - 1.4))) / 4 if u < 1 else 1; bx = lerp(-10, 150, u); cx = lerp(84, 262, v)
    im2 = grade(im, (.8, .78, .86)); m = Image.new("L", (W, H), 0); dm = ImageDraw.Draw(m); dm.polygon([(bx + 18, 372), (bx + 176, 372), (bx + 210, 520), (bx - 6, 520)], fill=255); dm.rectangle([36, 130, 156, 250], fill=255)
    lit = grade(im, (1.25, 1.16, .92)); im2.paste(lit, (0, 0), m); im = im2; d = ImageDraw.Draw(im, "RGBA"); d.polygon([(44, 242), (148, 242), (bx + 176, 372), (bx + 18, 372)], fill=(255, 240, 170, 40))
    tint((1.0, .98, .9)); mv = 0 < (hops % 1) * 2.4 - 1.4 < 1 and u < 1
    p = Pen(im, cx, 478 - (4 * abs(math.sin(t * 30)) if mv else 0), 1.45)
    if t < j: loaf(p, math.sin(t * 3), dict(op=0 if not mv else .5, happy=True, pupil=.2, blush=True), tph=t * 2)
    else:
        loaf(p, math.sin(t * 3), dict(op=.55, pupil=.25, mouth="flat"), tph=t * 2); q = p.sub(0, -30); q.part([[(-5, -2), (5, -2), (3, 5), (8, 22), (0, 29), (-8, 22), (-3, 5)]], col=(70, 100, 200), sh=(46, 70, 160), hi=(120, 150, 240))
        k = clamp(pop(t, wd("sun", 10) - .05, .22), 0, 1.1); 
        if k > .5: d = ImageDraw.Draw(im); box(d, 82, 252, 302, 302, (255, 236, 170), (120, 80, 40), 3); ctext(d, 192, 260, "EMPLOYEE", 2, (150, 70, 40), None); ctext(d, 192, 280, "OF THE MONTH", 2, (150, 70, 40), None)
        im = push(im, 1 + .18 * ease(ph(t, j, j + .3)), 250, 400)
    return im
def s_door(t):
    a0, a1 = wd("door", 2) - .12, wd("door", 4) - .1; tint(EVE)
    if t < a0:
        im = grade(set_living(), EVE); k = t > S("door") + .25; curl(Pen(im, 180, 470, 1.6), math.sin(t * 3), dict(op=1 if k else 0, pupil=1, wide=1.1 if k else 1, look=(1, -.5), ear=(0, .35 * k * math.sin(t * 40))))
        if k: ctext(ImageDraw.Draw(im), 122, 330, "!", 7, (255, 240, 120))
        return im
    if t < a1:
        sh = int((t * 900) % 96); bg = grade(set_hall(), EVE); im = Image.new("RGB", (W, H)); im.paste(bg, (0, 0)); d = ImageDraw.Draw(im)
        for i in range(-1, 6): box(d, i * 96 - sh, 180, i * 96 - sh + 44, 240, (150, 96, 72), hi=(190, 130, 96))
        q = random.Random(int(t * 30))
        for _ in range(16): y = q.randint(140, 520); x = q.randint(-60, W); d.line([x, y, x + q.randint(50, 130), y], fill=(255, 246, 220), width=2)
        run(Pen(im, 165, 462, 1.75), t * 24, dict(op=1, wide=1.14, pupil=1, mouth="open", mo=1, ear=(-.35, -.35)), tph=t * 20); return im
    im = grade(set_hall(), EVE); r = rays(t, (255, 226, 140), (255, 240, 180), 190, 260); im.paste(r.crop((0, 0, W, 430)), (0, 0)); tint(DAY); door(im, 1, glow=(255, 250, 220))
    s = clamp(pop(t, a1, .3), 0, 1.06); x = 196; hbody(Pen(im, x, 430, 1.1 * max(.5, s)), 1, wave=t * 9); hface(Pen(im, x, 430 - 222 * max(.5, s), 1.1), 0, "grin", happy=True, blush=True)
    back(Pen(im, 100, 530 - abs(math.sin(t * 11)) * 24, 1.2), tph=t * 16, turn=.12); 
    for i in range(6): z = (t * .9 + i / 6) % 1; heart(im, 50 + (i * 61) % 280, 440 - z * 280, 10 * math.sin(z * 3.14))
    return im
def s_normal(t):
    t0 = S("normal"); im = grade(set_hall(), EVE); tint(EVE); door(im, 1, 40, 130, 184, 430); hbody(Pen(im, 116, 430, 1.05), 1 if t < t0 + .5 else .25, wave=t * 9); hface(Pen(im, 116, 219, 1.05), 1, "smile" if t < t0 + .6 else "flat", 1, (1, .4))
    u = clamp(pop(t, t0 - .1, .25), 0, 1.1); tail = 1.1 + .3 * math.sin(t * 2)
    sit(Pen(im, 256, 500, 1.7, sy=.7 + .3 * u), tph=tail, headkw=dict(op=.5 if t < t0 + .75 else .42, pupil=.22, look=(1 if t < wd("normal", 1) + .5 else -1, 0), mouth="flat"), hr=.06)
    return push(im, 1 + .1 * ph(t, t0 + .4, E("normal") + .4), 260, 330)
def s_blink(t):
    b = wd("blink", 6); c = wd("blink", 8) - .1; warm = (255, 196, 140)
    def bg(cx, cc=(120, 62, 70), c2=(134, 72, 76)):
        im = Image.new("RGB", (W, H), cc); d = ImageDraw.Draw(im)
        for r, col in ((330, c2), (240, (156, 88, 82)), (150, (184, 110, 90))): d.ellipse([cx - r, 300 - r, cx + r, 300 + r], fill=col)
        for i in range(12): x, y = (i * 97 + 20) % W, (i * 151 + int(t * 9)) % H; d.rectangle([x, y, x + 2, y + 2], fill=(255, 220, 150))
        return im
    tint((1.0, .92, .86))
    if t < c:
        im = bg(180); o = 1 - ease(ph(t, b, b + .55)) + ease(ph(t, b + .95, b + 1.5)); head(Pen(im, 180, 306 + math.sin(t * 2) * 2, 2.35 + .35 * ph(t, S("blink"), c)), op=o * .95, pupil=.9, happy=False, blush=t > b + .4, mouth="w", talk=.55); return im
    im = bg(180); q = Pen(im, 0, 0); a = t - c; q.part([[(-10, 396), (370, 396), (370, 660), (-10, 660)]], col=(196, 92, 96), hi=(230, 136, 130))
    o = 1 - ease(ph(t, c + .25, c + .7)) + ease(ph(t, c + 1.25, c + 1.7)); hface(Pen(im, 104, 300, 1.9), max(.0, o), "smile", 0, (.7, 0), blush=True); Pen(im, 104, 300, 1.9).part([[(-40, 90), (-34, 48), (-12, 38), (0, 46), (12, 38), (34, 48), (40, 90)]], col=(98, 140, 200), sh=(70, 104, 160))
    sit(Pen(im, 258, 450, 1.45), tph=t * 2, headkw=dict(op=o if o > .1 else 0, happy=True, pupil=.95, look=(-.8, 0), blush=True, talk=.6), hr=-.1)
    heart(im, 184, 206 - 10 * a, 30 * clamp(pop(t, wd("blink", 13) - .05, .3), 0, 1.15) * (1 + .06 * math.sin(t * 9))); return im
def s_zoom(t):
    t0 = S("zoom") - .1; a = t - t0; c = wd("zoom", 4) - .05; e = wd("zoom", 7) + .75; tint((.6, .66, 1))
    if c < t < c + .85:
        im = rays(t * 4, (40, 30, 90), (60, 40, 120)); head(Pen(im, 180 + 4 * math.sin(t * 70), 300, 2.5, .1 * math.sin(t * 30)), op=1, op2=.8, wide=1.18, pupil=1, look=(math.sin(t * 25), math.cos(t * 31)), mouth="yell", mo=1, glow=(214, 255, 120), ear=(-.4, .3)); return im
    im = grade(set_living(), (.4, .46, .84)); P = .62; n = int(a / P); u = a / P - n; fl = n % 2 == 1; y = [470, 400, 520, 440, 500, 420][n % 6]; X = lambda v: lerp(-130, 490, v if not fl else 1 - v)
    p = Pen(im, 0, 0); f = ph(t, t0 + 2.35, t0 + 2.75); q = Pen(im, 316, 470, 1.3, 1.5 * f * f); q.part([ell(-12, -62, 12, 26, -.4), ell(12, -62, 12, 26, .4), ell(0, -72, 11, 28)], col=(88, 176, 96), sh=(58, 132, 74)); q.part([[(-20, -40), (20, -40), (14, 0), (-14, 0)]], col=(206, 110, 74), sh=(160, 78, 56), hi=(236, 150, 110))
    d = ImageDraw.Draw(im)
    for i in range(9): x = X(u - .1 - i * .02); yy = y - 20 - i * 13; d.line([x - 60, yy, x + 60, yy], fill=(170, 180, 240), width=2)
    run(Pen(im, X(u), y, 1.7, flip=fl), t * 30, dict(op=1, wide=1.18, pupil=1, mouth="open", mo=1, glow=(214, 255, 120), ear=(-.4, -.4)), tph=t * 24)
    for i in range(7): z = ph(t, t0 + n * P + i * .03, t0 + n * P + .35 + i * .03); x = X(u) - (90 + i * 16) * (1 if not fl else -1); p.part(circles=[(x, y - 4 - 14 * z, 9 * (1 - z) + .1)], col=(210, 200, 220), out=None)
    return im
def s_legs(t):
    t0 = S("legs"); tint((.66, .72, 1)); im = grade(set_bed(), (.5, .56, .9)); bedset(im); br = math.sin(t * 1.9); aw = t > wd("legs", 7) - .1
    p = Pen(im, 70, 352, 1.3, -.32); hface(p, 0 if not aw else 1.1, "smile" if not aw else "flat", 1 if aw else 0, (1, .4), messy=True)
    q = Pen(im, 0, 0); q.part([[(86, 410), (120, 384), (200, 380 + br), (300, 384), (366, 392), (366, 470), (366, 640), (10, 640), (10, 470), (70, 440)]], col=(120, 134, 206), sh=None, hi=(160, 172, 232))
    for i in range(16): q.part([ell(40 + (i % 8) * 44, 470 + (i // 8) * 56 + (i % 2) * 24, 8, 8)], col=(150, 162, 226), out=None)
    dr = ease(ph(t, t0, t0 + .5)); curl(Pen(im, 246, lerp(300, 398, dr * dr), 1.35), br * 1.6)
    d = ImageDraw.Draw(im)
    for i in range(3): z = (t * .45 + i / 3) % 1; text(d, int(210 + z * 26 + 6 * math.sin(z * 8)), int(300 - z * 90), "Z", 2 + int(z * 2.9), (220, 230, 255))
    if aw and t < E("legs") + .8:
        k = clamp(pop(t, wd("legs", 7), .2), 0, 1); 
        if k > .5: box(d, 50, 236, 172, 262, (255, 255, 255), (46, 30, 40)); d.polygon([(84, 261), (98, 261), (86, 274)], fill=(255, 255, 255)); ctext(d, 111, 242, "I'M STUCK", 2, (60, 40, 60), None)
    return push(im, 1 + .08 * ph(t, t0, E("legs")), 210, 370)
def s_loop(t):
    t0 = S("loop") - .1; o = ease(ph(t, t0 + .05, t0 + .25)); o2 = ease(ph(t, t0 + .5, t0 + .65)); z = lerp(2.45, 2.75, ease(ph(t, t0 + .3, TOTAL))); return hug_eyes(t - TOTAL, z, max(0, o), max(0, o2))
SC = [(0, s_hook, "5:00 AM", "STARVING"), (S("bowl") - .1, s_bowl, "5:01 AM", "DYING"), (S("glass") - .1, s_glass, "5:02 AM", "EVIL"), (S("up") - .12, s_up, "5:03 AM", "INNOCENT"),
      (S("food") - .1, s_food, "7:00 AM", "IN LOVE"), (S("bites") - .1, s_bites, "7:01 AM", "OVER IT"), (S("shoes") - .1, s_shoes, "8:00 AM", "WORRIED"), (S("leave") - .1, s_leave, "8:01 AM", "ABANDONED"),
      (S("bird") - .1, s_bird, "10:00 AM", "KILLER"), (S("glass2") - .15, s_glass2, "10:01 AM", "EMBARRASSED"), (S("sun") - .1, s_sun, "1:00 PM", "EMPLOYED"), (S("door") - .1, s_door, "6:00 PM", "OVERJOYED"),
      (S("normal") - .1, s_normal, "6:01 PM", "TOTALLY FINE"), (S("blink") - .1, s_blink, "9:00 PM", "LOVED"), (S("zoom") - .1, s_zoom, "3:00 AM", "FERAL"), (S("legs") - .1, s_legs, "4:00 AM", "COZY"), (S("loop") - .1, s_loop, "4:59 AM", "SUSPICIOUS")]
# caption groups
def groups():
    G = []
    for l in N["lines"]:
        cur = []
        for w in l["words"]:
            if cur and (tw(" ".join(x[0] for x in cur + [w]), 3) > 292 or cur[-1][0][-1] in ".!?," or len(cur) == 4): G.append(cur); cur = []
            cur.append(w)
        G.append(cur)
    return [((g[0][1] - .06) * (i > 0), (G[i + 1][0][1] - .06 if i + 1 < len(G) else TOTAL), g) for i, g in enumerate(G)]
GR = groups()
def clean(w): return w.upper().replace("A.M.", "AM").replace("P.M.", "PM").rstrip(".,")
def outlined(d, x, y, s, sc, col):
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2, 4):
            if dx or dy: text(d, x + dx, y + dy, s, sc, (24, 14, 30), None)
    text(d, x, y, s, sc, col, None)
def hud(im, t, i):
    t0, _, ck, mood = SC[i]; d = ImageDraw.Draw(im)
    if ck == "4:59 AM" and t > wd("loop", 4): ck = "5:00 AM"; mood = "STARVING"
    if ck == "1:00 PM": m = int(ph(t, t0 + .6, S("sun") + 2.4) * 240) // 5 * 5; ck = f"{1 + m // 60}:{m % 60:02d} PM"
    w = tw(ck, 3) + 24; y = 64 - int(8 * math.exp(-(t - t0) * 14)) * (t0 > 0); x = 180 - w // 2
    h = int(ck.split(":")[0]) % 12 + 12 * ck.endswith("PM"); dark = h < 6 or h >= 20
    d.rectangle([x, y, x + w, y + 32], fill=(30, 26, 64) if dark else (255, 246, 220), outline=(24, 14, 30), width=2); ctext(d, 180, y + 6, ck, 3, (190, 214, 255) if dark else (210, 90, 50), None)
    s = "MOOD: " + mood; w2 = tw(s, 2) + 16; d.rectangle([180 - w2 // 2, y + 32, 180 + w2 // 2, y + 54], fill=(24, 14, 30)); text(d, 180 - w2 // 2 + 8, y + 36, "MOOD: ", 2, (200, 190, 210), None); text(d, 180 - w2 // 2 + 8 + tw("MOOD: ", 2) + 2, y + 36, mood, 2, (255, 214, 90), None)
def caption(im, t):
    for a, b, g in GR:
        if a <= t < min(b, g[-1][2] + .28):
            d = ImageDraw.Draw(im); ws = [clean(w[0]) for w in g]; full = " ".join(ws); sc = 4 if tw(full, 4) <= 290 else 3; x = 180 - tw(full, sc) // 2; y = 508 - 4 * sc - int(5 * math.exp(-(t - a) * 18))
            for k, w in enumerate(ws):
                nx = g[k + 1][1] if k + 1 < len(g) else 1e9; on = w and g[k][1] - .04 <= t < nx - .04; outlined(d, x, y, w, sc, (255, 220, 70) if on else (255, 255, 255)); x += (len(w) + 1) * 6 * sc
            return
MT = json.load(open(f"{HERE}/mouth.json"))
def frame(t):
    q = min(len(MT["open"]) - 1, int(t * 30) * 2); K.TALK[:] = MT["open"][q], MT["wide"][q]
    i = max(k for k, s in enumerate(SC) if t >= s[0] or k == 0); im = SC[i][1](t); a = t - SC[i][0]
    if i and a < .06: im = Image.blend(im, Image.new("RGB", (W, H), (255, 250, 235)), .35 * (1 - a / .06))
    hud(im, t, i); caption(im, t); return im
def job(a):
    k, f0, f1 = a; out = f"{BUILD}/part{k}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=1080:1920:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-tune", "animation", "-pix_fmt", "yuv420p", "-threads", "1", out], stdin=subprocess.PIPE)
    for f in range(f0, f1): p.stdin.write(frame(f / FPS).tobytes())
    p.stdin.close(); assert p.wait() == 0; return out
if __name__ == "__main__":
    if sys.argv[1] == "contact":
        ts = [float(x) for x in sys.argv[3:]]; ims = Pool(4).map(frame, ts); c = min(6, len(ims)); r = -(-len(ims) // c); sh = Image.new("RGB", (c * W, r * H))
        for i, m in enumerate(ims): sh.paste(m, (i % c * W, i // c * H))
        sh.save(f"{BUILD}/{sys.argv[2]}.png")
    else:
        n = int(TOTAL * FPS); k = 12; e = [n * i // k for i in range(k + 1)]
        with Pool(4) as p: parts = p.map(job, [(i, e[i], e[i + 1]) for i in range(k)], 1)
        open(f"{BUILD}/l.txt", "w").write("".join(f"file '{x}'\n" for x in parts)); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{BUILD}/l.txt", "-c", "copy", f"{BUILD}/silent.mp4"], check=True)
