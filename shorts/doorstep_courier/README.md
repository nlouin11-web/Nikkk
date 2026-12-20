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
