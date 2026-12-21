"""Resumable frame renderer. python render_chunk.py scene.blend outdir start end [step offset]"""
import bpy, os, sys, time
b, out, s, e = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
os.makedirs(out, exist_ok=True); todo = [f for f in range(s, e + 1) if not os.path.exists(f"{out}/f_{f:04d}.png")]
if not todo: sys.exit(0)
bpy.ops.wm.open_mainfile(filepath=b); sc = bpy.context.scene; sc.cycles.samples = int(os.environ.get("SPP", sc.cycles.samples)); sc.render.resolution_percentage = int(os.environ.get("PCT", 100))
for f in todo:
    t = time.time(); sc.frame_set(f); tmp = f"{out}/tmp_{f:04d}.png"; sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); os.replace(tmp, f"{out}/f_{f:04d}.png"); print("F", f, round(time.time() - t, 1), flush=True)
