"""Synthesised soundtrack: chiptune score, heartbeat, SFX, narration, ducking."""
import math, os, subprocess
import numpy as np
from timeline import SC, TOTAL, SR, BEATS, BUILD, label_abs_times, nerve_spawns
import render  # for simulation-driven cues (immune pops)

N = int((TOTAL + 0.5) * SR)
rng = np.random.default_rng(1)

def load(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()

def add(buf, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(buf): return
    x = x[: len(buf) - i]
    buf[i:i + len(x)] += x * g

def env(n, a=0.005, r=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)

def sq(f, n, duty=0.25):
    ph = (np.arange(n) * f / SR) % 1
    return np.where(ph < duty, 1.0, -1.0)

def tri(f, n):
    ph = (np.arange(n) * f / SR) % 1
    return 4 * np.abs(ph - 0.5) - 1

def midi(m): return 440 * 2 ** ((m - 69) / 12)

# ---------- music ----------
music = np.zeros(N, np.float32)
BPM = 100; st = 60 / BPM / 4
prog = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]  # Am F C G
step = 0; t = 0.0
end_music = TOTAL - 0.2
while t < end_music:
    bar = int(step // 16)
    root, ch = prog[(bar // 2) % 4]
    k = step % 16
    # arp
    note = ch[[0, 1, 2, 1][k % 4]] + 12 + (12 if k in (6, 14) else 0)
    n = int(st * SR)
    add(music, sq(midi(note), n, 0.125) * env(n, 0.002, 0.07), t, 0.05)
    # bass on 8ths
    if k % 2 == 0:
        n2 = int(st * 2 * SR)
        add(music, tri(midi(root - 12), n2) * env(n2, 0.003, 0.25), t, 0.16)
    # hat
    if k % 4 == 2:
        nh = int(0.04 * SR); x = rng.standard_normal(nh); x = np.diff(x, prepend=0)
        add(music, x * env(nh, 0.001, 0.012), t, 0.03)
    # pad at bar start
    if k == 0:
        n3 = int(st * 16 * SR)
        pad = sum(tri(midi(m), n3) for m in ch) / 3
        e = np.minimum(1, np.arange(n3) / (0.4 * SR)) * np.minimum(1, (n3 - np.arange(n3)) / (0.4 * SR))
        add(music, pad * e, t, 0.035)
    step += 1; t += st
# fade music in/out
fi = np.minimum(1, np.arange(N) / (1.2 * SR))
fo = np.clip((TOTAL - np.arange(N) / SR) / 2.5, 0, 1)
music *= fi * fo

# ---------- narration ----------
vo = np.zeros(N, np.float32)
for s in SC:
    for c in s["caps"]:
        add(vo, load(c["wav"]), c["start"], 0.9)

# duck music under voice
e = np.abs(vo)
w = int(0.08 * SR)
sm = np.convolve(e, np.ones(w) / w, mode="same")
duck = 1 - 0.5 * np.clip(sm * 12, 0, 1)
duck = np.convolve(duck, np.ones(w) / w, mode="same")
music *= duck

# ---------- heartbeat ----------
hb = np.zeros(N, np.float32)
def thump(g):
    n = int(0.16 * SR); tt = np.arange(n) / SR
    f = 55 * np.exp(-tt * 6)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 28) * g
for b in BEATS:
    si = next(i for i, s in enumerate(SC) if b < s["start"] + s["dur"]) if b < TOTAL else 8
    g = 0.55 if si == 5 else 0.32
    add(hb, thump(1.0), b, g)
    add(hb, thump(0.6), b + 0.26 * (60 / 72) * 0.9, g)

# ---------- sfx ----------
fx = np.zeros(N, np.float32)
def blip():
    n = int(0.06 * SR); x = sq(1320, n, 0.5) * env(n, 0.001, 0.03)
    x[: n // 2] = sq(880, n // 2, 0.5) * env(n // 2, 0.001, 0.03)
    return x
def whoosh(dur=0.45):
    n = int(dur * SR); x = rng.standard_normal(n)
    out = np.zeros(n); y = 0.0
    tt = np.arange(n) / n
    a = 0.02 + 0.25 * np.sin(np.pi * tt)
    for i in range(n): y += a[i] * (x[i] - y); out[i] = y
    return out * np.sin(np.pi * tt) * 2.2
def zap():
    n = int(0.12 * SR); tt = np.arange(n) / SR
    f = 1800 * np.exp(-tt * 18) + 300
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-tt * 25)
def pop():
    n = int(0.08 * SR); tt = np.arange(n) / SR
    f = 300 + 1400 * tt / tt[-1]
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 35)
def tick():
    n = int(0.015 * SR); return sq(2400, n, 0.5) * env(n, 0.0005, 0.005)
def alarm():
    n = int(0.12 * SR); return sq(988, n, 0.5) * env(n, 0.002, 0.2)
def chime():
    n = int(1.2 * SR); tt = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * midi(m) * tt) * np.exp(-tt * 3) for m in (69, 76, 81)) / 3

W = whoosh()
for i, s in enumerate(SC[1:], 1):
    add(fx, W, s["start"] - 0.15, 0.35)
for T in label_abs_times(): add(fx, blip(), T, 0.10)
# title typing ticks
for k in range(0, 49, 2): add(fx, tick(), k / 34, 0.06)
# xray scan riser
n = int(2.0 * SR); tt = np.arange(n) / SR
add(fx, sq(1, n, 0.5) * 0 + np.sin(2 * np.pi * np.cumsum(200 + 600 * tt / 2) / SR) * 0.5 * np.sin(np.pi * tt / 2), 1.15, 0.08)
S4 = SC[3]
for k, s0 in enumerate(nerve_spawns(S4["dur"])): add(fx, zap(), S4["start"] + s0, 0.07 if k else 0.12)
S6 = SC[5]
t0 = S6["start"] + 0.70 * S6["dur"]
t = t0
while t < S6["start"] + S6["dur"] - 0.1:
    add(fx, alarm(), t, 0.07); t += 0.5
S7 = SC[6]
for e in render.SIM7[1]:
    if e is not None and e < S7["dur"]: add(fx, pop(), S7["start"] + e, 0.12)
add(fx, chime(), SC[8]["start"] + 0.52 * SC[8]["dur"], 0.22)

mix = music + vo + hb + fx
mix = np.tanh(mix * 1.1) / 1.1
mix /= max(1e-6, np.abs(mix).max()) / 0.89
st = np.stack([mix, mix], 1).astype(np.float32)
open(os.path.join(BUILD, "mix.f32"), "wb").write(st.tobytes())
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2",
                "-i", os.path.join(BUILD, "mix.f32"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-ar", str(SR), os.path.join(BUILD, "mix.wav")], check=True)
print("audio ok", TOTAL)
