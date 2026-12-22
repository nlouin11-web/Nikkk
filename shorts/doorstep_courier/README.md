# The Courier: doorstep POV short

A POV horror skit in the "what would you do?" style: someone at the door won't leave. The character is original: a too-tall courier with a long neck, a porcelain mask, a painted stitched grin, glowing pinprick pupils and long pointed fingers.

## Pipeline (all runs headless)
1. `script.py`: the dialogue lines. `timeline.py` turns the lines and their TTS durations into every timed beat.
2. TTS: Kokoro (offline). The courier is `am_onyx`, pitched down with a hollow echo. You are `af_heart`. The output goes to `audio/` and `durations.json`.
3. `build.py`: builds the Blender scene and its animation. This covers the porch, rain, the house interior, the courier rig, the POV arm, the door and the grip-hand scare, plus head-bob lip motion taken from the voice envelope. Run it with Blender's `bpy` (pip `bpy==5.3.1`) and Eevee on lavapipe (`VK_ICD_FILENAMES=/opt/lavapipe/lvp_icd.json`).
4. `sound.py`: synthesises the rain bed (muffled when the door is shut), knocks, creaks, the door thud, stingers, a drone, the countdown ticks and the booms, then mixes in the dialogue. Master it to -14 LUFS with two-pass loudnorm.
5. `overlays.py`: makes the hook text, the captions (courier lines in yellow, yours in white), the A/B choice UI with its 3-2-1 countdown, and the end card.
6. `compose.py`: upscales to 1080x1920, applies the grade, vignette and grain, lays on the overlays, adds the audio and outputs the MP4.

## Lessons from this build
- In bpy 5.x, `transform_apply(scale=True)` also bakes in the location of fresh primitives, so the object's pivot ends up at the parent's origin. Run `origin_set` before scaling or rotating a part on its own (this bug hid the pupils).
- Keyframing `hide_render` on an empty does not hide its children. Key every child with CONSTANT interpolation.
- A POV doorway needs the camera kept outside the door's swing radius. Turn the camera toward the gap for any reveal at the door edge.
- Face fill: a soft area light parented to the camera keeps a masked face readable in close-ups without warm spill from the house.

## QA round 1 (fake viewers)
- Picky Critic: captions at y=1180 covered the grin in the close-up → captions drop to y=1560 once the courier forces the door.
- Sound-Off Viewer: end card wrapped "DO?" onto its own line and collided with "Comment A or B" → explicit two-line title, subtitle moved down.
- Render: lavapipe segfaults randomly (~1 per 1000 frames) → 40-frame chunks in fresh processes with retries; a 2h background job limit is hit at ~1200 frames, so restart the loop from the last chunk.
- Known: 8-sample Eevee grain on the porcelain mask in the close-up; raise EEVEE_SAMPLES to 16+ if render time allows.

## v2: realistic rebuild (`v2/`)
- Primitives can never look realistic. v2 fits CC0 MakeHuman data (body, photo skin, teeth, suit; `fetch_assets.sh`) and renders in Cycles on CPU.
- Run: `ASSETS=<dir> python v2/build2.py durations.json v2.blend`, then `PCT=75 SPP=4 python v2/render_chunk.py v2.blend frames 0 1256`, then `compose.py`. Timeline, sound and overlays are shared with v1.
- 540x960 at 4 samples plus denoise looks the same as 6-12 samples: about 5 s/frame on 4 cores, roughly 2 h in all.
- Render a 30% / 3-sample animatic of every 5th frame first (2 min); it catches pose and framing bugs before the long render.
- `REACH` lines from build2.py show when a hand cannot reach its target. Fix shoulder or prop positions until they are near zero.
- Straps on deforming cloth: shrinkwrap to the coat after the armature, or they cut through the lapel.
- Rejected: optical-flow in-between frames. Rain makes smudges and warps the street lamps.

## v3 sound (`voice.py`, `sound2.py`)
- Feedback on v2: effects "too static", voice "not clean". Causes: a constant filtered-noise rain bed under everything, all effects synthesised, the courier voice pitch-shifted + time-stretched + echoed, and tanh saturation on the master.
- Voice: blend Kokoro styles for depth, never pitch-shift. Match each take to its slot with the speed setting, then nudge by whole frames so baked lip sync holds.
- Effects: CC0 recordings (`@fastmotion/sfx`). Rain is separate drops, never a noise bed. Leave real quiet before scares.
- Master: linear gain and a peak limiter, no saturation. Effects duck under speech.
- `the_courier_v3.mp4` = v2 picture (stream copy) + new audio. Avoid sound packs that do not state where recordings came from.

## v4 voices (Supertonic 2, free, offline)
- Replaces Kokoro: 44.1 kHz, more pitch movement. Courier = speaker 6 (deep), woman = speaker 2.
- `voice.py` records many takes per line and keeps the best for clarity, expression and lip match. Changing punctuation changes the rhythm. Run line groups in parallel with THREADS=1.
- Off-camera speaker: do not squeeze her into the old slot, only end before the next line.
- If no take matches the lips: put the new take in `lips/`, rebuild, and re-render only that line's frames (seamless, about 5 s/frame).
- Keep foley (pen) out from under dialogue.
