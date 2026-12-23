"""Mouth track from the narration: openness from loudness, width from vowel sound, lips shut on m/b/p."""
import json, re
import numpy as np
from scipy.io import wavfile
FPS = 60; LEAD = .03
sr, v = wavfile.read("build/vo.wav"); d = json.load(open("narration.json")); n = int(d["total"] * FPS) + 2
o, w = np.zeros(n), np.ones(n)
ROUND = {"so", "oh", "good", "you're", "food", "who", "you", "done", "shoes", "forever", "would", "destroy", "door", "okay", "normal", "slowly", "off", "love", "glass", "job", "follow", "water", "on", "floor", "one", "what", "bowl", "or", "to", "of", "awake"}
WIDE = {"i", "it's", "me", "is", "it", "she", "she's", "seven", "leaving", "leave", "three", "eat", "ten", "this", "empty", "asleep", "say", "day", "best", "never", "p.m", "a.m", "my", "life", "bites", "alive", "time", "might", "i'm", "five", "six"}
for l in d["lines"]:
    a, b = int(l["start"] * FPS), min(n - 1, int(l["end"] * FPS) + 2); e = []
    for f in range(a, b): c = int((f / FPS + LEAD) * sr); x = v[max(0, c - 300):c + 300]; e.append(np.sqrt((x ** 2).mean()))
    e = np.array(e); e = np.clip((e / np.percentile(e, 92) - .10) / .9, 0, 1) ** .75; s = 0
    for i, q in enumerate(e): s += (q - s) * (.62 if q > s else .38); o[a + i] = s
    for word, t0, t1 in l["words"]:
        k = word.lower().strip(",.!?"); i0, i1 = int((t0 - LEAD) * FPS), int((t1 - LEAD) * FPS)
        w[i0:i1 + 1] = .68 if k in ROUND else 1.18 if k in WIDE else 1.0
        if k[0] in "mbp": o[i0:i0 + 3] *= [.4, .05, .4]
        if k[-1] in "mp" and k not in ("a.m", "p.m") or k in ("am", "a.m", "p.m", "i'm", "him", "time"): o[max(0, i1 - 2):i1 + 1] *= .15
w = np.convolve(np.pad(w, 3, "edge"), np.ones(7) / 7, "valid")
json.dump(dict(open=[round(float(x), 3) for x in o], wide=[round(float(x), 3) for x in w]), open("mouth.json", "w"))
print("frames", n, "open>.1:", round((o > .1).mean(), 2), "max", o.max().round(2))
