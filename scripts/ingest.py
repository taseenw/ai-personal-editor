#!/usr/bin/env python3
"""Register raw clips, make contact sheets, transcribe every clip with word timings.

Usage:  PY ingest.py <project> <clip files or a folder> [--newest N] [--model small.en] [--prompt "names, keywords"]
Writes: sources.json  {"c1": "/abs/clip.MOV", ...}  (oldest -> newest)
        work/sheets.jpg  8 frames per clip, one row per clip
        words_cN.json    word timings per clip
        transcript.txt   per clip: timed lines, words@time, silence map (S=silence start, E=silence end)
Originals are only read, never changed.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, VIDEO_EXT, probe, run, save, silences, transcribe, whisper  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('clips', nargs='+')
ap.add_argument('--newest', type=int)
ap.add_argument('--model', default='small.en')
ap.add_argument('--prompt', default='')
a = ap.parse_args()

proj = os.path.abspath(os.path.expanduser(a.project))
work = os.path.join(proj, 'work')
os.makedirs(work, exist_ok=True)
files = []
for c in map(os.path.expanduser, a.clips):
    if os.path.isdir(c):
        files += [os.path.join(c, f) for f in os.listdir(c) if f.lower().endswith(VIDEO_EXT)]
    else:
        files.append(c)
files = sorted({os.path.abspath(f) for f in files}, key=os.path.getmtime)
if a.newest:
    files = files[-a.newest:]
if not files:
    sys.exit('no video files found')
sources = {f'c{k + 1}': f for k, f in enumerate(files)}
save(os.path.join(proj, 'sources.json'), sources)

sheets = []
for cid, f in sources.items():
    w, h, fr, d = probe(f)
    print(f'{cid}  {w}x{h} {fr}fps {d:.1f}s  {os.path.basename(f)}')
    sh = os.path.join(work, f'sheet_{cid}.jpg')
    run([FF, '-loglevel', 'error', '-y', '-i', f, '-vf', f'fps=8/{d},scale=180:-2,tile=8x1', '-frames:v', '1', sh])
    sheets.append(sh)
ins = sum((['-i', s] for s in sheets), [])
stack = ['-filter_complex', f'vstack={len(sheets)}'] if len(sheets) > 1 else []
run([FF, '-loglevel', 'error', '-y', *ins, *stack, os.path.join(work, 'sheets.jpg')])

m = whisper(a.model)
lines = []
for cid, f in sources.items():
    words, segs = transcribe(m, f, os.path.join(work, f'{cid}.wav'), a.prompt)
    save(os.path.join(proj, f'words_{cid}.json'), words)
    lines.append(f'===== {cid}  {os.path.basename(f)}')
    lines += [f'[{s:6.2f}-{e:6.2f}] {t}' for s, e, t in segs]
    lines.append('words: ' + ' '.join(f"{w['text']}@{w['start']:.2f}" for w in words))
    lines.append('silence map: ' + ' '.join(f'S{s:.2f} E{e:.2f}' for s, e in silences(f)))
with open(os.path.join(proj, 'transcript.txt'), 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(lines) + '\n')
print('\n'.join(lines))
