#!/bin/sh
# One-time setup for the edit-video skill (macOS + Homebrew). Safe to re-run.
set -e
here=$(cd "$(dirname "$0")" && pwd)
cd "$here"

for b in ffmpeg python3.12 node; do
  command -v "$b" >/dev/null 2>&1 || { echo "missing $b -> brew install ffmpeg python@3.12 node"; exit 1; }
done

if [ ! -x .venv/bin/python ]; then
  python3.12 -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
# faster-whisper 1.2.1 breaks with PyAV 19, so av is pinned below 19
.venv/bin/python -m pip install -q 'faster-whisper==1.2.1' 'av>=11,<19' whisperx yt-dlp pillow opencv-python-headless

# Fonts (SIL Open Font License, from Google Fonts) and the face detector (OpenCV Zoo YuNet, Apache-2.0)
mkdir -p fonts models
get() { [ -s "$2" ] || curl -sSfL -o "$2" "$1"; }
get "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf" fonts/Inter.ttf
get "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf" fonts/Montserrat.ttf
get "https://github.com/google/fonts/raw/main/ofl/oswald/Oswald%5Bwght%5D.ttf" fonts/Oswald.ttf
get "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" models/face_yunet.onnx

.venv/bin/python - <<'PY'
import cv2, faster_whisper, whisperx, PIL, yt_dlp
from PIL import ImageFont
for f in ('Inter', 'Montserrat', 'Oswald'):
    ImageFont.truetype(f'fonts/{f}.ttf', 20).get_variation_names()
cv2.FaceDetectorYN.create('models/face_yunet.onnx', '', (320, 320))
print('edit-video: READY')
PY
