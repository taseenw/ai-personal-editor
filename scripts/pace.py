#!/usr/bin/env python3
"""Pause stats of a finished video, to compare a cut with Taseen's own manual cuts.

Usage:  PY pace.py <video> <words.json of that video>
Prints word-gap percentiles and every quiet stretch over 0.25 s (below the voice threshold), i.e. dead air.
His manual cut (rustredevelop/v1.mov, 2026-12-18): gaps p50 0.021 / p90 0.080 / max 0.361, 2 quiet runs > 0.25 s.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Voice  # noqa: E402

video, words = sys.argv[1], json.load(open(sys.argv[2]))
v = Voice(video, words, os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), 'work', 'pace.wav'))
gaps = [b['start'] - a['end'] for a, b in zip(words, words[1:])]
runs, c, st = [], 0, 0
for i, q in enumerate(v.db < v.thr):
    if q:
        st = i if c == 0 else st
        c += 1
    elif c:
        runs.append((round(c / 100, 2), round(st / 100, 2)))
        c = 0
long = sorted([r for r in runs if r[0] > 0.25 and r[1] > 0.05], reverse=True)
print(f'gaps p50 {np.percentile(gaps, 50):.3f} p90 {np.percentile(gaps, 90):.3f} max {max(gaps):.3f}   '
      f'dead air > 0.25 s: {len(long)}  {long[:10]}')
print('his benchmark: gaps p50 0.021 p90 0.080 max 0.361, dead air > 0.25 s: 2')
