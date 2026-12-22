"""Clean dialogue takes. Usage: python voice.py <kokoro_dir> durations.json
Each line is generated at the speed that fits its slot, so the baked lip movement still lines up.
No pitch shift, time stretch or echo: those are what made the first voices sound dirty."""
import sys, os, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, sosfilt, lfilter, resample_poly
from kokoro_onnx import Kokoro
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from script import LINES
D, dur = sys.argv[1], json.load(open(sys.argv[2])); OUT = os.path.join(HERE, "audio2"); os.makedirs(OUT, exist_ok=True)
k = Kokoro(f"{D}/kokoro-v1.0.onnx", f"{D}/voices-v1.0.bin"); st = k.get_voice_style
VOICE = {"C": .5 * st("am_onyx") + .5 * st("am_michael"), "Y": st("af_heart")}
SR = 48000


def peq(x, f, g, q=1.0, kind="peak"):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; c, s = np.cos(w), np.sin(w); al = s / 2 / q
    if kind == "peak":
        b, a = [1 + al * A, -2 * c, 1 - al * A], [1 + al / A, -2 * c, 1 - al / A]
    else:  # high shelf
        r = 2 * np.sqrt(A) * al
        b = [A * (A + 1 + (A - 1) * c + r), -2 * A * (A - 1 + (A + 1) * c), A * (A + 1 + (A - 1) * c - r)]
        a = [A + 1 - (A - 1) * c + r, 2 * (A - 1 - (A + 1) * c), A + 1 - (A - 1) * c - r]
    return lfilter(np.array(b) / a[0], np.array(a) / a[0], x)


def trim(s, sr):
    n = int(.01 * sr); r = np.sqrt(np.convolve(s ** 2, np.ones(n) / n, "same")); i = np.where(r > r.max() * .012)[0]
    return s[max(0, i[0] - int(.012 * sr)):i[-1] + int(.05 * sr)]


def level(x, target=-19):  # gentle compression, then match speech loudness line to line
    e = np.sqrt(np.maximum(sosfiltfilt(butter(2, 12, "lp", fs=SR, output="sos"), x ** 2), 1e-9))
    db = 20 * np.log10(e); top = np.percentile(db, 85)
    x = x * 10 ** (-np.maximum(db - (top - 6), 0) * .45 / 20)
    v = np.sqrt((x[e > e.max() * .15] ** 2).mean()); return x * 10 ** (target / 20) / v


for lid, sp, text, _ in LINES:
    want, sp0 = dur[lid], .88 if sp == "C" else 1.0; best = None
    for _i in range(5):
        s, sr = k.create(text, voice=VOICE[sp], speed=float(np.clip(sp0, .72, 1.4)), lang="en-us"); s = trim(s, sr); d = len(s) / sr
        if best is None or abs(d - want) < abs(best[1] - want): best = (s, d, sp0)
        if abs(d - want) < .03: break
        sp0 *= d / want
    s, d, sp0 = best; x = resample_poly(s, 2, 1).astype(float)
    x = sosfilt(butter(4, 70 if sp == "C" else 110, "hp", fs=SR, output="sos"), x)
    x = peq(x, 260, -2.5) if sp == "C" else peq(x, 300, -1.5)
    x = peq(x, 3200, 4.0 if sp == "C" else 1.0, .8)
    x = peq(x, 7000, 4.5 if sp == "C" else 0.5, .7, "shelf")
    x = level(x); f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); g = int(.03 * SR); x[-g:] *= np.linspace(1, 0, g)
    sf.write(f"{OUT}/{lid}.wav", x, SR, subtype="PCM_16")
    print(f"{lid:4s} want {want:.2f} got {d:.2f} speed {sp0:.2f} peak {abs(x).max():.2f}")
