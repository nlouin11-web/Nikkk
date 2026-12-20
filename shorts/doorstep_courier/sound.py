"""Synth SFX + dialogue mix for 'The Courier'. Usage: python sound.py durations.json out.wav"""
import sys, os, numpy as np, scipy.io.wavfile as w
from scipy.signal import butter, sosfilt, resample_poly
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline

SR = 44100
rng = np.random.default_rng(1)
lines, EV, TOTAL = timeline.build(sys.argv[1])
N = int((TOTAL + 0.5) * SR)
mix = np.zeros(N, np.float32)
lp = lambda x, c, o=2: sosfilt(butter(o, c, 'lp', fs=SR, output='sos'), x).astype(np.float32)
hp = lambda x, c, o=2: sosfilt(butter(o, c, 'hp', fs=SR, output='sos'), x).astype(np.float32)
bp = lambda x, a, b: sosfilt(butter(2, [a, b], 'bp', fs=SR, output='sos'), x).astype(np.float32)


def put(sig, t, g=1.0):
    i = int(t * SR)
    if i >= N: return
    seg = sig[:N - i] * g
    mix[i:i + len(seg)] += seg


def norm(x): return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


def env_ar(n, a, r):
    e = np.ones(n, np.float32); ai = int(a * SR); ri = int(r * SR)
    if ai: e[:ai] = np.linspace(0, 1, ai)
    if ri: e[-ri:] *= np.linspace(1, 0, ri)
    return e


def knock():
    n = int(0.25 * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * 110 * t) * np.exp(-t * 35) + lp(rng.normal(0, 1, n), 1200) * np.exp(-t * 60) * 0.6
    return norm(y)


def creak(d=0.6, f0=320):
    n = int(d * SR); t = np.arange(n) / SR
    f = f0 + 60 * np.sin(2 * np.pi * 3 * t) + rng.normal(0, 8, n).cumsum() / 200
    ph = 2 * np.pi * np.cumsum(f) / SR
    pulses = (np.sin(2 * np.pi * 38 * t) > 0.6).astype(np.float32)
    y = np.sign(np.sin(ph)) * 0.3 + np.sin(ph * 2) * 0.3
    y = bp(y * (0.4 + 0.6 * pulses), 300, 2500) * np.sin(np.linspace(0, np.pi, n)) ** 0.7
    return norm(y)


def thud(d=0.5):
    n = int(d * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * np.cumsum(70 + 80 * np.exp(-t * 30)) / SR) * np.exp(-t * 12) + lp(rng.normal(0, 1, n), 900) * np.exp(-t * 40) * 0.7
    return norm(y)


def scribble(d):
    n = int(d * SR); t = np.arange(n) / SR
    y = bp(rng.normal(0, 1, n), 2500, 7000) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 5.5 * t))) * env_ar(n, 0.05, 0.1)
    return norm(y)


def boom(d=2.2):
    n = int(d * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * np.cumsum(32 + 50 * np.exp(-t * 10)) / SR) * np.exp(-t * 2.2) + lp(rng.normal(0, 1, n), 900) * np.exp(-t * 2.8) * 0.35
    return norm(y)


def stinger(d=1.6):  # dissonant string-ish screech
    n = int(d * SR); t = np.arange(n) / SR
    y = sum(np.sign(np.sin(2 * np.pi * f * t + rng.uniform(0, 6))) for f in (466, 493, 523, 987)) / 4
    y = bp(y, 400, 5000) * np.exp(-t * 2.5) * (1 - np.exp(-t * 80))
    return norm(y)


def drone(d):
    n = int(d * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 58.3 * t) + 0.3 * np.sin(2 * np.pi * 110.7 * t)
    y += lp(rng.normal(0, 1, n), 300) * 0.4
    return norm(y) * (np.linspace(0, 1, n) ** 1.5)


def whoosh(d=0.32):
    n = int(d * SR); x = rng.normal(0, 1, n)
    y = bp(x, 500, 4000) * np.sin(np.linspace(0, np.pi, n)) ** 1.6
    return norm(y)


def tick():
    n = int(0.06 * SR); t = np.arange(n) / SR
    return norm(hp(rng.normal(0, 1, n), 3000) * np.exp(-t * 120) + np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 90) * 0.5)


def load(path):
    sr, a = w.read(path)
    a = a.astype(np.float32) / (32768 if a.dtype == np.int16 else 1)
    if a.ndim > 1: a = a.mean(1)
    if sr != SR: a = resample_poly(a, SR, sr).astype(np.float32)
    return a


# ---- rain ambience: muffled when door closed, open/bright when door open, muffled again in house pan
rain = bp(rng.normal(0, 1, N), 400, 9000) * 0.5 + lp(rng.normal(0, 1, N), 500) * 0.5
rain = norm(rain)
rain_muf = lp(rain, 600, 4)
tt = np.arange(N) / SR
openness = np.interp(tt, [0, EV["door_open"][0], EV["door_open"][1], EV["pan_out"][0], EV["pan_out"][1], EV["pan_back"][0], EV["pan_back"][1],
                          EV["door_close"][0], EV["door_close"][1], EV["force_open"][0], EV["force_open"][1], TOTAL],
                     [0, 0, 1, 1, 0.35, 0.35, 1, 1, 0.15, 0.15, 1, 1])
amb = (rain * openness + rain_muf * (1 - openness)) * 0.09
end_fade = np.interp(tt, [0, EV["endcard"][0], EV["endcard"][0] + 0.5, TOTAL + 1], [1, 1, 0, 0])
mix += amb * end_fade

# ---- foley
for k in EV["knock"]: put(knock(), k, 0.5)
put(creak(0.65, 300), EV["door_open"][0], 0.12)
put(scribble(1.0), EV["sign"][0] + 0.35, 0.06)
# house silence: clock ticks during the pan
for i in range(int((EV["pan_back"][0] - EV["pan_out"][1]) / 0.5) + 1):
    put(tick(), EV["pan_out"][1] + 0.2 + i * 0.5, 0.08)
put(creak(0.45, 260), EV["door_close"][0], 0.08)
put(thud(), EV["door_close"][1], 0.35)  # door stopped by hand
put(stinger(1.2), EV["grab"], 0.18)
put(creak(0.35, 380), EV["force_open"][0], 0.14)
put(boom(), EV["force_open"][1] - 0.05, 0.42)
c9 = [l for l in lines if l["id"] == "c9"][0]
dr = drone(EV["choice"][0] - c9["start"] + 0.4)
put(dr, c9["start"] - 0.3, 0.16)
put(stinger(1.8), EV["tilt"][0] + 0.15, 0.22)
put(whoosh(), EV["choice"][0] - 0.16, 0.25)
for i in range(3): put(tick(), EV["choice"][0] + 0.6 + i * 1.0, 0.25)
put(boom(1.6), EV["endcard"][0], 0.3)

# ---- dialogue (POV voice slightly closer/louder)
for l in lines:
    a = load(os.path.join(HERE, "audio", l["id"] + ".wav"))
    put(a, l["start"], 0.9 if l["sp"] == "Y" else 1.0)

# ---- master
x = mix / (np.abs(mix).max() + 1e-9)
x = np.tanh(x * 1.6) / np.tanh(1.6) * 0.95
w.write(sys.argv[2], SR, (x * 32767).astype(np.int16))
print("wrote", sys.argv[2], round(len(x) / SR, 2), "s")
