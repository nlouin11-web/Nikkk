"""v4: What happens when you break a bone? (pixel-anatomy style)
usage: python render4.py contact [T ...] | video
"""
import math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw
from render import text, tw, ctext, clamp, lerp, ease, lc, dim, path_len, path_at
import render2 as R2
from render2 import W, H, S, FPS, OUTDOOR, voronoi, smooth_noise, zoom, zmap, brackets, flash, ph, draw_neut, draw_macro, draw_fibro

BUILD = R2.BUILD
TOTAL = 43.0
WH = 720

T_DIVE, T_IN, T_BREAK, T_HRS, T_SOFT, T_HARD, T_REM, T_OUT, T_END = 3.4, 4.2, 6.5, 9.0, 14.0, 20.5, 27.0, 33.5, 37.0
TAGS = [(T_IN, 1, "HEALTHY BONE"), (T_BREAK, 1, "SECONDS"), (T_HRS, 2, "HOURS"), (T_SOFT, 2, "2 WEEKS"),
        (T_HARD, 2, "6 WEEKS"), (T_REM, 2, "MONTHS"), (T_OUT, 2, "MONTHS LATER")]

# world layers
SURF, EPI_B, DERM_B, FAT_B, MUS1_B = 110, 140, 176, 216, 300
PER_T, COR_T, MED_T, MED_B, COR_B, PER_B = 300, 305, 346, 434, 474, 479
CX, CY = 180, 390
YY, XX = np.mgrid[0:WH, 0:W]

def muscle(d, y0, y1, rng):
    y = y0 + 2
    while y < y1 - 6:
        hgt = 12; x = -int(rng.integers(0, 40))
        while x < W:
            L = int(rng.integers(70, 150))
            d.rounded_rectangle([x, y, x + L, y + hgt], radius=5, fill=(174, 38, 52), outline=(110, 18, 34))
            d.line([(x + 4, y + 2), (x + L - 4, y + 2)], fill=(214, 76, 88))
            d.line([(x + 4, y + hgt - 2), (x + L - 4, y + hgt - 2)], fill=(132, 24, 40))
            for sx in range(x + 4, x + L - 4, 3): d.point((sx, y + 6), fill=(150, 30, 46))
            for nx in range(x + 10, x + L - 8, int(rng.integers(18, 30))): d.line([(nx, y + 6), (nx + 3, y + 6)], fill=(150, 160, 96))
            x += L + 2
        y += hgt + 2

def cortex_tex(h, seed):
    img = Image.new("RGB", (W, h), (232, 218, 190)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for y in range(2, h, 5): d.line([(0, y), (W, y)], fill=(222, 206, 176))
    for i in range(int(W * h / 220)):
        x, y = rng.integers(0, W), rng.integers(3, h - 3)
        d.ellipse([x - 5, y - 4, x + 5, y + 4], fill=(240, 228, 204), outline=(200, 182, 150))
        d.ellipse([x - 2, y - 2, x + 2, y + 2], outline=(210, 190, 160))
        d.point((x, y), fill=(176, 40, 50))
    return np.asarray(img)

def build_base():
    img = Image.new("RGB", (W, WH), (9, 12, 16)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(4)
    d.rectangle([0, SURF, W, DERM_B], fill=(168, 70, 86))
    xs = np.arange(W); wave = (EPI_B + 4 * np.sin(xs / 12.0)).astype(int)
    for x in range(W): d.line([(x, SURF), (x, wave[x])], fill=(214, 120, 150))
    row = 0; ry = SURF + 6
    while ry < EPI_B + 2:
        for cx in range(-8 + (row % 2) * 8, W + 8, 16):
            if ry > wave[clamp(cx, 0, W - 1)] - 4: continue
            d.ellipse([cx - 8, ry - 6, cx + 8, ry + 6], fill=(238, 156, 182), outline=(170, 70, 110))
            d.ellipse([cx - 3, ry - 3, cx + 3, ry + 3], outline=(252, 214, 226))
        ry += 11; row += 1
    for x in range(W - 1): d.line([(x, wave[x]), (x + 1, wave[x + 1])], fill=(250, 232, 236), width=2)
    d.rectangle([0, SURF - 3, W, SURF + 1], fill=(240, 196, 206))
    for cx in range(10, W, 47):
        d.line([(cx - 3, EPI_B + 20), (cx - 3, EPI_B + 2), (cx + 3, EPI_B + 2), (cx + 3, EPI_B + 20)], fill=(176, 36, 52), width=2)
    a = np.asarray(img).copy()
    lab, edge, d1, _ = voronoi(FAT_B - DERM_B, W, 40, 5)
    fat = np.zeros((FAT_B - DERM_B, W, 3)); fat[:] = (238, 196, 84); fat[d1 < 5] = (250, 220, 120)
    fat[edge < 2.2] = (214, 128, 128); fat[edge < 1] = (170, 70, 90)
    a[DERM_B:FAT_B] = fat
    a[FAT_B:WH] = (90, 14, 28)
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    muscle(d, FAT_B, PER_T, rng); muscle(d, PER_B, WH, rng)
    a = np.asarray(img).copy()
    # bone
    a[COR_T:MED_T] = cortex_tex(MED_T - COR_T, 1)
    a[MED_B:COR_B] = cortex_tex(COR_B - MED_B, 2)
    lab, edge, d1, _ = voronoi(MED_B - MED_T, W, 70, 9)
    mar = np.zeros((MED_B - MED_T, W, 3)); mar[:] = (156, 30, 46)
    mar[(lab % 4 == 0)] = (240, 200, 100)
    mar[(lab % 4 == 0) & (d1 < 4)] = (252, 226, 140)
    mar[edge < 2.2] = (226, 206, 176)
    a[MED_T:MED_B] = mar
    for y0, y1 in ((PER_T, COR_T), (COR_B, PER_B)):
        a[y0:y1] = (226, 150, 90); a[y0 + 1] = (246, 186, 120)
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    # nutrient vessels in periosteum + marrow
    for vy in (PER_T + 2, PER_B - 3, MED_T + 22, MED_B - 22):
        d.line([(0, vy), (W, vy)], fill=(176, 30, 46), width=2)
    return np.asarray(img).copy()

BASE = build_base()

# ---------- fracture geometry ----------
_jag = smooth_noise(WH, 31, 3, 2.5)
def frac_x(y): return CX + 0.32 * (y - CY) + _jag[int(clamp(y, 0, WH - 1))]
FX = np.array([frac_x(y) for y in range(WH)])
BONE = (YY >= PER_T) & (YY < PER_B)
CORT = ((YY >= COR_T) & (YY < MED_T)) | ((YY >= MED_B) & (YY < COR_B)) | ((YY >= PER_T) & (YY < COR_T)) | ((YY >= COR_B) & (YY < PER_B))
DX = XX - FX[:, None]

def gap_mask(k):
    # crack grows top->bottom then opens
    grow = PER_T + (PER_B - PER_T) * clamp(k * 2.2)
    hw = 1 + 4 * ease(clamp(k * 1.4 - 0.3))
    return BONE & (np.abs(DX) <= hw) & (YY <= grow)

GAP = gap_mask(1.0)
def ell(s=1.0):
    rx, ry = max(62 * s, 1e-3), lerp(90, 122, s)
    return ((XX - CX) / rx) ** 2 + ((YY - CY) / ry) ** 2 <= 1
MARROW = (YY >= MED_T) & (YY < MED_B)
CALL = (ell(1.0) & ~(CORT & ~GAP) & ~MARROW) | (MARROW & (np.abs(DX) < 26 + 6 * np.sin(YY / 7.0))) | GAP

rng = np.random.default_rng(12)
NOISE = rng.random((WH, W))
ORD = np.clip(1 - np.abs(DX) / 62.0, 0, 1) * 0.8 + NOISE * 0.2   # 0 far from break -> 1 at the break
ORD = (ORD - ORD[CALL].min()) / (ORD[CALL].max() - ORD[CALL].min())

def tex_cart():
    img = Image.new("RGB", (W, WH), (196, 214, 232)); d = ImageDraw.Draw(img)
    r = np.random.default_rng(3)
    for i in range(1800):
        x, y = r.integers(0, W), r.integers(0, WH)
        d.ellipse([x - 3, y - 2, x + 3, y + 2], fill=(220, 232, 246), outline=(150, 170, 200))
        d.point((x, y), fill=(110, 120, 190))
    return np.asarray(img)

def tex_woven():
    lab, edge, d1, _ = voronoi(WH, W, 420, 6)
    t = np.zeros((WH, W, 3), np.uint8); t[:] = (150, 40, 54)
    t[edge > 2.0] = (234, 214, 176)
    t[(edge > 2.0) & (edge < 3.2)] = (206, 180, 140)
    return t

CART = tex_cart(); WOVEN = tex_woven()

def rbc_layer():
    lay = Image.new("RGBA", (W, WH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    idm = Image.new("I", (W, WH), 0); di = ImageDraw.Draw(idm)
    r = np.random.default_rng(17); pos = []
    for y in range(240, 540, 3):
        off = (y // 3 % 2) * 2.5; x = 100 + off
        while x < 260:
            if CALL[y, int(x)] or GAP[y, int(x)]: pos.append((x, y))
            x += 5
    o = np.zeros(len(pos) + 1)
    for i, (x, y) in enumerate(pos):
        o[i + 1] = abs(x - frac_x(y)) / 62 * 0.75 + r.random() * 0.25
        c = [(176, 28, 46), (150, 22, 40), (196, 40, 56)][r.integers(0, 3)]
        d.ellipse([x - 3, y - 2, x + 3, y + 2], fill=c + (255,), outline=(100, 10, 26, 255))
        d.point((x, y), fill=(232, 96, 104, 255))
        di.ellipse([x - 3, y - 2, x + 3, y + 2], fill=i + 1)
    return np.asarray(lay), np.asarray(idm).astype(np.int32), o
RBCL, RBCI, RBCO = rbc_layer()

# ---------- actors ----------
R = np.random.default_rng(44)
def in_call(x, y): return CALL[int(clamp(y, 0, WH - 1)), int(clamp(x, 0, W - 1))]
def rand_call(n, seed):
    r = np.random.default_rng(seed); out = []
    while len(out) < n:
        x, y = r.uniform(120, 240), r.uniform(270, 510)
        if in_call(x, y): out.append((x, y, r.uniform(0, 6.28)))
    return out
MACS = rand_call(9, 1); NEUTS = rand_call(8, 2); OBL = rand_call(26, 3)
OCL = [(frac_x(y) + s * 9, y, s) for y, s in ((325, -1), (325, 1), (455, -1), (455, 1), (380, -1), (400, 1))]
CHIPS = [(frac_x(y) + R.uniform(-4, 4), y, R.uniform(-1, 1), R.uniform(-1.5, -0.3)) for y in R.uniform(PER_T, PER_B, 14)]
VESS = [[(CX + s * 58, y), (CX + s * 38, y + 4), (CX + s * 18, y - 3), (frac_x(y) - s * 3, y + 2)] for s in (-1, 1) for y in (282, 292, 488, 498, 375, 405)]

def osteoclast(d, x, y, T, i):
    r = 9
    pts = [(x + math.cos(t) * r * (1 + .2 * math.sin(3 * t + T * 2 + i)), y + math.sin(t) * r * .75) for t in np.linspace(0, 6.28, 14, endpoint=False)]
    d.polygon(pts, fill=(170, 110, 210), outline=(90, 50, 130))
    for k in range(4): d.ellipse([x - 6 + k * 3.5, y - 2, x - 3 + k * 3.5, y + 1], fill=(80, 40, 120))

def osteoblast(d, x, y):
    d.rectangle([x - 3, y - 3, x + 3, y + 3], fill=(60, 196, 170), outline=(20, 100, 90))
    d.point((x, y), fill=(20, 80, 70))

# ---------- labels ----------
LABELS = [
    (1.6, 3.3, "BROKEN FEMUR", lambda T: R2.WOUND_O, 196, 240),
    (4.4, 5.2, "CORTICAL BONE", lambda T: (90, 325), 20, 60),
    (5.2, 5.9, "BONE MARROW", lambda T: (260, 390), 160, 60),
    (5.9, 6.5, "PERIOSTEUM", lambda T: (60, PER_T + 1), 20, 60),
    (7.0, 8.0, "FRACTURE", lambda T: (frac_x(330), 330), 150, 60),
    (8.0, 8.95, "PERIOSTEUM IS FULL OF NERVES", lambda T: (100, PER_T + 1), 8, 60),
    (9.5, 11.3, "BLOOD CLOT (HEMATOMA)", lambda T: (frac_x(390) + 20, 390), 20, 60),
    (11.3, 12.8, "IMMUNE CELLS CLEAR DEBRIS", lambda T: mac_pos(0, T), 8, 60),
    (12.8, 13.9, "OSTEOCLASTS EAT DEAD BONE", lambda T: OCL[0][:2], 8, 60),
    (14.5, 16.8, "SOFT CALLUS: CARTILAGE", lambda T: (CX - 40, 280), 20, 60),
    (16.8, 20.3, "NEW BLOOD VESSELS", lambda T: VESS[0][1], 20, 60),
    (21.0, 23.4, "OSTEOBLASTS BUILD BONE", lambda T: obl_pos(4, T), 20, 60),
    (23.4, 25.4, "HARD CALLUS", lambda T: (CX - 40, 285), 120, 60),
    (25.4, 26.9, "THE GAP IS BRIDGED", lambda T: (frac_x(330), 330), 40, 60),
    (27.5, 29.5, "REMODELING", lambda T: (CX, 296), 120, 60),
    (29.5, 31.4, "EXTRA BONE CARVED AWAY", lambda T: ocl_rem_pos(0, T), 20, 60),
    (31.4, 33.3, "NO SCAR - JUST NEW BONE", lambda T: (frac_x(330), 330), 20, 60),
    (34.4, 36.8, "HEALED", lambda T: R2.WOUND_O, 196, 240),
]

def mac_pos(i, T):
    x, y, p = MACS[i]; return x + math.sin(T * .8 + p) * 6, y + math.cos(T * .6 + p) * 5
def obl_pos(i, T):
    x, y, p = OBL[i]; return x + math.sin(T + p) * 2, y + math.cos(T * 1.3 + p) * 2
def rem_scale(T): return 1 - ease(ph(T, T_REM + 0.4, T_REM + 5.2))
def ocl_rem_pos(i, T):
    s = rem_scale(T); ang = [0.6, 2.5, 3.7, 5.6][i % 4]
    rx, ry = 62 * s, lerp(90, 122, s)
    return CX + math.cos(ang) * rx * 0.95, CY + math.sin(ang) * ry * 0.95

def draw_labels(d, T, M=None, oy=0):
    for t0, t1, s, fn, lx, ly in LABELS:
        if not (t0 <= T < t1): continue
        ax, ay = fn(T)
        if M: ax, ay = M(ax, ay)
        else: ay -= oy
        k = T - t0; g = ease(k / 0.25); n = int(k * 40); sw = tw(s, 2)
        tx = clamp(lx, 8, W - sw - 8); ty = ly; endx = clamp(ax, tx + 4, tx + sw - 4); col = (240, 244, 248)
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
    for i in range(n): d.polygon([(x + i * 8, y), (x + i * 8 + 7, y + 6), (x + i * 8, y + 12)], fill=(240, 244, 248))
    text(d, x + n * 8 + 6, y - 1, s, 2, (240, 244, 248), (0, 0, 0))

# ---------- tissue frame ----------
def tissue_frame(T):
    w = BASE.copy()
    bk = ph(T, T_BREAK, T_BREAK + 0.9)
    s = rem_scale(T)
    callus_now = ell(s) & CALL if T > T_REM else CALL
    if bk > 0:
        gap = gap_mask(bk) if bk < 1 else GAP
        hem = ease(ph(T, T_BREAK + 1.0, T_HRS + 1.6))
        soft = ease(ph(T, T_SOFT + 0.2, T_SOFT + 5.0))
        hard = ease(ph(T, T_HARD + 0.2, T_HARD + 5.5))
        reg = ((callus_now & (ORD > 1 - hem * 1.1)) | gap) if hem > 0 else gap
        # remodelled area returns to base gradually (from the outside in)
        if T > T_REM:
            back = CALL & ~callus_now
            w[back] = BASE[back]
            remgap = gap & (NOISE < ease(ph(T, T_REM + 1.5, T_REM + 5.5)))
            reg = reg & ~remgap
        bg = (16, 6, 12) if hem <= 0 else lc((60, 12, 24), (120, 30, 44), hem)
        if hem <= 0: w[gap] = bg
        else:
            w[reg] = bg
            show = (RBCI > 0) & reg & (RBCL[..., 3] > 0)
            if T > T_HRS + 2.5:   # clot darkens / organises
                pass
            w[show] = RBCL[..., :3][show]
        if soft > 0:
            reg = callus_now | gap if T > T_REM else CALL | gap
            if T > T_REM: reg = reg & ~(gap & (NOISE < ease(ph(T, T_REM + 1.5, T_REM + 5.5))))
            m = reg & (ORD < soft)
            w[m] = CART[m]
        if hard > 0:
            m = reg & (ORD < hard)
            w[m] = WOVEN[m]
        ring = gap & (~np.roll(gap, 1, 1) | ~np.roll(gap, -1, 1)) if hem <= 0 else None
        if ring is not None: w[ring] = (84, 12, 28)
    img = Image.fromarray(w); d = ImageDraw.Draw(img)
    # flowing cells in the marrow/periosteum vessels
    for vy in (PER_T + 2, PER_B - 3, MED_T + 22, MED_B - 22):
        for i in range(14):
            x = (i * 29.1 + T * 40 + vy) % (W + 20) - 10
            if bk > 0 and abs(x - frac_x(vy)) < 8 and T < T_HARD + 3: continue
            d.rectangle([x - 1, vy - 1, x + 1, vy + 1], fill=(230, 70, 80))
    # crack moment: chips + pain pulses along periosteum
    if T_BREAK < T < T_BREAK + 1.6:
        q = (T - T_BREAK) / 1.6
        for x0, y0, vx, vy in CHIPS:
            x = x0 + vx * 30 * q; y = y0 + vy * 30 * q + 40 * q * q
            d.rectangle([x - 1, y - 1, x + 2, y + 2], fill=(236, 224, 196), outline=(150, 130, 100))
    if T_BREAK + 0.4 < T < T_HRS:
        for yy in (PER_T + 1, PER_B - 2):
            for j in range(6):
                sdist = ((T - T_BREAK) * 150 + j * 30) % 180
                for sgn in (-1, 1):
                    x = frac_x(yy) + sgn * (6 + sdist)
                    d.rectangle([x - 2, yy - 2, x + 2, yy + 2], fill=(255, 255, 200))
    # immune cells
    if T_HRS + 1.8 < T < T_SOFT + 2.5:
        fade = ph(T, T_SOFT, T_SOFT + 2.5)
        for i in range(len(MACS)):
            if i / len(MACS) < fade: continue
            if T < T_HRS + 1.8 + i * 0.12: continue
            draw_macro(d, *mac_pos(i, T), i, T)
        for i, (x, y, p) in enumerate(NEUTS):
            if i / len(NEUTS) < fade * 1.5: continue
            draw_neut(d, x + math.sin(T * 2 + p) * 4, y + math.cos(T * 1.7 + p) * 4, i)
    if T_HRS + 3.6 < T < T_SOFT + 1.5:
        for i, (x, y, sg) in enumerate(OCL):
            osteoclast(d, x + sg * 2 * math.sin(T * 2 + i), y, T, i)
    # new vessels sprouting into callus
    vk = ease(ph(T, T_SOFT + 2.6, T_SOFT + 5.5)); vf = ph(T, T_REM + 1, T_REM + 4)
    if vk > 0 and vf < 1:
        for P in VESS:
            cum = path_len(P); L = cum[-1] * vk
            pts = [path_at(P, cum, u) for u in np.linspace(0, L, 10)]
            d.line(pts, fill=dim((196, 36, 52), 1 - vf * 0.7), width=2)
            d.line(pts, fill=dim((240, 110, 120), 1 - vf * 0.7), width=1)
    # fibroblasts / chondroblasts
    if T_SOFT < T < T_HARD + 1:
        for i, (x, y, p) in enumerate(rand_call(10, 7)):
            if i / 10 < ph(T, T_HARD - 0.5, T_HARD + 1): continue
            draw_fibro(d, x + math.sin(T + p) * 4, y, p * 0.3)
    # osteoblasts lining the ossification front
    hk = ph(T, T_HARD, T_HARD + 0.5); hf = ph(T, T_REM, T_REM + 2)
    if hk > 0 and hf < 1:
        hard = ease(ph(T, T_HARD + 0.2, T_HARD + 5.5))
        for i, (x, y, p) in enumerate(OBL):
            if i / len(OBL) < hf: continue
            # put each osteoblast near the current front
            fx = frac_x(y); side = -1 if x < fx else 1
            target = 62 * (1 - min(hard, 0.97)) * 0.8
            xx = fx + side * (target + (i % 5) * 2) + math.sin(T + p) * 1.5
            if in_call(xx, y): osteoblast(d, xx, y + math.cos(T * 1.3 + p))
    # osteoclasts remodelling the outer callus
    if T_REM + 0.2 < T < T_REM + 6:
        for i in range(8):
            x, y = ocl_rem_pos(i, T)
            if 0 < y < WH: osteoclast(d, x, y, T, i)
    oy = int(round(lerp(-40, -26, ease(ph(T, T_IN, T_OUT)))))
    padded = Image.new("RGB", (W, WH + 80), (9, 12, 16)); padded.paste(img, (0, 80))
    view = padded.crop((0, oy + 80, W, oy + 80 + H)); vd = ImageDraw.Draw(view)
    draw_labels(vd, T, oy=oy); tag(vd, T)
    if T_BREAK < T < T_BREAK + 0.5:           # impact shake + flash
        k = 1 - (T - T_BREAK) / 0.5
        sx = int(round(math.sin(T * 90) * 5 * k))
        view = Image.fromarray(np.roll(np.asarray(view), sx, 1))
        view = flash(view, k * 0.6 if T - T_BREAK < 0.12 else 0)
    return view

# ---------- outdoor ----------
def outdoor(T):
    img = Image.fromarray(OUTDOOR.copy()); d = ImageDraw.Draw(img)
    for i, (x, y, r) in enumerate(R2.CLOUDS):
        cx = (x + T * (3 + i)) % (W + 80) - 40
        if cx > 200:
            for dx, dy, rr in ((0, 0, r), (-r * .8, 4, r * .7), (r * .8, 5, r * .6)):
                d.rectangle([cx + dx - rr, y + dy - rr * .35, cx + dx + rr, y + dy + rr * .35], fill=(250, 252, 250))
    a = np.asarray(img).copy(); o = OUTDOOR
    keep = ~((o[:, :, 2] > 180) & (YY[:H] < 300)); a[keep] = o[keep]
    return Image.fromarray(a)

def xray_inset(d, T, healed=False):
    # small x-ray card showing the femur
    x0, y0, w, h = 230, 360, 110, 170
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=(10, 16, 26), outline=(140, 240, 230))
    text(d, x0 + 4, y0 + 4, "X-RAY", 1, (140, 240, 230))
    cx = x0 + w // 2
    d.rectangle([cx - 8, y0 + 18, cx + 8, y0 + h - 18], fill=(210, 226, 236))
    d.ellipse([cx - 14, y0 + 12, cx + 14, y0 + 30], fill=(210, 226, 236))
    d.ellipse([cx - 14, y0 + h - 30, cx + 14, y0 + h - 12], fill=(210, 226, 236))
    d.rectangle([cx - 3, y0 + 30, cx + 3, y0 + h - 30], fill=(140, 160, 180))
    if not healed:
        ym = y0 + h // 2
        d.line([(cx - 10, ym - 4), (cx - 3, ym + 1), (cx + 2, ym - 3), (cx + 10, ym + 3)], fill=(10, 16, 26), width=2)
        if int(T * 4) % 2: d.rectangle([cx - 14, ym - 9, cx + 14, ym + 8], outline=(255, 90, 100))

END = [(0.3, 3, "BONES HEAL", (255, 255, 255)), (0.6, 3, "WITHOUT A SCAR", (255, 255, 255)),
       (1.4, 2, "THEY REBUILD THEMSELVES", (220, 228, 240)), (1.6, 2, "WITH BRAND NEW BONE", (220, 228, 240)),
       (2.5, 2, "A CAST KEEPS THE ENDS", (140, 240, 230)), (2.7, 2, "LINED UP WHILE IT HEALS", (140, 240, 230)),
       (3.6, 2, "SUSPECT A BREAK?", (255, 214, 90)), (3.8, 3, "GET IT CHECKED", (255, 214, 90))]

def frame(T):
    if T < T_IN:
        img = outdoor(T)
        zs = 1 + 0.16 * ease(T / T_DIVE)
        img = zoom(img, *R2.WOUND_O, zs); M = zmap(*R2.WOUND_O, zs)
        d = ImageDraw.Draw(img)
        if 1.0 < T < T_DIVE: xray_inset(d, T)
        wx, wy = M(*R2.WOUND_O)
        if T > 1.2: brackets(d, wx, wy, (T - 1.2) / 0.4, s=24)
        draw_labels(d, T, M=M)
        n = int(T * 30)
        if T < T_DIVE:
            d.rectangle([0, 52, W, 124], fill=(8, 12, 18))
            ctext(d, 180, 66, "WHAT HAPPENS WHEN"[:n], 2, (255, 255, 255), (20, 30, 40))
            ctext(d, 180, 92, "YOU BREAK A BONE?"[:max(0, n - 17)], 3, (255, 230, 120), (20, 30, 40))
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
    img = outdoor(T)
    zs = 1 + 5 * (1 - ease(k / 0.9)) + 0.22 * ease((k - 0.9) / 8)
    img = zoom(img, *R2.WOUND_O, zs); M = zmap(*R2.WOUND_O, zs)
    d = ImageDraw.Draw(img)
    if 0.9 < k and T < T_END: xray_inset(d, T, healed=True)
    wx, wy = M(*R2.WOUND_O)
    if k > 0.8 and T < T_END: brackets(d, wx, wy, (k - 0.8) / 0.4, s=24)
    draw_labels(d, T, M=M)
    if T < T_END: tag(d, T)
    if k < 0.3: img = flash(img, 1 - k / 0.3)
    if T >= T_END:
        e = T - T_END
        img = Image.fromarray((np.asarray(img).astype(np.float32) * (1 - 0.72 * ease(e / 0.6))).astype(np.uint8)); d = ImageDraw.Draw(img)
        y = 140
        for t0, sc, s_, col in END:
            if e > t0: ctext(d, 180, y, s_[:int((e - t0) * 40)], sc, col, (0, 0, 0))
            y += 7 * sc + (12 if sc == 3 else 8)
            if t0 in (0.6, 1.6, 2.7): y += 22
    if T > TOTAL - 0.4:
        img = Image.fromarray((np.asarray(img).astype(np.float32) * clamp((TOTAL - T) / 0.4)).astype(np.uint8))
    return img

def render_range(args):
    f0, f1, out = args
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W*S}x{H*S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                          "-preset", "medium", "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(f0, f1): p.stdin.write(np.asarray(frame(f / FPS)).repeat(S, 0).repeat(S, 1).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "contact":
        ts = [float(x) for x in sys.argv[2:]] or [2.0, 5.0, 6.8, 8.3, 10.5, 12.0, 13.2, 15.5, 18.5, 22.0, 24.5, 26.2, 28.5, 31.0, 35.5, 41.5]
        cols = 8; rows = (len(ts) + cols - 1) // cols
        sheet = Image.new("RGB", (W * cols, H * rows))
        for i, T in enumerate(ts): sheet.paste(frame(T), ((i % cols) * W, (i // cols) * H))
        sheet.save(os.path.join(BUILD, "contact4.png"))
    elif mode == "video":
        from multiprocessing import Pool
        n = int(round(TOTAL * FPS)); k = 4
        chunks = [(i * n // k, (i + 1) * n // k, os.path.join(BUILD, f"v4part{i}.mp4")) for i in range(k)]
        with Pool(k) as pool: parts = pool.map(render_range, chunks)
        with open(os.path.join(BUILD, "v4parts.txt"), "w") as fh:
            for pth in parts: fh.write(f"file '{pth}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        os.path.join(BUILD, "v4parts.txt"), "-c", "copy", os.path.join(BUILD, "video4.mp4")], check=True)
        print("frames", n)
