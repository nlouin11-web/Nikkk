"""Shared timeline: turns dialogue + durations into timed events (seconds)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from script import LINES

FPS = 30
START = 1.35  # first line after door opens


def build(durations_path):
    dur = json.load(open(durations_path))
    t = START
    lines = []
    for lid, sp, text, pause in LINES:
        d = dur[lid]
        lines.append(dict(id=lid, sp=sp, text=text, start=t, end=t + d))
        t += d + pause
    L = {l["id"]: l for l in lines}
    ev = {}
    ev["knock"] = [0.08, 0.36]
    ev["hand_knob"] = (0.15, 0.55)
    ev["door_open"] = (0.6, 1.25)
    ev["sign"] = (L["y1"]["start"] - 0.1, L["c3"]["start"] + 0.2)
    ev["shiver"] = (L["c4"]["start"], L["c5"]["end"])
    ev["pan_out"] = (L["y4"]["start"] - 0.35, L["y4"]["start"] + 0.15)
    ev["pan_back"] = (L["y5"]["end"] + 1.05, L["y5"]["end"] + 1.6)
    c8e = L["c8"]["end"]
    ev["door_close"] = (c8e + 0.05, c8e + 0.5)
    ev["grab"] = c8e + 0.62
    ev["force_open"] = (c8e + 1.3, c8e + 1.6)
    ev["tilt"] = (L["c14"]["start"], L["c14"]["start"] + 0.45)
    ev["choice"] = (L["c14"]["end"] + 0.35, L["c14"]["end"] + 0.35 + 3.8)
    ev["endcard"] = (ev["choice"][1], ev["choice"][1] + 1.6)
    total = ev["endcard"][1]
    return lines, ev, total


if __name__ == "__main__":
    lines, ev, total = build(sys.argv[1])
    for l in lines:
        print(f"{l['start']:6.2f}-{l['end']:6.2f} {l['sp']} {l['text']}")
    for k, v in ev.items():
        print(k, v)
    print("total", total)
