"""Pixel-art renderer. Draws every frame at 360x640, upscales 3x (nearest)
to 1080x1920 with CRT scanlines, and encodes 60 fps H.264.

usage: python render.py preview T1 T2 ...   -> build/prev_T.png
       python render.py video                -> build/video.mp4 (silent)
"""
import math, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw
from timeline import SC, TOTAL, FPS, BEATS, LABEL_T, BUILD, nerve_spawns

W, H, S = 360, 640, 3

# ---------------- palette ----------------
BG = (7, 9, 20); GRID = (14, 20, 40)
CYAN = (79, 209, 255); DCYAN = (24, 70, 110); WHITE = (238, 242, 255)
YEL = (255, 214, 70); DYEL = (110, 90, 30); RED = (232, 56, 72); DRED = (120, 22, 40)
BLUE = (70, 120, 235); DBLUE = (30, 50, 120); PINK = (236, 148, 168)
SKIN = (226, 176, 136); SKIN2 = (246, 206, 170); DERM = (214, 124, 132); DERM2 = (232, 150, 156)
FAT = (244, 204, 110); FAT2 = (255, 228, 150); MUSC = (170, 44, 58); MUSC2 = (128, 30, 44)
GREEN = (110, 225, 90); DGREEN = (40, 110, 40); PURPLE = (168, 118, 224); ORANGE = (255, 140, 60)
BODY = (22, 34, 66); BODYO = (79, 209, 255); BONE = (200, 236, 255)

def lerp(a, b, k): return a + (b - a) * k
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def lc(c1, c2, k): k = clamp(k); return tuple(int(lerp(a, b, k)) for a, b in zip(c1, c2))
def dim(c, k): return tuple(int(v * k) for v in c)

# ---------------- 5x7 pixel font ----------------
_F = {
'A':" ### ,#   #,#   #,#####,#   #,#   #,#   #",'B':"#### ,#   #,#   #,#### ,#   #,#   #,#### ",
'C':" ####,#    ,#    ,#    ,#    ,#    , ####",'D':"#### ,#   #,#   #,#   #,#   #,#   #,#### ",
'E':"#####,#    ,#    ,#### ,#    ,#    ,#####",'F':"#####,#    ,#    ,#### ,#    ,#    ,#    ",
'G':" ####,#    ,#    ,#  ##,#   #,#   #, ####",'H':"#   #,#   #,#   #,#####,#   #,#   #,#   #",
'I':"#####,  #  ,  #  ,  #  ,  #  ,  #  ,#####",'J':"  ###,   # ,   # ,   # ,   # ,#  # , ##  ",
'K':"#   #,#  # ,# #  ,##   ,# #  ,#  # ,#   #",'L':"#    ,#    ,#    ,#    ,#    ,#    ,#####",
'M':"#   #,## ##,# # #,# # #,#   #,#   #,#   #",'N':"#   #,##  #,# # #,#  ##,#   #,#   #,#   #",
'O':" ### ,#   #,#   #,#   #,#   #,#   #, ### ",'P':"#### ,#   #,#   #,#### ,#    ,#    ,#    ",
'Q':" ### ,#   #,#   #,#   #,# # #,#  # , ## #",'R':"#### ,#   #,#   #,#### ,# #  ,#  # ,#   #",
'S':" ####,#    ,#    , ### ,    #,    #,#### ",'T':"#####,  #  ,  #  ,  #  ,  #  ,  #  ,  #  ",
'U':"#   #,#   #,#   #,#   #,#   #,#   #, ### ",'V':"#   #,#   #,#   #,#   #,#   #, # # ,  #  ",
'W':"#   #,#   #,#   #,# # #,# # #,# # #, # # ",'X':"#   #,#   #, # # ,  #  , # # ,#   #,#   #",
'Y':"#   #,#   #, # # ,  #  ,  #  ,  #  ,  #  ",'Z':"#####,    #,   # ,  #  , #   ,#    ,#####",
'0':" ### ,#   #,#  ##,# # #,##  #,#   #, ### ",'1':"  #  , ##  ,  #  ,  #  ,  #  ,  #  , ### ",
'2':" ### ,#   #,    #,   # ,  #  , #   ,#####",'3':"#####,   # ,  #  ,   # ,    #,#   #, ### ",
'4':"   # ,  ## , # # ,#  # ,#####,   # ,   # ",'5':"#####,#    ,#### ,    #,    #,#   #, ### ",
'6':"  ## , #   ,#    ,#### ,#   #,#   #, ### ",'7':"#####,    #,   # ,  #  , #   , #   , #   ",
'8':" ### ,#   #,#   #, ### ,#   #,#   #, ### ",'9':" ### ,#   #,#   #, ####,    #,   # , ##  ",
'.':"     ,     ,     ,     ,     , ##  , ##  ",',':"     ,     ,     ,     , ##  ,  #  , #   ",
'!':"  #  ,  #  ,  #  ,  #  ,  #  ,     ,  #  ",'?':" ### ,#   #,    #,   # ,  #  ,     ,  #  ",
"'":"  #  ,  #  , #   ,     ,     ,     ,     ",'-':"     ,     ,     , ### ,     ,     ,     ",
':':"     , ##  , ##  ,     , ##  , ##  ,     ",'/':"    #,    #,   # ,  #  , #   ,#    ,#    ",
'%':"##   ,##  #,   # ,  #  , #   ,#  ##,   ##",'(':"   # ,  #  , #   , #   , #   ,  #  ,   # ",
')':" #   ,  #  ,   # ,   # ,   # ,  #  , #   ",'=':"     ,     ,#####,     ,#####,     ,     ",
'+':"     ,  #  ,  #  ,#####,  #  ,  #  ,     ",'>':" #   ,  #  ,   # ,    #,   # ,  #  , #   ",
'<':"   # ,  #  , #   ,#    , #   ,  #  ,   # ",'&':" ##  ,#  # ,# #  , #   ,# # #,#  # , ## #",
'#':" # # ,#####, # # , # # , # # ,#####, # # ",'~':"    #,#####,   # ,  #  ,#####, #   ,#    ",
'*':"     ,     ,     ,  #  ,     ,     ,     ",'_':"     ,     ,     ,     ,     ,     ,#####",
' ':"     ,     ,     ,     ,     ,     ,     ",
}
GLYPH = {k: [(x, y) for y, row in enumerate(v.split(',')) for x, ch in enumerate(row) if ch == '#']
         for k, v in _F.items()}

def tw(s, sc=1): return len(s) * 6 * sc - sc

def text(d, x, y, s, sc=1, col=WHITE, shadow=(0, 0, 0)):
    x, y = int(x), int(y)
    s = s.upper()
    for pas in ((1, shadow), (0, col)) if shadow else ((0, col),):
        o, c = pas
        cx = x
        for ch in s:
            for gx, gy in GLYPH.get(ch, GLYPH['?']):
                px, py = cx + gx * sc + o * sc, y + gy * sc + o * sc
                if sc == 1: d.point((px, py), fill=c)
                else: d.rectangle([px, py, px + sc - 1, py + sc - 1], fill=c)
            cx += 6 * sc

def ctext(d, cx, y, s, sc=1, col=WHITE, shadow=(0, 0, 0)):
    text(d, cx - tw(s, sc) // 2, y, s, sc, col, shadow)

# ---------------- camera ----------------
class Cam:
    def __init__(s, cx=180, cy=320, z=1.0): s.cx, s.cy, s.z = cx, cy, z
    def p(s, x, y): return ((x - s.cx) * s.z + W / 2, (y - s.cy) * s.z + H / 2)
    def r(s, v): return v * s.z
    def w(s, v): return max(1, int(round(v * s.z)))
    def pts(s, L): return [s.p(x, y) for x, y in L]

def ell(d, cam, x, y, rx, ry, **kw):
    X, Y = cam.p(x, y); d.ellipse([X - rx * cam.z, Y - ry * cam.z, X + rx * cam.z, Y + ry * cam.z], **kw)

def pline(d, cam, L, col, w):
    P = cam.pts(L); ww = cam.w(w)
    d.line(P, fill=col, width=ww)
    if ww > 2:
        for X, Y in P:
            d.ellipse([X - ww / 2 + .5, Y - ww / 2 + .5, X + ww / 2 - .5, Y + ww / 2 - .5], fill=col)

def path_len(L):
    return [0.0] + list(np.cumsum([math.dist(L[i], L[i + 1]) for i in range(len(L) - 1)]))

def path_at(L, cum, s):
    s = clamp(s, 0, cum[-1])
    for i in range(len(L) - 1):
        if s <= cum[i + 1]:
            k = (s - cum[i]) / max(1e-6, cum[i + 1] - cum[i])
            return (lerp(L[i][0], L[i + 1][0], k), lerp(L[i][1], L[i + 1][1], k))
    return L[-1]

# ---------------- shared backgrounds ----------------
RNG = np.random.default_rng(7)
DUST = RNG.random((70, 3))

def background(t, tint=GRID):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    off = int(t * 6) % 20
    for x in range(-off, W, 20): d.line([(x, 0), (x, H)], fill=tint)
    for y in range(-off, H, 20): d.line([(0, y), (W, y)], fill=tint)
    for i, (x, y, z) in enumerate(DUST):
        X = (x * W + t * (4 + z * 10)) % W; Y = (y * H - t * (6 + z * 14)) % H
        c = int(30 + 50 * z * (0.6 + 0.4 * math.sin(t * 3 + i)))
        d.point((X, Y), fill=(c // 2, c, c + 20))
    return img, d

BAYER = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
                  [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
                  [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                  [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64.0
THR = np.tile(BAYER.repeat(3, 0).repeat(3, 1), (H // 24 + 1, W // 24 + 1))[:H, :W]

def dissolve(a, b, k):
    if k <= 0: return a
    if k >= 1: return b
    A, B = np.asarray(a), np.asarray(b)
    return Image.fromarray(np.where((THR < k)[..., None], B, A))

YY, XX = np.mgrid[0:H, 0:W]

def lens(img, t, cx=180, cy=300, r=158, mag="400"):
    a = np.asarray(img).copy()
    dd = (XX - cx) ** 2 + (YY - cy) ** 2
    out = dd > r * r
    a[out] = (a[out] * 0.12 + np.array(BG) * 0.88).astype(np.uint8)
    ring = (dd > r * r) & (dd < (r + 3) ** 2)
    a[ring] = CYAN
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    for k in range(36):
        ang = k / 36 * 2 * math.pi + t * 0.15
        L = 8 if k % 3 == 0 else 4
        d.line([(cx + math.cos(ang) * (r + 5), cy + math.sin(ang) * (r + 5)),
                (cx + math.cos(ang) * (r + 5 + L), cy + math.sin(ang) * (r + 5 + L))], fill=DCYAN)
    text(d, cx + r - 40, cy + r - 2, "X" + mag, 1, CYAN)
    return img, d

def label(d, t, t0, ax, ay, lx, ly, txt, col=CYAN, cps=38, sc=2, tx=None):
    if t < t0: return
    k = t - t0
    w = tw(txt, sc) + 6
    hh = 7 * sc // 2 + 4
    if tx is not None:
        x0 = clamp(tx, 2, W - w - 2)
        lx = clamp(ax, x0 + 4, x0 + w - 4); ly2 = ly - hh if ay < ly else ly + hh
    else:
        x0 = lx + 2 if lx >= ax else lx - 2 - w
        x0 = clamp(x0, 2, W - w - 2); ly2 = ly
    g = ease(k / 0.18)
    ex, ey = lerp(ax, lx, g), lerp(ay, ly2, g)
    pr = 2 + (1 if int(k * 6) % 2 == 0 else 0)
    d.rectangle([ax - pr, ay - pr, ax + pr, ay + pr], outline=col)
    d.line([(ax, ay), (ex, ey)], fill=col)
    if k < 0.15: return
    n = int((k - 0.15) * cps)
    s = txt[:n]
    if not s: return
    d.rectangle([x0, ly - hh, x0 + w, ly + hh], fill=(5, 8, 18), outline=dim(col, 0.6))
    text(d, x0 + 3, ly - 7 * sc // 2, s, sc, col, None)

# ---------------- body ----------------
ARM_L = [(124, 174), (104, 265), (96, 352)]
LEG_L = [(158, 352), (152, 470), (150, 584)]
def mir(L): return [(360 - x, y) for x, y in L]
TORSO = [(128, 162), (232, 162), (242, 182), (228, 250), (224, 332), (230, 362), (130, 362), (136, 332), (132, 250), (118, 182)]
WOUND = (210, 292)

def body_shapes(d, cam, col, grow=0):
    g = grow
    ell(d, cam, 180, 106, 30 + g, 36 + g, fill=col)
    X0, Y0 = cam.p(170 - g, 136); X1, Y1 = cam.p(190 + g, 168); d.rectangle([X0, Y0, X1, Y1], fill=col)
    d.polygon(cam.pts(TORSO), fill=col, outline=col, width=cam.w(g * 2) if g else 0)
    for A in (ARM_L, mir(ARM_L)):
        pline(d, cam, A[:2], col, 22 + 2 * g); pline(d, cam, A[1:], col, 17 + 2 * g)
        ell(d, cam, A[2][0], A[2][1] + 10, 9 + g, 11 + g, fill=col)
    for L in (LEG_L, mir(LEG_L)):
        pline(d, cam, L[:2], col, 32 + 2 * g); pline(d, cam, L[1:], col, 24 + 2 * g)
        ell(d, cam, L[2][0] + (-6 if L[0][0] < 180 else 6), L[2][1] + 8, 15 + g, 8 + g, fill=col)

def silhouette(d, cam, fill=BODY, outline=BODYO):
    body_shapes(d, cam, outline, grow=1.6 / max(cam.z, .5))
    body_shapes(d, cam, fill, 0)

def skeleton(d, cam, col=BONE, a=1.0):
    c = dim(col, a); c2 = dim(col, a * 0.7)
    ell(d, cam, 180, 102, 24, 28, outline=c, width=cam.w(2))
    ell(d, cam, 171, 106, 5, 5, fill=(4, 10, 24)); ell(d, cam, 189, 106, 5, 5, fill=(4, 10, 24))
    pline(d, cam, [(168, 122), (180, 132), (192, 122)], c, 2)
    for y in range(146, 340, 9):
        X0, Y0 = cam.p(176, y); X1, Y1 = cam.p(184, y + 6); d.rectangle([X0, Y0, X1, Y1], fill=c2)
    pline(d, cam, [(176, 168), (132, 172)], c, 3); pline(d, cam, [(184, 168), (228, 172)], c, 3)
    for i in range(7):
        y = 180 + i * 11; wv = 44 - abs(i - 2) * 2
        X0, Y0 = cam.p(180 - wv, y); X1, Y1 = cam.p(180 + wv, y + 26)
        d.arc([X0, Y0, X1, Y1], 195, 345, fill=c2, width=cam.w(2))
    d.polygon(cam.pts([(146, 326), (214, 326), (222, 346), (200, 362), (160, 362), (138, 346)]), outline=c, width=cam.w(2))
    for A in (ARM_L, mir(ARM_L)):
        pline(d, cam, A[:2], c, 4); pline(d, cam, [(A[1][0] - 2, A[1][1]), (A[2][0] - 2, A[2][1])], c2, 2)
        pline(d, cam, [(A[1][0] + 2, A[1][1]), (A[2][0] + 2, A[2][1])], c2, 2)
    for L in (LEG_L, mir(LEG_L)):
        pline(d, cam, L[:2], c, 5); pline(d, cam, L[1:], c, 4)
        ell(d, cam, L[1][0], L[1][1], 5, 5, outline=c)

def organs(d, cam, a=1.0, hl=None, t=0, heart_k=0.0):
    hl = hl or {}
    def oc(name, col):
        k = a
        if name in hl:
            k = a * (0.55 + 0.45 * hl[name])
        return dim(col, k)
    ell(d, cam, 180, 88, 19, 12, fill=oc('brain', (222, 140, 170)))
    pline(d, cam, [(168, 88), (192, 88)], oc('brain', (160, 90, 120)), 1)
    ell(d, cam, 158, 214, 17, 33, fill=oc('lung', (190, 96, 130)))
    ell(d, cam, 202, 214, 17, 33, fill=oc('lung', (190, 96, 130)))
    hs = 1 + 0.18 * heart_k
    ell(d, cam, 189, 226, 11 * hs, 12 * hs, fill=oc('heart', RED))
    d.polygon(cam.pts([(140, 248), (196, 250), (186, 272), (150, 278)]), fill=oc('liver', (150, 70, 50)))
    ell(d, cam, 204, 262, 15, 11, fill=oc('stomach', (226, 150, 120)))
    ell(d, cam, 157, 292, 7, 11, fill=oc('kidney', (180, 70, 80)))
    ell(d, cam, 203, 292, 7, 11, fill=oc('kidney', (180, 70, 80)))
    gut = [(160, 296), (200, 296), (200, 306), (160, 306), (160, 316), (200, 316), (200, 326), (165, 326)]
    pline(d, cam, gut, oc('gut', (236, 170, 140)), 6)
    for n, v in hl.items():
        pass

# nerves (scene 4)
NERVE_PATH = [WOUND, (198, 290), (184, 290), (183, 230), (182, 160), (180, 132), (180, 104)]
NERVE_CUM = path_len(NERVE_PATH)
PERIPH = [
    [(182, 176), (150, 178), (106, 265), (98, 350)], [(178, 176), (210, 178), (254, 265), (262, 350)],
    [(182, 340), (160, 352), (152, 470), (150, 580)], [(178, 340), (200, 352), (208, 470), (210, 580)],
] + [[(182, 196 + i * 18), (150 + (i % 2) * 6, 204 + i * 18)] for i in range(7)] \
  + [[(178, 196 + i * 18), (210 - (i % 2) * 6, 204 + i * 18)] for i in range(7)]

# circulation (scene 6)
ART = [
    [(189, 226), (186, 200), (176, 188), (174, 150), (172, 112)],
    [(189, 226), (192, 200), (186, 188), (188, 150), (190, 112)],
    [(186, 200), (150, 176), (106, 265), (96, 352)],
    [(192, 200), (210, 176), (254, 265), (264, 352)],
    [(189, 226), (184, 250), (183, 336), (160, 354), (152, 470), (150, 580)],
    [(183, 336), (200, 354), (208, 470), (210, 580)],
    [(184, 290), (158, 292)], [(184, 290), (203, 292)],
]
VEIN = [[(x + 5, y + 2) for x, y in L][::-1] for L in ART]
ART_C = [path_len(L) for L in ART]; VEIN_C = [path_len(L) for L in VEIN]

# ---------------- cross-section ----------------
SURF, EPI, DER, FATB, FASC, MUSB = 150, 162, 212, 292, 297, 440
XS = RNG.random((260, 2))
LOB = [(int(x * 400) - 20, int(FATB - 72 + y * 70), 10 + int(z * 8)) for x, y, z in RNG.random((40, 3))]
VES_RBC = RNG.random((60, 2))

def tract_poly(depth=380, wtop=7, wmid=4, x=180):
    return [(x - wtop, SURF - 1), (x + wtop, SURF - 1), (x + wmid + 2, (SURF + depth) / 2), (x + 1, depth),
            (x - 1, depth), (x - wmid - 1, (SURF + depth) / 2)]

def cross_section(t, cam, tract=None, vessel_flow=1.0, injury=0.0, heal=None, labels_t=None):
    img, d = background(t)
    def band(y0, y1, col):
        X0, Y0 = cam.p(-60, y0); X1, Y1 = cam.p(420, y1); d.rectangle([X0, Y0, X1, Y1], fill=col)
    band(MUSB, 700, (60, 14, 24))
    band(FASC, MUSB, MUSC)
    for y in range(FASC + 3, MUSB, 6):
        pline(d, cam, [(-60, y), (420, y)], MUSC2, 1)
    for i in range(0, 480, 26):
        x = i - 60 + (i // 26 % 2) * 13
        pline(d, cam, [(x, FASC + 2), (x + 4, MUSB)], (150, 36, 50), 1)
    band(FATB, FASC, (236, 226, 210))
    band(DER, FATB, FAT)
    for x, y, r in LOB:
        ell(d, cam, x, y, r, r * 0.8, outline=FAT2, width=cam.w(1))
    band(EPI, DER, DERM)
    for x, y in XS:
        X, Y = cam.p(x * 400 - 20, EPI + 4 + y * (DER - EPI - 8))
        d.point((X, Y), fill=DERM2)
    # capillary loops in dermis
    for cx in range(-20, 400, 46):
        pline(d, cam, [(cx, DER - 4), (cx + 4, EPI + 8), (cx + 10, EPI + 8), (cx + 14, DER - 4)], (200, 40, 60), 1.5)
    # hair follicle + sweat gland
    pline(d, cam, [(60, SURF - 18), (66, SURF), (80, DER - 6)], (90, 50, 40), 2)
    ell(d, cam, 81, DER - 5, 5, 4, fill=(150, 90, 80))
    pline(d, cam, [(300, SURF), (300, DER - 10)], (190, 210, 240), 1)
    ell(d, cam, 300, DER - 4, 6, 4, outline=(190, 210, 240), width=cam.w(1))
    band(SURF, EPI, SKIN)
    band(SURF, SURF + 2, SKIN2)
    # nerve, artery, vein
    NY, AY, VY = 232, 250, 271
    band(NY, NY + 5, YEL)
    for x in range(-60, 420, 14):
        X0, Y0 = cam.p(x, NY + 2); X1, _ = cam.p(x + 6, NY + 2); d.line([(X0, Y0), (X1, Y0)], fill=(255, 245, 180))
    band(AY - 6, AY + 6, RED)
    band(AY - 6, AY - 4, (255, 120, 130))
    band(VY - 7, VY + 7, BLUE)
    band(VY - 7, VY - 5, (130, 170, 255))
    for i, (x, y) in enumerate(VES_RBC):
        if i % 2 == 0:
            X = (x * 480 + t * 70 * vessel_flow) % 480 - 60; Y = AY - 3 + y * 6; c = (255, 170, 170)
        else:
            X = 420 - (x * 480 + t * 40 * vessel_flow) % 480; Y = VY - 4 + y * 8; c = (170, 190, 255)
        P = cam.p(X, Y); r = cam.r(1.4)
        d.rectangle([P[0] - r, P[1] - r * .7, P[0] + r, P[1] + r * .7], fill=c)
    if tract is not None:
        depth, k = tract
        poly = tract_poly(depth)
        # disrupted zone halo
        if injury > 0:
            for j in range(3):
                ww = 10 + j * 8
                halo = [(180 - ww, SURF), (180 + ww, SURF), (180 + ww * 0.6, depth + j * 4), (180 - ww * 0.6, depth + j * 4)]
                d.polygon(cam.pts(halo), outline=lc((90, 40, 60), (255, 120, 140), injury * (0.5 + 0.5 * math.sin(t * 5 - j))))
        if heal is None:
            d.polygon(cam.pts(poly), fill=(24, 8, 20))
            # jagged edge pixels
            for i in range(int(18 * k)):
                yy = SURF + (depth - SURF) * (i + .5) / 18
                ww = lerp(7, 1, (yy - SURF) / (depth - SURF))
                for sgn in (-1, 1):
                    X, Y = cam.p(180 + sgn * (ww + 1 + (i * 7 % 3)), yy)
                    d.rectangle([X, Y, X + cam.r(1), Y + cam.r(1)], fill=(60, 20, 40))
        else:
            heal(d, cam, poly, depth)
    return img, d

# ---------------- scene 1: intro ----------------
TITLE = ["WHAT HAPPENS INSIDE", "YOUR BODY DURING A", "STAB WOUND?"]

def scene1(t, D):
    img, d = background(t)
    z = lerp(0.78, 0.86, ease(t / D))
    cam = Cam(180, 300, z)
    build = ease(t / 0.7)
    sil = Image.new("RGB", (W, H), (0, 0, 0)); sd = ImageDraw.Draw(sil)
    silhouette(sd, cam)
    xr = Image.new("RGB", (W, H), (0, 0, 0)); xd = ImageDraw.Draw(xr)
    silhouette(xd, cam, fill=(10, 30, 62), outline=CYAN)
    organs(xd, cam, 0.9)
    skeleton(xd, cam)
    top = cam.p(0, 60)[1]; bot = cam.p(0, 612)[1]
    scan = ease((t - 1.15) / 2.0)
    sy = lerp(top, bot, scan)
    a = np.asarray(sil).copy(); b = np.asarray(xr)
    by = lerp(bot, top, build)
    a[(YY < by)] = 0
    rows = YY < sy
    a[rows] = b[rows]
    base = np.asarray(img).copy()
    m = a.sum(2) > 0
    base[m] = a[m]
    img = Image.fromarray(base); d = ImageDraw.Draw(img)
    if 0 < scan < 1:
        d.rectangle([20, sy - 1, W - 20, sy + 1], fill=WHITE)
        for k in range(1, 6):
            d.line([(20, sy - 1 - k * 2), (W - 20, sy - 1 - k * 2)], fill=dim(CYAN, 1 - k / 6))
        text(d, W - 70, sy - 10, "SCANNING", 1, CYAN)
    # title, typed
    n = int(t * 34)
    used = 0
    for i, line in enumerate(TITLE):
        s = line[:max(0, n - used)]; used += len(line)
        col = YEL if i == 2 else WHITE
        if s: ctext(d, 180 - (tw(line, 3) - tw(s, 3)) // 2, 34 + i * 27, s, 3, col, (60, 20, 30))
    if n < sum(len(l) for l in TITLE) and int(t * 8) % 2 == 0:
        pass
    if scan >= 1:
        text(d, 18, 140, "X-RAY MODE", 1, CYAN)
    return img

# ---------------- scene 2: beneath the skin ----------------
def xs_cam2(t, D):
    k = ease((t - 0.6) / (D - 0.6))
    return Cam(lerp(150, 190, k), lerp(300, 290, k), lerp(0.95, 1.12, k))

def scene2(t, D):
    cam = xs_cam2(t, D)
    img, d = cross_section(t, cam)
    L = LABEL_T[1]
    def lab(name, wx, wy, txt, col, bx, by):
        ax, ay = cam.p(wx, wy)
        label(d, t, L[name] * D, ax, ay, 0, by, txt, col, tx=bx)
    lab("EPIDERMIS", 100, (SURF + EPI) / 2, "EPIDERMIS", WHITE, 16, 112)
    lab("DERMIS", 250, 192, "DERMIS", PINK, 214, 112)
    lab("FAT", 70, 222, "SUBCUTANEOUS FAT", FAT2, 12, 350)
    lab("MUSCLE", 80, 380, "MUSCLE", (255, 120, 130), 12, 440)
    lab("ARTERY", 236, 250, "ARTERY", (255, 130, 140), 236, 350)
    lab("VEIN", 268, 271, "VEIN", (150, 180, 255), 268, 392)
    lab("NERVE", 310, 234, "NERVE", YEL, 268, 432)
    # zoom-in intro from body
    if t < 1.0:
        k = ease(t / 0.8)
        bimg, bd = background(t)
        cz = Cam(lerp(180, WOUND[0], k), lerp(300, WOUND[1], k), lerp(0.86, 7.0, k * k))
        silhouette(bd, cz, fill=(10, 30, 62), outline=CYAN)
        organs(bd, cz, 0.9); skeleton(bd, cz)
        img = dissolve(bimg, img, ease((t - 0.55) / 0.4))
    return img

# ---------------- scene 3: injury ----------------
def scene3(t, D):
    k = ease(t / (D * 0.5))
    cam = Cam(lerp(190, 180, k), lerp(290, 268, k), lerp(1.12, 1.55, k))
    depth = 385
    img, d = cross_section(t, cam, tract=(depth, ease(t / 0.6)), injury=ease((t - D * 0.55) / 0.5), vessel_flow=0.8)
    # disrupted cells around tract
    rng = np.random.default_rng(3)
    for i in range(26):
        side = -1 if i % 2 else 1
        yy = SURF + 8 + rng.random() * (depth - SURF - 20)
        ww = lerp(7, 2, (yy - SURF) / (depth - SURF))
        xx = 180 + side * (ww + 4 + rng.random() * 14)
        X, Y = cam.p(xx, yy); r = cam.r(2.5 + rng.random() * 2)
        st = rng.random() * 360
        app = ease((t - D * 0.58 - i * 0.02) / 0.3)
        if app > 0:
            d.arc([X - r, Y - r, X + r, Y + r], st, st + 230, fill=lc((40, 20, 30), (255, 200, 210), app), width=1)
            d.point((X + rng.random() * 2, Y), fill=(160, 60, 110))
    # leaking cell dots from damaged vessels (stylised, small)
    for i in range(10):
        ph = (t * 0.35 + i / 10) % 1
        for vy, c in ((250, (255, 110, 120)), (271, (150, 170, 255))):
            sx = 180 + (1 if i % 2 else -1) * ph * 6
            X, Y = cam.p(sx, vy + (ph * 10 if i % 2 else -ph * 8))
            if t > D * 0.7: d.rectangle([X, Y, X + 1, Y + 1], fill=c)
    L = LABEL_T[2]
    a = cam.p(180, SURF); label(d, t, L["SURFACE"] * D, a[0], a[1], a[0] + 50, a[1] - 26, "SMALL SURFACE OPENING", WHITE)
    a = cam.p(180, depth - 6); label(d, t, L["DEEP"] * D, a[0], a[1], a[0] - 40, a[1] + 20, "DEEPER INJURY", (255, 140, 150))
    a = cam.p(170, 200); label(d, t, L["CELLS"] * D, a[0], a[1], a[0] - 40, a[1] - 22, "DISRUPTED CELLS", PINK)
    a = cam.p(183, 250); label(d, t, L["VESSEL"] * D, a[0], a[1], a[0] + 50, a[1] + 34, "DAMAGED VESSELS", (255, 130, 140))
    return img

# ---------------- scene 4: nerves ----------------
def scene4(t, D):
    img, d = background(t)
    spawns = nerve_spawns(D)
    speed = 230.0
    lead = min(NERVE_CUM[-1], max(0.0, (t - spawns[0]) * speed))
    lp = path_at(NERVE_PATH, NERVE_CUM, lead)
    zk = ease((t - 1.5) / 1.6)
    fk = ease((t - 0.2) / 1.2)
    cx = lerp(lerp(WOUND[0], lp[0], fk), 180, zk); cy = lerp(lerp(WOUND[1], lp[1], fk), 250, zk)
    cam = Cam(cx, cy, lerp(2.6, 1.15, zk))
    silhouette(d, cam, fill=(12, 20, 44), outline=DCYAN)
    for P in PERIPH: pline(d, cam, P, DYEL, 1)
    pline(d, cam, NERVE_PATH[2:6], (150, 120, 40), 4)       # spinal cord
    arrivals = [s + NERVE_CUM[-1] / speed for s in spawns]
    glow = sum(math.exp(-(t - a) * 5) for a in arrivals if t >= a)
    ell(d, cam, 180, 98, 23, 22, fill=lc((90, 50, 70), (255, 200, 120), min(1, glow * 0.6)))
    ell(d, cam, 180, 98, 23, 22, outline=YEL, width=cam.w(1))
    pline(d, cam, [(166, 98), (194, 98)], (60, 30, 40), 1)
    pline(d, cam, NERVE_PATH[:3], (200, 160, 50), 2)
    # receptor burst at wound
    W0 = cam.p(*WOUND)
    for k in range(8):
        ang = k * math.pi / 4 + t * 2
        rr = cam.r(4 + 3 * (0.5 + 0.5 * math.sin(t * 12)))
        d.line([W0, (W0[0] + math.cos(ang) * rr, W0[1] + math.sin(ang) * rr)], fill=ORANGE)
    d.rectangle([W0[0] - 1, W0[1] - 1, W0[0] + 1, W0[1] + 1], fill=WHITE)
    for s0 in spawns:
        if t < s0: continue
        dist = (t - s0) * speed
        if dist > NERVE_CUM[-1] + 10: continue
        for j in range(7):
            q = path_at(NERVE_PATH, NERVE_CUM, dist - j * 5)
            X, Y = cam.p(*q); r = max(1, cam.r(2.2 - j * 0.28))
            c = lc(WHITE, YEL, j / 4) if j < 4 else dim(YEL, 1 - (j - 3) / 4)
            d.rectangle([X - r, Y - r, X + r, Y + r], fill=c)
    L = LABEL_T[3]
    a = cam.p(*WOUND); label(d, t, L["RECEPTOR"] * D, a[0], a[1], a[0] + 22, a[1] + 30, "PAIN RECEPTORS FIRE", ORANGE)
    a = cam.p(183, 230); label(d, t, L["SPINE"] * D, a[0], a[1], a[0] - 50, a[1] + 10, "SPINAL CORD", YEL)
    a = cam.p(180, 86); label(d, t, L["BRAIN"] * D, a[0], a[1], a[0] + 44, a[1] - 22, "BRAIN: PAIN FELT", (255, 210, 140))
    if glow > 0.2:
        ctext(d, cam.p(180, 98)[0], cam.p(180, 98)[1] - 3, "!", 1, (80, 20, 20), None)
    return img

# ---------------- scene 5: platelets ----------------
P5 = np.random.default_rng(11)
RBC5 = P5.random((46, 3))
PLT5 = P5.random((34, 4))
ESC5 = P5.random((9, 3))
VT, VB = 220, 380   # vessel wall inner y
BREAK = (170, 214)

def rbc(d, X, Y, r, ang=0.0, col=(220, 40, 56)):
    rx, ry = r, r * (0.55 + 0.45 * abs(math.cos(ang)))
    d.ellipse([X - rx, Y - ry, X + rx, Y + ry], fill=col)
    if ry > 2.5: d.ellipse([X - rx * .45, Y - ry * .4, X + rx * .45, Y + ry * .4], fill=(250, 110, 120))
    d.arc([X - rx, Y - ry, X + rx, Y + ry], 200, 340, fill=(255, 150, 160))

def platelet(d, X, Y, r, act=0.0, seed=0):
    col = lc((200, 170, 235), (250, 220, 255), act)
    pts = []
    n = 6 + int(act * 4)
    for k in range(n):
        ang = k / n * 2 * math.pi + seed
        rr = r * (1 + (0.6 * act if k % 2 else 0) + 0.2 * math.sin(seed * 3 + k))
        pts.append((X + math.cos(ang) * rr, Y + math.sin(ang) * rr * 0.8))
    d.polygon(pts, fill=col, outline=PURPLE)

def plt_target(i):
    a, b = PLT5[i, 2], PLT5[i, 3]
    x = lerp(BREAK[0] - 6, BREAK[1] + 6, a)
    y = VB - 6 + b * 18 - 6 * math.sin(a * math.pi)
    return x, y

def scene5(t, D):
    img, d = background(t, tint=(40, 14, 22))
    a = np.asarray(img).copy(); a[:] = (a * 0.4 + np.array((60, 18, 28)) * 0.6).astype(np.uint8)
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    zz = lerp(1.0, 1.12, ease(t / D))
    cam = Cam(lerp(180, 190, ease(t / D)), 300, zz)
    # tissue cells outside vessel
    for i in range(18):
        x = (i * 53) % 380; y = 420 + (i * 37) % 60
        ell(d, cam, x, y, 18, 12, outline=(120, 40, 60), width=1)
        ell(d, cam, x, 175 - (i * 29) % 50, 18, 12, outline=(120, 40, 60), width=1)
    # lumen
    X0, Y0 = cam.p(-40, VT); X1, Y1 = cam.p(400, VB); d.rectangle([X0, Y0, X1, Y1], fill=(110, 20, 34))
    for wy, sgn in ((VT, -1), (VB, 1)):
        X0, Y0 = cam.p(-40, wy if sgn > 0 else wy - 12); X1, Y1 = cam.p(400, wy + 12 if sgn > 0 else wy)
        d.rectangle([X0, Y0, X1, Y1], fill=(236, 150, 168))
        for x in range(-40, 400, 16):
            ell(d, cam, x + 8, wy + 6 * sgn, 5, 2.5, fill=(200, 110, 130))
    # the break in the lower wall
    X0, Y0 = cam.p(BREAK[0], VB - 1); X1, Y1 = cam.p(BREAK[1], VB + 13)
    d.rectangle([X0, Y0, X1, Y1], fill=(60, 18, 28))
    for k in range(6):
        jx = BREAK[0] + k * 2; d.point(cam.p(jx, VB + 12 - k), fill=(236, 150, 168))
        d.point(cam.p(BREAK[1] - k * 2, VB + 12 - k), fill=(236, 150, 168))
    plug = ease((t - 0.45 * D) / (0.4 * D))
    # escaping cells (fewer once the plug forms)
    for i, (sx, sp, ph) in enumerate(ESC5):
        q = (t * (0.35 + sp * 0.3) + ph) % 1
        if q > 1 - plug * 0.9: continue
        x = lerp(BREAK[0] + 6, BREAK[1] - 6, sx) + math.sin(q * 6 + i) * 4
        y = VB - 4 + q * 60
        P = cam.p(x, y); rbc(d, P[0], P[1], cam.r(5), q * 3 + i)
    # flowing RBCs
    for i, (x0, ly, sp) in enumerate(RBC5):
        yy = lerp(VT + 10, VB - 10, ly)
        prof = 1 - ((ly - 0.5) * 2) ** 2
        x = (x0 * 460 + t * (40 + 90 * prof) * (0.8 + 0.4 * sp)) % 460 - 50
        P = cam.p(x, yy); rbc(d, P[0], P[1], cam.r(7), t * 2 + i)
    # platelets
    for i in range(len(PLT5)):
        x0, ly = PLT5[i, 0], PLT5[i, 1]
        yy = lerp(VT + 14, VB - 14, ly)
        sp = 70
        ta = lerp(0.3 * D, 0.82 * D, i / len(PLT5))
        flow = lambda tt: ((x0 * 460 + tt * sp) % 460 - 50, yy + math.sin(tt * 2 + i) * 3)
        if t < ta:
            x, y = flow(t); act = 0
        else:
            fx, fy = flow(ta); tx, ty = plt_target(i)
            k = ease((t - ta) / 0.7); x, y = lerp(fx, tx, k), lerp(fy, ty, k); act = k
        P = cam.p(x, y); platelet(d, P[0], P[1], cam.r(3.2), act, i)
    img, d = lens(img, t, cy=300, mag="400")
    L = LABEL_T[4]
    p = cam.p(240, 300); label(d, t, L["RBC"] * D, p[0], p[1], 0, 196, "RED BLOOD CELLS", (255, 140, 150), tx=90)
    p = cam.p(192, VB + 6); label(d, t, L["BREAK"] * D, p[0], p[1], 0, 432, "VESSEL WALL BREAK", PINK, tx=80)
    p = cam.p(*plt_target(0)); label(d, t, L["PLT"] * D, p[0], p[1], 0, 250, "PLATELETS", (220, 190, 255), tx=40)
    p = cam.p(192, VB); label(d, t, L["PLUG"] * D, p[0], p[1], 0, 470, "PLATELET PLUG", WHITE, tx=100)
    return img

# ---------------- scene 6: circulation / shock ----------------
FLOW6 = np.random.default_rng(5).random((len(ART), 9))

def beat_env(T):
    """0..1 pulse right after each heartbeat (absolute time)."""
    k = 0.0
    for b in BEATS:
        if b > T: break
        if T - b < 0.4: k = max(k, math.exp(-(T - b) * 10))
    return k

def scene6(t, D):
    T0 = SC[5]["start"]
    img, d = background(t)
    p = t / D
    loss = ease(p / 0.75)
    cam = Cam(180, 318, lerp(0.92, 0.98, ease(p)))
    hk = beat_env(T0 + t)
    silhouette(d, cam, fill=(12, 22, 48), outline=DCYAN)
    hl = {'brain': 0.5 + 0.5 * math.sin(t * 6), 'kidney': 0.5 + 0.5 * math.sin(t * 6)} if p > 0.45 else {}
    organs(d, cam, lerp(0.75, 0.42, loss), hl=hl, t=t, heart_k=hk)
    art_c = lc(RED, (150, 50, 60), loss); vein_c = lc(BLUE, (50, 70, 140), loss)
    for L in VEIN: pline(d, cam, L, dim(vein_c, 0.8), 1.5)
    for L in ART: pline(d, cam, L, art_c, 2)
    speed = 60 + 50 * loss
    dens = 1 - 0.45 * loss
    for i, L in enumerate(ART):
        cum = ART_C[i]
        for j, ph in enumerate(FLOW6[i]):
            if j / 9 > dens: continue
            s = (ph * cum[-1] + t * speed) % cum[-1]
            X, Y = cam.p(*path_at(L, cum, s)); d.rectangle([X - 1, Y - 1, X + 1, Y + 1], fill=(255, 190, 190))
        cumv = VEIN_C[i]
        for j, ph in enumerate(FLOW6[i][:5]):
            s = (ph * cumv[-1] + t * speed * 0.7) % cumv[-1]
            X, Y = cam.p(*path_at(VEIN[i], cumv, s)); d.point((X, Y), fill=(180, 200, 255))
    # wound site: cells leaving (stylised)
    Wp = cam.p(*WOUND)
    d.rectangle([Wp[0] - 2, Wp[1] - 2, Wp[0] + 2, Wp[1] + 2], outline=WHITE)
    for k in range(5):
        q = (t * 0.8 + k / 5) % 1
        d.point((Wp[0] + 3 + q * 14, Wp[1] + math.sin(q * 6 + k) * 3), fill=dim((255, 90, 100), 1 - q))
    # gauges
    L6 = LABEL_T[5]
    def gauge(x, label_s, val, col, t0):
        if t < t0: return
        a = ease((t - t0) / 0.3)
        y0, y1 = 150, 420
        d.rectangle([x, y0, x + 18, y1], outline=dim(col, a))
        hh = (y1 - y0 - 4) * val * a
        for yy in range(int(y1 - 2 - hh), y1 - 1, 3):
            d.line([(x + 3, yy), (x + 15, yy)], fill=col)
        lines = label_s.split(' ')
        for i, s in enumerate(lines):
            ctext(d, x + 9, y1 + 8 + i * 10, s, 1, col)
    vol = 1 - 0.38 * loss
    o2 = 1 - 0.55 * ease((p - 0.25) / 0.6)
    gauge(28, "BLOOD VOLUME", vol, (255, 110, 120), L6["VOL"] * D)
    gauge(W - 46, "O2 TO ORGANS", o2, CYAN, L6["O2"] * D)
    if t >= L6["SHOCK"] * D:
        if int(t * 4) % 2 == 0:
            d.rectangle([60, 470, 300, 500], fill=(90, 10, 20), outline=RED)
            ctext(d, 180, 478, "WARNING: SHOCK", 2, WHITE, (40, 0, 0))
        else:
            d.rectangle([60, 470, 300, 500], outline=RED)
            ctext(d, 180, 478, "WARNING: SHOCK", 2, RED, None)
    if p > 0.45:
        a = cam.p(180, 98); text(d, a[0] + 26, a[1] - 4, "LOW O2", 1, (255, 160, 160))
    return img

# ---------------- scene 7: immune ----------------
def sim7(D):
    rng = np.random.default_rng(21)
    n_b = 12
    bac = [[180 + (rng.random() - .5) * 170, 250 + (rng.random() - .5) * 120, rng.random() * 6.28] for _ in range(n_b)]
    eaten = [None] * n_b
    cells = [  # x, y, speed, radius, kind
        [80, 400, 46, 13, 'N'], [120, 430, 42, 13, 'N'], [280, 410, 44, 13, 'N'], [50, 320, 30, 20, 'M']]
    dt = 1 / FPS
    frames = int(D * FPS) + 2
    track = np.zeros((frames, len(cells), 2))
    for f in range(frames):
        tt = f * dt
        for ci, c in enumerate(cells):
            start = 0.15 + ci * 0.35
            if tt > start:
                best, bd = None, 1e9
                for bi, b in enumerate(bac):
                    if eaten[bi] is None:
                        dd = math.dist((c[0], c[1]), (b[0], b[1]))
                        if dd < bd: best, bd = bi, dd
                if best is not None:
                    b = bac[best]
                    vx, vy = b[0] - c[0], b[1] - c[1]; n = math.hypot(vx, vy) + 1e-6
                    wob = math.sin(tt * 3 + ci) * 0.4
                    c[0] += (vx / n + wob * -vy / n) * c[2] * dt
                    c[1] += (vy / n + wob * vx / n) * c[2] * dt
                    if n < c[3] + 2: eaten[best] = tt
            track[f, ci] = (c[0], c[1])
    return bac, eaten, cells, track

SIM7 = sim7(SC[6]["dur"])

def wbc(d, X, Y, r, t, seed, kind):
    pts = []
    n = 14
    for k in range(n):
        ang = k / n * 2 * math.pi
        rr = r * (1 + 0.12 * math.sin(ang * 3 + t * 4 + seed) + (0.25 * max(0, math.sin(ang * 2 - t * 2 + seed)) if kind == 'M' else 0))
        pts.append((X + math.cos(ang) * rr, Y + math.sin(ang) * rr))
    d.polygon(pts, fill=(226, 232, 246), outline=(150, 170, 220))
    if kind == 'N':
        for k in range(3):
            ang = k * 2.1 + seed
            d.ellipse([X + math.cos(ang) * r * .35 - r * .28, Y + math.sin(ang) * r * .35 - r * .28,
                       X + math.cos(ang) * r * .35 + r * .28, Y + math.sin(ang) * r * .35 + r * .28], fill=PURPLE)
    else:
        d.ellipse([X - r * .4, Y - r * .3, X + r * .3, Y + r * .4], fill=(130, 90, 200))
        for k in range(4):
            d.point((X + math.cos(k * 1.7) * r * .6, Y + math.sin(k * 1.7) * r * .6), fill=GREEN)

def scene7(t, D):
    img, d = background(t, tint=(36, 16, 30))
    a = np.asarray(img).copy(); a[:] = (a * 0.4 + np.array((52, 22, 38)) * 0.6).astype(np.uint8)
    img = Image.fromarray(a); d = ImageDraw.Draw(img)
    cam = Cam(180, 300, lerp(1.0, 1.08, ease(t / D)))
    for i in range(22):
        x = (i * 61) % 380; y = 150 + (i * 43) % 320
        ell(d, cam, x, y, 22, 16, outline=(110, 50, 80), width=1)
        ell(d, cam, x + 3, y, 4, 4, fill=(90, 40, 70))
    pline(d, cam, [(-20, 470), (120, 440), (260, 470), (400, 450)], (120, 26, 40), 16)
    for k in range(8):
        q = (t * 0.25 + k / 8) % 1
        x = lerp(-20, 400, q); y = 460 - 12 * math.sin(q * 6)
        P = cam.p(x, y); rbc(d, P[0], P[1], cam.r(4), k + t)
    bac, eaten, cells, track = SIM7
    f = min(len(track) - 1, int(t * FPS))
    for bi, (bx, by, ang) in enumerate(bac):
        e = eaten[bi]
        sc = 1.0 if e is None or t < e else max(0, 1 - (t - e) / 0.25)
        if sc <= 0: continue
        ang2 = ang + math.sin(t * 3 + bi) * 0.4
        bx2, by2 = bx + math.sin(t * 2 + bi) * 2, by + math.cos(t * 1.7 + bi) * 2
        dx, dy = math.cos(ang2) * 6 * sc, math.sin(ang2) * 6 * sc
        P0, P1 = cam.p(bx2 - dx, by2 - dy), cam.p(bx2 + dx, by2 + dy)
        d.line([P0, P1], fill=DGREEN, width=max(1, int(cam.r(6 * sc))))
        d.line([P0, P1], fill=GREEN, width=max(1, int(cam.r(3.5 * sc))))
        if e is not None and 0 <= t - e < 0.3:
            P = cam.p(bx, by); rr = cam.r(4 + (t - e) * 40)
            d.ellipse([P[0] - rr, P[1] - rr, P[0] + rr, P[1] + rr], outline=WHITE)
    for ci, c in enumerate(cells):
        x, y = track[f, ci]
        P = cam.p(x, y)
        wbc(d, P[0], P[1], cam.r(c[3]), t, ci * 1.3, c[4])
    img, d = lens(img, t, cy=300, mag="1000")
    L = LABEL_T[6]
    alive = [i for i in range(len(bac)) if eaten[i] is None or eaten[i] > L["BACT"] * D + 1.5]
    bi = alive[0] if alive else 0
    p = cam.p(bac[bi][0], bac[bi][1]); label(d, t, L["BACT"] * D, p[0], p[1], 0, 168, "BACTERIA", GREEN, tx=190)
    fN = min(len(track) - 1, int(max(t, L["NEUT"] * D) * FPS))
    p = cam.p(*track[fN, 0]); label(d, t, L["NEUT"] * D, p[0], p[1], 0, 470, "NEUTROPHIL", WHITE, tx=40)
    p = cam.p(*track[f, 3]); label(d, t, L["MACRO"] * D, p[0], p[1], 0, 138, "MACROPHAGE", (200, 170, 255), tx=40)
    return img

# ---------------- scene 8: healing ----------------
FIB = np.random.default_rng(31).random((60, 4))
PHASES = [("HEMOSTASIS", "MINUTES"), ("INFLAMMATION", "DAYS"), ("PROLIFERATION", "WEEKS"), ("REMODELING", "MONTHS")]

def scene8(t, D):
    p = t / D
    ph = min(3, int(p * 4)); pk = p * 4 - ph
    cam = Cam(180, 236, lerp(1.7, 1.85, ease(p)))
    depth = 300
    fill_lvl = ease((p - 0.5) / 0.3)
    scar = ease((p - 0.76) / 0.2)
    def heal(d, cam, poly, depth):
        d.polygon(cam.pts(poly), fill=lc((120, 24, 40), (90, 20, 36), p))
        # fibrin mesh
        nf = int(len(FIB) * ease(p / 0.22))
        for i in range(nf):
            y0 = SURF + FIB[i, 0] * (depth - SURF); y1 = y0 + (FIB[i, 1] - .5) * 30
            w0 = lerp(7, 1, (y0 - SURF) / (depth - SURF))
            pline(d, cam, [(180 - w0, y0), (180 + w0, clamp(y1, SURF, depth))], (250, 230, 150), 0.5)
        # granulation tissue rising from the bottom
        if fill_lvl > 0:
            top = lerp(depth, SURF, fill_lvl)
            col = lc((236, 110, 130), (246, 214, 204), scar)
            sub = [(x, max(y, top)) for x, y in poly]
            d.polygon(cam.pts(sub), fill=col)
            for i in range(10):
                yy = lerp(depth, top, (i + .5) / 10)
                if scar > 0.3:
                    pline(d, cam, [(176, yy), (184, yy)], (255, 236, 230), 0.6)
                else:
                    ell(d, cam, 180 + (i % 3 - 1) * 2, yy, 1.2, 1.2, fill=(255, 150, 160))
        # epidermis closing over
        close = ease((p - 0.62) / 0.15)
        if close > 0:
            for sgn in (-1, 1):
                x0 = 180 + sgn * 9; x1 = 180 + sgn * lerp(9, 0, close)
                X0, Y0 = cam.p(min(x0, x1), SURF); X1, Y1 = cam.p(max(x0, x1), EPI - 3)
                d.rectangle([X0, Y0, X1, Y1], fill=lc(SKIN, (250, 226, 214), scar))
    img, d = cross_section(t, cam, tract=(depth, 1), heal=heal, vessel_flow=0.6)
    # inflammation glow
    infl = clamp(1 - abs(p - 0.4) / 0.2)
    if infl > 0.3:
        c = cam.p(180, 220)
        for j in range(4):
            rr = cam.r(30 + j * 10 + 4 * math.sin(t * 5))
            d.ellipse([c[0] - rr * .6, c[1] - rr, c[0] + rr * .6, c[1] + rr], outline=dim(ORANGE, infl * (1 - j / 4)))
        for k in range(10):
            q = (t * 0.6 + k / 10) % 1
            sgn = 1 if k % 2 else -1
            x = 180 + sgn * lerp(60, 8, q); y = 200 + (k * 13) % 80
            P = cam.p(x, y); r = cam.r(2.4)
            d.ellipse([P[0] - r, P[1] - r, P[0] + r, P[1] + r], fill=(230, 236, 250), outline=PURPLE)
    if scar > 0:
        a = cam.p(180, SURF); label(d, t, 0.84 * D, a[0], a[1], a[0] + 40, a[1] - 30, "SCAR TISSUE", (250, 226, 214))
    if fill_lvl > 0.2 and scar < 0.5:
        a = cam.p(180, 260); label(d, t, 0.56 * D, a[0], a[1], a[0] - 40, a[1] + 26, "NEW TISSUE", PINK)
    if p < 0.3:
        a = cam.p(182, 200); label(d, t, 0.05 * D, a[0], a[1], a[0] + 40, a[1] + 30, "FIBRIN MESH", (250, 230, 150))
    # phase timeline
    y = 44
    d.rectangle([6, y - 10, W - 6, y + 34], fill=(5, 8, 18), outline=DCYAN)
    d.line([(45, y), (W - 45, y)], fill=DCYAN, width=2)
    d.line([(45, y), (45 + (W - 90) * clamp(p / 0.92), y)], fill=CYAN, width=2)
    for i, (nm, tm) in enumerate(PHASES):
        x = 45 + i * (W - 90) / 3
        on = i <= ph
        col = YEL if i == ph else (CYAN if on else DCYAN)
        r = 4 if i == ph else 3
        d.rectangle([x - r, y - r, x + r, y + r], fill=col if on else BG, outline=col)
        ctext(d, clamp(x, 40, W - 40), y + 9, nm, 1, col if on else dim(DCYAN, 1.5))
        ctext(d, clamp(x, 40, W - 40), y + 20, tm, 1, dim(col, 0.8) if on else DCYAN)
    return img

# ---------------- scene 9: conclusion ----------------
def cross_icon(d, cx, cy, s, col):
    d.rectangle([cx - s, cy - 3 * s, cx + s, cy + 3 * s], fill=col)
    d.rectangle([cx - 3 * s, cy - s, cx + 3 * s, cy + s], fill=col)

def scene9(t, D):
    split = 0.52 * D
    k = ease(t / (split * 0.7))
    img, d = background(t)
    cam = Cam(lerp(WOUND[0], 180, k), lerp(WOUND[1], 300, k), lerp(4.0, 0.86, k))
    silhouette(d, cam, fill=(10, 30, 62), outline=CYAN)
    pulse = 0.5 + 0.5 * math.sin(t * 7)
    organs(d, cam, 0.85, hl={'gut': pulse, 'kidney': pulse, 'liver': pulse * .5} if t > 0.3 * D else {})
    skeleton(d, cam, a=0.6)
    Wp = cam.p(*WOUND)
    d.rectangle([Wp[0] - 1, Wp[1] - 1, Wp[0] + 1, Wp[1] + 1], fill=WHITE)
    if t > 0.25 * D:
        for j in range(3):
            rr = cam.r(10 + j * 8) * (0.8 + 0.2 * pulse)
            d.ellipse([Wp[0] - rr, Wp[1] - rr, Wp[0] + rr, Wp[1] + rr], outline=dim((255, 120, 140), 1 - j / 3))
    L = LABEL_T[8]
    label(d, t, L["OUT"] * D, Wp[0], Wp[1], Wp[0] + 40, Wp[1] - 60, "SMALL OUTSIDE", WHITE)
    g = cam.p(180, 316)
    label(d, t, L["IN"] * D, g[0], g[1], g[0] - 50, g[1] + 70, "~ SMALL INSIDE", (255, 140, 150))
    if t > split:
        card = Image.new("RGB", (W, H), BG); cd = ImageDraw.Draw(card)
        tt = t - split
        bimg, _ = background(t, tint=(30, 10, 18))
        card = bimg; cd = ImageDraw.Draw(card)
        s = 6 + (1 if beat_env(SC[8]["start"] + t) > 0.5 else 0)
        cross_icon(cd, 180, 150, s, RED)
        cd.rectangle([180 - 34, 150 - 34, 180 + 34, 150 + 34], outline=dim(RED, 0.6))
        if tt > 0.25: ctext(cd, 180, 210, "CALL", 4, WHITE, (90, 10, 20))
        if tt > 0.45: ctext(cd, 180, 250, "EMERGENCY", 4, (255, 90, 100), (60, 0, 10))
        if tt > 0.65: ctext(cd, 180, 290, "SERVICES", 4, (255, 90, 100), (60, 0, 10))
        rows = ["IF SOMEONE IS HURT:", "* CALL FOR HELP NOW", "* PRESS FIRMLY ON", "  THE WOUND", "* LEAVE ANY OBJECT", "  IN PLACE"]
        for i, r in enumerate(rows):
            if tt > 1.2 + i * 0.25:
                text(cd, 66, 352 + i * 22, r, 2, YEL if i == 0 else WHITE)
        if tt > 2.2:
            ctext(cd, 180, 512, "EDUCATIONAL CONTENT - NOT MEDICAL ADVICE", 1, (140, 150, 180))
        img = dissolve(img, card, ease(tt / 0.45))
    return img

SCENE_FNS = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8, scene9]

# ---------------- HUD + captions ----------------
def ecg_val(T):
    v = 0.0
    for b in BEATS:
        dt = T - b
        if dt < -0.2: break
        if dt > 0.6: continue
        v += 0.12 * math.exp(-((dt + 0.10) / 0.025) ** 2)    # P
        v -= 0.15 * math.exp(-((dt + 0.015) / 0.008) ** 2)
        v += 1.00 * math.exp(-((dt) / 0.010) ** 2)           # R
        v -= 0.25 * math.exp(-((dt - 0.02) / 0.010) ** 2)
        v += 0.25 * math.exp(-((dt - 0.22) / 0.045) ** 2)    # T
    return v

def current_bpm(T):
    prev = [b for b in BEATS if b <= T]
    if len(prev) < 2: return 72
    return int(round(60 / (prev[-1] - prev[-2])))

def hud(img, T, si):
    d = ImageDraw.Draw(img)
    s = SC[si]
    # corner brackets
    for (x, y, sx, sy) in ((4, 4, 1, 1), (W - 5, 4, -1, 1), (4, H - 5, 1, -1), (W - 5, H - 5, -1, -1)):
        d.line([(x, y), (x + 14 * sx, y)], fill=DCYAN, width=2); d.line([(x, y), (x, y + 14 * sy)], fill=DCYAN, width=2)
    d.rectangle([8, 7, 200, 21], fill=(5, 8, 18))
    text(d, 12, 10, f"{si + 1}/9 {s['name']}", 1, CYAN)
    # ECG monitor
    x0, y0, w, h = W - 110, 7, 100, 22
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=(4, 14, 10), outline=(30, 90, 50))
    pts = []
    for i in range(w - 30):
        tt = T - (w - 30 - i) * (2.0 / (w - 30))
        pts.append((x0 + 2 + i, y0 + h - 6 - ecg_val(tt) * 12))
    d.line(pts, fill=GREEN)
    bpm = current_bpm(T)
    col = RED if bpm > 115 else GREEN
    text(d, x0 + w - 26, y0 + 4, f"{bpm:3d}", 1, col, None)
    text(d, x0 + w - 26, y0 + 13, "BPM", 1, dim(col, 0.7), None)
    if beat_env(T) > 0.5:
        d.rectangle([x0 + w - 7, y0 + 3, x0 + w - 4, y0 + 6], fill=RED)

def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        if len(cur) + len(w_) + (1 if cur else 0) > n:
            lines.append(cur); cur = w_
        else:
            cur = (cur + " " + w_) if cur else w_
    if cur: lines.append(cur)
    return lines

ALLCAPS = [c for s in SC for c in s["caps"]]

def captions(img, T):
    d = ImageDraw.Draw(img)
    cur = None
    for i, c in enumerate(ALLCAPS):
        nxt = ALLCAPS[i + 1]["start"] if i + 1 < len(ALLCAPS) else 1e9
        if c["start"] - 0.08 <= T < min(nxt - 0.02, c["end"] + 0.6):
            cur = c
    if not cur: return
    lines = wrap(cur["text"].upper(), 27)
    k = clamp((T - cur["start"]) / max(0.1, cur["end"] - cur["start"]))
    total = sum(len(l) for l in lines)
    shown = k * total * 1.02
    y1 = H - 10; y0 = y1 - (len(lines) * 18 + 10)
    d.rectangle([10, y0, W - 10, y1], fill=(4, 6, 14), outline=DCYAN)
    used = 0
    for i, l in enumerate(lines):
        x = 180 - tw(l, 2) // 2
        y = y0 + 6 + i * 18
        text(d, x, y, l, 2, (90, 100, 130), None)
        n = int(clamp(shown - used, 0, len(l)))
        # reveal whole words only
        cut = l[:n]
        if n < len(l) and ' ' in cut: cut = cut[:cut.rfind(' ')]
        elif n < len(l): cut = ""
        if cut: text(d, x, y, cut, 2, WHITE, (0, 0, 0))
        used += len(l)

# ---------------- frame assembly ----------------
TR = 0.3

def frame(T):
    si = 0
    for i, s in enumerate(SC):
        if T >= s["start"]: si = i
    s = SC[si]; t = T - s["start"]
    img = SCENE_FNS[si](t, s["dur"])
    if si > 0 and t < TR and si != 1:
        ps = SC[si - 1]
        prev = SCENE_FNS[si - 1](ps["dur"] + t, ps["dur"])
        img = dissolve(prev, img, ease(t / TR))
    if T > TOTAL - 0.5:
        a = np.asarray(img).astype(np.float32) * clamp((TOTAL - T) / 0.5)
        img = Image.fromarray(a.astype(np.uint8))
    hud(img, T, si)
    captions(img, T)
    return img

SCAN = np.ones((H * S, 1, 1), np.float32); SCAN[2::3] = 0.80

def upscale(img):
    a = np.asarray(img).repeat(S, 0).repeat(S, 1).astype(np.float32)
    return (a * SCAN).astype(np.uint8)

def render_range(args):
    f0, f1, out = args
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W*S}x{H*S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                          "-preset", "medium", "-crf", "17", "-tune", "animation", "-pix_fmt", "yuv420p", out],
                         stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(upscale(frame(f / FPS)).tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "preview":
        for a in sys.argv[2:]:
            T = float(a)
            frame(T).resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(BUILD, f"prev_{a}.png"))
    elif mode == "contact":
        # contact sheet: 3 frames per scene
        ts = []
        for s in SC:
            for f in (0.2, 0.55, 0.9): ts.append(s["start"] + s["dur"] * f)
        cols = 9
        sheet = Image.new("RGB", (W * cols, H * 3))
        for i, T in enumerate(ts):
            sheet.paste(frame(T), ((i // 3) * W, (i % 3) * H))
        sheet.save(os.path.join(BUILD, "contact.png"))
    elif mode == "video":
        from multiprocessing import Pool
        n = int(round(TOTAL * FPS))
        k = 4
        chunks = [(i * n // k, (i + 1) * n // k, os.path.join(BUILD, f"part{i}.mp4")) for i in range(k)]
        with Pool(k) as pool:
            parts = pool.map(render_range, chunks)
        with open(os.path.join(BUILD, "parts.txt"), "w") as fh:
            for pth in parts: fh.write(f"file '{pth}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        os.path.join(BUILD, "parts.txt"), "-c", "copy", os.path.join(BUILD, "video.mp4")], check=True)
        print("frames", n)
