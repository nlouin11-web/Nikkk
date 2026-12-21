"""v3: What happens when a mosquito bites you? (same dense pixel-anatomy style as v2)
usage: python render3.py contact [T ...] | video
"""
import math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw
from render import text, tw, ctext, clamp, lerp, ease, lc, dim
import render2 as R2
from render import path_len, path_at
R2.path_len, R2.path_at = path_len, path_at
from render2 import (BASE, SURF, EPI_B, DERM_B, FAT_T, FAT_B, VES1, VES2, W, H, S, FPS,
                     OUTDOOR, WOUND_O, nerve_y, draw_nerve, draw_neut, zoom, zmap, brackets, flash, ph)

BUILD = R2.BUILD
TOTAL = 42.0
PAD = 120
WORLD = np.vstack([np.full((PAD, W, 3), (9, 12, 16), np.uint8), BASE])
WHP = WORLD.shape[0]
YY, XX = np.mgrid[0:WHP, 0:W]
SP = SURF + PAD          # padded surface row
BX = 182                 # bite x

T_DIVE, T_IN = 3.4, 4.2
T_STY, T_SAL, T_FEED, T_LEAVE = 4.8, 7.0, 9.0, 13.0
T_MIN, T_ITCH, T_HRS, T_DAYS, T_OUT, T_END = 14.0, 21.0, 25.5, 30.0, 33.0, 36.5
TAGS = [(T_IN, 1, "SECONDS"), (T_FEED, 2, "2 MINUTES"), (T_MIN, 2, "MINUTES"), (T_HRS, 2, "HOURS"),
        (T_DAYS, 2, "DAYS"), (T_OUT, 2, "DAYS LATER")]

def P(x, y): return x, y + PAD   # world -> padded

# ---------- stylet path ----------
STY = [P(BX, SURF), P(BX + 2, 262), P(BX - 4, 296), P(BX + 3, 318), P(BX - 2, VES1 - 2)]
STY_C = R2.path_len(STY)
def sty_len(T):
    k = ease(ph(T, T_STY, T_SAL - 0.2))
    probe = 6 * math.sin((T - T_STY) * 9) * (1 - ph(T, T_SAL - 0.6, T_SAL)) if T_STY < T < T_SAL else 0
    L = STY_C[-1] * k + probe
    if T > T_LEAVE: L *= 1 - ease(ph(T, T_LEAVE, T_LEAVE + 0.5))
    return max(0, L)

def sty_tip(T): return R2.path_at(STY, STY_C, sty_len(T))

# ---------- swelling warp ----------
def bump_amp(T): return 15 * ease(ph(T, T_MIN + 3.2, T_MIN + 6.5)) * (1 - ease(ph(T, T_DAYS - 0.5, T_DAYS + 2.2)))
def redness(T): return ease(ph(T, T_MIN + 2.5, T_MIN + 6)) * (1 - ease(ph(T, T_HRS + 1, T_DAYS + 2.4)))
def Dx(x, T): return bump_amp(T) * np.exp(-((np.asarray(x, float) - BX) / 46.0) ** 2)
def Wy(y):
    y = np.asarray(y, float)
    return np.clip((FAT_B + PAD - y) / (FAT_B - SURF), 0, 1)
def lift(x, y, T): return float(Dx(x, T) * Wy(y))

def warped_world(T):
    a = bump_amp(T)
    w = WORLD
    if a > 0.3:
        src = np.clip((YY + Dx(XX, T) * Wy(YY)).astype(int), 0, WHP - 1)
        w = WORLD[src, XX]
    else:
        w = WORLD.copy()
    r = redness(T)
    if r > 0:
        m = (YY > SP - 30) & (YY < DERM_B + PAD) & (w.astype(int).sum(2) > 120)
        al = (r * 0.38 * np.exp(-((XX - BX) / 62.0) ** 2))[..., None] * m[..., None]
        w = (w * (1 - al) + np.array((255, 70, 90)) * al).astype(np.uint8)
    return w

# ---------- actors ----------
RNG = np.random.default_rng(8)
SAL = [(T_SAL + i * 0.03 + (0 if i < 50 else 2.0), RNG.uniform(0, 6.28), RNG.uniform(10, 34)) for i in range(64)]
MAST = [(BX + dx, y, RNG.uniform(0, 6.28)) for dx, y in ((-46, 282), (40, 278), (-22, 326), (30, 322), (-70, 314), (66, 310))]
GRAN = RNG.random((6, 14, 2))
LEAK = RNG.random((40, 3))
WBC3 = [(BX + RNG.uniform(-40, 40), VES1, RNG.uniform(0, 1)) for _ in range(7)]

def sal_pos(i, T):
    te, ang, dist = SAL[i]
    tip = R2.path_at(STY, STY_C, STY_C[-1] * (0.5 + 0.5 * (i % 7) / 6))
    k = 1 - math.exp(-(T - te) * 1.4)
    x = tip[0] + math.cos(ang) * dist * k
    y = tip[1] + math.sin(ang) * dist * k * 0.7
    return x, y

def sal_alive(i, T):
    if T < SAL[i][0]: return 0.0
    gone = T_HRS + 0.6 + (i % 16) * 0.22
    return clamp(1 - (T - gone) / 0.3)

def mosquito(d, hx, hy, fill=0.0, wing=0.0, bend=0.0, flying=False, sc=1.0, labium_to=None):
    def p(x, y): return hx + x * sc, hy + y * sc
    leg_c, band = (30, 30, 36), (230, 230, 236)
    # legs (feet on skin when landed)
    for (ax, ay), (kx, ky), (fx, fy) in (((14, -8), (-14, -38), (-40, 10)), ((18, -6), (6, -36), (-16, 10)),
                                         ((22, -6), (44, -40), (40, 10)), ((24, -8), (68, -34), (70, 10)),
                                         ((26, -10), (96, -30), (104, 6)), ((20, -10), (-30, -44), (-58, 4))):
        if flying: fy -= 14; fx = fx * 0.8
        pts = [p(ax, ay), p(kx, ky), p(fx, fy)]
        d.line(pts, fill=leg_c, width=max(1, int(2 * sc)))
        for k in range(1, 6):
            q = (pts[1][0] + (pts[2][0] - pts[1][0]) * k / 6, pts[1][1] + (pts[2][1] - pts[1][1]) * k / 6)
            if k % 2: d.point(q, fill=band)
    # wings
    for j, off in enumerate((0, 10)):
        ang = math.radians(-35 + off + (math.sin(wing) * 40 if flying else 0))
        cx, cy = p(30 + 30 * math.cos(ang), -28 + 30 * math.sin(ang))
        rx, ry = 34 * sc, 7 * sc
        pts = [(cx + math.cos(ang) * rx * math.cos(t) - math.sin(ang) * ry * math.sin(t),
                cy + math.sin(ang) * rx * math.cos(t) + math.cos(ang) * ry * math.sin(t)) for t in np.linspace(0, 6.28, 20)]
        d.polygon(pts, outline=(170, 190, 220))
        d.line([pts[0], pts[10]], fill=(120, 140, 170))
    # abdomen (swells + reddens)
    seg = 8
    for k in range(seg):
        u = k / (seg - 1)
        x, y = p(34 + 56 * u, -30 - 44 * u)
        wdt = (6 + 6 * fill * math.sin(math.pi * (0.2 + 0.8 * u))) * sc
        col = lc((70, 68, 76), (196, 34, 46), fill)
        d.ellipse([x - wdt, y - wdt * 0.9, x + wdt, y + wdt * 0.9], fill=col, outline=(20, 20, 24))
        if k % 2 == 0: d.arc([x - wdt, y - wdt * 0.9, x + wdt, y + wdt * 0.9], 200, 340, fill=band if fill < 0.6 else (250, 140, 140))
    # thorax with lyre markings
    x, y = p(18, -14)
    d.ellipse([x - 14 * sc, y - 11 * sc, x + 14 * sc, y + 11 * sc], fill=(76, 70, 66), outline=(20, 20, 24))
    d.arc([x - 8 * sc, y - 8 * sc, x + 2 * sc, y + 8 * sc], 100, 260, fill=band)
    d.arc([x - 2 * sc, y - 8 * sc, x + 8 * sc, y + 8 * sc], 280, 80, fill=band)
    # head, eye, antennae, palps
    d.ellipse([hx - 9 * sc, hy - 9 * sc, hx + 9 * sc, hy + 9 * sc], fill=(54, 52, 60), outline=(16, 16, 20))
    d.ellipse([hx - 5 * sc, hy - 8 * sc, hx + 7 * sc, hy + 4 * sc], fill=(36, 20, 28))
    d.point((hx + 2 * sc, hy - 5 * sc), fill=(140, 140, 190)); d.point((hx - 1 * sc, hy - 3 * sc), fill=(110, 110, 160))
    for ex, ey in ((-26, -30), (-16, -36)):
        d.line([p(-4, -6), p(ex, ey)], fill=(40, 40, 46))
        for k in range(1, 5):
            q = p(-4 + (ex + 4) * k / 5, -6 + (ey + 6) * k / 5); d.point((q[0] - 1, q[1] - 1), fill=(90, 90, 100))
    d.line([p(-4, 6), p(-12, 14)], fill=(50, 50, 56), width=max(1, int(2 * sc)))
    # labium (the sheath) - bends back as the stylets go in
    a = p(-3, 8)
    b = labium_to if labium_to is not None else p(-6, 34)
    mx, my = (a[0] + b[0]) / 2 - bend * 16 * sc, (a[1] + b[1]) / 2 + bend * 2
    pts = [(lerp(lerp(a[0], mx, u), lerp(mx, b[0], u), u), lerp(lerp(a[1], my, u), lerp(my, b[1], u), u)) for u in np.linspace(0, 1, 10)]
    d.line(pts, fill=(30, 28, 32), width=max(1, int(3 * sc)))
    d.line(pts, fill=(96, 90, 96), width=1)

def outdoor_mosq(d, T, x, y):
    wing = T * 60
    d.line([(x - 4, y - 1), (x + 5, y - 4)], fill=(30, 30, 36), width=2)
    d.ellipse([x + 3, y - 9, x + 10, y - 3], fill=(40, 40, 46))
    for s in (-1, 1):
        wy = y - 8 - 4 * abs(math.sin(wing + s))
        d.line([(x + 2, y - 4), (x + 8, wy)], fill=(210, 225, 240))
    for k in range(3):
        d.line([(x - 2 + k * 4, y - 1), (x - 4 + k * 5, y + 5)], fill=(30, 30, 36))
    d.line([(x - 4, y - 1), (x - 8, y + 3)], fill=(30, 30, 36))

def mosq_out_pos(T):
    k = ease(ph(T, 0.2, 2.2))
    x = lerp(400, WOUND_O[0] + 6, k) + math.sin(T * 7) * 10 * (1 - k)
    y = lerp(150, WOUND_O[1], k) + math.cos(T * 9) * 8 * (1 - k)
    return x, y

# ---------- labels ----------
LABELS = [
    (2.4, 3.3, "ONLY FEMALES BITE", lambda T: R2.WOUND_O, 196, 240),
    (5.0, 6.9, "6 NEEDLE-SHARP STYLETS", lambda T: sty_tip(T), 20, 60),
    (7.1, 8.9, "SALIVA STOPS CLOTTING", lambda T: (sal_pos(5, T)[0], sal_pos(5, T)[1]), 20, 60),
    (9.4, 12.8, "SIPS UP TO 3X ITS WEIGHT", lambda T: (BX + 110, SP - 110), 20, 60),
    (14.5, 16.3, "MAST CELLS DETECT SALIVA", lambda T: (MAST[0][0], MAST[0][1] + PAD - lift(MAST[0][0], MAST[0][1] + PAD, T)), 20, 60),
    (16.3, 17.9, "HISTAMINE RELEASED", lambda T: (MAST[1][0] + 10, MAST[1][1] + PAD - 8 - lift(MAST[1][0], MAST[1][1] + PAD, T)), 120, 60),
    (17.9, 19.4, "VESSELS LEAK FLUID", lambda T: (BX + 30, VES1 + PAD - 8 - lift(BX + 30, VES1 + PAD, T)), 20, 60),
    (19.4, 20.9, "THE BUMP", lambda T: (BX, SP - 6 - lift(BX, SP, T)), 200, 60),
    (21.4, 23.4, "ITCH SIGNAL TO BRAIN", lambda T: (60, nerve_y(60) + PAD - lift(60, nerve_y(60) + PAD, T)), 20, 60),
    (23.4, 25.3, "SCRATCHING = MORE HISTAMINE", lambda T: (BX, SP - 6 - lift(BX, SP, T)), 8, 60),
    (26.0, 29.6, "WHITE BLOOD CELLS CLEAN UP", lambda T: wbc_pos(0, T), 8, 60),
    (30.6, 32.8, "BACK TO NORMAL", lambda T: (BX, SP - 4), 160, 60),
    (34.0, 36.3, "BUMP GONE", lambda T: R2.WOUND_O, 196, 240),
]

def draw_labels(d, T, M=None, oy=0):
    for t0, t1, s, fn, lx, ly in LABELS:
        if not (t0 <= T < t1): continue
        ax, ay = fn(T)
        if M: ax, ay = M(ax, ay)
        else: ay -= oy
        k = T - t0
        g = ease(k / 0.25)
        n = int(k * 40)
        sw = tw(s, 2)
        tx = clamp(lx, 8, W - sw - 8); ty = ly
        endx = clamp(ax, tx + 4, tx + sw - 4)
        col = (240, 244, 248)
        d.line([(endx, ty + 16), (lerp(endx, ax, g), lerp(ty + 16, ay, g))], fill=col)
        d.rectangle([ax - 2, ay - 2, ax + 2, ay + 2], outline=col)
        text(d, tx, ty, s[:n], 2, col, (0, 0, 0))

def tag(d, T):
    cur = None
    for t0, n, s in TAGS:
        if T >= t0: cur = (t0, n, s)
    if not cur or T > T_END - 0.3: return
    t0, n, s = cur
    if T - t0 < 0.5 and int((T - t0) * 12) % 2: return
    x, y = 12, 26
    for i in range(n):
        d.polygon([(x + i * 8, y), (x + i * 8 + 7, y + 6), (x + i * 8, y + 12)], fill=(240, 244, 248))
    text(d, x + n * 8 + 6, y - 1, s, 2, (240, 244, 248), (0, 0, 0))

def wbc_pos(i, T):
    sx, sy, p0 = WBC3[i]
    tgt = sal_pos(i * 7 % 64, T)
    k = ease(ph(T, T_HRS + 0.2 + p0 * 0.5, T_HRS + 2.4 + p0 * 0.5))
    x = lerp(sx, tgt[0], k) + math.sin(T * 3 + i) * 2
    y = lerp(sy + PAD, tgt[1], k)
    return x, y - lift(x, y, T)

# ---------- tissue frame ----------
def tissue_frame(T):
    w = warped_world(T)
    img = Image.fromarray(w); d = ImageDraw.Draw(img)
    # flowing blood in vessels
    for vy, sp, n in ((VES1, 50, 22), (VES2, 40, 18)):
        for i in range(n):
            x = (i * 37.3 + T * sp) % (W + 20) - 10
            y = vy + PAD - lift(x, vy + PAD, T)
            d.ellipse([x - 2, y - 2, x + 2, y + 1], fill=(214, 50, 60), outline=(110, 10, 24))
    # nerve, drawn warped
    pts = [(x, y + PAD - lift(x, y + PAD, T)) for x in range(0, W + 1, 6) for y in [nerve_y(min(x, W - 1))]]
    d.line(pts, fill=(130, 90, 20), width=4); d.line(pts, fill=(226, 180, 64), width=2)
    # itch pulses
    if T_ITCH < T < T_HRS + 1.5:
        for j in range(5):
            s = ((T - T_ITCH) * 120 + j * 44) % 200
            x = BX - 10 - s
            if x < 0: continue
            y = nerve_y(x) + PAD - lift(x, nerve_y(x) + PAD, T)
            d.rectangle([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 210)); d.rectangle([x + 2, y - 1, x + 4, y + 1], fill=(255, 220, 80))
    # mast cells
    for i, (mx, my, p0) in enumerate(MAST):
        y0 = my + PAD; x0 = mx; y0 -= lift(x0, y0, T)
        td = T_MIN + 1.6 + i * 0.25
        k = ph(T, td, td + 2.5)
        d.ellipse([x0 - 8, y0 - 6, x0 + 8, y0 + 6], fill=lc((150, 96, 196), (120, 90, 150), k), outline=(70, 40, 100))
        d.ellipse([x0 - 3, y0 - 2, x0 + 2, y0 + 3], fill=(80, 40, 120))
        for g in range(14):
            gx, gy = GRAN[i, g]
            ang = gx * 6.28; rr = 2 + gy * 4
            if T < td:
                d.point((x0 + math.cos(ang) * rr, y0 + math.sin(ang) * rr * 0.7), fill=(60, 20, 90))
            else:
                dist = rr + 34 * (1 - math.exp(-(T - td) * 0.9))
                fade = 1 - ph(T, T_HRS + 1, T_DAYS)
                if fade <= 0: continue
                c = dim((255, 200, 60), 0.4 + 0.6 * fade)
                d.rectangle([x0 + math.cos(ang) * dist - 1, y0 + math.sin(ang) * dist * 0.7 - 1,
                             x0 + math.cos(ang) * dist + 1, y0 + math.sin(ang) * dist * 0.7 + 1], fill=c)
    # plasma leaking from vessel
    lk = ph(T, T_MIN + 3.4, T_MIN + 6)
    lf = 1 - ph(T, T_DAYS - 0.5, T_DAYS + 2)
    if lk > 0 and lf > 0:
        for i, (a, b, c) in enumerate(LEAK):
            if i / len(LEAK) > lk: continue
            x = BX + (a - 0.5) * 110
            y = VES1 + PAD - 6 - b * 50 * (0.5 + 0.5 * lk)
            y -= lift(x, y, T)
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=lc((60, 30, 40), (150, 206, 255), lf), outline=(90, 140, 200))
    # saliva
    for i in range(len(SAL)):
        a = sal_alive(i, T)
        if a <= 0: continue
        if i >= 50 and T < T_FEED: continue
        x, y = sal_pos(i, T); y -= lift(x, y, T)
        r = 2 * a
        d.ellipse([x - r, y - r, x + r, y + r], fill=(150, 232, 110), outline=(60, 130, 50))
    # white blood cells
    if T_HRS < T < T_DAYS + 0.8:
        for i in range(len(WBC3)):
            if T < T_HRS + WBC3[i][2] * 0.5: continue
            if T > T_DAYS and (T - T_DAYS) * 2 > i * 0.25 + 0.3: continue
            x, y = wbc_pos(i, T)
            draw_neut(d, x, y, i)
    # stylets
    L = sty_len(T)
    if L > 0:
        pts = []
        s = 0.0
        while s <= L:
            q = R2.path_at(STY, STY_C, s); pts.append((q[0], q[1])); s += 2
        if len(pts) > 1:
            d.line(pts, fill=(28, 26, 30), width=3); d.line(pts, fill=(130, 120, 130), width=1)
        # blood drawn up the stylet while feeding
        if T_FEED < T < T_LEAVE:
            for j in range(9):
                q = ((T - T_FEED) * 1.8 + j / 9) % 1
                pq = R2.path_at(STY, STY_C, L * (1 - q))
                d.rectangle([pq[0] - 1, pq[1] - 1, pq[0] + 1, pq[1] + 1], fill=(230, 50, 60))
        # vessel cue
        if T_STY + 1.5 < T < T_LEAVE:
            tip = sty_tip(T)
            if tip[1] > VES1 + PAD - 8:
                d.ellipse([tip[0] - 5, tip[1] - 4, tip[0] + 5, tip[1] + 4], outline=(255, 150, 160))
    # mosquito
    if T < T_LEAVE + 1.4:
        fl = ease(ph(T, T_LEAVE + 0.4, T_LEAVE + 1.4))
        fill = ease(ph(T, T_FEED, T_LEAVE))
        hx, hy = BX + 10 + fl * 160, SP - 18 - fl * 300
        bend = ease(ph(T, T_STY, T_SAL)) * (1 - ease(ph(T, T_LEAVE, T_LEAVE + 0.4)))
        lab_to = (BX, SP - 2) if fl == 0 else None
        mosquito(d, hx, hy, fill, T * 70, bend, flying=fl > 0, sc=1.6, labium_to=lab_to)
    # crop
    oy = int(round(lerp(70, 58, ease(ph(T, T_IN, T_OUT)))))
    view = img.crop((0, oy, W, oy + H)); vd = ImageDraw.Draw(view)
    draw_labels(vd, T, oy=oy)
    tag(vd, T)
    return view

# ---------- outdoor ----------
def outdoor(T, after=False):
    img = R2.outdoor_frame(T, scar=False) if False else Image.fromarray(OUTDOOR.copy())
    d = ImageDraw.Draw(img)
    for i, (x, y, r) in enumerate(R2.CLOUDS):
        cx = (x + T * (3 + i)) % (W + 80) - 40
        if cx > 200:
            for dx, dy, rr in ((0, 0, r), (-r * .8, 4, r * .7), (r * .8, 5, r * .6)):
                d.rectangle([cx + dx - rr, y + dy - rr * .35, cx + dx + rr, y + dy + rr * .35], fill=(250, 252, 250))
    a = np.asarray(img).copy(); o = OUTDOOR
    keep = ~((o[:, :, 2] > 180) & (YY[:H] < 300)); a[keep] = o[keep]
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    if after:
        x, y = WOUND_O
        d.point((x, y), fill=(236, 170, 150))
    return img

END = [(0.3, 3, "ONLY FEMALES BITE", (255, 255, 255)), (0.8, 2, "THEY NEED BLOOD", (220, 228, 240)), (1.0, 2, "TO MAKE EGGS", (220, 228, 240)),
       (1.8, 2, "SOME SPREAD MALARIA,", (255, 140, 140)), (2.0, 2, "DENGUE & ZIKA", (255, 140, 140)),
       (2.9, 3, "USE REPELLENT", (255, 214, 90)), (3.3, 3, "DON'T SCRATCH", (255, 214, 90))]

def frame(T):
    if T < T_IN:
        img = outdoor(T)
        zs = 1 + 0.16 * ease(T / T_DIVE)
        img = zoom(img, *WOUND_O, zs); M = zmap(*WOUND_O, zs)
        d = ImageDraw.Draw(img)
        mx, my = M(*mosq_out_pos(T))
        outdoor_mosq(d, T, mx, my)
        wx, wy = M(*WOUND_O)
        if T > 2.2: brackets(d, wx, wy, (T - 2.2) / 0.4)
        draw_labels(d, T, M=M)
        n = int(T * 30)
        if T < T_DIVE:
            d.rectangle([0, 52, W, 124], fill=(8, 12, 18))
            ctext(d, 180, 66, "WHAT HAPPENS WHEN"[:n], 2, (255, 255, 255), (20, 30, 40))
            ctext(d, 180, 92, "A MOSQUITO BITES?"[:max(0, n - 17)], 3, (255, 230, 120), (20, 30, 40))
        if T > T_DIVE:
            k = (T - T_DIVE) / (T_IN - T_DIVE)
            img = zoom(img, wx, wy, 1 + 14 * ease(k) ** 2)
            img = flash(img, (k - 0.6) / 0.4)
        return img
    if T < T_OUT:
        img = tissue_frame(T)
        if T < T_IN + 0.3: img = flash(img, 1 - (T - T_IN) / 0.3)
        if T > T_OUT - 0.25: img = flash(img, (T - (T_OUT - 0.25)) / 0.25)
        return img
    k = T - T_OUT
    img = outdoor(T, after=True)
    zs = 1 + 5 * (1 - ease(k / 0.9)) + 0.22 * ease((k - 0.9) / 8)
    img = zoom(img, *WOUND_O, zs); M = zmap(*WOUND_O, zs)
    d = ImageDraw.Draw(img)
    wx, wy = M(*WOUND_O)
    if k > 0.8 and T < T_END: brackets(d, wx, wy, (k - 0.8) / 0.4)
    draw_labels(d, T, M=M)
    if T < T_END: tag(d, T)
    if k < 0.3: img = flash(img, 1 - k / 0.3)
    if T >= T_END:
        e = T - T_END
        a = np.asarray(img).astype(np.float32) * (1 - 0.72 * ease(e / 0.6))
        img = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(img)
        y = 150
        for t0, sc, s, col in END:
            if e > t0: ctext(d, 180, y, s[:int((e - t0) * 40)], sc, col, (0, 0, 0))
            y += 7 * sc + (18 if sc == 3 else 10)
            if t0 in (0.3, 1.0, 2.0): y += 20
    if T > TOTAL - 0.4:
        img = Image.fromarray((np.asarray(img).astype(np.float32) * clamp((TOTAL - T) / 0.4)).astype(np.uint8))
    return img

def render_range(args):
    f0, f1, out = args
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W*S}x{H*S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                          "-preset", "medium", "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(np.asarray(frame(f / FPS)).repeat(S, 0).repeat(S, 1).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "contact":
        ts = [float(x) for x in sys.argv[2:]] or [1.2, 2.8, 5.5, 8.0, 11.0, 13.6, 15.5, 17.0, 19.8, 22.0, 24.0, 27.5, 31.5, 34.5, 39.5, 41.5]
        cols = 8; rows = (len(ts) + cols - 1) // cols
        sheet = Image.new("RGB", (W * cols, H * rows))
        for i, T in enumerate(ts): sheet.paste(frame(T), ((i % cols) * W, (i // cols) * H))
        sheet.save(os.path.join(BUILD, "contact3.png"))
    elif mode == "video":
        from multiprocessing import Pool
        n = int(round(TOTAL * FPS)); k = 4
        chunks = [(i * n // k, (i + 1) * n // k, os.path.join(BUILD, f"v3part{i}.mp4")) for i in range(k)]
        with Pool(k) as pool: parts = pool.map(render_range, chunks)
        with open(os.path.join(BUILD, "v3parts.txt"), "w") as fh:
            for pth in parts: fh.write(f"file '{pth}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        os.path.join(BUILD, "v3parts.txt"), "-c", "copy", os.path.join(BUILD, "video3.mp4")], check=True)
        print("frames", n)
