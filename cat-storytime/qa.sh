#!/bin/bash
# Mux + parallel technical QA.
set -e; cd "$(dirname "$0")"; V=cat_day_storytime.mp4
ffmpeg -y -loglevel error -i build/silent.mp4 -i build/final.wav -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart $V
ls -la $V; ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration -of compact $V
(ffmpeg -hide_banner -i $V -vf "scale=360:640,blackdetect=d=0.05:pix_th=0.06,freezedetect=n=-62dB:d=0.4" -an -f null - 2>&1 | grep -E "black_start|freeze_" | sed 's/^/VID /' ; echo "video scan done") &
(ffmpeg -hide_banner -i $V -af "silencedetect=n=-45dB:d=0.4,ebur128=peak=true" -vn -f null - 2>&1 | grep -E "silence_|I:|Peak:" | tail -6 | sed 's/^/AUD /') &
(ffmpeg -y -loglevel error -i $V -vf "fps=2,scale=180:320:flags=area,tile=16x6" -frames:v 1 build/sheet.png) &
python3 asr_check.py & wait
