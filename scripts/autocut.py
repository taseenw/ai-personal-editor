#!/usr/bin/env python3
"""Draft edl.json that keeps every spoken stretch of every clip and drops the dead air between them.

Usage:  PY autocut.py <project> [--gap 0.45] [--pad 0.08] [--db -38]
Speech comes from the aligned word times (so background noise is not "speech"); each cut edge then goes to where the
voice actually starts/stops, measured against this clip's own noise floor and speech level (no fixed gap), so no
quiet time is left at the start or end of a cut.
A starting point for one-continuous-take videos: Claude then deletes flubbed/repeated segments from edl.json.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Voice, find_restarts, load, probe, save  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('--punch', type=float, default=1.0, help='zoom on every other segment (1 = off; his style: off, add 1-3 by hand)')
ap.add_argument('--keep-restarts', action='store_true')
ap.add_argument('--gap', type=float, default=0.25, help='pauses longer than this between words are cut')
ap.add_argument('--lead', type=float, default=0.02, help='air kept before the voice starts (s)')
ap.add_argument('--tail', type=float, default=0.01, help='air kept after the voice stops (s)')
a = ap.parse_args()

proj = os.path.abspath(os.path.expanduser(a.project))
edl = []
for cid, f in load(os.path.join(proj, 'sources.json')).items():
    dur = probe(f)[3]
    words = load(os.path.join(proj, f'words_{cid}.json'), [])
    voice = Voice(f, words, os.path.join(proj, 'work', f'{cid}_env.wav'))
    print(f'{cid} noise {voice.noise:.0f} dB, speech {voice.speech:.0f} dB, cut threshold {voice.thr:.0f} dB')
    drop = set()
    if not a.keep_restarts:
        for i, j in find_restarts(words):
            print(f"{cid} restart dropped: {' '.join(w['text'] for w in words[i:j])!r}  (kept: {' '.join(w['text'] for w in words[j:j + 5])!r} ...)")
            drop.update(range(i, j))
    groups, prev = [], None
    for k, w in enumerate(words):
        if k in drop:
            prev = None
            continue
        if groups and prev is not None and w['start'] - groups[-1][-1]['end'] <= a.gap:
            groups[-1].append(w)
        else:
            groups.append([w])
        prev = k
    for g in groups:
        s, e = g[0]['start'], g[-1]['end']
        # cut right where the voice starts/stops (measured on this clip), with a hair of air so no syllable clips
        i0, i1 = words.index(g[0]), words.index(g[-1])
        prev_end = words[i0 - 1]['end'] if i0 > 0 else 0.0
        next_start = words[i1 + 1]['start'] if i1 + 1 < len(words) else dur
        cin = voice.onset(s, floor=prev_end) - a.lead
        cout = voice.offset(e, ceil=next_start) + a.tail
        cin, cout = max(0.0, min(cin, s)), min(dur, max(cout, e))
        cin, cout = max(cin, prev_end), min(cout, next_start - 0.01)   # never into a neighbouring (dropped) word
        # still loud at the cut = the next/previous sound runs straight on (a restart, an "uh"): cut in the dip
        if voice.loud(cout - 0.01):
            # only search the tail of the LAST word (never the dip before it, which would cut the word off)
            lw = g[-1]
            cout = voice.valley(max(lw['start'] + 0.6 * (lw['end'] - lw['start']), e - 0.25), cout)
        if voice.loud(cin + 0.01):
            fw = g[0]                                   # only the head of the FIRST word
            cin = voice.valley(cin, min(fw['start'] + 0.4 * (fw['end'] - fw['start']), s + 0.04))
        if edl and edl[-1]['clip'] == cid and cin <= edl[-1]['out']:
            edl[-1]['out'] = round(cout, 3)
            edl[-1]['line'] += ' ' + ' '.join(w['text'] for w in g)
            continue
        edl.append({'id': f'{cid}_{len(edl) + 1}', 'clip': cid, 'in': round(cin, 3), 'out': round(cout, 3),
                    'line': ' '.join(w['text'] for w in g)})
for k, s in enumerate(edl):
    if a.punch > 1 and k % 2:
        s['zoom'] = a.punch          # assemble.py centres it on the eyes
save(os.path.join(proj, 'edl.json'), edl)
# safety check: a kept word whose sound reaches past a cut edge = possible clipped word (listen there)
for s in edl:
    ws = load(os.path.join(proj, f"words_{s['clip']}.json"), [])
    for x in ws:
        inside = s['in'] - 0.01 <= (x['start'] + x['end']) / 2 <= s['out']
        if inside and (x['start'] < s['in'] - 0.02 or x['end'] > s['out'] + 0.05):
            print(f"  check: {x['text']!r} ({x['start']:.2f}-{x['end']:.2f}) vs cut {s['in']:.2f}-{s['out']:.2f}")
for k, s in enumerate(edl):
    print(f"{k:3d} {s['clip']} {s['in']:7.2f}-{s['out']:7.2f}  {s['line']}")
print(f'{len(edl)} segments, {sum(s["out"] - s["in"] for s in edl):.1f}s kept')
