#!/usr/bin/env python3
"""QA a render: frames just before/after every cut in one strip, plus frames at given times; optional phone copy.

Usage:  PY check.py <project> <video> [--at 1.5 4 9.2] [--phone]
Writes work/cut_check.jpg (before|after pairs, left to right) and work/at_check.jpg. LOOK at them.
--phone writes <video>-phone.mp4 (720p, small enough to AirDrop/send).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, load, run  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('video')
ap.add_argument('--at', type=float, nargs='*', default=[])
ap.add_argument('--phone', action='store_true')
a = ap.parse_args()
proj = os.path.abspath(os.path.expanduser(a.project))
video = os.path.abspath(os.path.expanduser(a.video))
work = os.path.join(proj, 'work', 'check')
os.makedirs(work, exist_ok=True)


def strip(frames_or_times, name, by_frame):
    pngs = []
    for k, v in enumerate(frames_or_times):
        p = os.path.join(work, f'{name}_{k:03d}.png')
        if by_frame:
            # seek straight to the frame (decoding the whole video per frame took ~10 min on a 60 s cut with 28 joins)
            run([FF, '-loglevel', 'error', '-y', '-ss', f'{v / 30:.3f}', '-i', video, '-vf', 'scale=180:-2', '-frames:v', '1', p])
        else:
            run([FF, '-loglevel', 'error', '-y', '-ss', f'{v:.3f}', '-i', video, '-vf', 'scale=270:-2', '-frames:v', '1', p])
        pngs.append(p)
    if not pngs:
        return
    sheet = os.path.join(proj, 'work', f'{name}.jpg')
    ins = sum((['-i', p] for p in pngs), [])
    run([FF, '-loglevel', 'error', '-y', *ins, *(['-filter_complex', f'hstack={len(pngs)}'] if len(pngs) > 1 else []), sheet])
    print(sheet)


segs = load(os.path.join(proj, 'segments.json'), [])
strip([n for s in segs[1:20] for n in (s['frame'] - 1, s['frame'])], 'cut_check', True)
strip(a.at, 'at_check', False)
if a.phone:
    out = os.path.splitext(video)[0] + '-phone.mp4'
    run([FF, '-loglevel', 'error', '-y', '-i', video, '-vf', 'scale=720:-2', '-c:v', 'libx264', '-crf', '26', '-preset', 'slow',
         '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out])
    print(out, f'{os.path.getsize(out) / 1e6:.1f} MB')
