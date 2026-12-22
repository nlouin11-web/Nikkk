"""Soundtrack: narration + mood-following chiptune + synthesized cat/foley SFX, ducked, -14 LUFS."""
import os, subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly
import render as R
from render import S, E, wd, TOTAL, BUILD
SR = 48000; NN = int(TOTAL * SR); rng = np.random.default_rng(3)
mus, fx, vo = np.zeros(NN), np.zeros(NN), np.zeros(NN)
def add(b, x, t, g=1.):
    i = int(t * SR)
    if i < 0: x = x[-i:]; i = 0
    x = x[:max(0, len(b) - i)]; b[i:i + len(x)] += x * g
T = lambda d: np.arange(int(d * SR)) / SR
def ph(f, n): return np.cumsum(np.broadcast_to(f, (n,))) / SR
def sq(f, n, d=.25): p = ph(f, n) % 1; return np.where(p < d, 1., -1.) - (2 * d - 1)
def tri(f, n): return 4 * np.abs(ph(f, n) % 1 - .5) - 1
def sine(f, n): return np.sin(2 * np.pi * ph(f, n))
def lp(x, a): return lfilter([a], [1, a - 1], x)
def nz(n): return rng.standard_normal(n)
mid = lambda m: 440 * 2 ** ((m - 69) / 12)
def res(x, f, q): 
    r = np.exp(-np.pi * f / q / SR); return lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * f / SR), r * r], x)
def meow(d=.6, f0=480, f1=760, f2=380, open_=1.):
    t = T(d); u = t / d; n = len(t); f = np.interp(u, [0, .3, .6, 1], [f0, f1, f1 * .95, f2]) * (1 + .012 * np.sin(2 * np.pi * 7 * t))
    src = lfilter([1], [1, -.75], 2 * (ph(f, n) % 1) - 1) * .3 + nz(n) * .02; w = np.interp(u, [0, .35, .7, 1], [0, 1, .8, .1]) * open_
    y = (1 - w) * res(src, 700, 5) + w * (res(src, 1250, 6) + .6 * res(src, 2400, 8)); y *= np.minimum(1, t / .04) * np.minimum(1, (d - t) / .16); return y / np.abs(y).max()
def purr(d):
    t = T(d); x = lp(nz(len(t)), .06) * (np.maximum(0, np.sin(2 * np.pi * 25 * t)) ** 3) * (.7 + .3 * np.sin(2 * np.pi * .7 * t)); return x / np.abs(x).max() * np.minimum(1, t / .3) * np.minimum(1, (d - t) / .3)
def thud(f=70, k=9): t = T(.5); return sine(f * (1 + 1.5 * np.exp(-t * 30)), len(t)) * np.exp(-t * k)
def crash():
    t = T(1.); y = lp(nz(len(t)), .7) * np.exp(-t * 14) * .6
    for i in range(26): k = rng.uniform(0, .35); f = rng.uniform(2200, 7500); y += np.where(t > k, np.sin(2 * np.pi * f * (t - k)) * np.exp(-np.maximum(0, t - k) * rng.uniform(18, 50)), 0) * .16
    return y + lp(nz(len(t)), .1) * np.exp(-t * 5) * .8
def crunch(): t = T(.12); return np.diff(nz(len(t)), prepend=0) * (rng.random(len(t)) > .6) * np.exp(-t * 32)
def whoosh(d=.4): t = T(d); return lp(nz(len(t)), .12) * np.sin(np.pi * t / d) ** 2 * 1.6
def pop_(f=600): t = T(.09); return sine(f + 900 * t / .09, len(t)) * np.exp(-t * 34)
def ding(m=(76, 83)): t = T(1.); return sum(np.sin(2 * np.pi * mid(x) * t) * np.exp(-t * 5) for x in m) / len(m)
def scrape(d): t = T(d); return res(nz(len(t)), 1900, 7) * (.5 + .5 * np.sin(2 * np.pi * 13 * t)) * np.minimum(1, t / .1) * np.minimum(1, (d - t) / .05)
def chirp(): t = T(.11); return sine(3100 + 1100 * np.sin(t * 60), len(t)) * np.sin(np.pi * t / t[-1]) ** 2
def step(): t = T(.07); return lp(nz(len(t)), .2) * np.exp(-t * 60) * 2
# --- score: (start, bpm, key chords, drive, style)
MAJ = [(60, [60, 64, 67]), (57, [57, 60, 64]), (65, [65, 69, 72]), (67, [67, 71, 74])]; MIN = [(57, [57, 60, 64]), (53, [53, 57, 60]), (50, [50, 53, 57]), (52, [52, 56, 59])]
SEC = [(0, 92, MIN, 0), (S("food") - .1, 132, MAJ, 2), (S("bites") - .1, 100, MAJ, 0), (S("shoes") - .1, 92, MIN, 0), (S("leave") - .1, 66, MIN, -1), (S("bird") - .1, 150, MIN, 2), (S("glass2") - .1, 0, None, 0),
       (S("sun") - .1, 88, MAJ, 1), (S("door") + .6, 160, MAJ, 2), (S("normal") - .1, 0, None, 0), (S("blink") - .1, 72, MAJ, -1), (S("zoom") - .1, 184, MIN, 2), (S("legs") - .1, 66, MAJ, -1), (S("loop") - .1, 92, MIN, 0), (TOTAL, 0, None, 0)]
for (a, bpm, ch, dr), nx in zip(SEC, SEC[1:]):
    if not ch: continue
    st = 60 / bpm / 4; k = 0; t = a; buf = np.zeros(NN)
    while t < nx[0] - .02:
        root, c = ch[(k // 16) % 4] if dr != 2 else ch[(k // 8) % 4]; n = int(st * 1.9 * SR); e = np.exp(-np.arange(n) / SR / (.09 if dr >= 0 else .3)) * np.minimum(1, np.arange(n) / 200)
        if dr >= 0 and k % 16 in ((0, 3, 6, 8, 11, 14) if dr < 2 else range(16)): add(buf, lp(sq(mid(c[[0, 1, 2, 1][k % 4]] + 12), n, .25), .35) * e, t, .10)
        if dr < 0 and k % 2 == 0: add(buf, tri(mid(c[[0, 1, 2, 1, 2, 1][k // 2 % 6]] + 12), n * 2)[:n * 2] * np.exp(-np.arange(n * 2) / SR / .35) * np.minimum(1, np.arange(n * 2) / 300), t, .16)
        if k % (4 if dr >= 0 else 8) == 0: m = int(st * 3.4 * SR); add(buf, tri(mid(root - 12), m) * np.exp(-np.arange(m) / SR / .3) * np.minimum(1, np.arange(m) / 200), t, .22)
        if dr >= 1 and k % 4 == 2: q = T(.04); add(buf, np.diff(nz(len(q)), prepend=0) * np.exp(-q * 90), t, .05)
        if dr == 2 and k % 8 == 0: add(buf, thud(55, 16), t, .3)
        if dr == 2 and k % 8 == 4: q = T(.12); add(buf, lp(nz(len(q)), .6) * np.exp(-q * 30), t, .12)
        k += 1; t += st
    tt = np.arange(NN) / SR; mus += buf * np.clip((tt - a) / .02 + 1, 0, 1) * np.clip((nx[0] - tt) / .06, 0, 1)
# --- sfx
def A(x, t, g): add(fx, x, t, g)
A(purr(1.9), 0, .10); A(meow(.5, 430, 700, 420), wd("bowl", 5) - .2, .10)
A(thud(90, 12), wd("bowl", 5) + .22, .5)
g0, g1 = wd("glass", 2), E("glass") + .12; A(scrape(g1 - g0), g0, .5); t = T(.42); A(sine(1500 - 2300 * t, len(t)) * .5, g1, .12); A(crash(), g1 + .5, .55)
A(pop_(500), S("up") - .1, .3); A(ding(), wd("up", 1), .16)
for i in range(22): A(crunch(), wd("food", 2) + i * .055, .05)
A(meow(.35, 520, 900, 600), wd("food", 2) + .55, .09); A(whoosh(), wd("food", 6) - .3, .4)
for i in range(3): A(crunch(), S("bites") + .0 + i / 3.6, .22); A(pop_(500 + i * 180), S("bites") - .02 + i / 3.6, .16)
A(thud(90, 14), S("shoes") + .45, .5); A(thud(90, 14), S("shoes") + 1.15, .5)
A(thud(60, 7), wd("leave", 3) - .05, .9); A(crash()[:4000] * 0 + lp(nz(4000), .3) * np.exp(-np.arange(4000) / 700), wd("leave", 3) - .05, .4)
c = wd("leave", 4) - .1; q = T(E("leave") - c + .3); A(lp(nz(len(q)), .25) * np.minimum(1, (q[-1] - q) / .1), c, .05); A(ding((64, 63)), wd("leave", 6), .14)
for i in range(7): A(chirp(), S("bird") - .05 + i * .14, .06)
c = wd("bird", 3)
for i in range(16): t = T(.03); A(sq(900 + 200 * (i % 3), len(t), .5) * np.exp(-t * 90), c + .06 + i * .055, .05)
A(thud(120, 10), S("glass2") + .1, .9); d_ = .85; t = T(d_); A(res(sq(700 + 260 * np.sin(t * 9) + 300 * t, len(t), .5), 1400, 5) * np.sin(np.pi * t / d_), S("glass2") + .55, .10); A(chirp(), S("glass2") + 1.25, .07)
A(purr(3.4), S("sun") - .1, .11); A(ding((79, 84, 88)), wd("sun", 10) - .05, .2)
A(pop_(900), S("door") + .25, .35)
for i in range(int(1.2 / .075)): A(step(), wd("door", 2) - .1 + i * .075, .22)
A(whoosh(.5), wd("door", 4) - .35, .5); A(ding((72, 76, 79, 84)), wd("door", 4) - .1, .25)
t = T(.45); A(lp(nz(len(t)), .5) * np.sin(2 * np.pi * (300 + 700 * t) * t) * (1 - t / .45), S("normal") - .12, .35)
A(purr(E("blink") - S("blink") + .5), S("blink"), .13); A(ding((76, 80, 83)), wd("blink", 13) - .05, .2)
for i in range(int(2.8 / .07)): A(step(), S("zoom") + i * .07, .16)
for i in range(5): A(whoosh(.35), S("zoom") - .1 + i * .62, .35)
A(meow(.8, 520, 980, 700), wd("zoom", 4) - .05, .10); A(crash(), S("zoom") + 2.35, .4)
A(thud(80, 12), S("legs") + .4, .35); A(purr(3.5), S("legs") + .3, .15); A(pop_(400), wd("legs", 7), .2)
A(pop_(800), S("loop") - .05, .25); A(ding((69, 68)), wd("loop", 4), .14)
# --- voice + duck
sr, v = wavfile.read(f"{BUILD}/vo.wav"); v = resample_poly(v.astype(np.float64), 2, 1)
v = v - lfilter([.0085], [1, -.9915], v); add(vo, v, 0)
env = lfilter([1 - np.exp(-1 / (.12 * SR))], [1, -np.exp(-1 / (.12 * SR))], np.abs(vo)); act = np.clip(env / .035, 0, 1)
duck = lfilter([1 - np.exp(-1 / (.08 * SR))], [1, -np.exp(-1 / (.08 * SR))], act)
mix = vo * 1.6 + mus * .75 * (1 - .55 * duck) + fx * .8 * (1 - .68 * duck)
mix = np.tanh(mix * 1.1) / 1.1; f = int(.02 * SR); mix[:f] *= np.linspace(.2, 1, f); mix[-f:] *= np.linspace(1, .2, f)
wavfile.write(f"{BUILD}/mix.wav", SR, (mix / np.abs(mix).max() * .9).astype(np.float32))
bed = mus * .75 * (1 - .55 * duck) + fx * .8 * (1 - .68 * duck); m = act > .6
print("voice over bed dB while speaking:", round(20 * np.log10(np.sqrt((1.5 * vo[m]) ** 2).mean() / np.sqrt(bed[m] ** 2).mean()), 1))
# two-pass loudness for a clean -14
import json, re
p = subprocess.run(["ffmpeg", "-i", f"{BUILD}/mix.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
j = json.loads(p[p.rindex("{"):p.rindex("}") + 1])
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{BUILD}/mix.wav", "-af", f"volume={-14 - float(j['input_i']):.2f}dB,alimiter=limit=0.80:attack=2:release=60:level=false", "-ar", "48000", "-ac", "2", f"{BUILD}/final.wav"], check=True)
