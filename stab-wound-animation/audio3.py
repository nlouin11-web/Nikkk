"""v3 soundtrack: no narration. Chiptune score + foley-style SFX keyed to render2 timeline."""
import os, subprocess
import numpy as np
import render2 as R2
import render3 as R

SR = 48000; TOTAL = R.TOTAL
N = int((TOTAL + 0.3) * SR)
rng = np.random.default_rng(2)
def add(buf, x, t, g=1.0):
    i = int(t * SR)
    if i < 0: x = x[-i:]; i = 0
    if i >= len(buf): return
    x = x[: len(buf) - i]; buf[i:i + len(x)] += x * g
def env(n, a=0.005, r=0.1):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)
def sq(f, n, duty=0.25):
    ph = (np.cumsum(np.broadcast_to(f, (n,))) / SR) % 1; return np.where(ph < duty, 1.0, -1.0)
def tri(f, n):
    ph = (np.cumsum(np.broadcast_to(f, (n,))) / SR) % 1; return 4 * np.abs(ph - 0.5) - 1
def sine(f, n): return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, (n,))) / SR)
def midi(m): return 440 * 2 ** ((m - 69) / 12)
def lp(x, a):
    y = np.zeros_like(x); s = 0.0
    for i in range(len(x)): s += a * (x[i] - s); y[i] = s
    return y
def noise(n): return rng.standard_normal(n)

# ---------- music ----------
mus = np.zeros(N)
BPM = 96; st = 60 / BPM / 4
# intro/outro (outdoor) major & light; tissue section minor, healing turns hopeful
def chords(t):
    if t < R.T_IN or t > R.T_OUT:
        return [(60, [60, 64, 67]), (65, [65, 69, 72]), (57, [57, 60, 64]), (67, [67, 71, 74])]
    if t < R.T_HRS:
        return [(57, [57, 60, 64]), (53, [53, 57, 60]), (52, [52, 55, 59]), (57, [57, 60, 64])]
    return [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]
step = 0; t = 0.0
while t < TOTAL - 0.5:
    bar = step // 16; k = step % 16
    root, ch = chords(t)[(bar // 2) % 4]
    n = int(st * SR)
    tissue = R.T_IN <= t <= R.T_OUT
    if not (R.T_DIVE < t < R.T_IN + 0.6):
        note = ch[[0, 1, 2, 1, 2, 0, 1, 2][k % 8]] + 12 + (12 if k in (7, 15) else 0)
        add(mus, sq(midi(note), n, 0.125) * env(n, 0.002, 0.08), t, 0.045)
        if k % 2 == 0:
            n2 = int(st * 2 * SR)
            add(mus, tri(midi(root - 12), n2) * env(n2, 0.003, 0.3), t, 0.17)
        if k % 4 == 2:
            nh = int(0.04 * SR); x = np.diff(noise(nh), prepend=0)
            add(mus, x * env(nh, 0.001, 0.012), t, 0.028)
        if k in (0, 8) and tissue and t > R.T_STY:
            nk = int(0.18 * SR); tt = np.arange(nk) / SR
            add(mus, sine(60 * np.exp(-tt * 14) + 40, nk) * np.exp(-tt * 16), t, 0.3)
    if k == 0:
        n3 = int(st * 16 * SR)
        pad = sum(tri(midi(m) * 1.003, n3) + tri(midi(m) * 0.997, n3) for m in ch) / 6
        e = np.minimum(1, np.arange(n3) / (0.5 * SR)) * np.minimum(1, (n3 - np.arange(n3)) / (0.5 * SR))
        add(mus, pad * e, t, 0.04)
    step += 1; t += st
fo = np.clip((TOTAL - np.arange(N) / SR) / 2.0, 0, 1); mus *= fo

# ---------- sfx ----------
fx = np.zeros(N)
def whoosh(d=0.8, up=True):
    n = int(d * SR); tt = np.linspace(0, 1, n)
    a = 0.02 + 0.3 * (tt if up else 1 - tt)
    y = np.zeros(n); s = 0.0; x = noise(n)
    for i in range(n): s += a[i] * (x[i] - s); y[i] = s
    return y * np.sin(np.pi * tt) ** 1.5 * 2.5
def boom():
    n = int(1.0 * SR); tt = np.arange(n) / SR
    return sine(70 * np.exp(-tt * 3) + 28, n) * np.exp(-tt * 3.5)
def blip():
    n = int(0.05 * SR); x = sq(1500, n, .5) * env(n, .001, .02); x[:n // 2] = sq(1000, n // 2, .5)[:n // 2] * env(n // 2, .001, .02); return x
def tick(): n = int(0.012 * SR); return sq(2600, n, .5) * env(n, .0005, .004)
def ff():   # fast-forward tape whirr
    n = int(0.45 * SR); tt = np.arange(n) / SR
    return (sq(400 + 2400 * tt / tt[-1], n, .5) * 0.4 + noise(n) * 0.15) * np.sin(np.pi * tt / tt[-1])
def crackle(d=0.25):
    n = int(d * SR); x = np.zeros(n); idx = rng.integers(0, n, 60); x[idx] = rng.uniform(-1, 1, 60)
    return lp(x, 0.6) * 3
def zap():
    n = int(0.1 * SR); tt = np.arange(n) / SR; return sq(1600 * np.exp(-tt * 20) + 200, n, .5) * np.exp(-tt * 30)
def squish():
    n = int(0.09 * SR); tt = np.arange(n) / SR; return sine(220 + 500 * tt / tt[-1], n) * np.exp(-tt * 30)
def tear():
    n = int(0.7 * SR); tt = np.arange(n) / SR
    return lp(noise(n), 0.25) * (np.exp(-tt * 5)) * 2 + sine(90 * np.exp(-tt * 4), n) * np.exp(-tt * 6) * 0.8
def chime():
    n = int(1.6 * SR); tt = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * midi(m) * tt) * np.exp(-tt * 2.5) for m in (72, 76, 79, 84)) / 4
def bird():
    n = int(0.12 * SR); tt = np.arange(n) / SR
    return sine(3200 + 900 * np.sin(tt * 90), n) * np.sin(np.pi * tt / tt[-1]) ** 2
def heartbeat(t, g):
    n = int(0.15 * SR); tt = np.arange(n) / SR
    th = sine(55 * np.exp(-tt * 6), n) * np.exp(-tt * 28)
    add(fx, th, t, g); add(fx, th * 0.6, t + 0.24, g)

# ---------- sfx ----------
fx = np.zeros(N)
def whoosh(d=0.8, up=True):
    n = int(d * SR); tt = np.linspace(0, 1, n)
    a = 0.02 + 0.3 * (tt if up else 1 - tt)
    y = np.zeros(n); s = 0.0; x = noise(n)
    for i in range(n): s += a[i] * (x[i] - s); y[i] = s
    return y * np.sin(np.pi * tt) ** 1.5 * 2.5
def boom():
    n = int(1.0 * SR); tt = np.arange(n) / SR
    return sine(70 * np.exp(-tt * 3) + 28, n) * np.exp(-tt * 3.5)
def blip():
    n = int(0.05 * SR); x = sq(1500, n, .5) * env(n, .001, .02); x[:n // 2] = sq(1000, n // 2, .5)[:n // 2] * env(n // 2, .001, .02); return x
def tick(): n = int(0.012 * SR); return sq(2600, n, .5) * env(n, .0005, .004)
def ff():   # fast-forward tape whirr
    n = int(0.45 * SR); tt = np.arange(n) / SR
    return (sq(400 + 2400 * tt / tt[-1], n, .5) * 0.4 + noise(n) * 0.15) * np.sin(np.pi * tt / tt[-1])
def crackle(d=0.25):
    n = int(d * SR); x = np.zeros(n); idx = rng.integers(0, n, 60); x[idx] = rng.uniform(-1, 1, 60)
    return lp(x, 0.6) * 3
def zap():
    n = int(0.1 * SR); tt = np.arange(n) / SR; return sq(1600 * np.exp(-tt * 20) + 200, n, .5) * np.exp(-tt * 30)
def squish():
    n = int(0.09 * SR); tt = np.arange(n) / SR; return sine(220 + 500 * tt / tt[-1], n) * np.exp(-tt * 30)
def tear():
    n = int(0.7 * SR); tt = np.arange(n) / SR
    return lp(noise(n), 0.25) * (np.exp(-tt * 5)) * 2 + sine(90 * np.exp(-tt * 4), n) * np.exp(-tt * 6) * 0.8
def chime():
    n = int(1.6 * SR); tt = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * midi(m) * tt) * np.exp(-tt * 2.5) for m in (72, 76, 79, 84)) / 4
def bird():
    n = int(0.12 * SR); tt = np.arange(n) / SR
    return sine(3200 + 900 * np.sin(tt * 90), n) * np.sin(np.pi * tt / tt[-1]) ** 2
def heartbeat(t, g):
    n = int(0.15 * SR); tt = np.arange(n) / SR
    th = sine(55 * np.exp(-tt * 6), n) * np.exp(-tt * 28)
    add(fx, th, t, g); add(fx, th * 0.6, t + 0.24, g)


amb = lp(noise(N), 0.01) * 4
mask = np.zeros(N)
for a, b in ((0, R.T_DIVE + 0.4), (R.T_OUT, TOTAL)):
    mask[int(a * SR):int(b * SR)] = 1
mask = np.convolve(mask, np.ones(int(0.3 * SR)) / (0.3 * SR), "same")
fx += amb * mask * 0.08
for t in (0.3, 1.6, 34.0, 35.4): 
    for j in range(3): add(fx, bird(), t + j * 0.13, 0.05)
# mosquito buzz: approach outdoors, close-up in tissue, fly-off
def buzz(t0, t1, g0, g1):
    n = int((t1 - t0) * SR); tt = np.arange(n) / SR
    f = 560 + 25 * np.sin(2 * np.pi * 6 * tt) + 15 * np.sin(2 * np.pi * 0.7 * tt)
    x = (sq(f, n, 0.3) * 0.6 + sq(f * 2.01, n, 0.5) * 0.25)
    x = lp(x, 0.35)
    g = np.linspace(g0, g1, n) * np.minimum(1, tt / 0.1) * np.minimum(1, (tt[-1] - tt) / 0.15)
    add(fx, x * g, t0)
buzz(0.2, 2.25, 0.05, 0.22)
buzz(R.T_LEAVE + 0.35, R.T_LEAVE + 1.8, 0.3, 0.0)
for k in range(0, 34, 2): add(fx, tick(), k / 30, 0.05)
add(fx, whoosh(0.9), R.T_DIVE - 0.1, 0.5); add(fx, boom(), R.T_IN, 0.55)
for t0, *_ in R.LABELS: add(fx, blip(), t0, 0.09)
for t0, n, s in R.TAGS:
    if t0 > R.T_IN + 0.1: add(fx, ff(), t0 - 0.05, 0.12)
# stylets sawing in
t = R.T_STY
while t < R.T_SAL - 0.2:
    add(fx, crackle(0.06), t, 0.08); t += 0.11
# saliva squirts
for k in range(6): add(fx, squish(), R.T_SAL + k * 0.3, 0.08)
# sipping
t = R.T_FEED
while t < R.T_LEAVE:
    nn = int(0.12 * SR); tt = np.arange(nn) / SR
    add(fx, sine(180 + 260 * tt / tt[-1], nn) * np.sin(np.pi * tt / tt[-1]) * (0.5 + 0.5 * noise(nn) * 0.3), t, 0.12); t += 0.24
# histamine pops
for i in range(6):
    td = R.T_MIN + 1.6 + i * 0.25
    for j in range(4): add(fx, squish(), td + j * 0.05, 0.07)
# itch crackle
t = R.T_ITCH
while t < R.T_HRS:
    add(fx, crackle(0.1), t, 0.1); add(fx, zap(), t, 0.04); t += 0.37
# heartbeat in tissue
t = R.T_IN + 0.2
while t < R.T_OUT:
    heartbeat(t, 0.18); t += 60 / 72
add(fx, whoosh(0.7, up=False), R.T_OUT - 0.2, 0.4)
add(fx, chime(), R.T_END + 0.3, 0.25)
add(fx, boom(), R.T_END + 2.9, 0.3)
mix = mus + fx
mix = np.tanh(mix * 1.2) / 1.2
mix /= np.abs(mix).max() / 0.89
st2 = np.stack([mix, mix], 1).astype(np.float32)
raw = os.path.join(R.BUILD, "mix3.f32"); open(raw, "wb").write(st2.tobytes())
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw,
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), os.path.join(R.BUILD, "mix3.wav")], check=True)
print("audio3 ok")
