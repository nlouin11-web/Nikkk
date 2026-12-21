"""v2: dense 'pixel-anatomy documentary' style.
Outdoor bookends -> full-frame tissue cross-section -> fast-forward healing.

usage: python render2.py preview T ...   | contact | video
"""
import math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw
from render import text, tw, ctext, BAYER, clamp, lerp, ease, lc, dim

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build"); os.makedirs(BUILD, exist_ok=True)
W, H, S, FPS = 360, 640, 3, 60
WH = 680                      # world height of the tissue cross-section
TOTAL = 47.0

# ---------------- timeline (seconds) ----------------
T_DIVE, T_TISSUE = 3.6, 4.4
T_TEAR = 7.4
T_MIN, T_HRS, T_DAYS, T_WEEKS, T_MONTHS = 11.4, 17.0, 21.0, 26.5, 32.5
T_OUT2, T_END = 37.0, 41.0
TAGS = [(T_TISSUE, 1, "HEALTHY TISSUE"), (T_TEAR, 1, "SECONDS"),
        (T_MIN, 2, "MINUTES"), (T_HRS, 2, "HOURS"), (T_DAYS, 2, "DAYS"), (T_WEEKS, 2, "WEEKS"),
        (T_MONTHS, 2, "MONTHS"), (T_OUT2, 2, "MONTHS LATER")]
# (start, end, text, world-x, world-y, label-x, label-y)   label y is screen space
LABELS = [
    (1.3, 3.5, "STAB WOUND", None, None, 196, 250),
    (4.7, 5.5, "EPIDERMIS", 120, 228, 30, 120),
    (5.5, 6.2, "DERMIS", 230, 300, 200, 120),
    (6.2, 6.8, "FAT", 120, 390, 40, 120),
    (6.8, 7.4, "MUSCLE", 250, 500, 210, 120),
    (8.2, 9.6, "TORN BLOOD VESSEL", 160, 336, 30, 120),
    (9.6, 11.3, "PAIN SIGNALS", 90, 312, 20, 120),
    (12.3, 13.8, "PLATELETS", 205, 336, 160, 120),
    (13.8, 15.4, "FIBRIN MESH", 175, 300, 30, 120),
    (15.4, 16.9, "SCAB", 200, 192, 190, 120),
    (17.5, 19.0, "NEUTROPHILS", 0, 0, 30, 120),
    (19.0, 20.8, "BACTERIA", 0, 0, 180, 120),
    (21.6, 23.8, "MACROPHAGES", 0, 0, 30, 120),
    (23.8, 26.3, "FIBROBLASTS", 0, 0, 170, 120),
    (27.3, 29.4, "NEW TISSUE", 180, 470, 30, 120),
    (29.4, 32.3, "NEW BLOOD VESSELS", 175, 350, 120, 120),
    (33.0, 34.6, "NEW SKIN", 180, 230, 40, 120),
    (35.2, 36.9, "SCAR TISSUE", 180, 380, 160, 120),
    (38.0, 40.8, "SCAR", None, None, 210, 250),
]

def ph(T, a, b): return clamp((T - a) / (b - a))

# ---------------- helpers ----------------
def voronoi(h, w, n, seed, jitter=None):
    rng = np.random.default_rng(seed)
    pts = rng.random((n, 2)) * [w, h]
    yy, xx = np.mgrid[0:h, 0:w]
    d = (xx[..., None] - pts[:, 0]) ** 2 + (yy[..., None] - pts[:, 1]) ** 2
    idx = np.argsort(d, axis=2)
    lab = idx[..., 0]
    d1 = np.sqrt(np.take_along_axis(d, idx[..., :1], 2)[..., 0])
    d2 = np.sqrt(np.take_along_axis(d, idx[..., 1:2], 2)[..., 0])
    return lab, d2 - d1, d1, pts

def smooth_noise(n, seed, scale=8.0, amp=1.0):
    rng = np.random.default_rng(seed)
    k = rng.standard_normal(n // int(scale) + 3)
    xs = np.arange(n) / scale
    i = xs.astype(int); f = xs - i; f = f * f * (3 - 2 * f)
    return (k[i] * (1 - f) + k[i + 1] * f) * amp

# ---------------- tissue world ----------------
SURF, EPI_B, DERM_B, FAT_T, FAT_B, FASC_B, MUS_B, BONE_B = 200, 258, 352, 356, 420, 432, 588, 632
VES1, VES2 = 337, 426
TIP = 576

def build_base():
    a = np.zeros((WH, W, 3), np.uint8); a[:] = (9, 12, 16)
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    xs = np.arange(W)
    wave = (EPI_B + 7 * np.sin(xs / 15.0)).astype(int)
    # dermis background
    d.rectangle([0, SURF, W, DERM_B], fill=(168, 70, 86))
    # papillary dermis: dark red with capillary loops under wave crests
    for x in range(W):
        d.line([(x, wave[x]), (x, wave[x] + 22)], fill=(122, 30, 46))
    for k in range(-1, 26):
        cx = int(k * 15 * math.pi / math.pi * 1.0 * 2 + 8) if False else int((k + 0.75) * 2 * math.pi * 15) // 2
    crests = [int(15 * (math.pi / 2 + 2 * math.pi * k) + 0) for k in range(-1, 5)]
    crests = [int(15 * (3 * math.pi / 2 + 2 * math.pi * k)) for k in range(0, 5)]
    for cx in [x for x in range(4, W, 47)]:
        top = EPI_B - 4
        for off, col in ((0, (90, 16, 30)), (1, (176, 36, 52))):
            d.line([(cx - 4 + off, top + 26), (cx - 4 + off, top + 2), (cx + 4 - off, top + 2), (cx + 4 - off, top + 26)], fill=col, width=2)
    # reticular dermis collagen
    for i in range(160):
        x = rng.integers(0, W); y = rng.integers(wave.max() + 18, DERM_B - 4)
        L = rng.integers(6, 16)
        d.line([(x, y), (x + L, y + rng.integers(-2, 3))], fill=(196, 104, 118))
    # glands
    for gx in (70, 300):
        d.ellipse([gx - 9, 318, gx + 9, 332], fill=(214, 140, 150), outline=(140, 60, 80))
        for k in range(4): d.ellipse([gx - 6 + k * 3, 321, gx - 3 + k * 3, 325], outline=(240, 190, 200))
    # vessel 1 (dermal) and vessel 2 (fascia)
    for vy, r in ((VES1, 6), (VES2, 5)):
        d.rectangle([0, vy - r, W, vy + r], fill=(96, 12, 26))
        d.rectangle([0, vy - r + 2, W, vy + r - 2], fill=(150, 22, 38))
        d.line([(0, vy - r), (W, vy - r)], fill=(214, 120, 130))
        d.line([(0, vy + r), (W, vy + r)], fill=(70, 8, 20))
    # epidermis: packed keratinocytes
    for x in range(W):
        d.line([(x, SURF), (x, wave[x])], fill=(214, 120, 150))
    rowy = SURF + 6; row = 0
    while rowy < EPI_B + 8:
        flat = clamp(1 - (rowy - SURF) / 34)
        rx = 8; ry = int(lerp(8, 3, flat))
        off = (row % 2) * 6
        for cx in range(-8 + (row % 2) * 8, W + 8, 16):
            if rowy - ry > wave[clamp(cx, 0, W - 1)] - 2: continue
            c1 = lc((238, 150, 178), (246, 196, 210), flat)
            d.ellipse([cx - rx, rowy - ry, cx + rx, rowy + ry], fill=c1, outline=(170, 70, 110))
            if ry > 3:
                d.ellipse([cx - 4, rowy - 4, cx + 4, rowy + 4], outline=(252, 214, 226))
                d.rectangle([cx - 1, rowy - 1, cx + 1, rowy + 1], fill=(150, 50, 96))
        rowy += 2 * ry - 1 if ry > 3 else 6; row += 1
    # basement membrane
    for x in range(W - 1):
        d.line([(x, wave[x]), (x + 1, wave[x + 1])], fill=(250, 232, 236), width=2)
    # stratum corneum
    d.rectangle([0, SURF - 4, W, SURF + 1], fill=(240, 196, 206))
    for y in (SURF - 3, SURF - 1): d.line([(0, y), (W, y)], fill=(252, 226, 232))
    # subcutaneous fat: voronoi adipocytes
    h = FAT_B - FAT_T
    lab, edge, d1, pts = voronoi(h, W, 70, 5)
    reg = np.asarray(img).copy()
    fat = np.zeros((h, W, 3)); fat[:] = (238, 196, 84)
    fat[d1 < 5] = (250, 220, 120)
    fat[edge < 2.2] = (214, 128, 128)
    fat[edge < 1.0] = (170, 70, 90)
    reg[FAT_T:FAT_B] = fat
    # fascia
    reg[FAT_B:FASC_B] = (214, 150, 150)
    reg[FAT_B:FAT_B + 1] = (240, 200, 196)
    # muscle fascicles
    mus = np.zeros((MUS_B - FASC_B, W, 3)); mus[:] = (90, 14, 28)
    reg[FASC_B:MUS_B] = mus
    img = Image.fromarray(reg); d = ImageDraw.Draw(img)
    for vy, r in ((VES2, 5),):
        d.rectangle([0, vy - r, W, vy + r], fill=(96, 12, 26))
        d.rectangle([0, vy - r + 2, W, vy + r - 2], fill=(150, 22, 38))
        d.line([(0, vy - r), (W, vy - r)], fill=(230, 160, 160))
    y = FASC_B + 2; k = 0
    while y < MUS_B - 6:
        hgt = 12
        x = -int(rng.integers(0, 40))
        while x < W:
            L = int(rng.integers(70, 150))
            d.rounded_rectangle([x, y, x + L, y + hgt], radius=5, fill=(174, 38, 52), outline=(110, 18, 34))
            d.line([(x + 4, y + 2), (x + L - 4, y + 2)], fill=(214, 76, 88))
            d.line([(x + 4, y + hgt - 2), (x + L - 4, y + hgt - 2)], fill=(132, 24, 40))
            for sx in range(x + 4, x + L - 4, 3):
                d.point((sx, y + 5), fill=(150, 30, 46)); d.point((sx + 1, y + 8), fill=(150, 30, 46))
            for nx in range(x + 10, x + L - 8, int(rng.integers(18, 30))):
                d.line([(nx, y + 6), (nx + 3, y + 6)], fill=(150, 160, 96))
            x += L + 2
        if k % 3 == 2:
            for cx in range(int(rng.integers(0, 30)), W, 37):
                d.ellipse([cx, y + hgt, cx + 3, y + hgt + 2], fill=(220, 50, 60))
        y += hgt + 2; k += 1
    # bone: periosteum + cortical with osteon canals
    d.rectangle([0, MUS_B, W, BONE_B], fill=(232, 220, 196))
    d.line([(0, MUS_B), (W, MUS_B)], fill=(214, 170, 110), width=2)
    for i in range(140):
        x = rng.integers(0, W); yy = rng.integers(MUS_B + 5, BONE_B - 3)
        d.line([(x, yy), (x + rng.integers(4, 10), yy)], fill=(176, 40, 50) if i % 3 else (200, 190, 170))
    reg = np.asarray(img).copy()
    hb = WH - BONE_B
    lab2, edge2, d12, _ = voronoi(hb, W, 60, 9)
    mar = np.zeros((hb, W, 3)); mar[:] = (150, 30, 44)
    mar[d12 < 3] = (200, 160, 90)
    mar[edge2 < 2.5] = (238, 226, 204)
    reg[BONE_B:] = mar
    reg[BONE_B:BONE_B + 2] = (200, 186, 160)
    return reg, wave

BASE, WAVE = build_base()
NERVE = [(0, 300), (60, 292), (110, 306), (160, 296), (200, 304), (250, 294), (300, 306), (360, 298)]

def draw_nerve(d, oy, cut=False):
    pts = [(x, y - oy) for x, y in NERVE]
    d.line(pts, fill=(130, 90, 20), width=4)
    d.line(pts, fill=(226, 180, 64), width=2)
    for x, y in pts[1:-1]:
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(240, 200, 90), outline=(140, 100, 30))

def nerve_y(x):
    for i in range(len(NERVE) - 1):
        (x0, y0), (x1, y1) = NERVE[i], NERVE[i + 1]
        if x0 <= x <= x1: return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return NERVE[-1][1]

# ---------------- wound tract ----------------
YY, XX = np.mgrid[0:WH, 0:W]
_nl = smooth_noise(WH, 11, 6, 2.2); _nr = smooth_noise(WH, 12, 6, 2.2)
def tract_hw(y):
    return np.where((y >= SURF - 5) & (y <= TIP), 2 + 32 * np.clip((TIP - y) / (TIP - SURF), 0, 1) ** 0.9, -1)
HW = tract_hw(np.arange(WH).astype(float))
LEFT = 180 - HW - _nl; RIGHT = 180 + HW + _nr

def tract_mask(k):
    L = 180 - (180 - LEFT) * k; R = 180 + (RIGHT - 180) * k
    m = (XX >= L[:, None]) & (XX <= R[:, None]) & (HW[:, None] > 0)
    return m

FULL = tract_mask(1.0)
edge_ring = FULL & ~np.roll(FULL, 2, 1) | FULL & ~np.roll(FULL, -2, 1)

# RBC pile with fill order
def build_rbc_layer():
    lay = Image.new("RGBA", (W, WH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    idm = Image.new("I", (W, WH), 0); di = ImageDraw.Draw(idm)
    rng = np.random.default_rng(17)
    pos = []
    for y in range(SURF - 3, TIP + 2, 3):
        off = (y // 3 % 2) * 2.5
        x = 120 + off
        while x < 240:
            if FULL[min(y, WH - 1), int(x)]: pos.append((x + rng.random() - .5, y))
            x += 5
    n = len(pos)
    order = np.zeros(n + 1)
    vals = []
    for i, (x, y) in enumerate(pos):
        o = (TIP - y) / (TIP - SURF) * 0.8 + rng.random() * 0.25
        vals.append(o)
    vals = np.array(vals); vals = (vals - vals.min()) / (vals.max() - vals.min())
    order[1:] = vals
    clear = np.ones(n + 1); clear[1:] = rng.random(n)
    for i, (x, y) in enumerate(pos):
        sh = rng.integers(0, 3)
        base = [(176, 28, 46), (150, 22, 40), (196, 40, 56)][sh]
        d.ellipse([x - 3, y - 2, x + 3, y + 2], fill=base + (255,), outline=(100, 10, 26, 255))
        d.point((x, y), fill=(232, 96, 104, 255))
        di.ellipse([x - 3, y - 2, x + 3, y + 2], fill=i + 1)
    return np.asarray(lay), np.asarray(idm).astype(np.int32), order, clear, n
RBCL, RBCI, RBC_ORD, RBC_CLR, NRBC = build_rbc_layer()

FIB = np.random.default_rng(23).random((90, 3))
SCARBASE = (BASE.astype(np.float32) * 0.5 + np.array((236, 186, 184)) * 0.5)
SCARBASE[:EPI_B + 10] = BASE[:EPI_B + 10] * 0.8 + np.array((250, 220, 226)) * 0.2
for y in range(EPI_B + 12, TIP, 4): SCARBASE[y] = SCARBASE[y] * 0.92 + np.array((255, 240, 236)) * 0.08
SCARBASE = SCARBASE.astype(np.uint8)

# ---------------- outdoor scene ----------------
def build_outdoor(seed=1):
    a = np.zeros((H, W, 3), np.uint8)
    for y in range(0, 300):
        k = y / 300
        c = lc((94, 196, 208), (222, 244, 236), k)
        a[y] = c
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    # far hills
    for i, (base, col, amp, fr) in enumerate(((210, (140, 186, 170), 26, 70), (236, (86, 160, 96), 18, 45))):
        pts = [(0, H)] + [(x, base - amp * (0.5 + 0.5 * math.sin(x / fr + i * 2)) - 6 * math.sin(x / 13)) for x in range(0, W + 4, 4)] + [(W, H)]
        d.polygon(pts, fill=col)
    # tree clumps
    rng = np.random.default_rng(seed)
    for cx in range(150, W + 30, 34):
        cy = 252 - rng.integers(0, 30); r = int(rng.integers(20, 30))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(56, 132, 64))
        d.ellipse([cx - r + 5, cy - r + 3, cx + r - 10, cy + r - 12], fill=(84, 168, 80))
        d.ellipse([cx - r + 9, cy - r + 6, cx - 2, cy - 4], fill=(132, 204, 106))
    d.rectangle([0, 282, W, 318], fill=(96, 176, 74))
    for i in range(120):
        x = rng.integers(0, W); y = rng.integers(284, 316)
        d.point((x, y), fill=(136, 206, 96) if i % 4 else (250, 240, 150))
    d.rectangle([0, 318, W, 330], fill=(130, 136, 130)); d.rectangle([0, 330, W, 334], fill=(90, 96, 92))
    for x in range(0, W, 46): d.line([(x, 318), (x, 330)], fill=(100, 104, 100))
    # cobblestone ground
    reg = np.asarray(img).copy()
    hgt = H - 334
    lab, edge, d1, _ = voronoi(hgt, W, 120, 4)
    g = np.zeros((hgt, W, 3)); g[:] = (58, 62, 60)
    g[d1 < 6] = (66, 70, 66)
    mossy = (lab % 5 == 0) & (edge < 4)
    g[mossy] = (56, 82, 52)
    g[edge < 1.6] = (30, 32, 32)
    reg[334:] = g
    img = Image.fromarray(reg); d = ImageDraw.Draw(img)
    # grass tuft bottom right
    for i in range(40):
        x = 300 + rng.integers(0, 70); y = H
        d.line([(x, y), (x + rng.integers(-8, 8), y - rng.integers(20, 70))], fill=(80, 170, 70) if i % 2 else (50, 130, 50), width=2)
    # leg: thigh with cel shading
    ys = np.array([150, 200, 260, 340, 420, 500, 560, 600, 640])
    xr = np.array([206, 214, 222, 226, 222, 212, 206, 214, 212])
    edge_x = np.interp(np.arange(H), ys, xr)
    reg = np.asarray(img).copy()
    dist = edge_x[:, None] - np.arange(W)[None, :]
    yy = np.arange(H)[:, None]
    leg = (dist > 0) & (yy > 170)
    skin = np.zeros((H, W, 3)); skin[:] = (240, 182, 150)
    skin[dist < 70] = (246, 196, 166)
    skin[(dist > 50) & (dist < 66)] = (252, 214, 188)
    skin[dist < 22] = (226, 156, 128)
    skin[dist < 10] = (204, 132, 112)
    skin[dist > 150] = (226, 162, 134)
    skin[dist < 2.5] = (110, 56, 46)
    reg[leg] = skin[leg]
    img = Image.fromarray(reg); d = ImageDraw.Draw(img)
    # shorts
    shorts = [(-5, -5), (186, -5), (206, 60), (222, 150), (226, 186), (180, 196), (100, 190), (-5, 200)]
    d.polygon(shorts, fill=(196, 178, 132), outline=(90, 70, 40))
    d.line([(-5, 200), (100, 190), (180, 196), (226, 186)], fill=(90, 70, 40), width=3)
    d.polygon([(150, 40), (206, 60), (220, 150), (190, 120)], fill=(170, 150, 104))
    d.line([(60, 90), (130, 150), (160, 170)], fill=(160, 140, 96), width=3)
    d.line([(20, 60), (90, 110)], fill=(214, 198, 156), width=3)
    d.rectangle([-5, 176, 226, 182], fill=(180, 160, 116))
    return np.asarray(img).copy()

OUTDOOR = build_outdoor()
CLOUDS = [(40, 40, 30), (220, 70, 22), (300, 30, 26), (120, 100, 18)]
WOUND_O = (150, 330)

def outdoor_frame(T, scar=False):
    img = Image.fromarray(OUTDOOR.copy()); d = ImageDraw.Draw(img)
    # clouds (behind leg region only matters right side)
    for i, (x, y, r) in enumerate(CLOUDS):
        cx = (x + T * (3 + i)) % (W + 80) - 40
        for dx, dy, rr in ((0, 0, r), (-r * .8, 4, r * .7), (r * .8, 5, r * .6)):
            d.rectangle([cx + dx - rr, y + dy - rr * .35, cx + dx + rr, y + dy + rr * .35], fill=(250, 252, 250))
    # redraw leg/shorts over clouds: paste original where leg/shorts (non-sky)
    a = np.asarray(img).copy(); o = OUTDOOR
    sky = (YY[:H] < 300)
    legmask = ~((o[:, :, 2] > 180) & sky)  # crude: keep non-sky pixels from original
    a[legmask] = o[legmask]
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    x, y = WOUND_O
    if not scar:
        d.ellipse([x - 9, y - 7, x + 9, y + 7], fill=(226, 140, 130))
        d.ellipse([x - 6, y - 4, x + 6, y + 4], fill=(212, 110, 104))
        d.polygon([(x - 5, y + 2), (x + 4, y - 3), (x + 5, y - 1), (x - 4, y + 3)], fill=(90, 14, 26))
        d.line([(x - 4, y + 2), (x + 4, y - 2)], fill=(160, 20, 36))
    else:
        d.line([(x - 7, y + 4), (x + 7, y - 3)], fill=(206, 128, 120), width=3)
        d.line([(x - 6, y + 3), (x + 6, y - 3)], fill=(252, 214, 204))
    return img

# ---------------- UI ----------------
def tag(d, T):
    cur = None
    for t0, n, s in TAGS:
        if T >= t0: cur = (t0, n, s)
    if not cur or T > T_END - 0.3: return
    t0, n, s = cur
    k = T - t0
    if k < 0.5 and int(k * 12) % 2: return
    x, y = 12, 26
    for i in range(n):
        d.polygon([(x + i * 8, y), (x + i * 8 + 7, y + 6), (x + i * 8, y + 12)], fill=(240, 244, 248))
    text(d, x + n * 8 + 6, y - 1, s, 2, (240, 244, 248), (0, 0, 0))

def draw_label(d, T, oy, scene_xy=None):
    for t0, t1, s, wx, wy, lx, ly in LABELS:
        if not (t0 <= T < t1): continue
        k = T - t0
        if scene_xy is not None and wx is None:
            ax, ay = scene_xy
        elif wx is None:
            continue
        else:
            ax, ay = dyn_anchor(s, T, wx, wy, oy)
        g = ease(k / 0.25)
        fade = clamp((t1 - T) / 0.15)
        if fade <= 0: continue
        n = int(k * 40)
        sw = tw(s, 2)
        tx = clamp(lx, 8, W - sw - 8); ty = ly
        endx = clamp(ax, tx + 4, tx + sw - 4) if abs(ax - (tx + sw / 2)) > sw / 2 else ax
        ex, ey = lerp(endx, ax, g), lerp(ty + 16, ay, g)
        col = (240, 244, 248)
        d.line([(endx, ty + 16), (ex, ey)], fill=col)
        d.rectangle([ax - 2, ay - 2, ax + 2, ay + 2], outline=col)
        text(d, tx, ty, s[:n], 2, col, (0, 0, 0))

DYN = {}
def dyn_anchor(s, T, wx, wy, oy):
    if s in DYN: return DYN[s](T, oy)
    return wx, wy - oy

# ---------------- cell actors ----------------
R = np.random.default_rng(41)
BACT = [(180 + R.uniform(-22, 22), R.uniform(SURF + 4, 250), R.uniform(0, 6.28)) for _ in range(9)]
NEUT = [(R.choice([150, 210]), R.choice([VES1, VES2]), R.uniform(0, 1)) for _ in range(9)]
MACRO = [(180 + R.uniform(-14, 14), R.uniform(240, 540), R.uniform(0, 6.28)) for _ in range(9)]
FIBRO = [(180 + R.uniform(-18, 18), R.uniform(260, 560), R.uniform(0, 6.28)) for _ in range(12)]

def bact_eaten(i):
    return T_HRS + 1.6 + i * 0.32

def neut_pos(i, T):
    sx, sy, ph0 = NEUT[i]
    tgt = BACT[i % len(BACT)]
    t0 = T_HRS + 0.1 + ph0 * 0.6
    k = ease((T - t0) / (bact_eaten(i % len(BACT)) - t0 - 0.1))
    x = lerp(sx, tgt[0], k) + math.sin(T * 3 + i) * 2
    y = lerp(sy, tgt[1], k)
    return x, y

def draw_neut(d, x, y, i, a=1.0):
    r = 6
    pts = [(x + math.cos(t) * r * (1 + .15 * math.sin(3 * t + i)), y + math.sin(t) * r * (1 + .15 * math.sin(3 * t + i))) for t in np.linspace(0, 6.28, 12, endpoint=False)]
    d.polygon(pts, fill=(236, 236, 246), outline=(150, 150, 190))
    for k in range(3):
        ang = k * 2.1 + i
        d.rectangle([x + math.cos(ang) * 2.5 - 1, y + math.sin(ang) * 2.5 - 1, x + math.cos(ang) * 2.5 + 1, y + math.sin(ang) * 2.5 + 1], fill=(150, 100, 210))

def draw_macro(d, x, y, i, T):
    r = 9
    pts = []
    for t in np.linspace(0, 6.28, 14, endpoint=False):
        rr = r * (1 + 0.25 * math.sin(2 * t + T * 2 + i) + 0.1 * math.sin(5 * t))
        pts.append((x + math.cos(t) * rr, y + math.sin(t) * rr * 0.8))
    d.polygon(pts, fill=(236, 176, 60), outline=(150, 96, 20))
    d.ellipse([x - 4, y - 3, x + 4, y + 3], fill=(150, 80, 30))
    d.point((x - 1, y - 1), fill=(220, 150, 80))

def draw_fibro(d, x, y, ang):
    dx, dy = math.cos(ang) * 7, math.sin(ang) * 3
    d.line([(x - dx, y - dy), (x + dx, y + dy)], fill=(40, 150, 130), width=3)
    d.line([(x - dx * .6, y - dy * .6), (x + dx * .6, y + dy * .6)], fill=(110, 220, 190), width=1)
    d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=(20, 90, 80))

# ---------------- tissue frame ----------------
def tissue_frame(T):
    oy = int(round(lerp(48, 24, ease(ph(T, T_TISSUE, T_OUT2)))))
    open_k = ease(ph(T, T_TEAR, T_TEAR + 0.7))
    w = BASE.copy()
    regen = ease(ph(T, T_WEEKS + 0.3, T_MONTHS + 0.6))
    front = lerp(TIP + 6, SURF - 6, regen)
    if open_k > 0:
        m = tract_mask(open_k)
        # rows healed from the bottom up
        healed = m & (YY > front + 3 * np.sin(XX / 5.0 + T))
        w[healed] = SCARBASE[healed]
        open_ = m & ~healed
        bgc = lc(lc((16, 6, 12), (74, 14, 28), ph(T, T_TEAR + 1.5, T_MIN + 1)), (196, 120, 128), ph(T, T_DAYS + 0.4, T_DAYS + 4.5))
        w[open_] = bgc
        # RBC pile
        fill = ease(ph(T, T_TEAR + 1.8, T_MIN + 1.2))
        clr = ease(ph(T, T_DAYS + 0.4, T_DAYS + 4.0))
        idx = RBCI
        show = (idx > 0) & (RBC_ORD[idx] < fill) & (RBC_CLR[idx] > clr) & open_
        al = RBCL[..., 3] > 0
        sm = show & al
        w[sm] = RBCL[..., :3][sm]
        # torn edges
        ring = open_ & (~np.roll(open_, 1, 1) | ~np.roll(open_, -1, 1))
        w[ring] = (84, 12, 28)
    img = Image.fromarray(w); d = ImageDraw.Draw(img)
    # moving blood cells in intact vessels
    vcut = open_k > 0 and T < T_WEEKS + 3.0
    for vy, sp, n in ((VES1, 50, 22), (VES2, 40, 18)):
        for i in range(n):
            x = (i * 37.3 + T * sp) % (W + 20) - 10
            if vcut and abs(x - 180) < HW[vy] * open_k + 4: continue
            d.ellipse([x - 2, vy - 2, x + 2, vy + 1], fill=(214, 50, 60), outline=(110, 10, 24))
    # cells streaming out of cut vessel ends (before the pile fills)
    if T_TEAR + 0.6 < T < T_MIN + 1.0:
        for vy in (VES1, VES2):
            hw = HW[vy]
            for i in range(10):
                q = ((T - T_TEAR) * 1.6 + i / 10) % 1
                sgn = -1 if i % 2 else 1
                x = 180 + sgn * hw * (1 - q)
                y = vy + q * 26 + math.sin(q * 7 + i) * 2
                d.ellipse([x - 3, y - 2, x + 3, y + 2], fill=(190, 34, 50), outline=(100, 10, 26))
    # nerve (cut while open)
    draw_nerve(d, 0)
    if open_k > 0 and T < T_MONTHS:
        ny = nerve_y(180)
        hwN = HW[int(ny)] * open_k + 1
        d.rectangle([180 - hwN, ny - 4, 180 + hwN, ny + 4], fill=(16, 6, 12) if T < T_TEAR + 1.8 else (150, 24, 40))
        if T_TEAR + 0.6 < T < T_MIN:
            for sgn in (-1, 1):
                cx = 180 + sgn * hwN
                for k in range(6):
                    ang = k * 1.05 + T * 20
                    rr = 3 + 3 * abs(math.sin(T * 17 + k))
                    d.line([(cx, ny), (cx + math.cos(ang) * rr, ny + math.sin(ang) * rr)], fill=(255, 240, 140))
                for j in range(4):
                    s = ((T - T_TEAR) * 140 + j * 40) % 180
                    px = cx - sgn * s
                    if 0 < px < W:
                        py = nerve_y(px)
                        d.rectangle([px - 2, py - 2, px + 2, py + 2], fill=(255, 255, 210))
                        d.rectangle([px - 1 + sgn * 3, py - 1, px + 1 + sgn * 3, py + 1], fill=(255, 220, 80))
    # debris flying while the tissue tears
    if T_TEAR < T < T_TEAR + 1.4:
        rng = np.random.default_rng(int((T - T_TEAR) * 0))
        q = (T - T_TEAR) / 1.4
        for i in range(30):
            yy0 = SURF + (i * 13.7) % (TIP - SURF)
            sgn = -1 if i % 2 else 1
            x = 180 + sgn * (HW[int(yy0)] + q * 20 * (0.5 + (i % 5) / 5))
            y = yy0 - q * 6 + q * q * 20
            c = tuple(int(v) for v in BASE[int(yy0), int(clamp(180 + sgn * 30, 0, W - 1))])
            d.rectangle([x, y, x + 2, y + 2], fill=dim(c, 1 - q * 0.5))
    # platelets clumping at cut ends
    pk = ease(ph(T, T_MIN + 0.8, T_MIN + 2.6))
    pf = 1 - ease(ph(T, T_DAYS + 1, T_WEEKS))
    if pk > 0 and pf > 0 and open_k > 0:
        rr = np.random.default_rng(5)
        for vy in (VES1, VES2):
            for sgn in (-1, 1):
                cx = 180 + sgn * HW[vy]
                for i in range(int(14 * pk)):
                    x = cx - sgn * rr.uniform(0, 8); y = vy + rr.uniform(-6, 6)
                    s = 2 + rr.integers(0, 2)
                    d.polygon([(x - s, y), (x, y - s), (x + s, y + 1), (x - 1, y + s)], fill=lc((60, 40, 60), (236, 220, 250), pf), outline=(160, 130, 200))
        for i in range(int(40 * pk)):
            y = SURF + rr.uniform(0, TIP - SURF)
            if y > front: continue
            sgn = -1 if i % 2 else 1
            x = 180 + sgn * (HW[int(y)] - 1)
            d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=(236, 220, 250))
    # fibrin mesh
    fk = ease(ph(T, T_MIN + 2.4, T_MIN + 4.4))
    ff = 1 - ease(ph(T, T_WEEKS + 1.5, T_MONTHS + 1.5))
    if fk > 0 and ff > 0 and open_k > 0:
        nf = int(len(FIB) * fk)
        for i in range(nf):
            y0 = SURF + FIB[i, 0] * (TIP - SURF - 10)
            y1 = clamp(y0 + (FIB[i, 1] - .5) * 60, SURF, TIP - 5)
            if max(y0, y1) > front: continue
            x0 = LEFT[int(y0)] + 1; x1 = RIGHT[int(y1)] - 1
            if FIB[i, 2] > .5: x0, x1 = RIGHT[int(y0)] - 1, LEFT[int(y1)] + 1
            c = lc((60, 40, 30), (236, 214, 156), ff)
            d.line([(x0, y0 + 1), (x1, y1 + 1)], fill=dim(c, 0.6))
            d.line([(x0, y0), (x1, y1)], fill=c)
    # bacteria + neutrophils (hours)
    if T_HRS - 0.3 < T < T_DAYS + 1.5:
        for i, (bx, by, ang) in enumerate(BACT):
            e = bact_eaten(i)
            sc = 1 if T < e else clamp(1 - (T - e) / 0.25)
            if sc <= 0 or T < T_HRS - 0.3: continue
            a2 = ang + math.sin(T * 3 + i) * .4
            dx, dy = math.cos(a2) * 4 * sc, math.sin(a2) * 4 * sc
            d.line([(bx - dx, by - dy), (bx + dx, by + dy)], fill=(30, 100, 40), width=4)
            d.line([(bx - dx, by - dy), (bx + dx, by + dy)], fill=(120, 230, 90), width=2)
        for i in range(len(NEUT)):
            if T < T_HRS + NEUT[i][2] * 0.6: continue
            x, y = neut_pos(i, T)
            if T > T_DAYS + 0.5:
                if (T - T_DAYS) * 2 > 1 + i * 0.2: continue
            draw_neut(d, x, y, i)
    # macrophages (days)
    mk = ph(T, T_DAYS + 0.3, T_DAYS + 1.2)
    mf = ph(T, T_WEEKS + 2.5, T_MONTHS)
    if mk > 0 and mf < 1:
        for i, (mx, my, p0) in enumerate(MACRO):
            if my > front: continue
            if i / len(MACRO) > mk or i / len(MACRO) < mf: continue
            x = mx + math.sin(T * 0.8 + p0) * 8; y = my + math.cos(T * 0.6 + p0) * 6
            x = clamp(x, LEFT[int(y)] + 6, RIGHT[int(y)] - 6) if RIGHT[int(y)] - LEFT[int(y)] > 14 else 180
            draw_macro(d, x, y, i, T)
    # fibroblasts
    fbk = ph(T, T_DAYS + 2.6, T_DAYS + 3.4); fbf = ph(T, T_OUT2 - 0.8, T_OUT2)
    if fbk > 0 and fbf < 1:
        for i, (fx, fy, p0) in enumerate(FIBRO):
            if i / len(FIBRO) > fbk or i / len(FIBRO) < fbf: continue
            y = fy - (T - T_DAYS) * 3 if T < T_WEEKS else fy - (T_WEEKS - T_DAYS) * 3 + math.sin(T * 1.3 + p0) * 6
            x = fx + math.sin(T + p0) * 5
            if y < SURF + 10: continue
            draw_fibro(d, x, y, p0 * 0.3)
    # new capillaries in regenerated tissue
    if regen > 0.2:
        for i, vy in enumerate(range(TIP - 30, SURF + 40, -38)):
            if vy < front + 6: continue
            g = clamp((vy - front) / 40)
            hw = HW[vy]
            d.line([(180 - hw - 4, vy), (180 - hw * .3, vy - 6 * g), (180 + hw * .3, vy - 6 * g), (180 + hw + 4, vy)], fill=(196, 36, 52), width=2)
    # scab
    sk = ease(ph(T, T_MIN + 4.0, T_MIN + 5.3))
    lift = ease(ph(T, T_MONTHS + 1.6, T_MONTHS + 3.4))
    if sk > 0.3 and lift < 1:
        hw = HW[SURF] + 8
        yb = SURF + 2 - lift * 60; ytop = yb - 16 * sk
        x0, x1 = 180 - hw - 6 * sk, 180 + hw + 6 * sk
        col = lc((170, 30, 44), (120, 22, 34), ph(T, T_MIN + 5, T_DAYS))
        d.rounded_rectangle([x0, ytop, x1, yb], radius=4, fill=col, outline=(70, 10, 20))
        rr = np.random.default_rng(9)
        for i in range(60 if yb - ytop > 6 else 0):
            x = rr.uniform(x0 + 2, x1 - 2); y = rr.uniform(ytop + 2, yb - 2)
            d.point((x, y), fill=(200, 60, 70) if i % 2 else (90, 14, 26))
        d.line([(x0 + 3, ytop + 1), (x1 - 3, ytop + 1)], fill=(244, 220, 220), width=2)
    # new skin bridging under the scab
    close = ease(ph(T, T_MONTHS + 0.2, T_MONTHS + 1.6))
    if close > 0 and open_k > 0:
        a = np.asarray(img).copy()
        hwc = HW[SURF] + 6
        band = (YY < EPI_B + 6) & (YY >= SURF - 4) & (np.abs(XX - 180) < hwc * close + (hwc if close >= .99 else 0) * 0) & FULL
        a[band] = SCARBASE[band]
        img = Image.fromarray(a); d = ImageDraw.Draw(img)
    view = img.crop((0, oy, W, oy + H))
    vd = ImageDraw.Draw(view)
    # dark top gradient area overlay already dark; labels
    draw_label(vd, T, oy)
    tag(vd, T)
    return view

# dynamic label anchors
def _cell_anchor(kind):
    def f(T, oy):
        if kind == "neut":
            x, y = neut_pos(2, T); return x, y - oy
        if kind == "bact":
            i = max(range(len(BACT)), key=lambda j: bact_eaten(j))
            return BACT[i][0], BACT[i][1] - oy
        if kind == "macro":
            mx, my, p0 = MACRO[1]; return mx + math.sin(T * 0.8 + p0) * 8, my + math.cos(T * 0.6 + p0) * 6 - oy
        if kind == "fibro":
            fx, fy, p0 = FIBRO[3]; return fx + math.sin(T + p0) * 5, fy - (T - T_DAYS) * 3 - oy
    return f
DYN.update({"NEUTROPHILS": _cell_anchor("neut"), "BACTERIA": _cell_anchor("bact"),
            "MACROPHAGES": _cell_anchor("macro"), "FIBROBLASTS": _cell_anchor("fibro")})

# ---------------- composition ----------------
THR = np.tile(BAYER.repeat(3, 0).repeat(3, 1), (H // 24 + 1, W // 24 + 1))[:H, :W]
def dissolve(a, b, k):
    A, B = np.asarray(a), np.asarray(b)
    return Image.fromarray(np.where((THR < k)[..., None], B, A))

def zmap(cx, cy, z):
    w, h = W / z, H / z
    x0 = clamp(cx - w / 2, 0, W - w); y0 = clamp(cy - h / 2, 0, H - h)
    return lambda x, y: ((x - x0) * z, (y - y0) * z)

def zoom(img, cx, cy, z):
    if z <= 1.001: return img
    w, h = W / z, H / z
    x0 = clamp(cx - w / 2, 0, W - w); y0 = clamp(cy - h / 2, 0, H - h)
    return img.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.NEAREST)

def brackets(d, x, y, k, s=16):
    s = int(lerp(40, s, ease(k)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            d.line([(x + sx * s, y + sy * s), (x + sx * (s - 7), y + sy * s)], fill=(140, 240, 230), width=2)
            d.line([(x + sx * s, y + sy * s), (x + sx * s, y + sy * (s - 7))], fill=(140, 240, 230), width=2)

def flash(img, k):
    if k <= 0: return img
    a = np.asarray(img).astype(np.float32)
    return Image.fromarray((a + (255 - a) * clamp(k)).astype(np.uint8))

END_LINES = [(0.4, 3, "SMALL OUTSIDE,", (255, 255, 255)), (0.9, 3, "SERIOUS INSIDE.", (255, 110, 120)),
             (1.9, 2, "STAB WOUNDS CAN DAMAGE", (230, 236, 244)), (2.2, 2, "DEEP ORGANS & VESSELS", (230, 236, 244)),
             (3.0, 2, "ALWAYS CALL", (255, 214, 90)), (3.2, 3, "EMERGENCY", (255, 214, 90)), (3.4, 3, "SERVICES", (255, 214, 90)),
             (4.2, 1, "PRESS FIRMLY ON THE WOUND - LEAVE ANY OBJECT IN PLACE", (200, 206, 220))]

def frame(T):
    if T < T_TISSUE:
        img = outdoor_frame(T)
        zs = 1 + 0.16 * ease(T / T_DIVE)
        img = zoom(img, *WOUND_O, zs); M = zmap(*WOUND_O, zs)
        d = ImageDraw.Draw(img)
        wx, wy = M(*WOUND_O)
        if T > 0.9: brackets(d, wx, wy, (T - 0.9) / 0.4)
        draw_label(d, T, 0, scene_xy=(wx + 14, wy - 14))
        n = int(T * 30)
        if T < T_DIVE:
            d.rectangle([0, 52, W, 124], fill=(8, 12, 18))
            ctext(d, 180, 70, "WHAT HAPPENS"[:n], 3, (255, 255, 255), (20, 30, 40))
            ctext(d, 180, 98, "INSIDE A STAB WOUND?"[:max(0, n - 12)], 2, (255, 230, 120), (20, 30, 40))
        if T > T_DIVE:
            k = (T - T_DIVE) / (T_TISSUE - T_DIVE)
            img = zoom(img, wx, wy, 1 + 14 * ease(k) ** 2)
            img = flash(img, (k - 0.6) / 0.4)
        return img
    if T < T_OUT2:
        img = tissue_frame(T)
        if T < T_TISSUE + 0.3: img = flash(img, 1 - (T - T_TISSUE) / 0.3)
        if T > T_OUT2 - 0.25: img = flash(img, (T - (T_OUT2 - 0.25)) / 0.25)
        return img
    img = outdoor_frame(T, scar=True)
    k = (T - T_OUT2)
    zs = 1 + 5 * (1 - ease(k / 0.9)) + 0.22 * ease((k - 0.9) / 9.0)
    img = zoom(img, *WOUND_O, zs); M = zmap(*WOUND_O, zs)
    d = ImageDraw.Draw(img)
    wx, wy = M(*WOUND_O)
    if k > 0.8: brackets(d, wx, wy, (k - 0.8) / 0.4)
    draw_label(d, T, 0, scene_xy=(wx + 12, wy - 10))
    if T < T_END: tag(d, T)
    if k < 0.3: img = flash(img, 1 - k / 0.3)
    if T >= T_END:
        e = T - T_END
        a = np.asarray(img).astype(np.float32) * (1 - 0.72 * ease(e / 0.6))
        img = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(img)
        y = 150
        for t0, sc, s, col in END_LINES:
            if e > t0:
                ctext(d, 180, y, s[:int((e - t0) * 40)], sc, col, (0, 0, 0))
            y += 7 * sc + (16 if sc == 3 else 10)
            if t0 in (0.9, 2.2): y += 22
    if T > TOTAL - 0.4:
        a = np.asarray(img).astype(np.float32) * clamp((TOTAL - T) / 0.4)
        img = Image.fromarray(a.astype(np.uint8))
    return img

def upscale(img):
    return np.asarray(img).repeat(S, 0).repeat(S, 1)

def render_range(args):
    f0, f1, out = args
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W*S}x{H*S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                          "-preset", "medium", "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p", out],
                         stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(upscale(frame(f / FPS)).tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "contact":
        ts = [float(x) for x in sys.argv[2:]] or [1.5, 3.9, 5.0, 8.0, 10.5, 12.5, 14.5, 16.0, 18.5, 22.5, 25, 28, 31, 34, 36, 39, 44, 46.5]
        cols = 6; rows = (len(ts) + cols - 1) // cols
        sheet = Image.new("RGB", (W * cols, H * rows))
        for i, T in enumerate(ts):
            sheet.paste(frame(T), ((i % cols) * W, (i // cols) * H))
        sheet.save(os.path.join(BUILD, "contact2.png"))
    elif mode == "video":
        from multiprocessing import Pool
        n = int(round(TOTAL * FPS)); k = 4
        chunks = [(i * n // k, (i + 1) * n // k, os.path.join(BUILD, f"v2part{i}.mp4")) for i in range(k)]
        with Pool(k) as pool: parts = pool.map(render_range, chunks)
        with open(os.path.join(BUILD, "v2parts.txt"), "w") as fh:
            for pth in parts: fh.write(f"file '{pth}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        os.path.join(BUILD, "v2parts.txt"), "-c", "copy", os.path.join(BUILD, "video2.mp4")], check=True)
        print("frames", n)
