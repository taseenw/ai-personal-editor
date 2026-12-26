#!/usr/bin/env python3
"""Captions for the finished cut.

  PY captions.py transcribe <project> [--words 3] [--retranscribe --model medium.en --prompt "names"]
      Words of the cut -> words.json + out/captions.srt (short chunks timed to the words). Taken from the source
      clips' aligned transcripts via segments.json (exact, nothing dropped); --retranscribe transcribes the cut instead.
      Spelling fixes and highlights come from <project>/captions.json, applied on every transcribe:
        {"fix": {"MacCandle": "MacCready", "in the time": "in a time"}, "highlight": ["R.J. MacCready", "Rust"]}
      Fix anything else in out/captions.srt by hand (keep the timing lines) before burning.
  PY captions.py burn <project> [--video out/cut.mp4] [--out out/final.mp4] [--style oneword]
      --style picks a named look from config.json "captionStyles" (use the same --style on transcribe: it sets words
      per caption). "oneword" = his talking-video captions (one word at a time, Arial Black caps, hard shadow).
      notes.json entries can carry "style": "header" (his lowercase top header, Avenir Next Medium) from "noteStyles".
      Draws every caption in out/captions.srt onto the video -> out/final.mp4. Style comes from config.json "captions".
      Also draws <project>/notes.json (title over the head, asides on the chest) in the "notes" style.
Homebrew's ffmpeg has no subtitles filter, so captions are drawn with Pillow and overlaid.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, config, load, probe, run, save, transcribe, whisper  # noqa: E402

STYLE = {  # defaults; override any key in config.json -> "captions"
    'font': '/System/Library/Fonts/Avenir Next.ttc', 'face': 'Heavy',
    'size': 78, 'color': '#FFFFFF', 'accent': '#FFD60A', 'stroke': '#000000', 'strokeWidth': 7,
    'y': 0.71,             # preferred vertical centre, fraction of frame height; moved automatically if it hits the face
    'avoidFace': True,     # never cover the face: below the chin if it fits, else above the head
    'bottomLimit': 0.79,   # lowest caption edge (TikTok/Reels buttons + description below this)
    'topLimit': 0.09,      # highest caption edge (top UI above this)
    'maxWidth': 0.82,      # wrap width, fraction of frame width
    'uppercase': False, 'words': 3, 'maxChars': 22,
    'shrink': 0.75,        # shrink a long caption down to this before wrapping to a 2nd line (1 = wrap right away)
    'shadow': 0.0,         # soft drop shadow opacity (0 = none); Instagram-native look uses ~0.6 with no stroke
    'shadowBlur': 6, 'box': 0.0,   # box = opacity of a dark rounded box behind the text (0 = none)
}

NOTE_STYLE = {  # titles / asides layer (notes.json): Instagram-native text look; override in config.json "notes"
    'font': 'Montserrat.ttf', 'face': 'Bold', 'size': 62, 'color': 'auto', 'accent': '#FFD60A',
    'stroke': '#000000', 'strokeWidth': 0, 'shadow': 0.4, 'shadowBlur': 4, 'box': 0.0,
    'maxWidth': 0.78, 'shrink': 1.0, 'uppercase': False,
}
NOTE_Y = {'top': 0.17, 'chest': 0.66, 'middle': 0.5}


def from_source(proj, speed):
    """Words of the cut, taken from the verbatim + aligned transcripts of the source clips (words_cN.json) and
    moved onto the cut's timeline with segments.json. Exact: every kept word is there, nothing dropped words are.
    (Transcribing the finished cut again loses short words at tight joins: "built out," -> "built".)"""
    from common import load
    segs = load(os.path.join(proj, 'segments.json'))
    if not segs:
        return None
    src, words = {}, []
    for sg in segs:
        if sg['clip'] not in src:
            src[sg['clip']] = load(os.path.join(proj, f"words_{sg['clip']}.json"))
        if src[sg['clip']] is None:
            return None
        sp = sg.get('speed', speed)
        for w in src[sg['clip']]:
            mid = (w['start'] + w['end']) / 2
            if sg['in'] <= mid <= sg['out']:
                words.append({'text': w['text'],
                              'start': round(sg['at'] + max(0.0, w['start'] - sg['in']) / sp, 3),
                              'end': round(sg['at'] + (min(w['end'], sg['out']) - sg['in']) / sp, 3)})
    return words


def ts(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def parse_ts(s):
    h, m, rest = s.strip().split(':')
    sec, ms = rest.split(',')
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


WEAK = {'the', 'a', 'an', 'of', 'to', 'in', 'on', 'for', 'with', 'is', 'are', 'and', 'my', 'your', 'his', 'at', 'by', 'it'}
JOIN = {'and', 'but', 'so', 'because', 'or', 'like', 'which', 'where', 'especially'}


def chunk(words, n, max_chars):
    """Group words into short captions that read as phrases, timed to the aligned words."""
    low = lambda x: re.sub(r'[^\w]', '', x['text']).lower()
    ends = lambda x: x['text'][-1:] in '.,?!;:' and not re.fullmatch(r'(?:[A-Za-z]\.){1,3}', x['text'])  # "R.J." isn't an end
    groups, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        text = ' '.join(x['text'] for x in cur)
        if (nxt is None or ends(w) or nxt['start'] - w['end'] > 0.35 or len(cur) >= n
                or len(text + ' ' + nxt['text']) > max_chars or (low(nxt) in JOIN and len(cur) >= 2)):
            groups.append(cur)
            cur = []
    # never end a caption on "the / a / of / to ...": hand trailing weak words to the next caption
    for k in range(len(groups) - 1):
        g, h = groups[k], groups[k + 1]
        while (len(g) > 1 and low(g[-1]) in WEAK and not ends(g[-1]) and h[0]['start'] - g[-1]['end'] <= 0.35
               and len(h) < n + 1 and len(' '.join(x['text'] for x in [g[-1]] + h)) <= max_chars + 4):
            h.insert(0, g.pop())
    caps = []
    for k, g in enumerate(groups):
        start, end = g[0]['start'], g[-1]['end'] + 0.3
        if k + 1 < len(groups):
            nxt = groups[k + 1][0]['start']
            end = nxt if nxt - g[-1]['end'] < 0.6 else min(end, nxt)
        caps.append((start, end, ' '.join(x['text'] for x in g)))
    return caps


def fix_words(words, proj):
    """Apply captions.json "fix" to the word list before chunking, so multi-word fixes survive caption breaks.
    Same word count: words replaced in place (timing kept). Different count: merged onto the first word."""
    from common import load
    fixes = load(os.path.join(proj, 'captions.json'), {}).get('fix', {})
    bare = lambda t: re.sub(r'[^\w.]', '', t).lower().rstrip('.') if not re.fullmatch(r'(?:[A-Za-z]\.)+', t.strip(',;:!?')) else t.strip(',;:!?').lower()
    for wrong, right in fixes.items():
        ws, rs = wrong.split(), right.split()
        k = 0
        while k + len(ws) <= len(words):
            if [bare(w['text']) for w in words[k:k + len(ws)]] == [bare(x) for x in ws]:
                tail = re.sub(r'^.*?([.,?!;:]*)$', r'\1', words[k + len(ws) - 1]['text'])
                if len(ws) == len(rs):
                    for j, r in enumerate(rs):
                        words[k + j]['text'] = r
                else:
                    words[k]['text'] = right
                    words[k]['end'] = words[k + len(ws) - 1]['end']
                    del words[k + 1:k + len(ws)]
                if tail and right[-1:] not in '.,?!;:' and not words[k + len(rs if len(ws) == len(rs) else [0]) - 1]['text'].endswith(tail):
                    words[k + len(rs if len(ws) == len(rs) else [0]) - 1]['text'] += tail
            k += 1
    return words


def polish(text, proj):
    """Apply <project>/captions.json: whole-word spelling fixes, then *accent* on highlight phrases."""
    from common import load
    cfg = load(os.path.join(proj, 'captions.json'), {})
    for phrase in sorted(cfg.get('highlight', []), key=len, reverse=True):
        text = re.sub(rf'(?<![\w*.]){re.escape(phrase)}(?![\w*])', lambda m: f'*{m.group(0)}*', text, flags=re.I)
    return text


def read_srt(path):
    caps = []
    for block in re.split(r'\n\s*\n', open(path, encoding='utf-8').read().strip()):
        lines = block.strip().splitlines()
        tl = next((i for i, l in enumerate(lines) if '-->' in l), None)
        if tl is None:
            continue
        a, b = lines[tl].split('-->')
        text = ' '.join(lines[tl + 1:]).strip()
        if text:
            caps.append((parse_ts(a), parse_ts(b), text))
    return caps


def load_font(path, face, size):
    """A font file + face name ('Heavy', 'SemiBold'...). Relative paths are in SK/fonts/. Works for .ttc collections
    and variable fonts (Montserrat/Oswald/Inter: the face is a named weight)."""
    from PIL import ImageFont
    from common import SKILL
    if not os.path.isabs(path):
        path = os.path.join(SKILL, 'fonts', path)
    try:
        f = ImageFont.truetype(path, size)
        names = [n.decode() if isinstance(n, bytes) else n for n in f.get_variation_names()]
        if face in names:
            f.set_variation_by_name(face)
            return f
    except (OSError, AttributeError):
        pass
    best = None
    for i in range(64):
        try:
            f = ImageFont.truetype(path, size, index=i)
        except OSError:
            break
        best = best or f
        if f.getname()[1].lower() == face.lower():
            return f
    return best or ImageFont.truetype(path, size)


def render(text, st, fw, fh, png):
    """Draw one caption. Words wrapped in *asterisks* in the SRT are drawn in the accent colour."""
    from PIL import Image, ImageDraw
    scale = fw / 1080
    font = load_font(st['font'], st['face'], round(st['size'] * scale))
    sw = round(st['strokeWidth'] * scale)
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    words, hi = [], False
    for raw in text.split():
        start = raw.startswith('*')
        end = raw.rstrip('.,?!;:').endswith('*')
        hi = hi or start
        words.append((raw.replace('*', ''), hi))
        if end:
            hi = False
    # one line, TikTok style: shrink a long caption (down to 75%) before letting it wrap
    full = ' '.join(w for w, _ in words)
    size = round(st['size'] * scale)
    while d.textlength(full, font=font) > st['maxWidth'] * fw and size > st.get('shrink', 0.75) * st['size'] * scale:
        size -= 2
        font = load_font(st['font'], st['face'], size)
    space = d.textlength(' ', font=font)
    lines, cur, width = [], [], 0
    for w, h in words:
        if w == '/':                                 # " / " in the text forces a line break
            lines.append((cur, width))
            cur, width = [], 0
            continue
        lw = d.textlength(w, font=font)
        if cur and width + space + lw > st['maxWidth'] * fw:
            lines.append((cur, width))
            cur, width = [], 0
        width += (space if cur else 0) + lw
        cur.append((w, h, lw))
    lines.append((cur, width))
    asc, desc = font.getmetrics()
    blur = round(st.get('shadowBlur', 6) * scale) if st.get('shadow') else 0
    boxpad = round(14 * scale) if st.get('box') else 0
    lh, pad = asc + desc + round(4 * scale), sw + 4 + 2 * blur + boxpad
    tw = round(max(w for _, w in lines))
    img = Image.new('RGBA', (tw + 2 * pad, lh * len(lines) + 2 * pad), (0, 0, 0, 0))

    def draw(dr, fill_override=None):
        for k, (ws, width) in enumerate(lines):
            x = (img.width - width) / 2
            for w, h, lw in ws:
                col = '#FFFFFF' if st['color'] == 'auto' else st['color']
                dr.text((x, pad + k * lh), w, font=font, fill=fill_override or (st['accent'] if h else col),
                        stroke_width=sw, stroke_fill=st['stroke'])
                x += lw + space

    if st.get('box'):
        dr = ImageDraw.Draw(img)
        dr.rounded_rectangle((pad - boxpad, pad - boxpad // 2, pad + tw + boxpad, pad + lh * len(lines) + boxpad // 2),
                             radius=round(10 * scale), fill=(0, 0, 0, round(255 * st['box'])))
    if blur:
        from PIL import ImageFilter
        sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
        draw(ImageDraw.Draw(sh), (*st.get('shadowColor', (0, 0, 0)), round(255 * st['shadow'])))
        ox, oy = st.get('shadowOffset', (0, 2))       # hard drop shadow (his one-word captions): offset ~(3, 4), blur ~1
        sh = sh.filter(ImageFilter.GaussianBlur(blur)).transform(img.size, Image.AFFINE,
                                                                 (1, 0, -round(ox * scale), 0, 1, -round(oy * scale)))
        img = Image.alpha_composite(img, sh)
    draw(ImageDraw.Draw(img))
    img.save(png)
    return img.width, img.height


def bg_luma(video, x, y, w, h, s, e):
    """Mean brightness (0-1) of the frame region behind a text box, sampled at 3 moments of its time span."""
    import cv2
    cap = cv2.VideoCapture(video)
    vals = []
    for t in (s + 0.1, (s + e) / 2, e - 0.1):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
        ok, fr = cap.read()
        if ok:
            roi = fr[max(0, y):y + h, max(0, x):x + w]
            if roi.size:
                vals.append(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).mean() / 255)
    return sum(vals) / len(vals) if vals else 0.0


def readable(st, video, x, y, w, h, s, e):
    """color "auto": white text with a soft dark shadow, unless the background behind it is bright (white wall,
    sky): then black text with a faint light shadow, like Instagram does."""
    if st.get('color') != 'auto':
        return st
    if bg_luma(video, x, y, w, h, s, e) > 0.62:
        return {**st, 'color': '#111111', 'shadowColor': (255, 255, 255), 'shadow': 0.35}
    return {**st, 'color': '#FFFFFF'}


def place(video, st, fh, ch, work):
    """Caption centre y (px). Preferred st['y'] unless it touches the face; then below the chin if it fits above
    bottomLimit, else above the head. One position for the whole video so captions never jump around."""
    want = st['y'] * fh
    if not st.get('avoidFace', True):
        return want
    from face import face_zone
    cut = os.path.join(os.path.dirname(work), 'out', 'cut.mp4')   # measure the face on the plain cut, not over pop-ups
    z = face_zone(cut if os.path.exists(cut) else video)
    if not z:
        print('captions: no face found, using preferred position')
        return want
    gap = 0.015 * fh
    lo, hi = st['topLimit'] * fh + ch / 2, st['bottomLimit'] * fh - ch / 2
    clear = lambda c: c + ch / 2 + gap <= z['top'] or c - ch / 2 - gap >= z['chin']
    below, above = z['chin'] + gap + ch / 2, z['top'] - gap - ch / 2
    if lo <= want <= hi and clear(want):
        cy, why = want, 'preferred spot is clear of the face'
    elif below <= hi:
        cy, why = below, 'below the chin'
    elif above >= lo:
        cy, why = above, 'above the head (no room under the chin)'
    else:
        cy, why = lo, 'top edge (face fills the frame; overlaps forehead/hair, not the eyes or mouth)'
    save(os.path.join(work, 'caption_place.json'), {**z, 'caption_center': cy, 'why': why})
    print(f"captions at y {cy / fh:.2f} ({why}); face {z['top'] / fh:.2f}-{z['chin'] / fh:.2f} over {z['frames']} frames")
    return cy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['transcribe', 'burn'])
    ap.add_argument('project')
    ap.add_argument('--model', default='small.en')
    ap.add_argument('--prompt', default='')
    ap.add_argument('--words', type=int)
    ap.add_argument('--video')
    ap.add_argument('--out')
    ap.add_argument('--style', help='named caption style from config.json "captionStyles" (e.g. oneword)')
    ap.add_argument('--retranscribe', action='store_true', help='transcribe the cut again instead of mapping source words')
    a = ap.parse_args()
    proj = os.path.abspath(os.path.expanduser(a.project))
    st = {**STYLE, **config().get('captions', {})}
    if a.style:
        st.update(config().get('captionStyles', {})[a.style])
    work, outdir = os.path.join(proj, 'work'), os.path.join(proj, 'out')
    os.makedirs(work, exist_ok=True)
    srt = os.path.join(outdir, 'captions.srt')
    video = os.path.abspath(os.path.expanduser(a.video)) if a.video else os.path.join(outdir, 'cut.mp4')

    if a.cmd == 'transcribe':
        words = None if a.retranscribe else from_source(proj, config().get('speed', 1.0))
        if words:
            print(f'captions: {len(words)} words mapped from the source transcripts onto the cut (no re-transcription)')
        else:
            words, _ = transcribe(whisper(a.model), video, os.path.join(work, 'cut.wav'), a.prompt)
        save(os.path.join(proj, 'words.json'), words)
        words = fix_words(words, proj)
        caps = chunk(words, a.words or st['words'], st['maxChars'])
        caps = [(s, e, polish(t, proj)) for s, e, t in caps]
        with open(srt, 'w', encoding='utf-8') as fh:
            for k, (s, e, t) in enumerate(caps, 1):
                fh.write(f'{k}\n{ts(s)} --> {ts(e)}\n{t}\n\n')
        for s, e, t in caps:
            print(f'{s:7.2f}-{e:7.2f}  {t}')
        print(srt)
        return

    caps = read_srt(srt)
    fw, fh, _, _ = probe(video)
    pngdir = os.path.join(work, 'caps')
    os.makedirs(pngdir, exist_ok=True)
    sized = []
    for k, (s, e, t) in enumerate(caps, 1):
        if st['uppercase']:
            t = t.upper()
        png = os.path.join(pngdir, f'{k:04d}.png')
        sized.append((s, e, png, *render(t, st, fw, fh, png)))
    ch = max((h for *_, h in sized), default=0)
    cy = place(video, st, fh, ch, work)
    layers = [(s, e, png, round((fw - w) / 2), round(cy - h / 2)) for s, e, png, w, h in sized]
    # titles / asides: <project>/notes.json [{"start": 0, "end": 2.5, "text": "PHP cooked. / Cybersecurity bullish.",
    #   "at": "top" | "chest" | "middle" | 0.3}]   (" / " = line break, *word* = accent)
    nst = {**NOTE_STYLE, **config().get('notes', {})}
    for k, n in enumerate(load(os.path.join(proj, 'notes.json'), []), 1):
        png = os.path.join(pngdir, f'note_{k:03d}.png')
        nst_k = {**nst, **config().get('noteStyles', {}).get(n.get('style', ''), {})}   # e.g. "style": "header"
        w, h = render(n['text'], nst_k, fw, fh, png)
        at = n.get('at', nst_k.get('at', 'top'))
        y = (NOTE_Y.get(at, 0.17) if isinstance(at, str) else float(at)) * fh
        x0, y0 = round((fw - w) / 2), round(y - h / 2)
        ost = readable(nst_k, video, x0, y0, w, h, n['start'], n['end'])
        if ost['color'] != '#FFFFFF':
            w, h = render(n['text'], ost, fw, fh, png)
            print(f"note {k}: bright background -> dark text")
        layers.append((n['start'], n['end'], png, x0, y0))
    ins, graph, last = [], [], '0:v'
    for k, (s, e, png, x, y) in enumerate(layers, 1):
        ins += ['-i', png]
        graph.append(f"[{last}][{k}:v]overlay={x}:{y}:enable='between(t,{s:.3f},{e - 0.001:.3f})'[v{k}]")
        last = f'v{k}'
    script = os.path.join(work, 'captions.filter')
    with open(script, 'w') as fh_:
        fh_.write(';\n'.join(graph) if graph else 'null')
    final = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(outdir, 'final.mp4')
    run([FF, '-loglevel', 'error', '-y', '-i', video, *ins, '-/filter_complex', script,
         '-map', f'[{last}]' if graph else '0:v', '-map', '0:a?', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
         '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', final])
    print(f'{final}  ({len(caps)} captions)')


if __name__ == '__main__':
    main()
