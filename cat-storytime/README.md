# A Day in the Life of My Cat

46 s vertical pixel-art storytime (1080x1920, 60 fps) narrated by the cat.

- `voice.py` - script and narration (Kokoro-82M, Apache-2.0, run locally) with word timings -> `narration.json`
- `lipsync.py` - mouth track from the narration (loudness, vowel width, lips shut on m/b/p) -> `mouth.json`
- `cat.py` - procedural cat rig (sit, loaf, curl, flop, run, back view, faces)
- `render.py` - sets, 17 scenes, clock/mood HUD, captions
- `audio.py` - score, sound effects, ducking, mastering
- `qa.sh` - mux plus black/freeze/silence/loudness/intelligibility checks

Build: `KOKORO_DIR=<model dir> python3 voice.py && python3 lipsync.py && python3 audio.py && python3 render.py video && ./qa.sh`
