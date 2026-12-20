"""Frames + overlays + audio -> final 1080x1920 MP4.
Usage: python compose.py frames_dir overlays_dir mix.wav out.mp4"""
import sys, json, subprocess, os
FR, OV, AUD, OUT = sys.argv[1:5]
meta = json.load(open(os.path.join(OV, "items.json")))
items, total = meta["items"], meta["total"]
inputs = ["-framerate", "30", "-i", os.path.join(FR, "f_%04d.png")]
for png, *_ in items:
    inputs += ["-loop", "1", "-framerate", "30", "-t", f"{total + 1:.2f}", "-i", os.path.join(OV, png)]
inputs += ["-i", AUD]
# grade: gentle S-curve, cool shadows, vignette, fine grain; hold last rendered frame under the end card
f = ["[0:v]scale=1080:1920:flags=lanczos,tpad=stop_mode=clone:stop_duration=3,"
     "curves=master='0/0 0.25/0.21 0.75/0.8 1/1':blue='0/0.03 0.5/0.5 1/0.97',"
     "vignette=angle=PI/5,noise=alls=6:allf=t,format=yuv420p[b0]"]
prev = "b0"
for i, (png, s, e) in enumerate(items, start=1):
    nxt = f"b{i}"
    f.append(f"[{prev}][{i}:v]overlay=0:0:enable='between(t,{s:.3f},{e:.3f})'[{nxt}]")
    prev = nxt
cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(f), "-map", f"[{prev}]", "-map", f"{len(items) + 1}:a",
       "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
print("wrote", OUT)
