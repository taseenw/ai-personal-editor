#!/usr/bin/env python3
"""Measure the pacing of finished reels (Taseen's own or ones to copy): links or local files.

Usage:  PY analyze_ref.py <name> <reel URL or video file> [more ...] [--cookies chrome|safari]
Writes SK/styles/<name>/:
  <id>.mp4 + <id>.info.json   downloaded reels (yt-dlp), creator credit in the info file
  <id>.sheet.jpg              a frame every 1 s, 8 per row (row n = seconds 8n..8n+7) (look at caption look/position, framing)
  report.json / report.txt    per reel + overall: shot length, cuts/min, words/sec, pauses left between words
Instagram sometimes refuses logged-out downloads: --cookies chrome uses the login from that browser.
"""
import argparse
import glob
import json
import os
import re
import statistics as st
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, SKILL, err, probe, run, transcribe, whisper  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('refs', nargs='+')
ap.add_argument('--cookies')
ap.add_argument('--model', default='small.en')
a = ap.parse_args()
out = os.path.join(SKILL, 'styles', a.name)
os.makedirs(out, exist_ok=True)

files = []
for r in a.refs:
    if re.match(r'https?://', r):
        before = set(glob.glob(os.path.join(out, '*.mp4')))
        cmd = [sys.executable, '-m', 'yt_dlp', '-q', '--no-warnings', '-f', 'mp4/best', '--write-info-json',
               '-o', os.path.join(out, '%(id)s.%(ext)s'), r]
        if a.cookies:
            cmd[3:3] = ['--cookies-from-browser', a.cookies]
        res = subprocess.run(cmd, capture_output=True, text=True)
        new = sorted(set(glob.glob(os.path.join(out, '*.mp4'))) - before)
        if res.returncode or not new:
            print(f'FAILED to download {r}: {res.stderr.strip()[-300:]}\n  (try --cookies chrome, or save the reel and pass the file)')
        files += new
    else:
        files.append(os.path.abspath(os.path.expanduser(r)))

m = whisper(a.model)
rows = []
for f in files:
    vid = os.path.splitext(os.path.basename(f))[0]
    w, h, _, dur = probe(f)
    log = err([FF, '-hide_banner', '-i', f, '-vf', "select='gt(scene,0.12)',showinfo", '-f', 'null', '-'])
    cuts = sorted({round(float(x), 2) for x in re.findall(r'pts_time:([0-9.]+)', log)})
    shots = [b - a_ for a_, b in zip([0.0] + cuts, cuts + [dur])]
    words, _ = transcribe(m, f, os.path.join(out, f'{vid}.wav'), align=True)
    os.remove(os.path.join(out, f'{vid}.wav'))
    gaps = [b['start'] - a_['end'] for a_, b in zip(words, words[1:])]
    talk = (words[-1]['end'] - words[0]['start']) if words else 0
    run([FF, '-loglevel', 'error', '-y', '-i', f, '-vf', f'fps=1,scale=216:-2,tile=8x{max(1, int(dur // 8) + 1)}',
         '-frames:v', '1', os.path.join(out, f'{vid}.sheet.jpg')])
    rows.append({
        'id': vid, 'size': f'{w}x{h}', 'duration': round(dur, 1), 'cuts': len(cuts),
        'cuts_per_min': round(len(cuts) / dur * 60, 1), 'median_shot_s': round(st.median(shots), 2),
        'words_per_sec': round(len(words) / talk, 2) if talk else None,
        'dead_air_at_start_s': round(words[0]['start'], 2) if words else None,
        'pause_median_s': round(st.median(gaps), 3) if gaps else None,
        'pause_p90_s': round(sorted(gaps)[int(len(gaps) * .9)], 3) if gaps else None,
        'pause_max_s': round(max(gaps), 2) if gaps else None,
        'transcript': ' '.join(x['text'] for x in words),
    })

if rows:
    num = lambda k: [r[k] for r in rows if r[k] is not None]
    overall = {k: round(st.median(num(k)), 3) for k in
               ('duration', 'cuts_per_min', 'median_shot_s', 'words_per_sec', 'dead_air_at_start_s', 'pause_p90_s', 'pause_max_s')
               if num(k)}
    with open(os.path.join(out, 'report.json'), 'w') as fh:
        json.dump({'overall': overall, 'reels': rows}, fh, indent=1)
    lines = [f"{r['id']}: {r['duration']}s, {r['cuts']} cuts ({r['cuts_per_min']}/min, median shot {r['median_shot_s']}s), "
             f"{r['words_per_sec']} words/s, pauses median {r['pause_median_s']}s / 90% under {r['pause_p90_s']}s / max "
             f"{r['pause_max_s']}s, first word at {r['dead_air_at_start_s']}s" for r in rows]
    lines.append('OVERALL (median): ' + ', '.join(f'{k} {v}' for k, v in overall.items()))
    with open(os.path.join(out, 'report.txt'), 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print(out)
