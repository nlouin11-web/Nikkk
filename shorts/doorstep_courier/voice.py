"""Dialogue takes (Supertonic 2, 44.1 kHz, runs offline). Usage: python voice.py <supertonic_dir> durations.json
Records several takes per line at the speed that fits its slot, then keeps the best one for
clarity (speech recognition), natural pitch movement and match to the baked lip movement.
No pitch shift, time stretch or echo: those are what made the first voices sound dirty."""
import sys, os, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, sosfilt, lfilter, resample_poly
import re, difflib, librosa, sherpa_onnx as so
from pocketsphinx import Decoder
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from script import LINES
D, dur = sys.argv[1], json.load(open(sys.argv[2])); OUT = os.path.join(HERE, "audio2"); os.makedirs(OUT, exist_ok=True)
p = D.rstrip("/") + "/"
tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(num_threads=int(os.environ.get("THREADS", 4)), supertonic=so.OfflineTtsSupertonicModelConfig(
    duration_predictor=p + "duration_predictor.int8.onnx", text_encoder=p + "text_encoder.int8.onnx", vector_estimator=p + "vector_estimator.int8.onnx",
    vocoder=p + "vocoder.int8.onnx", tts_json=p + "tts.json", unicode_indexer=p + "unicode_indexer.bin", voice_style=p + "voice.bin"))))
VOICE = {"C": 6, "Y": 2}; TAKES = 8; dec = Decoder(); rng = np.random.default_rng(3)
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


def say(text, sid, speed):
    c = so.GenerationConfig(); c.sid = sid; c.speed = float(np.clip(speed, .7, 1.6)); c.num_steps = 16; c.silence_scale = .2; c.extra = {"lang": "en"}
    o = tts.generate(text, c); return trim(np.array(o.samples), o.sample_rate), o.sample_rate


def heard(x, text):
    y = resample_poly(x, 1, 3); y = np.concatenate([np.zeros(3000), y, np.zeros(3000)]); y = (y / abs(y).max() * 26000).astype("<i2")
    dec.start_utt(); dec.process_raw(y.tobytes(), full_utt=True); dec.end_utt(); h = dec.hyp().hypstr.split() if dec.hyp() else []
    w = re.findall(r"[a-z']+", text.lower()); return sum(b.size for b in difflib.SequenceMatcher(None, w, h).get_matching_blocks()) / len(w)


def envl(x):
    n = SR // 30; x = x[:len(x) // n * n]; return np.sqrt((x.reshape(-1, n) ** 2).mean(1))


def lips(x, lid):
    a, r = sf.read(f"{HERE}/audio/{lid}.wav"); a, b = envl(a), envl(x); n = min(len(a), len(b))
    return max(np.corrcoef(a[max(0, -k):n - max(0, k)], b[max(0, k):n - max(0, -k)])[0, 1] for k in range(-3, 4))


# other punctuation for the same words changes rhythm; tried when lips are hard to match
ALT = {"c5": ["Mind if I come inside? ... Just to warm up.", "Mind if I come inside, just to warm up?"],
       "c6": ["Oh. That's alright.", "Oh, that's alright.", "Ohh... that's alright."],
       "c7": ["Alright. Well...", "Alright... well.", "All right, well."],
       "c8": ["Stay warm.", "Stay... warm!"], "c9": ["Nobody... answered you.", "Nobody answered you..."],
       "c12": ["I'll only be a minute...", "I'll only be... a minute.", "I will only be a minute."], "c14": ["Okay...?", "O.K.?", "Ohh, kay?"][:2]}
ALT["y1"] = ["Oh, sure!", "Oh sure."]; ALT["y4"] = ["Honey?", "Honey!"]; ALT["y2"] = ["Oh. Um... sorry.", "Oh, umm, sorry."]; ALT["c3"] = ["Thank you.", "Thank you..."]; ALT["c11"] = ["Don't you?", "Don't... you?"]
SLACK = {"y1": .25, "y2": .22, "y3": .15, "y4": .2, "y5": .7}   # she is off camera: only has to end before the next line
only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
for lid, sp, text, _ in LINES:
    if only and lid not in only: continue
    want, speed, best = dur[lid], 1.0, None; variants = [text] + ALT.get(lid, [])
    for t in range(TAKES * len(variants) + 1):
        s, sr = say(variants[t % len(variants)], VOICE[sp], speed); d = len(s) / sr
        if t == 0:
            if sp == "Y": want = float(np.clip(d, want, want + SLACK[lid]))
            speed = float(np.clip(d / want, .8, 1.3)); base = speed; continue          # first take only measures natural length
        x = resample_poly(s, 160, 147).astype(float)
        f0 = librosa.pyin(resample_poly(x, 1, 3), fmin=50, fmax=420, sr=16000)[0]
        mv = np.nanstd(12 * np.log2(f0 / np.nanmedian(f0))) if np.isfinite(f0).any() else 0
        h, lp = heard(x, text), lips(x, lid) if sp == "C" else 0
        score = 1.5 * h + 1.6 * lp + .12 * min(mv, 4) - 8 * max(0, abs(d - want) - .08)
        if best is None or score > best[0]: best = (score, x, d, h, lp, mv, speed)
        speed = float(np.clip(base * rng.uniform(.9, 1.12), .75, 1.35))
    _, x, d, h, lp, mv, speed = best
    x = sosfilt(butter(4, 65 if sp == "C" else 110, "hp", fs=SR, output="sos"), x)
    if sp == "C": x = peq(peq(x, 280, -1.5), 3200, 2.0, .8)
    x = level(x); f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); g = int(.04 * SR); x[-g:] *= np.linspace(1, 0, g)
    sf.write(f"{OUT}/{lid}.wav", x, SR, subtype="PCM_16")
    print(f"{lid:4s} slot {want:.2f} got {d:.2f} speed {speed:.2f} heard {h:.0%} lips {lp:.2f} pitch-move {mv:.1f}st", flush=True)
