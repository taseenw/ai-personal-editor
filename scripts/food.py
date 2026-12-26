#!/usr/bin/env python3
"""Food-review finishing pass (his food style, styles/food.md): gunshots on the opening bite montage AND on every
bite through the video (at the frame the food hits the mouth), and the
rating numbers drawn the way he does them in his reels (plain white number, soft shadow, beside the head of
whoever gives it, on screen ~1.3 s, no animation).

Usage:  PY food.py <project> [--video out/cut.mp4] [--out out/final.mp4] [--preview]
Reads   edl.json/segments.json (pieces with "hook": true get a gunshot on their first frame, including the first
        food shot (else it opens on near-silence); the montage's own audio is ducked under them. Body pieces with
        "bite": <source time the food touches the mouth> get a gunshot at that moment: find it frame by frame.)
        Sound: SK/assets/sfx/gunshot.wav (a real sample) if present, else the synthesized one (sfx.py).
        ratings.json  [{"text": "7.75", "clip": "c10", "t": 81.24, "who": "T"|"F", "dur": 1.3}]
          t = source time of the number word; who = which person says it (T = Taseen, left of a two-shot;
          F = the friend, right). Placement comes from face detection in the cut at that moment.
--preview: writes out/ratings-preview.jpg (each rating on its frame) and stops.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, H, W, load, run  # noqa: E402
from face import MODEL  # noqa: E402
import sfx  # noqa: E402

SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = '/System/Library/Fonts/Avenir Next.ttc'   # Medium: matches the numbers in his reels (checked on the Reese's 7.6)
FONT_FACE = 'Medium'
SHOT_WAV = os.path.join(SK, 'assets', 'sfx', 'gunshot.wav')

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('--video', default='out/cut.mp4')
ap.add_argument('--out', default='out/final.mp4')
ap.add_argument('--preview', action='store_true')
ap.add_argument('--duck', type=float, default=0.45, help='montage audio level under the gunshots')
ap.add_argument('--shot-gain', type=float, default=0.8)
a = ap.parse_args()
proj = os.path.abspath(os.path.expanduser(a.project))
J = lambda *p: os.path.join(proj, *p)  # noqa: E731
video = J(a.video)
segs = load(J('segments.json'))
edl = {p['id']: p for p in load(J('edl.json'))}
ratings = load(J('ratings.json'), [])
work = J('work', 'food')
os.makedirs(work, exist_ok=True)


def cut_time(clip, t):
    for s in segs:
        if s['clip'] == clip and s['in'] - 0.05 <= t <= s['out'] + 0.05:
            return s['at'] + (t - s['in']) / s.get('speed', 1.0)
    raise SystemExit(f'rating at {clip} {t} is not in the cut')


def faces_at(t):
    import cv2
    cap = cv2.VideoCapture(video)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, fr = cap.read()
    det = cv2.FaceDetectorYN.create(MODEL, '', (320, 320), 0.6)
    s = 480 / fr.shape[1]
    sm = cv2.resize(fr, (480, round(fr.shape[0] * s)))
    det.setInputSize((sm.shape[1], sm.shape[0]))
    _, f = det.detect(sm)
    out = [] if f is None else [tuple(float(v) / s for v in x[:4]) for x in f]
    return fr, sorted(out, key=lambda b: b[0])        # left to right: x, y, w, h


def render(text, size):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    f = None
    for i in range(16):
        try:
            g = ImageFont.truetype(FONT, size, index=i)
        except OSError:
            break
        if g.getname()[1] == FONT_FACE:
            f = g
            break
    if f is None:                                   # not on a Mac: closest free font
        f = ImageFont.truetype(os.path.join(SK, 'fonts', 'Montserrat.ttf'), size)
        f.set_variation_by_axes([500])
    l, t, r, b = f.getbbox(text)
    pad = size // 3
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('L', im.size, 0)
    ImageDraw.Draw(sh).text((pad - l, pad - t + size // 40), text, font=f, fill=110)   # his shadow is faint
    sh = sh.filter(ImageFilter.GaussianBlur(size // 18))
    im.paste((0, 0, 0, 255), (0, 0), sh)
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=(255, 255, 255, 255))
    return im


def place(r, t):
    """Beside the speaker's head toward the middle of the frame, at eye/forehead height; above it if no room."""
    fr, fs = faces_at(t + 0.2)
    size = r.get('size', 165)
    im = render(r['text'], size)
    iw, ih = im.size
    if fs:
        x, y, w, h = fs[0] if r.get('who', 'T') == 'T' or len(fs) == 1 else fs[-1]
        if len(fs) == 1 and r.get('who') == 'F' and x + w / 2 < W * 0.4:
            x, y, w, h = x, y, w, h                     # only one face found: use it
        cx = x + w / 2
        gap = 0.18 * w
        if cx < W / 2 and x + w + gap + iw < W * 0.92:          # face on the left: number to its right
            px = x + w + gap
        elif cx >= W / 2 and x - gap - iw > W * 0.08:           # face on the right: number to its left
            px = x - gap - iw
        else:                                                   # no room beside: above the head
            px = cx - iw / 2
        py = y - 0.05 * h if px != cx - iw / 2 else y - 0.55 * h - ih
        py = max(H * 0.10, min(py, H * 0.62 - ih))
        px = max(W * 0.06, min(px, W * 0.94 - iw))
    else:
        px, py = (W - iw) / 2, H * 0.22
    return im, int(px), int(py), fr


placed = []
for k, r in enumerate(ratings):
    t = cut_time(r['clip'], r['t'])
    im, x, y, fr = place(r, t)
    p = os.path.join(work, f'rating_{k}.png')
    im.save(p)
    placed.append(dict(r, at=round(t, 2), x=x, y=y, png=p, frame=fr))
    print(f"rating {r['text']:>5} at {t:6.2f}s  x={x} y={y}  ({r.get('who', 'T')})")

if a.preview:
    from PIL import Image
    thumbs = []
    for p in placed:
        fr = Image.fromarray(p['frame'][:, :, ::-1]).convert('RGBA')
        fr.alpha_composite(Image.open(p['png']), (p['x'], p['y']))
        thumbs.append(fr.convert('RGB').resize((360, 640)))
    S = Image.new('RGB', (360 * max(1, len(thumbs)), 640))
    for i, t in enumerate(thumbs):
        S.paste(t, (i * 360, 0))
    S.save(J('out', 'ratings-preview.jpg'), quality=88)
    print(J('out', 'ratings-preview.jpg'))
    sys.exit()

# gunshots on the montage cuts
hook = [s for s in segs if edl.get(s['id'], {}).get('hook')]
shots = [s['at'] for s in hook]   # first one on frame 0: the food shot alone is near-silent
for s in segs:                    # every bite in the body: on the frame the food hits the mouth
    b = edl.get(s['id'], {}).get('bite')
    if b is not None and not edl[s['id']].get('hook'):
        shots.append(round(s['at'] + (b - s['in']) / s.get('speed', 1.0), 3))
print('gunshots at', ' '.join(f'{t:.2f}' for t in shots))
hook_end = (hook[-1]['at'] + hook[-1]['frames'] / 30) if hook else 0
inputs, filt, mix = ['-i', video], [], []
for k, t in enumerate(shots):
    w = SHOT_WAV if os.path.exists(SHOT_WAV) else os.path.join(work, f'shot{k}.wav')
    if w != SHOT_WAV:
        sfx.write(w, sfx.gunshot(seed=k, tail=0.35))
    inputs += ['-i', w]
    filt.append(f'[{k + 1}:a]aresample=48000,volume={a.shot_gain},adelay={int(t * 1000)}:all=1[s{k}]')
    mix.append(f'[s{k}]')
base = f"[0:a]aresample=48000,volume='if(lt(t,{hook_end:.3f}),{a.duck},1)':eval=frame[base]"
filt.insert(0, base)
filt.append(f"[base]{''.join(mix)}amix=inputs={len(mix) + 1}:normalize=0:duration=first[aout]")
# ratings
v = '[0:v]'
for k, p in enumerate(placed):
    inputs += ['-i', p['png']]
    idx = len(shots) + 1 + k
    nv = f'[v{k}]'
    filt.append(f"{v}[{idx}:v]overlay={p['x']}:{p['y']}:enable='between(t,{p['at']:.2f},{p['at'] + p.get('dur', 1.3):.2f})'{nv}")
    v = nv
vmap = v if placed else '0:v'
cmd = [FF, '-loglevel', 'error', '-y', *inputs, '-filter_complex', ';'.join(filt), '-map', vmap, '-map', '[aout]',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
       '-movflags', '+faststart', J(a.out)]
if not placed:
    cmd[cmd.index('-c:v'):cmd.index('-c:v') + 2] = ['-c:v', 'copy']
run(cmd)
print(f'{len(shots)} gunshots, {len(placed)} ratings -> {J(a.out)}')
