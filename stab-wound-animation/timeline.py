"""Shared timeline: narration, scene timing, heartbeat schedule, SFX cues.

Both the renderer and the audio mixer import this, so picture and sound
are driven by exactly the same numbers.
"""
import json, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
os.makedirs(BUILD, exist_ok=True)

FPS = 60
SR = 48000
VOICE = "mb-us2"
VOICE_SPEED = 168

SCENES = [
    ("INTRODUCTION", [
        "What happens inside your body during a stab wound?",
        "Let's scan beneath the surface.",
    ]),
    ("BENEATH THE SKIN", [
        "Your skin is built in layers: the epidermis, the dermis, and a cushion of fat.",
        "Below sit muscle, blood vessels, and nerves.",
    ]),
    ("TISSUE INJURY", [
        "A puncture wound may look small on the outside,",
        "but deep below, it can tear cells and damage blood vessels.",
    ]),
    ("NERVOUS SYSTEM", [
        "Instantly, pain receptors fire.",
        "Electrical signals race along nerves, through the spinal cord, to the brain.",
    ]),
    ("BLOOD + CIRCULATION", [
        "Damaged vessels begin to leak.",
        "Platelets rush in and stick together, forming a plug.",
    ]),
    ("EMERGENCY RESPONSE", [
        "If blood loss is serious, blood pressure falls.",
        "The heart races, but organs get less oxygen.",
        "This is shock: a life-threatening emergency.",
    ]),
    ("IMMUNE SYSTEM", [
        "Next, white blood cells arrive",
        "to clear damaged tissue and destroy bacteria.",
    ]),
    ("HEALING", [
        "Fibrin threads reinforce the clot.",
        "Inflammation brings repair cells, and new tissue grows.",
        "Over months, a scar forms.",
    ]),
    ("CONCLUSION", [
        "Puncture wounds can injure deep organs, even when the outside looks small.",
        "If someone is hurt, call emergency services right away.",
    ]),
]

LEAD = 0.35      # silence before first line of a scene
GAP = 0.18       # between lines
TAIL = 0.45      # after last line
LEAD_FIRST = 0.30
TAIL_LAST = 2.6  # hold the end card


def _wav_path(si, li):
    return os.path.join(BUILD, f"vo_{si}_{li}.wav")


def build_narration(force=False):
    meta_path = os.path.join(BUILD, "narration.json")
    key = json.dumps([SCENES, VOICE, VOICE_SPEED])
    if not force and os.path.exists(meta_path):
        meta = json.load(open(meta_path))
        if meta.get("key") == key:
            return meta
    durs = []
    for si, (_, lines) in enumerate(SCENES):
        row = []
        for li, line in enumerate(lines):
            raw = _wav_path(si, li) + ".raw.wav"
            subprocess.run(["espeak-ng", "-v", VOICE, "-s", str(VOICE_SPEED),
                            "-p", "42", "-w", raw, line], check=True)
            # resample to 48k mono, trim leading/trailing silence
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                            "-af", "silenceremove=start_periods=1:start_threshold=-50dB,"
                                   "areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                                   "highpass=f=90,acompressor=threshold=-18dB:ratio=3",
                            "-ar", str(SR), "-ac", "1", _wav_path(si, li)], check=True)
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", _wav_path(si, li)],
                                 capture_output=True, text=True, check=True).stdout
            row.append(float(out))
        durs.append(row)
    meta = {"key": key, "durs": durs}
    json.dump(meta, open(meta_path, "w"))
    return meta


def build_timeline():
    meta = build_narration()
    scenes = []
    T = 0.0
    n = len(SCENES)
    for si, (name, lines) in enumerate(SCENES):
        lead = LEAD_FIRST if si == 0 else LEAD
        tail = TAIL_LAST if si == n - 1 else TAIL
        t = lead
        caps = []
        for li, line in enumerate(lines):
            d = meta["durs"][si][li]
            caps.append({"start": T + t, "end": T + t + d, "text": line,
                         "wav": _wav_path(si, li)})
            t += d + GAP
        dur = max(t - GAP + tail, 4.0)
        if si == n - 1:
            dur = max(dur, 8.5)   # room for the end card
        scenes.append({"name": name, "start": T, "dur": dur, "caps": caps})
        T += dur
    return {"scenes": scenes, "total": T}


TL = build_timeline()
TOTAL = TL["total"]
SC = TL["scenes"]


def scene_at(T):
    for i, s in enumerate(SC):
        if T < s["start"] + s["dur"]:
            return i
    return len(SC) - 1


# ---------- label cue times (fraction of scene duration) ----------
LABEL_T = {
    1: {"EPIDERMIS": 0.28, "DERMIS": 0.37, "FAT": 0.46, "MUSCLE": 0.66,
        "ARTERY": 0.74, "VEIN": 0.80, "NERVE": 0.86},
    2: {"SURFACE": 0.12, "DEEP": 0.42, "CELLS": 0.60, "VESSEL": 0.74},
    3: {"RECEPTOR": 0.08, "SPINE": 0.48, "BRAIN": 0.70},
    4: {"RBC": 0.10, "BREAK": 0.25, "PLT": 0.45, "PLUG": 0.78},
    5: {"VOL": 0.06, "O2": 0.30, "SHOCK": 0.70},
    6: {"BACT": 0.12, "NEUT": 0.30, "MACRO": 0.50},
    8: {"OUT": 0.12, "IN": 0.30},
}


def label_abs_times():
    out = []
    for si, d in LABEL_T.items():
        for k, f in d.items():
            out.append(SC[si]["start"] + f * SC[si]["dur"])
    return out


# ---------- heartbeat ----------
def bpm_at(T):
    i = scene_at(T)
    s = SC[i]
    p = (T - s["start"]) / s["dur"]
    if i <= 2:
        return 72 + 6 * i
    if i == 3:
        return 88
    if i == 4:
        return 92
    if i == 5:
        return 96 + 40 * min(1.0, p * 1.2)
    if i == 6:
        return 100 - 12 * p
    if i == 7:
        return 86 - 16 * p
    return 68


def heartbeats():
    beats, T = [], 0.25
    while T < TOTAL:
        beats.append(T)
        T += 60.0 / bpm_at(T)
    return beats


BEATS = heartbeats()

# nerve pulse spawns in scene 4 (local times)
def nerve_spawns(D):
    out, t = [], 0.35
    while t < D - 1.3:
        out.append(t)
        t += 0.42
    return out


if __name__ == "__main__":
    for s in SC:
        print(f"{s['name']:22s} start {s['start']:6.2f}  dur {s['dur']:5.2f}")
    print("TOTAL", round(TOTAL, 2))
