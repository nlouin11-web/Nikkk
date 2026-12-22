"""Narration: Kokoro-82M (Apache-2.0) run locally, then force-aligned for word timings.
Set KOKORO_DIR to a folder with model.onnx, voices/, config.json, us_gold.json, us_silver.json."""
import json, os, re, sys, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, "build")
KD = os.environ.get("KOKORO_DIR", "")
SR = 24000
VOICE = os.environ.get("CAT_VOICE", "af_heart")
# (id, text, speed, silence after in seconds)
LINES = [
 ("hook",   "It's five a.m., and I am starving.", 1.08, .22),
 ("bowl",   "My bowl is half empty. I might not make it.", 1.02, .25),
 ("glass",  "So I push her water off the table. Slowly.", 1.0, 1.05),
 ("up",     "Oh good. You're awake.", 1.0, .40),
 ("food",   "Seven a.m. Breakfast! I love her. This is the best day of my life!", 1.12, .20),
 ("bites",  "Three bites. I'm done.", 1.0, .45),
 ("shoes",  "Then she puts on her shoes.", 1.0, .25),
 ("leave",  "She's leaving me. Forever. Just like yesterday.", .98, .45),
 ("bird",   "Ten a.m. Bird. I would destroy him.", 1.04, .30),
 ("glass2", "But there is glass.", .95, .55),
 ("sun",    "One p.m. I follow the sun across the floor. This is my job.", .98, .45),
 ("door",   "Six p.m. The door! She's back! She's alive!", 1.14, .30),
 ("normal", "Okay. Act normal.", 1.0, .50),
 ("blink",  "I just look at her, and blink. Slowly. That's how cats say, I love you.", .93, .60),
 ("zoom",   "Three a.m. I have never felt so alive!", 1.15, .95),
 ("legs",   "Then I fall asleep on her legs, so she can never leave.", .93, .75),
 ("loop",   "Wait. What time is it?", 1.0, .30),
]
def g2p_setup():
    v = json.load(open(f"{KD}/config.json"))["vocab"]
    d = json.load(open(f"{KD}/us_silver.json")); d.update(json.load(open(f"{KD}/us_gold.json")))
    return v, d
FIX = {"a.m.": "ˌAˈɛm", "p.m.": "pˌiˈɛm", "a": "ɐ", "the": "ðə", "i": "I", "to": "tə", "and": "ænd", "i'm": "Im", "it's": "ɪts",
       "she's": "ʃiz", "that's": "ðæts", "you're": "jʊɹ", "can't": "kˈænt", "puts": "pˌʊts", "shoes": "ʃˈuz", "leaving": "lˈivɪŋ", "bites": "bˈIts", "cats": "kˈæts", "pushed": "pˈʊʃt"}
def g2p(text, d):
    out = []
    for w in text.split():
        m = re.match(r"^(.*?)([,.!?]*)$", w); core, p = m.group(1), m.group(2)
        if core.lower() in ("a.m", "p.m"): core += "."; p = p[1:] if p.startswith(".") else p
        k = core.lower(); ph = FIX.get(k) or d.get(k) or d.get(core)
        if isinstance(ph, dict): ph = ph["DEFAULT"]
        assert ph, w
        out.append(ph + p)
    s = " ".join(out)
    return s if s[-1] in ".!?" else s + "."
def main():
    import onnxruntime as ort
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    vocab, d = g2p_setup()
    so = ort.SessionOptions(); so.intra_op_num_threads = 4
    sess = ort.InferenceSession(f"{KD}/model.onnx", so)
    names = [i.name for i in sess.get_inputs()]
    st = np.fromfile(f"{KD}/voices/{VOICE}.bin", np.float32).reshape(-1, 1, 256)
    from pocketsphinx import Decoder
    def norm(t): return re.sub(r"[^a-z' ]", "", t.lower().replace("a.m.", "a m").replace("p.m.", "p m")).split()
    meta = []; t = 0.12; full = []
    for id_, text, sp, gap in LINES:
        ph = g2p(text, d); ids = [vocab[c] for c in ph if c in vocab]
        miss = [c for c in ph if c not in vocab]; assert not miss, miss
        a = sess.run(None, {names[0]: np.array([[0] + ids + [0]], np.int64), names[1]: st[len(ids)], names[2]: np.array([sp], np.float32)})[0].ravel()
        e = np.abs(a); th = .012 * e.max(); nz = np.where(e > th)[0]; a = a[max(0, nz[0] - 500):nz[-1] + 1600].copy()
        a[:120] *= np.linspace(0, 1, 120); a[-1200:] *= np.linspace(1, 0, 1200)
        rms = np.sqrt((a ** 2).mean()); a = a * (.11 / rms)
        # word timings: forced alignment
        pcm = (np.clip(resample_poly(a, 2, 3), -1, 1) * 30000).astype(np.int16)
        wd = text.split(); seq = []; owner = []
        for i, w in enumerate(wd):
            for n in norm(w): seq.append(n); owner.append(i)
        dec = Decoder(samprate=16000, loglevel="FATAL", bestpath=False); dec.set_align_text(" ".join(seq))
        dec.start_utt(); dec.process_raw(np.concatenate([np.zeros(3200, np.int16), pcm, np.zeros(3200, np.int16)]).tobytes(), full_utt=True); dec.end_utt()
        segs = [(s.word, s.start_frame / 100 - .2, s.end_frame / 100 - .19) for s in dec.seg() if s.word[0] not in "<["]
        words = [[w, None, None] for w in wd]
        if len(segs) == len(seq):
            for (w, s0, s1), o in zip(segs, owner):
                words[o][1] = s0 if words[o][1] is None else words[o][1]; words[o][2] = s1
            ok = True
        else:
            ok = False; L = [len(w) + 2 for w in wd]; c = np.cumsum([0] + L) / sum(L) * len(a) / SR
            for i in range(len(wd)): words[i][1:] = [c[i], c[i + 1]]
        # free recognition as intelligibility check
        dec2 = Decoder(samprate=16000, loglevel="FATAL"); dec2.start_utt(); dec2.process_raw(pcm.tobytes(), full_utt=True); dec2.end_utt()
        hyp = dec2.hyp().hypstr if dec2.hyp() else ""
        dur = len(a) / SR
        print(f"{t:6.2f} {dur:5.2f} align={ok} {text}\n        heard: {hyp}")
        meta.append(dict(id=id_, text=text, start=t, end=t + dur, words=[[w, t + max(0, s0), t + s1] for w, s0, s1 in words]))
        full.append((t, a)); t += dur + gap
    tot = t
    buf = np.zeros(int(tot * SR) + SR // 2, np.float32)
    for t0, a in full: i = int(t0 * SR); buf[i:i + len(a)] += a
    wavfile.write(f"{BUILD}/vo.wav", SR, buf)
    json.dump(dict(total=tot, lines=meta), open(f"{HERE}/narration.json", "w"), indent=1, ensure_ascii=False)
    print("TOTAL", tot)
if __name__ == "__main__": main()
