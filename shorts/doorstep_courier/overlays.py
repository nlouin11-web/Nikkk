"""Caption / hook / choice / end-card overlays (1080x1920 PNGs) + ffmpeg filter script.
Usage: python overlays.py durations.json outdir"""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline

W, H = 1080, 1920
lines, EV, TOTAL = timeline.build(sys.argv[1])
OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
F_BLACK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
font = lambda p, s: ImageFont.truetype(p, s)


def text_img(text, size, fill, stroke=7, y=None, maxw=860, fpath=F_BLACK):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font(fpath, size)
    words, rows, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f) > maxw and cur:
            rows.append(cur); cur = wd
        else:
            cur = t
    rows.append(cur)
    lh = int(size * 1.18)
    y0 = y - lh * len(rows) // 2
    for i, r in enumerate(rows):
        tw = d.textlength(r, font=f)
        d.text(((W - tw) / 2, y0 + i * lh), r, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return im


items = []  # (png, start, end)
# hook text (sound-off / confused viewer)
im = text_img("POV: the courier won't leave", 60, (255, 255, 255, 255), 7, y=330, maxw=980)
im.save(f"{OUT}/hook.png"); items.append(("hook.png", 0.0, 3.2))
# captions
for l in lines:
    col = (255, 214, 92, 255) if l["sp"] == "C" else (255, 255, 255, 255)
    # close-in shot: the face fills the frame, so drop captions below the grin
    cy = 1560 if l["start"] >= EV["force_open"][0] else 1180
    im = text_img(l["text"], 64, col, 8, y=cy)
    im.save(f"{OUT}/cap_{l['id']}.png"); items.append((f"cap_{l['id']}.png", l["start"], l["end"] + 0.15))


# choice UI
def rrect(d, box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def choice(n):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fb = font(F_BLACK, 50); fs = font(F_BLACK, 44)
    t = "WHAT WOULD YOU DO?"; tw = d.textlength(t, font=fb); cx = 500
    rrect(d, (cx - tw / 2 - 40, 1230, cx + tw / 2 + 40, 1315), 42, (15, 15, 18, 235), (255, 255, 255, 255), 4)
    d.text((cx - tw / 2, 1245), t, font=fb, fill=(255, 255, 255, 255))
    for i, (lab, key, col) in enumerate((("SLAM THE DOOR", "A", (32, 150, 80, 245)), ("LET HIM IN", "B", (150, 28, 58, 245)))):
        y = 1345 + i * 130
        rrect(d, (140, y, 940, y + 112), 22, col, (255, 255, 255, 255), 4)
        rrect(d, (165, y + 22, 233, y + 90), 14, (255, 255, 255, 255))
        kw = d.textlength(key, font=fs); d.text((199 - kw / 2, y + 30), key, font=fs, fill=(20, 20, 20, 255))
        lw = d.textlength(lab, font=fs); d.text((560 - lw / 2, y + 30), lab, font=fs, fill=(255, 255, 255, 255))
    if n:
        d.ellipse((835, 1222, 935, 1322), fill=(15, 15, 18, 235), outline=(255, 255, 255, 255), width=5)
        f2 = font(F_BLACK, 60); s = str(n); sw = d.textlength(s, font=f2)
        d.text((885 - sw / 2, 1236), s, font=f2, fill=(255, 255, 255, 255))
    return im


c0, c1 = EV["choice"]
choice(0).save(f"{OUT}/choice_0.png"); items.append(("choice_0.png", c0, c0 + 0.6))
for i, n in enumerate((3, 2, 1)):
    choice(n).save(f"{OUT}/choice_{n}.png"); items.append((f"choice_{n}.png", c0 + 0.6 + i, min(c1, c0 + 1.6 + i)))
# end card (full frame)
e0, e1 = EV["endcard"]
im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
im.alpha_composite(text_img("WHAT WOULD", 96, (255, 255, 255, 255), 0, y=800, maxw=1000))
im.alpha_composite(text_img("YOU DO?", 96, (255, 255, 255, 255), 0, y=915, maxw=1000))
im.alpha_composite(text_img("Comment A or B", 66, (255, 214, 92, 255), 0, y=1075, fpath=F_BOLD))
im.save(f"{OUT}/endcard.png"); items.append(("endcard.png", e0, TOTAL + 1))
json.dump(dict(items=items, total=TOTAL), open(f"{OUT}/items.json", "w"))
print(len(items), "overlays; total", round(TOTAL, 2))
