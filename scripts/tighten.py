#!/usr/bin/env python3
"""Last pass on edl.json: make every piece match the AUDIO, not just the word timings.

Usage:  PY tighten.py <project> [--gap 0.25] [--lead 0.02] [--tail 0.01]
Whisper/WhisperX sometimes stretch a word's end across a real pause ("it's" absorbing a 1.8 s silence), so a cut
built from word times can hide dead air inside a piece or at its edges. This splits any piece at quiet stretches
longer than --gap and trims quiet heads/tails, using the clip's own loudness envelope (common.Voice).
A piece edge that sits in a deliberate dip (cut between a word and a dropped restart) is left alone.
Run it after autocut.py and after any hand edits (work/edits.py), before assemble.py.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Voice, load, save  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('--gap', type=float, default=0.25)
ap.add_argument('--lead', type=float, default=0.02)
ap.add_argument('--tail', type=float, default=0.01)
a = ap.parse_args()
proj = os.path.abspath(os.path.expanduser(a.project))
edl, src = load(os.path.join(proj, 'edl.json')), load(os.path.join(proj, 'sources.json'))
voices, out, changed = {}, [], 0
for s in edl:
    c = s['clip']
    if c not in voices:
        voices[c] = Voice(src[c], load(os.path.join(proj, f'words_{c}.json'), []), os.path.join(proj, 'work', f'{c}_env.wav'))
    v = voices[c]
    lo, hi = int(s['in'] * 100), int(s['out'] * 100)
    # split on real speech (above the voice threshold); each run then keeps the word's fade (thr_off) for at most
    # 0.12 s after and 0.05 s before
    loud = [i for i in range(lo, hi) if v.db[i] > v.thr]
    if not loud:
        changed += 1
        continue                                       # nothing audible in it: drop
    # split at quiet runs longer than gap (between loud frames)
    runs, start = [], loud[0]
    for p, q in zip(loud, loud[1:]):
        if (q - p) / 100 > a.gap:
            runs.append((start, p))
            start = q
    runs.append((start, loud[-1]))
    for k, (r0, r1) in enumerate(runs):
        e = r1
        while e + 1 < hi and e + 1 - r1 <= 12 and v.db[e + 1] > v.thr_off:   # keep the word's fade
            e += 1
        while r0 - 1 >= lo and r1 - r0 >= 0 and v.db[r0 - 1] > v.thr_off and (runs[k][0] - (r0 - 1)) <= 5:
            r0 -= 1
        t_in = max(s['in'], r0 / 100 - a.lead)
        t_out = min(s['out'], (e + 1) / 100 + a.tail)
        if k == 0 and r0 - lo <= 3 and v.db[lo] <= v.thr:
            t_in = s['in']                             # piece already starts on the voice (or in a dip): keep
        if k == len(runs) - 1 and hi - r1 <= 3:
            t_out = s['out']
        if t_out - t_in > 0.06:
            out.append({**s, 'in': round(t_in, 3), 'out': round(t_out, 3)})
    if len(runs) > 1 or abs(out[-1]['out'] - s['out']) > 0.02 or abs(out[-len(runs)]['in'] - s['in']) > 0.02:
        changed += 1
for k, s in enumerate(out):
    s['id'] = f"{s['clip']}_{k + 1}"
save(os.path.join(proj, 'edl.json'), out)
print(f'tighten: {len(edl)} -> {len(out)} pieces, {changed} adjusted, '
      f'{sum(s["out"] - s["in"] for s in out):.1f}s kept')
