#!/usr/bin/env python3
"""Cut edl.json from the original clips into <project>/out/cut.mp4 (1080x1920, constant 30fps).

Usage:  PY assemble.py <project> [--fps 30] [--keep-aspect]
edl.json: [{"id": "hook", "clip": "c1", "in": 12.66, "out": 15.72, "zoom": 1.0, "cx": 0.5, "cy": 0.5, "line": "..."}]
  zoom > 1 = punch-in cropped from the original, centred on (cx, cy) as fractions of the frame (sharp from 4K).
--keep-aspect: no 9:16 crop, keep the source frame size (all clips must share it).
Writes segments.json with each segment's start time and first frame in the cut.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, FP, H, W, config, load, out, probe, run, save  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--keep-aspect', action='store_true')
ap.add_argument('--speed', type=float, help='playback speed, pitch kept (default: config.json speed, else 1.0)')
a = ap.parse_args()

proj = os.path.abspath(os.path.expanduser(a.project))
work, outdir = os.path.join(proj, 'work'), os.path.join(proj, 'out')
os.makedirs(work, exist_ok=True)
os.makedirs(outdir, exist_ok=True)
src = load(os.path.join(proj, 'sources.json'))
edl = load(os.path.join(proj, 'edl.json'))
speed = a.speed or config().get('speed', 1.0)


def crop(z, cx, cy, sw, sh):
    if z <= 1:
        return ''
    w, h = round(sw / z / 2) * 2, round(sh / z / 2) * 2
    x = min(max(round(cx * sw - w / 2), 0), sw - w)
    y = min(max(round(cy * sh - h / 2), 0), sh - h)
    return f'crop={w}:{h}:{x}:{y},'


def nframes(f):
    return int(out([FP, '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames',
                    '-of', 'csv=p=0', f]).strip().split(',')[0])


parts, meta, fr = [], [], 0
for old in os.listdir(work):   # stale pieces from a longer previous cut
    if old.startswith('seg_') and old.endswith('.mp4'):
        os.remove(os.path.join(work, old))
for k, s in enumerate(edl):
    f = src[s['clip']]
    sw, sh, _, _ = probe(f)
    d = s['out'] - s['in']
    p = os.path.join(work, f'seg_{k:03d}.mp4')
    size = f'scale={sw}:{sh}' if a.keep_aspect else \
        f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}'
    if a.keep_aspect and s.get('zoom', 1) > 1:
        size = f'scale={sw}:{sh}:flags=lanczos'
    cx, cy = s.get('cx'), s.get('cy')
    if s.get('zoom', 1) > 1 and (cx is None or cy is None):   # punch in on the eyes so the face grows in place
        from face import face_point
        pt = face_point(f, (s['in'] + s['out']) / 2)
        cx, cy = (cx or (pt[0] if pt else .5)), (cy or (pt[1] if pt else .4))
        s['cx'], s['cy'] = round(float(cx), 3), round(float(cy), 3)
    # speed-up applied per piece (PTS/speed + atempo), so the join below needs no timing tricks
    vf = f"{crop(s.get('zoom', 1), cx or .5, cy or .5, sw, sh)}{size},setpts=(PTS-STARTPTS)/{speed},fps={a.fps},setsar=1"
    run([FF, '-loglevel', 'error', '-y', '-ss', f"{s['in']:.3f}", '-t', f'{d:.3f}', '-i', f,
         '-map', '0:v:0', '-map', '0:a:0', '-vf', vf,
         # 10 ms fades: enough to stop clicks, short enough not to eat a soft last consonant (30 ms ate an "r")
         '-af', f'afade=t=in:d=0.01,afade=t=out:st={max(d - 0.012, 0):.3f}:d=0.012,atempo={speed}',
         '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-pix_fmt', 'yuv420p',
         '-c:a', 'pcm_s16le', '-ar', '48000', p])
    n = nframes(p)
    # make the piece's audio exactly as long as its video (n frames). Without this the audio ran a few ms long and
    # the concat filter started each next piece after the audio, so the picture drifted up to 6 frames late
    # against segments.json by the end of an 85 s cut (2026-12-26): gunshots/ratings/bites landed off.
    # (apad + -shortest does NOT work here: the audio was padded forever.)
    fixed = p[:-4] + '_a.mp4'
    run([FF, '-loglevel', 'error', '-y', '-i', p, '-map', '0:v', '-map', '0:a', '-c:v', 'copy',
         '-af', f'apad,atrim=0:{n / a.fps:.6f}', '-c:a', 'pcm_s16le', '-ar', '48000', fixed])
    os.replace(fixed, p)
    parts.append(p)
    meta.append({**s, 'frame': fr, 'frames': n, 'at': round(fr / a.fps, 3)})
    fr += n
    print(f"{fr / a.fps:7.2f}s  {s.get('id', k)}  {s['clip']} {s['in']}-{s['out']}  {s.get('line', '')}")

cut = os.path.join(outdir, 'cut.mp4')
# join with the concat FILTER (decodes every piece and lays frames end to end). The concat demuxer dropped ~30% of
# the frames when pieces came from two different source clips (2026-12-18), so it is not used.
ins = sum((['-i', p] for p in parts), [])
graph = ''.join(f'[{k}:v][{k}:a]' for k in range(len(parts))) + f'concat=n={len(parts)}:v=1:a=1[v][a]'
script = os.path.join(work, 'concat.filter')
with open(script, 'w') as fh:
    fh.write(graph)
run([FF, '-loglevel', 'error', '-y', *ins, '-/filter_complex', script, '-map', '[v]', '-map', '[a]',
     '-r', str(a.fps), '-fps_mode', 'cfr', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p',
     '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', cut])
for m in meta:                       # pieces are already sped up: frame/at are cut-timeline values
    m['speed'] = speed
save(os.path.join(proj, 'segments.json'), meta)
total = nframes(cut)
print(f'{cut}  {fr / a.fps:.2f}s at {speed}x, {len(parts)} segments, {total} frames' +
      ('' if abs(total - fr) <= max(2, len(parts) // 8) else f'  << MISMATCH: pieces have {fr} frames, investigate'))
