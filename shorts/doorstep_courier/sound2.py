"""Cinematic stereo mix from CC0 recordings (npm @fastmotion/sfx, sounds CC0 1.0).
Usage: SFX=<pkg>/sounds python sound2.py durations.json out.wav [stem_dir]"""
import sys, os, json, glob, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, resample_poly, fftconvolve
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline
SR = 48000; rng = np.random.default_rng(7)
lines, EV, TOTAL = timeline.build(sys.argv[1]); L = {l["id"]: l for l in lines}
N = int((TOTAL + .02) * SR); tt = np.arange(N) / SR
bus = {k: np.zeros((N, 2)) for k in ("amb", "fx", "score", "vox")}
flt = lambda x, c, t, o=2: sosfilt(butter(o, c, t, fs=SR, output="sos"), x, axis=0)


def S(name, rate=1.0):  # load, peak-normalise, optional slow-down (= deeper)
    x, sr = sf.read(glob.glob(f"{os.environ['SFX']}/*/{name}.flac")[0], always_2d=True)
    if x.shape[1] == 1: x = np.repeat(x, 2, 1)
    if rate != 1: x = resample_poly(x, 100, int(round(100 * rate)), axis=0)
    return x / abs(x).max()


def put(b, x, t, db, pan=0.0, peak_at=None):
    if x.ndim == 1: x = np.stack([x, x], 1)
    if peak_at is not None: t = peak_at - abs(x).max(1).argmax() / SR
    x = x * 10 ** (db / 20) * [min(1, 1 - pan), min(1, 1 + pan)]
    i = int(t * SR)
    if i < 0: x, i = x[-i:], 0
    x = x[:max(0, N - i)]; bus[b][i:i + len(x)] += x


def room(x, rt, wet, cut=4500):  # short decorrelated tail
    n = int(rt * SR); t = np.arange(n) / SR
    ir = flt(rng.normal(0, 1, (n, 2)) * np.exp(-6.9 * t / rt)[:, None], cut, "lp"); ir[:int(.008 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0)); y = np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1) * wet
    y[:len(x)] += x; return y


def creak(d, rate0, rate1, f=(310, 720, 1450, 2300)):  # stick-slip: irregular clicks ringing a wooden panel
    n = int(d * SR); e = np.zeros(n); p = 0.0
    while p < d - .02:
        u = p / d; e[int(p * SR)] = rng.uniform(.4, 1) * np.sin(np.pi * min(1, u * 1.05)) ** .6
        p += 1 / (rate0 + (rate1 - rate0) * u) * rng.uniform(.75, 1.3)
    t = np.arange(int(.05 * SR)) / SR
    ir = sum(np.sin(2 * np.pi * k * t) * np.exp(-t * (60 + k / 12)) / (1 + i * .5) for i, k in enumerate(f))
    y = fftconvolve(e, ir)[:n]; return y / abs(y).max()


# ---- rain made of separate drops, not a noise bed: spaced, panned, each a different size
drops = np.zeros((N + SR, 2)); drip = S("props-drip")[:int(.35 * SR), 0]
for near, rate, amp in ((False, 55, .10), (True, 7, .5)):
    for t0 in np.cumsum(rng.exponential(1 / rate, int(TOTAL * rate * 1.2))):
        if t0 >= TOTAL: break
        f0 = rng.uniform(900, 3600) if not near else rng.uniform(420, 1500); n = int(rng.uniform(.012, .035) * SR); t = np.arange(n) / SR
        x = np.sin(2 * np.pi * f0 * (1 + 3 * t) * t) * np.exp(-t * 4.5 * SR / n) * np.minimum(1, t / .0008)
        p = rng.uniform(.15, .85); i = int(t0 * SR); g = amp * rng.lognormal(-.4, .5)
        drops[i:i + n] += x[:, None] * g * [np.sqrt(1 - p), np.sqrt(p)]
for t0 in np.cumsum(rng.uniform(.9, 2.4, 40)):  # gutter drip
    if t0 < TOTAL: i = int(t0 * SR); drops[i:i + len(drip)] += (drip * rng.uniform(.2, .45))[:, None] * [.35, .9]
drops = room(drops[:N], .35, .35, 6000)[:N]
o, c, po, pb, fo, ec = EV["door_open"], EV["door_close"], EV["pan_out"], EV["pan_back"], EV["force_open"], EV["endcard"][0]
opn = np.interp(tt, [0, o[0], o[1], po[0], po[1], pb[0], pb[1], c[0], c[1], fo[0], fo[1]], [0, 0, 1, 1, .15, .15, 1, 1, .05, .05, 1])[:, None]
swell = np.interp(tt, [0, 8, 13, 19, 26, 28, 30, 37, TOTAL], [.8, .8, 1.25, .8, .9, .7, .45, .15, .1])[:, None]
fade = np.interp(tt, [0, ec - .1, ec + .15], [1, 1, 0])[:, None]
bus["amb"] += (drops * opn + flt(drops, 450, "lp", 4) * .9 * (1 - opn)) * swell * fade * .5
put("amb", flt(S("cinematic-thunder-massive", .8), 260, "lp"), 8.6, -17, -.3)   # far-off thunder on "It's freezing"
put("amb", flt(S("cinematic-thunder-big", .85), 320, "lp"), 24.7, -19, .3)

# ---- foley
for k, t in enumerate(EV["knock"]):
    y = np.zeros((int(.35 * SR), 2)); kn, bd = S("foley-wood-touch", .9 - .04 * k), S("impact-medium-hard", .85)
    y[:len(kn)] += kn[:len(y)] * .8; y[:len(bd)] += bd[:len(y)] * .7
    put("fx", room(y, .35, .3, 2500), t, -5 + k)
put("fx", S("mechanical-latch-heavy"), .48, -10)
put("fx", room(np.stack([creak(.7, 26, 60)] * 2, 1), .4, .3), o[0], -19, -.25)
put("fx", S("props-tape"), 3.35, -30); put("fx", S("foley-card-touch"), 3.6, -19)          # clipboard
pw = S("writing-pen-write")[:int(.62 * SR)]; pw[-2000:] *= np.linspace(1, 0, 2000)[:, None]; put("fx", pw, 6.52, -13, .15); put("fx", S("writing-pen-tick"), EV["sign"][1] - .2, -14, .15)
put("fx", S("foley-paper-slide"), 7.35, -20); put("fx", S("props-box-open", .85), 7.6, -13, .1)  # parcel changes hands
put("fx", S("foley-fabric-slide"), 8.05, -17)
for t, g in ((8.75, -17), (9.7, -21), (11.6, -20), (12.7, -19), (17.8, -21), (23.45, -19)): put("fx", S("foley-fabric-slide", rng.uniform(.8, 1.05)), t, g, rng.uniform(-.3, .3))
put("fx", S("whoosh-medium-soft"), 0, -15, .3, peak_at=np.mean(po)); put("fx", S("whoosh-medium-soft", 1.1), 0, -14, -.3, peak_at=np.mean(pb))
clk = S("time-clock"); clk = clk[:int(.12 * SR)]
for i in range(6): put("fx", room(clk, .7, .5, 3000), po[1] + .15 + i * .5, -15 + (3 if i > 3 else 0), .45)
put("fx", S("bass-rumble-medium"), 21.7, -16)                                              # nobody answers
put("fx", creak(.4, 30, 80), c[0], -22); put("fx", S("foley-wood-slide", .7), c[0], -18)
hand = np.zeros((int(.5 * SR), 2)); a, b = S("impact-heavy-hard", .9), S("foley-wood-touch", .7); hand[:len(a)] += a[:len(hand)] * .9; hand[:len(b)] += b * .7
put("fx", room(hand, .5, .3, 2500), c[1], -4)                                              # door stopped dead
for i in range(4): put("fx", S("impact-light-hard", .8 + .08 * i), EV["grab"] + .05 + .055 * i, -15 - i, -.5)  # fingers land one by one
put("fx", creak(.75, 14, 48, (240, 560, 1180, 1900)), EV["grab"] + .1, -14, -.4)
put("fx", S("reverse-whoosh-medium-strong"), 0, -13, peak_at=fo[0] + .1)
put("fx", S("cinematic-slam-massive"), fo[1] - .1, -6); put("fx", room(S("impact-deep-hard"), .5, .25), fo[1] - .08, -7)
tl = EV["tilt"]
for i in range(9):                                                                           # neck cracks through the tilt
    x = creak(.07, 60, 60, (900, 1900, 3100)); put("fx", room(np.stack([x, x], 1), .25, .3), tl[0] + .03 + .43 * (i / 9) ** .8 + rng.uniform(0, .015), -13 + 5 * np.sin(np.pi * i / 8), .2)
ch = EV["choice"][0]
put("fx", S("whoosh-fast-medium"), 0, -13, peak_at=ch); put("fx", S("mechanical-switch-heavy"), ch, -14)
for i in range(3): put("fx", S("mechanical-switch-heavy", 1.15), ch + .6 + i, -10); put("fx", S("impact-deep-soft"), ch + .6 + i, -13)
put("fx", S("cinematic-drum-massive"), ec, -6)

# ---- score: low beating pad + bowed high cluster + quickening heartbeat; nothing plays under the friendly part
def pad(t0, t1, fs, db, a=1.0, r=.3, bright=600):
    n = int((t1 - t0) * SR); t = np.arange(n) / SR; y = np.zeros((n, 2))
    for f in fs:
        for ch_ in (0, 1):
            det = f * (1 + rng.uniform(-.004, .004)); ph = 2 * np.pi * np.cumsum(det * (1 + .003 * np.sin(2 * np.pi * rng.uniform(.15, .4) * t + rng.uniform(0, 6)))) / SR
            y[:, ch_] += sum(np.sin(h * ph) / h ** 1.6 for h in (1, 2, 3, 4, 5)) * (1 + .35 * np.sin(2 * np.pi * rng.uniform(.2, .7) * t + rng.uniform(0, 6)))
    y = flt(y, bright, "lp") * np.interp(t, [0, a, t[-1] - r, t[-1]], [0, 1, 1, 0])[:, None]; put("score", y / abs(y).max(), t0, db)
pad(9.2, 14.2, (55, 58.3), -23, 2.5, 1.5)
pad(19.6, 23.6, (49, 52), -19, 1.5, 1.0)
pad(fo[1] + .2, ec, (41.2, 43.7, 61.7), -13, 3)
pad(31.6, ec, (311, 329.6, 349.2), -25, 5.5, .15, 2200)
pad(tl[0], ec, (622, 659, 698), -25, .25, .1, 4000)
put("score", S("riser-4s-soft"), 0, -15, peak_at=ec - .05)
hb = flt(S("impact-deep-firm", .9), 140, "lp"); t = 29.9
while t < ec - .15:
    put("score", hb, t, -11); put("score", hb, t + .2, -15); t += np.interp(t, [29.9, 36, ec], [1.05, .8, .52])

# ---- dialogue: dry and centred, early/late takes nudged by whole frames onto the baked mouth shapes
def env(p):
    a, sr = sf.read(p); n = sr // 30; a = a[:len(a) // n * n]; return np.sqrt((a.reshape(-1, n) ** 2).mean(1))
talk = np.zeros(N)
for l in lines:
    p = f"{HERE}/audio2/{l['id']}.wav"; a, b = env(f"{HERE}/lips/{l['id']}.wav"), env(p); n = min(len(a), len(b))
    lag = max(range(-3, 4), key=lambda k: np.corrcoef(a[max(0, -k):n - max(0, k)], b[max(0, k):n - max(0, -k)])[0, 1])
    if l["sp"] == "Y": lag = 0
    x = sf.read(p)[0]; x = np.stack([x, x], 1); inside = l["id"] in ("y4", "y5"); g = 0
    x = room(x, .55, .16) if inside else room(x, .22, .05)          # she calls into the house; everything else stays dry
    if l["start"] > EV["force_open"][1]: g = 2.5
    t0 = l["start"] - lag / 30; put("vox", x, t0, g); talk[int(t0 * SR):int(t0 * SR) + int(.98 * len(sf.read(p)[0]))] = 1

# ---- mix: effects step back under speech, then a linear gain (limiter only catches stray peaks)
k = np.exp(-np.arange(int(.4 * SR)) / (.09 * SR)); duck = fftconvolve(np.concatenate([talk[int(.05 * SR):], np.zeros(int(.05 * SR))]), k / k.sum())[:N].clip(0, 1)[:, None]
bus["amb"] *= 10 ** (-5 * duck / 20); bus["fx"] *= 10 ** (-4 * duck / 20); bus["score"] *= 10 ** (-7 * duck / 20)
mix = sum(bus.values()); mix = sosfiltfilt(butter(2, 28, "hp", fs=SR, output="sos"), mix, axis=0)
mix[-int(.05 * SR):] *= np.linspace(1, 0, int(.05 * SR))[:, None]
sf.write(sys.argv[2], mix, SR, subtype="FLOAT")
if len(sys.argv) > 3:
    os.makedirs(sys.argv[3], exist_ok=True); [sf.write(f"{sys.argv[3]}/{n}.wav", b, SR, subtype="FLOAT") for n, b in bus.items()]
print("wrote", sys.argv[2], "peak", abs(mix).max().round(2))
