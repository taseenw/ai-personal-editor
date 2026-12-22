#!/usr/bin/env python3
"""Animated pop-up graphics over the cut.

Usage:  PY popups.py <project> [--preview] [--video out/cut.mp4] [--out out/graphics.mp4]
Reads <project>/popups.json, a list of pop-ups. Every pop-up has "start"/"end" (seconds on the cut, time them to
words in words.json) and optional "width" (fraction of frame width), "tilt" (degrees), "at" ("auto" = in the space
above his eyebrows, never over eyes/mouth; or a fraction of height), "label" (orange tag), "credit" ("@handle").
Kinds:
  card     {"image": "assets/x.png"}                         screenshot / photo
  clip     {"video": "assets/src.mp4", "from": 9.6, "crop": [x, y, w, h]}   snip of a video, plays inside the card
  profile  {"image": "assets/avatar.jpg", "name": "Arjay McCandless", "handle": "@arjay_the_dev", "sub": "YouTube"}
  list     {"title": "What Arjay makes", "items": [{"text": "System design", "sub": "optional", "at": 6.9}, ...]}
           items appear one by one at their "at" times (cut seconds); dot bullets ("numbered": true for 01 02 ..);
           "theme": "light" = white card, dark text (no orange)
           "style": "chips" = pill chips with a check that pop in and wrap into rows (compact, for 4-8 jots)
           "style": "swap"  = title stays, ONE big bubble that each new jot replaces as he says it (+ progress dots)
  text     {"title": "Find an active pain point. Solve it.", "tag": "TL;DR", "lines": [...], "size": 54}
  pill     {"text": "Hold a key. Talk. Done."}               one light line (white pill, dark text), minimal
  jots     {"items": [{"text": "...", "at": t}, ...]}        white text lines appearing one by one; "bubble": true
                                                             puts a soft dark box behind each (reads anywhere)
  notify   {"header": "Locked in", "items": [{"text", "at"}]} iOS-style banner, its line swaps per item (his "A")
  timeline {"title": "Prompt → wait → prompt", "gaps": [{"text", "at"}]}  work bar, gaps light up + labelled ("B")
           "mode": "steps" = no work segments: a path of steps that light up in order (linear path)
  pills    {"items": [{"text", "at", "bg", "fg"}]}          a row of pills popping in one by one
  agents   {"waves": [{"count", "at"}]}                      tiles with spinning ✻ + working bars (he found it ugly)
  sessions {"items": [{"app": "claude"|"codex", "at", "from"}]}  small terminal windows of agents working
  agentrows {"rows": [{"app", "repo", "task", "at", "from"}]} card "N agents · N repos" growing a row at a time:
           repo + task + agent counter + progress bar. HIS PICK for many agents across unrelated repos
pills "mode": "swap" = one bubble at a time, each replacing the last.
  status   {"text": "Thinking…", "from": 3}  or {"lines": [{"text", "from", "at"}, ...]} stacked agents                  Claude Code-style working line, glyph spins, seconds count
Colours: pill "bg"/"fg" (hex), list swap "accent" (hex).
  demo     {"header", "raw", "clean", "listen", "paste", "format"}  dictation demo: listening -> raw text -> cleaned
  full     {"image": "assets/x.jpg"}                          full-screen cutaway (hides the face), hard cut
Card options: "label" tag + "labelColor": "black" | "orange" | "white".
All but "full" pop in (scale 0.95 -> 1 + fade, 0.14 s) and fade out (0.12 s), with rounded corners, a soft shadow,
and >= 8% margin from the screen sides.
--preview: one still per pop-up on its own frame (work/popups/preview.jpg) for Taseen to approve. No video render.
"""
import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FF, SKILL, load, probe, run  # noqa: E402

ORANGE, NAVY, CARD = (255, 122, 26, 255), (17, 14, 34, 255), (20, 21, 26, 255)
FPS = 30
# Taseen (2026-12-18): animations "slightly less AI". Small, quick pop (95% -> 100% over 0.14 s), no tilt unless
# asked, soft shadow. Big bouncy scale-ins and tilted cards read as template-y.
POP_FROM, POP_IN, POP_OUT, TILT, SHADOW = 0.95, 0.14, 0.12, 0.0, 0.38


def font(name, face, size):
    from PIL import ImageFont
    f = ImageFont.truetype(os.path.join(SKILL, 'fonts', name), size)
    try:
        f.set_variation_by_name(face)
    except Exception:
        pass
    return f


def rounded(img, r):
    from PIL import Image, ImageChops, ImageDraw
    m = Image.new('L', img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, img.width - 1, img.height - 1), r, fill=255)
    img = img.convert('RGBA')
    img.putalpha(ImageChops.multiply(img.split()[-1], m))
    return img


class Decor:
    """Shadow + tilt + label + credit around a card, computed once so every frame of an animated card lands on the
    same canvas (no jitter)."""

    def __init__(self, size, fw, tilt, label, credit, label_color=None, shadow=True):
        from PIL import Image, ImageDraw, ImageFilter
        s = fw / 1080
        self.tilt = tilt
        self.pad = round(60 * s)
        extra = round(70 * s) if credit else 0
        W, H = size[0] + 2 * self.pad, size[1] + 2 * self.pad + extra
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        m = Image.new('L', size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), round(28 * s), fill=round(255 * SHADOW))
        sh.paste((0, 0, 0, 255), (self.pad, self.pad + round(14 * s)), m)
        self.base = sh.filter(ImageFilter.GaussianBlur(round(22 * s))) if shadow else Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.over = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(self.over)
        if label:
            f = font('Montserrat.ttf', 'Bold', round(30 * s))
            tw = d.textlength(label, font=f)
            x0, y0 = self.pad + round(22 * s), self.pad - round(22 * s)
            lc = {'black': (12, 12, 14, 255), 'orange': ORANGE, 'white': (255, 255, 255, 255)}.get(label_color or 'orange', ORANGE)
            d.rounded_rectangle((x0, y0, x0 + tw + round(32 * s), y0 + round(50 * s)), round(10 * s), fill=lc)
            d.text((x0 + round(16 * s), y0 + round(8 * s)), label, font=f,
                   fill=(12, 12, 14, 255) if label_color == 'white' else (255, 255, 255, 255))
        if credit:
            f = font('Montserrat.ttf', 'SemiBold', round(26 * s))
            tw = d.textlength(credit, font=f)
            d.rounded_rectangle(((W - tw) / 2 - round(16 * s), self.pad + size[1] + round(14 * s),
                                 (W + tw) / 2 + round(16 * s), self.pad + size[1] + round(58 * s)),
                                round(22 * s), fill=(0, 0, 0, 150))
            d.text(((W - tw) / 2, self.pad + size[1] + round(20 * s)), credit, font=f, fill=(255, 255, 255, 240))

    def __call__(self, card):
        from PIL import Image
        out = self.base.copy()
        out.alpha_composite(card, (self.pad, self.pad))
        out.alpha_composite(self.over)
        if self.tilt:
            out = out.rotate(self.tilt, resample=Image.BICUBIC, expand=True)
        return out


# ---------- card contents: each returns (size, frame(t_local) -> RGBA card image, key(t_local)) ----------

def image_card(path, fw, width):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    w = round(width * fw)
    im = rounded(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS), round(28 * fw / 1080))
    return im.size, lambda t: im, lambda t: 0


def clip_card(proj, p, fw, width, dur, gdir, k):
    """Frames of a source video snip (cropped), as long as the pop-up."""
    from PIL import Image
    src = os.path.join(proj, p['video'])
    x, y, w, h = p['crop']
    W = round(width * fw)
    H = round(h * W / w) // 2 * 2
    d = os.path.join(gdir, f'clip_{k:03d}')
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    run([FF, '-loglevel', 'error', '-y', '-ss', f"{p['from']:.3f}", '-t', f'{dur + 0.1:.3f}', '-i', src, '-vf',
         f'crop={w}:{h}:{x}:{y},scale={W}:{H}:flags=lanczos,fps={FPS}', os.path.join(d, '%05d.png')])
    files = sorted(os.listdir(d))
    r = round(28 * fw / 1080)
    idx = lambda t: min(len(files) - 1, int(t * FPS))
    return (W, H), lambda t: rounded(Image.open(os.path.join(d, files[idx(t)])), r), idx


def profile_card(proj, p, fw, width):
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    av = round(150 * s)
    H = av + round(72 * s)
    im = Image.new('RGBA', (W, H), CARD)
    a = Image.open(os.path.join(proj, p['image'])).convert('RGB')
    side = min(a.size)
    a = a.crop(((a.width - side) // 2, (a.height - side) // 2, (a.width + side) // 2, (a.height + side) // 2))
    a = a.resize((av, av), Image.LANCZOS).convert('RGBA')
    m = Image.new('L', (av, av), 0)
    ImageDraw.Draw(m).ellipse((0, 0, av - 1, av - 1), fill=255)
    a.putalpha(m)
    x0, y0 = round(36 * s), (H - av) // 2
    im.alpha_composite(a, (x0, y0))
    d = ImageDraw.Draw(im)
    tx = x0 + av + round(30 * s)
    d.text((tx, y0 + round(12 * s)), p['name'], font=font('Inter.ttf', 'Bold', round(50 * s)), fill=(255, 255, 255, 255))
    fh_ = font('Inter.ttf', 'Medium', round(34 * s))
    hy = y0 + round(76 * s)
    d.text((tx, hy), p.get('handle', ''), font=fh_, fill=(170, 172, 184, 255))
    if p.get('sub'):                       # tag pill on the handle line, after the handle (never over the name)
        f = font('Inter.ttf', 'SemiBold', round(26 * s))
        sw = d.textlength(p['sub'], font=f)
        x1 = tx + d.textlength(p.get('handle', ''), font=fh_) + round(20 * s)
        d.rounded_rectangle((x1, hy + round(2 * s), x1 + sw + round(36 * s), hy + round(42 * s)), round(20 * s),
                            fill=ORANGE)
        d.text((x1 + round(18 * s), hy + round(7 * s)), p['sub'], font=f, fill=(255, 255, 255, 255))
    im = rounded(im, round(28 * s))
    return im.size, lambda t: im, lambda t: 0


def list_card(p, fw, width, start):
    """Title + items that slide/fade in one by one at their cut times."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    items = p['items']
    ft = font('Inter.ttf', 'Bold', round(p.get('titleSize', 46) * s))
    fi = font('Inter.ttf', 'Bold', round(40 * s))
    fs = font('Inter.ttf', 'Medium', round(p.get('subSize', 29) * s))
    has_sub = any(it.get('sub') for it in items)
    top, row = round(118 * s), round(104 * s) if has_sub else round(72 * s)
    H = top + row * len(items) + round(26 * s)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.22

    light = p.get('theme') == 'light'
    BG, FG, SUB, ACC = ((250, 250, 248, 255), (18, 18, 20, 255), (110, 110, 118, 255), (18, 18, 20, 255)) if light \
        else (CARD, (255, 255, 255, 255), (160, 162, 176, 255), ORANGE)

    def frame(t):
        im = Image.new('RGBA', (W, H), BG)
        d = ImageDraw.Draw(im)
        d.text((round(40 * s), round(38 * s)), p['title'], font=ft, fill=FG)
        d.rounded_rectangle((round(40 * s), round(96 * s), round(110 * s), round(102 * s)), round(3 * s), fill=ACC)
        for i, it in enumerate(items):
            u = (t - reveal[i]) / ramp
            if u <= 0:
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            layer = Image.new('RGBA', (W, row), (0, 0, 0, 0))
            dl = ImageDraw.Draw(layer)
            if p.get('numbered'):
                dl.text((round(40 * s), round(14 * s)), f'{i + 1:02d}', font=fi, fill=ACC)
                tx = round(110 * s)
            else:                                    # default: orange dot bullets (Taseen: don't number)
                cy = round(14 * s) + round(26 * s)
                dl.ellipse((round(44 * s), cy - round(8 * s), round(60 * s), cy + round(8 * s)), fill=ACC)
                tx = round(84 * s)
            dl.text((tx, round(14 * s)), it['text'], font=fi, fill=FG)
            if it.get('sub'):
                dl.text((tx, round(62 * s)), it['sub'], font=fs, fill=SUB)
            if e < 1:
                layer.putalpha(layer.split()[-1].point(lambda v, e=e: round(v * e)))
            im.alpha_composite(layer, (0, top + i * row + round((1 - e) * 22 * s)))
        return rounded(im, round(28 * s))

    def key(t):   # frames only differ while an item is animating in
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 8) / 8)) for r in reveal)
    return (W, H), frame, key


def chips_card(p, fw, width, start):
    """Title + pill "chips" that pop in one by one at their cut times, wrapping into rows (compact, visual).
    Each chip: orange check + short jot. Use for 4-8 short jots of what he says."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    items = p['items']
    ft, fc = font('Inter.ttf', 'Bold', round(46 * s)), font('Inter.ttf', 'SemiBold', round(36 * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    padx, chh, gap, icon = round(24 * s), round(66 * s), round(14 * s), round(30 * s)
    x, y, pos = round(36 * s), round(118 * s), []
    for it in items:                                   # lay chips out in rows
        cw = padx + icon + round(14 * s) + round(d0.textlength(it['text'], font=fc)) + padx
        if x + cw > W - round(36 * s) and x > round(36 * s):
            x, y = round(36 * s), y + chh + gap
        pos.append((x, y, cw))
        x += cw + gap
    H = y + chh + round(36 * s)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.18

    def frame(t):
        im = Image.new('RGBA', (W, H), CARD)
        d = ImageDraw.Draw(im)
        d.text((round(36 * s), round(36 * s)), p['title'], font=ft, fill=(255, 255, 255, 255))
        d.rounded_rectangle((round(36 * s), round(94 * s), round(106 * s), round(100 * s)), round(3 * s), fill=ORANGE)
        for (cx, cy, cw), it, r in zip(pos, items, reveal):
            u = (t - r) / ramp
            if u <= 0:
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            chip = Image.new('RGBA', (cw, chh), (0, 0, 0, 0))
            dc = ImageDraw.Draw(chip)
            dc.rounded_rectangle((0, 0, cw - 1, chh - 1), chh // 2, fill=(38, 40, 48, 255), outline=(62, 64, 74, 255),
                                 width=max(1, round(2 * s)))
            ix, iy = padx, (chh - icon) // 2
            dc.ellipse((ix, iy, ix + icon, iy + icon), fill=ORANGE)
            lw = max(2, round(4 * s))
            dc.line((ix + icon * .27, iy + icon * .52, ix + icon * .44, iy + icon * .70, ix + icon * .74, iy + icon * .32),
                    fill=(255, 255, 255, 255), width=lw, joint='curve')
            dc.text((ix + icon + round(14 * s), (chh - round(44 * s)) // 2), it['text'], font=fc, fill=(240, 240, 245, 255))
            z = 0.9 + 0.1 * e
            if z < 1:
                chip = chip.resize((max(1, round(cw * z)), max(1, round(chh * z))), Image.LANCZOS)
            if e < 1:
                chip.putalpha(chip.split()[-1].point(lambda v, e=e: round(v * e)))
            im.alpha_composite(chip, (cx + (cw - chip.width) // 2, cy + (chh - chip.height) // 2))
        return rounded(im, round(28 * s))

    def key(t):
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 6) / 6)) for r in reveal)
    return (W, H), frame, key


def swap_card(p, fw, width, start):
    """Title stays; ONE big bubble under it shows the current jot, and each new jot replaces the last as he says it
    (old slides up + fades, new slides in). Small dots show progress. Taseen's pick for a run of jots (2026-12-18)."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    items = p['items']
    ft, fb = font('Inter.ttf', 'Bold', round(44 * s)), font('Inter.ttf', 'Bold', round(52 * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    icon, padx, bh = round(40 * s), round(30 * s), round(96 * s)
    bw_of = lambda t: padx + icon + round(18 * s) + round(d0.textlength(t, font=fb)) + padx
    W = max(round(width * fw), max(bw_of(it['text']) for it in items) + round(72 * s))
    H = round(108 * s) + bh + round(70 * s)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.2

    def bubble(text):
        bw = bw_of(text)
        b = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(b)
        d.rounded_rectangle((0, 0, bw - 1, bh - 1), bh // 2, fill=(40, 42, 50, 255), outline=(70, 72, 82, 255),
                            width=max(1, round(2 * s)))
        ix, iy = padx, (bh - icon) // 2
        acc = tuple(int(p.get('accent', '#FF7A1A')[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
        tick = (18, 18, 20, 255) if sum(acc[:3]) > 600 else (255, 255, 255, 255)
        d.ellipse((ix, iy, ix + icon, iy + icon), fill=acc)
        d.line((ix + icon * .27, iy + icon * .52, ix + icon * .44, iy + icon * .70, ix + icon * .74, iy + icon * .32),
               fill=tick, width=max(2, round(5 * s)), joint='curve')
        d.text((ix + icon + round(18 * s), (bh - round(62 * s)) // 2), text, font=fb, fill=(245, 245, 250, 255))
        return b

    def fade(img, a):
        if a >= 1:
            return img
        img = img.copy()
        img.putalpha(img.split()[-1].point(lambda v: round(v * a)))
        return img

    def frame(t):
        im = Image.new('RGBA', (W, H), CARD)
        d = ImageDraw.Draw(im)
        d.text((round(36 * s), round(34 * s)), p['title'], font=ft, fill=(255, 255, 255, 255))
        acc = tuple(int(p.get('accent', '#FF7A1A')[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
        d.rounded_rectangle((round(36 * s), round(90 * s), round(106 * s), round(96 * s)), round(3 * s), fill=acc)
        cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
        by = round(108 * s)
        if cur >= 0:
            u = min(1.0, (t - reveal[cur]) / ramp)
            e = 1 - (1 - u) ** 3
            if cur > 0 and u < 1:                       # previous jot leaves upward
                old = bubble(items[cur - 1]['text'])
                im.alpha_composite(fade(old, 1 - e), (round(36 * s), by - round(e * 26 * s)))
            new = bubble(items[cur]['text'])
            im.alpha_composite(fade(new, e), (round(36 * s), by + round((1 - e) * 26 * s)))
        n = len(items)                                 # progress dots
        dr, dg = round(7 * s), round(22 * s)
        x0, y0 = round(36 * s), H - round(36 * s)
        for i in range(n):
            col = acc if i <= cur else (70, 72, 82, 255)
            d.ellipse((x0 + i * dg, y0 - dr, x0 + i * dg + 2 * dr, y0 + dr), fill=col)
        return rounded(im, round(28 * s))

    def key(t):
        cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
        u = min(1.0, (t - reveal[cur]) / ramp) if cur >= 0 else 1.0
        return (cur, round(u * 8) / 8)
    return (W, H), frame, key


def pill_card(p, fw):
    """A single short line in a light pill (white, near-black text, no accent colours). Minimal, for a quick
    aside or a one-line idea ("Hold a key. Talk. Done."). Width fits the text."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    f = font('Inter.ttf', 'SemiBold', round(p.get('size', 50) * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    padx, h = round(44 * s), round(p.get('size', 50) * 2.0 * s)
    W = min(round(0.84 * fw), round(d0.textlength(p['text'], font=f)) + 2 * padx)
    im = Image.new('RGBA', (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    hexc = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    d.rounded_rectangle((0, 0, W - 1, h - 1), h // 2, fill=hexc(p.get('bg', '#FAFAF8')))
    d.text((padx, (h - round(p.get('size', 50) * 1.24 * s)) // 2), p['text'], font=f, fill=hexc(p.get('fg', '#121214')))
    return im.size, lambda t: im, lambda t: 0


def demo_card(p, fw, width, start):
    """Light "it works" demo of dictation: a prompt box that (1) listens (waveform), (2) gets the raw spoken text
    pasted in, (3) swaps to the cleaned/formatted text. Times are cut seconds: "listen", "paste", "format".
    {"kind": "demo", "header": "Yap -> prompt", "raw": "uh so make ...", "clean": "Make ...",
     "listen": 25.1, "paste": 26.3, "format": 27.55}"""
    import math
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    fh_, ft, fl = font('Inter.ttf', 'SemiBold', round(34 * s)), font('Inter.ttf', 'Medium', round(40 * s)), \
        font('Inter.ttf', 'Medium', round(32 * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    inner = W - round(2 * 34 * s) - round(2 * 30 * s)
    raw_l, clean_l = wrap(d0, p['raw'], ft, inner), wrap(d0, p['clean'], ft, inner)
    lh = round(54 * s)
    box_h = round(2 * 28 * s) + lh * max(len(raw_l), len(clean_l), 2)
    H = round(84 * s) + box_h + round(34 * s)
    t_listen, t_paste, t_fmt = (p[k] - start for k in ('listen', 'paste', 'format'))

    def frame(t):
        im = Image.new('RGBA', (W, H), (250, 250, 248, 255))
        d = ImageDraw.Draw(im)
        d.text((round(34 * s), round(26 * s)), p.get('header', ''), font=fh_, fill=(18, 18, 20, 255))
        bx0, by0 = round(34 * s), round(84 * s)
        d.rounded_rectangle((bx0, by0, W - round(34 * s), by0 + box_h), round(22 * s), fill=(255, 255, 255, 255),
                            outline=(222, 222, 226, 255), width=max(1, round(2 * s)))
        tx, ty = bx0 + round(30 * s), by0 + round(28 * s)
        if t < t_paste:                                   # listening: pill with a live waveform
            pw, ph = round(300 * s), round(62 * s)
            d.rounded_rectangle((tx, ty, tx + pw, ty + ph), ph // 2, fill=(18, 18, 20, 255))
            d.ellipse((tx + round(20 * s), ty + ph // 2 - round(8 * s), tx + round(36 * s), ty + ph // 2 + round(8 * s)),
                      fill=(255, 70, 70, 255))
            d.text((tx + round(50 * s), ty + round(12 * s)), 'Listening', font=fl, fill=(255, 255, 255, 255))
            for i in range(9):
                amp = 0.35 + 0.65 * abs(math.sin(t * 9 + i * 0.9)) if t >= t_listen else 0.2
                bh = round(amp * 34 * s)
                x = tx + round(200 * s) + i * round(10 * s)
                d.rounded_rectangle((x, ty + ph // 2 - bh // 2, x + round(5 * s), ty + ph // 2 + bh // 2), round(3 * s),
                                    fill=(255, 255, 255, 255))
            d.text((tx, ty + ph + round(22 * s)), 'hold key + talk', font=fl, fill=(150, 150, 158, 255))
        else:
            fmt = t >= t_fmt
            lines = clean_l if fmt else raw_l
            u = min(1.0, (t - (t_fmt if fmt else t_paste)) / 0.15)
            col = (18, 18, 20) if fmt else (110, 110, 118)
            a = round(255 * u)
            for k, line in enumerate(lines):
                d.text((tx, ty + k * lh), line, font=ft, fill=(*col, a))
        return rounded(im, round(28 * s))

    def key(t):
        if t < t_paste:
            return ('listen', round(t * 15))
        fmt = t >= t_fmt
        return ('fmt' if fmt else 'raw', min(1.0, round((t - (t_fmt if fmt else t_paste)) / 0.15 * 5) / 5))
    return (W, H), frame, key


def jots_card(p, fw, width, start):
    """Plain text jots, no card: Instagram-native text (Montserrat SemiBold, white, soft shadow), one line per jot,
    each fading/rising in at its time. The least "AI" look; his pick for quick asides (2026-12-18)."""
    from PIL import Image, ImageDraw, ImageFilter
    s = fw / 1080
    items = p['items']
    f = font('Montserrat.ttf', 'SemiBold', round(p.get('size', 50) * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    lh = round(p.get('size', 50) * (1.75 if p.get('bubble') else 1.35) * s)
    W = min(round(0.84 * fw), max(round(d0.textlength(it['text'], font=f)) for it in items) + round(80 * s))
    H = lh * len(items) + round(30 * s)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.18
    blur = round(5 * s)

    def frame(t):
        txt = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dt, ds = ImageDraw.Draw(txt), ImageDraw.Draw(sh)
        for i, it in enumerate(items):
            u = (t - reveal[i]) / ramp
            if u <= 0:
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            tw = d0.textlength(it['text'], font=f)
            x, y = (W - tw) / 2, round(12 * s) + i * lh + round((1 - e) * 14 * s)
            if p.get('bubble'):                         # soft dark box behind each line: reads on any background
                bp = round(20 * s)
                bh = round(p.get('size', 50) * 1.45 * s)
                dt.rounded_rectangle((x - bp, y - round(8 * s), x + tw + bp, y - round(8 * s) + bh), round(bh / 2),
                                     fill=(16, 16, 18, round(215 * e)))
            else:
                ds.text((x, y + round(2 * s)), it['text'], font=f, fill=(0, 0, 0, round(150 * e)))
            dt.text((x, y), it['text'], font=f, fill=(255, 255, 255, round(255 * e)))
        out = sh.filter(ImageFilter.GaussianBlur(blur))
        out.alpha_composite(txt)
        return out

    def key(t):
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 6) / 6)) for r in reveal)
    return (W, H), frame, key


def status_card(p, fw, start):
    """A terminal-style status line that is "working": a cycling star glyph + text + a seconds counter, the way
    Claude Code shows it while a prompt runs ("✻ Thinking… 12s"). {"kind": "status", "text": "Thinking…",
    "from": 3}. Dark rounded bar, monospace, Claude-ish orange glyph."""
    from PIL import Image, ImageDraw, ImageFont
    s = fw / 1080
    try:
        f = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', round(p.get('size', 44) * s))
    except OSError:
        f = font('Inter.ttf', 'Medium', round(p.get('size', 44) * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    tail = p.get('tail', '({s}s)')
    lines = p.get('lines') or [{'text': p['text'], 'from': p.get('from', 1), 'at': start}]
    longest = max((f"✻ {ln['text']} " + tail.format(s=99) for ln in lines), key=len)
    padx, h = round(36 * s), round(p.get('size', 44) * 2.1 * s)
    W = round(d0.textlength(longest, font=f)) + 2 * padx
    stars = '·✢✳✶✻✽'

    gap = round(14 * s)
    Htot = len(lines) * h + (len(lines) - 1) * gap

    def frame(t):
        im = Image.new('RGBA', (W, Htot), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, ln in enumerate(lines):
            lt = t - (ln['at'] - start)
            if lt < 0:
                continue
            e = min(1.0, lt / 0.18)
            y0 = i * (h + gap)
            d.rounded_rectangle((0, y0, W - 1, y0 + h - 1), round(18 * s), fill=(24, 24, 27, round(240 * e)))
            g = stars[int((t + i * 0.37) * 6) % len(stars)]
            secs = int(ln.get('from', 1) + lt)
            y = y0 + (h - round(p.get('size', 44) * 1.2 * s)) // 2
            d.text((padx, y), g, font=f, fill=(217, 119, 87, round(255 * e)))
            x = padx + d.textlength('✻ ', font=f)
            d.text((x, y), ln['text'], font=f, fill=(217, 119, 87, round(255 * e)))
            x += d.textlength(ln['text'] + ' ', font=f)
            d.text((x, y), tail.format(s=secs), font=f, fill=(140, 140, 148, round(255 * e)))
        return im

    return (W, Htot), frame, lambda t: (int(t * 6), tuple(min(1.0, round(max(0, t - (ln['at'] - start)) / 0.18 * 4) / 4)
                                                          for ln in lines), int(t))


def notify_card(p, fw, width, start):
    """iOS-style notification banner (his pick "A", 2026-12-22): light rounded banner, dark app-icon square, small
    grey header, the line in big dark text, "now" on the right. The line SWAPS to each item as he says it
    (slides up + fades). {"kind": "notify", "header": "Locked in", "items": [{"text": "Implement", "at": t}...]}"""
    from PIL import Image, ImageDraw
    s = fw / 1080
    W, H = round(width * fw), round(150 * s)
    items = p['items']
    fh_, fb, fn = font('Inter.ttf', 'SemiBold', round(32 * s)), font('Inter.ttf', 'SemiBold', round(52 * s)), \
        font('Inter.ttf', 'Medium', round(30 * s))
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.2
    icon = round(92 * s)

    if p.get('stack'):
        return notify_stack(p, fw, width, start)

    def frame(t):
        im = Image.new('RGBA', (W, H), (246, 246, 246, 240))
        d = ImageDraw.Draw(im)
        ix, iy = round(26 * s), (H - icon) // 2
        d.rounded_rectangle((ix, iy, ix + icon, iy + icon), round(18 * s), fill=(28, 28, 30, 255))
        cx, cy, r = ix + icon / 2, iy + icon / 2, icon * 0.22             # a check mark in the icon
        d.line((cx - r, cy, cx - r * .25, cy + r * .75, cx + r, cy - r * .7), fill=(255, 255, 255, 255),
               width=max(2, round(6 * s)), joint='curve')
        tx = ix + icon + round(24 * s)
        d.text((tx, round(22 * s)), p.get('header', ''), font=fh_, fill=(112, 112, 118, 255))
        d.text((W - round(100 * s), round(22 * s)), 'now', font=fn, fill=(142, 142, 148, 255))
        cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
        ty = round(64 * s)
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        if cur >= 0:
            u = min(1.0, (t - reveal[cur]) / ramp)
            e = 1 - (1 - u) ** 3
            if cur > 0 and u < 1:
                dl.text((tx, ty - round(e * 18 * s)), items[cur - 1]['text'], font=fb, fill=(18, 18, 20, round(255 * (1 - e))))
            dl.text((tx, ty + round((1 - e) * 18 * s)), items[cur]['text'], font=fb, fill=(18, 18, 20, round(255 * e)))
        mask = Image.new('L', (W, H), 0)                                  # keep the sliding text inside the banner
        ImageDraw.Draw(mask).rectangle((0, round(58 * s), W, H - round(8 * s)), fill=255)
        im.paste(layer, (0, 0), Image.composite(layer, Image.new('RGBA', (W, H), (0, 0, 0, 0)), mask).split()[-1])
        return rounded(im, round(32 * s))

    def key(t):
        cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
        return (cur, round(min(1.0, (t - reveal[cur]) / ramp) * 8) / 8 if cur >= 0 else 1)
    return (W, H), frame, key


def notify_stack(p, fw, width, start):
    """Several notification banners stacking in, one per item, newest drops in at the bottom (his "A" look for a
    list of distractions). Icon glyph per item via "icon" ("▶", "…", "↻"); header per banner = p["header"]."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    items = p['items']
    W, bh, gap = round(width * fw), round(140 * s), round(18 * s)
    H = len(items) * bh + (len(items) - 1) * gap
    fh_, fb, fn = font('Inter.ttf', 'SemiBold', round(30 * s)), font('Inter.ttf', 'SemiBold', round(48 * s)), \
        font('Inter.ttf', 'Medium', round(28 * s))
    icon = round(86 * s)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.22

    def banner(it):
        b = Image.new('RGBA', (W, bh), (246, 246, 246, 242))
        d = ImageDraw.Draw(b)
        ix, iy = round(26 * s), (bh - icon) // 2
        d.rounded_rectangle((ix, iy, ix + icon, iy + icon), round(18 * s), fill=(28, 28, 30, 255))
        g = it.get('icon', '•')
        gw = d.textlength(g, font=fb)
        d.text((ix + (icon - gw) / 2, iy + (icon - round(58 * s)) / 2), g, font=fb, fill=(255, 255, 255, 255))
        tx = ix + icon + round(24 * s)
        d.text((tx, round(20 * s)), p.get('header', ''), font=fh_, fill=(112, 112, 118, 255))
        d.text((W - round(100 * s), round(20 * s)), 'now', font=fn, fill=(142, 142, 148, 255))
        d.text((tx, round(58 * s)), it['text'], font=fb, fill=(18, 18, 20, 255))
        return rounded(b, round(30 * s))

    tiles = [banner(it) for it in items]

    def frame(t):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for i, tile in enumerate(tiles):
            u = (t - reveal[i]) / ramp
            if u <= 0:
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            tl = tile.copy()
            if e < 1:
                tl.putalpha(tl.split()[-1].point(lambda v, e=e: round(v * e)))
            im.alpha_composite(tl, (0, i * (bh + gap) - round((1 - e) * 30 * s)) if i * (bh + gap) - round((1 - e) * 30 * s) >= 0 else (0, 0))
        return im

    def key(t):
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 8) / 8)) for r in reveal)
    return (W, H), frame, key


def pills_card(p, fw, start):
    """A row of pills that pop in one after another as he says each ("Finished product" -> "✓ Tests green" ->
    "Fast"). {"kind": "pills", "items": [{"text", "at", "bg": "#hex", "fg": "#hex"}]}. Wraps to 2 rows if needed."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    items = p['items']
    f = font('Inter.ttf', 'SemiBold', round(p.get('size', 44) * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    padx, ph, gap = round(34 * s), round(p.get('size', 44) * 2.0 * s), round(16 * s)
    widths = [round(d0.textlength(it['text'], font=f)) + 2 * padx for it in items]
    maxw = round(0.86 * fw)
    rows, cur = [], []
    for i, w in enumerate(widths):
        if cur and sum(widths[j] for j in cur) + gap * len(cur) + w > maxw:
            rows.append(cur)
            cur = []
        cur.append(i)
    rows.append(cur)
    W = max(sum(widths[j] for j in r) + gap * (len(r) - 1) for r in rows)
    H = len(rows) * ph + (len(rows) - 1) * gap
    pos = {}
    for ri, r in enumerate(rows):
        rw = sum(widths[j] for j in r) + gap * (len(r) - 1)
        x = (W - rw) // 2
        for j in r:
            pos[j] = (x, ri * (ph + gap))
            x += widths[j] + gap
    hexc = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    tiles = []
    for it, w in zip(items, widths):
        t = Image.new('RGBA', (w, ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(t)
        d.rounded_rectangle((0, 0, w - 1, ph - 1), ph // 2, fill=hexc(it.get('bg', '#FAFAF8')))
        d.text((padx, (ph - round(p.get('size', 44) * 1.24 * s)) // 2), it['text'], font=f, fill=hexc(it.get('fg', '#121214')))
        tiles.append(t)
    reveal = [max(0.0, it['at'] - start) for it in items]
    ramp = 0.16
    if p.get('mode') == 'swap':        # one bubble at a time, each replaces the last (his pick, 2026-12-22)
        Wm, Hm = max(t.width for t in tiles), ph

        def sframe(t):
            im = Image.new('RGBA', (Wm, Hm), (0, 0, 0, 0))
            cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
            if cur < 0:
                return im
            u = min(1.0, (t - reveal[cur]) / ramp)
            e = 1 - (1 - u) ** 3
            if cur > 0 and u < 1:
                old_ = tiles[cur - 1].copy()
                old_.putalpha(old_.split()[-1].point(lambda v: round(v * (1 - e))))
                im.alpha_composite(old_, ((Wm - old_.width) // 2, 0))
            z = 0.9 + 0.1 * e
            tl = tiles[cur].resize((max(1, round(tiles[cur].width * z)), max(1, round(ph * z)))) if z < 1 else tiles[cur].copy()
            if e < 1:
                tl.putalpha(tl.split()[-1].point(lambda v: round(v * e)))
            im.alpha_composite(tl, ((Wm - tl.width) // 2, (Hm - tl.height) // 2))
            return im

        def skey(t):
            cur = max([i for i, r in enumerate(reveal) if t >= r], default=-1)
            return (cur, round(min(1.0, (t - reveal[cur]) / ramp) * 6) / 6 if cur >= 0 else 1)
        return (Wm, Hm), sframe, skey

    def frame(t):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for i, tile in enumerate(tiles):
            u = (t - reveal[i]) / ramp
            if u <= 0:
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            z = 0.9 + 0.1 * e
            tl = tile.resize((max(1, round(tile.width * z)), max(1, round(tile.height * z)))) if z < 1 else tile.copy()
            if e < 1:
                tl.putalpha(tl.split()[-1].point(lambda v, e=e: round(v * e)))
            x, y = pos[i]
            im.alpha_composite(tl, (x + (tile.width - tl.width) // 2, y + (tile.height - tl.height) // 2))
        return im

    return (W, H), frame, lambda t: tuple(min(1.0, max(0.0, round((t - r) / ramp * 6) / 6)) for r in reveal)


def agents_card(p, fw, start):
    """Simple "many agents working" animation: small dark tiles, each with a spinning ✻ and a working bar, that
    multiply in waves as he talks. {"kind": "agents", "waves": [{"count": 2, "at": t}, {"count": 6, "at": t}...]}"""
    import math
    from PIL import Image, ImageDraw
    s = fw / 1080
    waves = p['waves']
    n = max(w['count'] for w in waves)
    cols = p.get('cols', 6)
    rows = math.ceil(n / cols)
    tw, gap = round(118 * s), round(16 * s)
    W, H = cols * tw + (cols - 1) * gap, rows * tw + (rows - 1) * gap
    from PIL import ImageFont
    try:
        f = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', round(56 * s))   # has the ✻ glyphs
    except OSError:
        f = font('Inter.ttf', 'Bold', round(52 * s))
    stars = '·✢✳✶✻✽'
    # fill outward from the centre so a few tiles sit centred, not bunched on the left
    order = sorted(range(cols), key=lambda c: (abs(c - (cols - 1) / 2), c))
    slots = [(r_, c_) for r_ in range(rows) for c_ in order]
    born = []
    prev = 0
    for w in waves:
        for i in range(prev, w['count']):
            born.append(max(0.0, w['at'] - start) + 0.05 * (i - prev))     # a quick ripple inside each wave
        prev = w['count']

    def frame(t):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(n):
            lt = t - born[i]
            if lt < 0:
                continue
            e = 1 - (1 - min(1.0, lt / 0.16)) ** 3
            r_, c_ = slots[i]
            x0, y0 = c_ * (tw + gap), r_ * (tw + gap)
            z = round((1 - (0.85 + 0.15 * e)) * tw / 2)
            d.rounded_rectangle((x0 + z, y0 + z, x0 + tw - z, y0 + tw - z), round(22 * s), fill=(24, 24, 27, round(235 * e)))
            g = stars[int((t * 6) + i * 2) % len(stars)]
            gw = d.textlength(g, font=f)
            d.text((x0 + (tw - gw) / 2, y0 + round(14 * s)), g, font=f, fill=(217, 119, 87, round(255 * e)))
            bx0, bx1, by = x0 + round(20 * s), x0 + tw - round(20 * s), y0 + tw - round(30 * s)
            d.rounded_rectangle((bx0, by, bx1, by + round(8 * s)), round(4 * s), fill=(60, 60, 66, round(255 * e)))
            prog = (lt * (0.35 + 0.07 * (i % 5)) + 0.13 * i) % 1.0
            d.rounded_rectangle((bx0, by, bx0 + max(round(8 * s), (bx1 - bx0) * prog), by + round(8 * s)), round(4 * s),
                                fill=(235, 235, 235, round(255 * e)))
        return im

    return (W, H), frame, lambda t: round(t * 15)


def sessions_card(p, fw, start):
    """A few small terminal windows popping in, each a coding agent at work: Claude Code ("✻ Thinking… (12s)",
    orange spinner) or Codex ("• Working (8s)", grey shimmer). {"kind": "sessions", "items": [{"app": "claude" |
    "codex", "at": t, "from": 12}, ...]}, laid out 2 per row, centred."""
    from PIL import Image, ImageDraw, ImageFont
    s = fw / 1080
    items = p['items']
    try:
        mono = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', round(38 * s))
        mono_s = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', round(26 * s))
    except OSError:
        mono, mono_s = font('Inter.ttf', 'Medium', round(32 * s)), font('Inter.ttf', 'Medium', round(24 * s))
    ww, wh, gap = round(442 * s), round(160 * s), round(18 * s)
    cols = 2
    rows = (len(items) + 1) // 2
    W, H = cols * ww + gap, rows * wh + (rows - 1) * gap
    stars = '·✢✳✶✻✽'
    reveal = [max(0.0, it['at'] - start) for it in items]

    def window(it, lt, i):
        win = Image.new('RGBA', (ww, wh), (0, 0, 0, 0))
        d = ImageDraw.Draw(win)
        d.rounded_rectangle((0, 0, ww - 1, wh - 1), round(18 * s), fill=(22, 22, 25, 245), outline=(58, 58, 64, 255),
                            width=max(1, round(2 * s)))
        d.rectangle((round(2 * s), round(40 * s), ww - round(3 * s), round(41 * s)), fill=(50, 50, 56, 255))
        for k, col in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
            cx = round((22 + 22 * k) * s)
            d.ellipse((cx - round(7 * s), round(13 * s), cx + round(7 * s), round(27 * s)), fill=col + (255,))
        claude = it['app'] == 'claude'
        title = 'claude' if claude else 'codex'
        tw = d.textlength(title, font=mono_s)
        d.text(((ww - tw) / 2, round(8 * s)), title, font=mono_s, fill=(150, 150, 158, 255))
        secs = int(it.get('from', 1) + lt)
        y = round(80 * s)
        if claude:
            g = stars[int((lt * 6) + i * 2) % len(stars)]
            d.text((round(24 * s), y), f'{g} Thinking…', font=mono, fill=(217, 119, 87, 255))
            x = round(24 * s) + d.textlength(f'{g} Thinking… ', font=mono)
            d.text((x, y), f'({secs}s)', font=mono, fill=(140, 140, 148, 255))
        else:
            # Codex-style: "• Working" with a light shimmer moving across the word
            x = round(24 * s)
            d.text((x, y), '•', font=mono, fill=(230, 230, 235, 255))
            x += d.textlength('• ', font=mono)
            word = 'Working'
            sh = (lt * 1.6) % 1.4 - 0.2
            for k, ch in enumerate(word):
                pos = k / len(word)
                b = max(0.0, 1 - abs(pos - sh) * 4)
                c = round(120 + 135 * b)
                d.text((x, y), ch, font=mono, fill=(c, c, c + 5, 255))
                x += d.textlength(ch, font=mono)
            d.text((x + d.textlength(' ', font=mono), y), f'({secs}s)', font=mono, fill=(140, 140, 148, 255))
        return win

    def frame(t):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        n_on = sum(1 for r in reveal if t >= r)
        for i, it in enumerate(items):
            lt = t - reveal[i]
            if lt < 0:
                continue
            e = 1 - (1 - min(1.0, lt / 0.18)) ** 3
            r_, c_ = divmod(i, cols)
            on_row = min(cols, n_on - r_ * cols)                          # centre a lone window in its row
            x0 = c_ * (ww + gap) + (0 if on_row >= cols else (W - ww) // 2 - c_ * (ww + gap))
            y0 = r_ * (wh + gap) - round((1 - e) * 16 * s)
            wn = window(it, lt, i)
            if e < 1:
                wn.putalpha(wn.split()[-1].point(lambda v, e=e: round(v * e)))
            im.alpha_composite(wn, (max(0, x0), max(0, y0)))
        return im

    return (W, H), frame, lambda t: round(t * 15)


def agentrows_card(p, fw, width, start):
    """His pick "A" for many agents at once (2026-12-22): a dark card "N agents · N repos" that GROWS a row at a
    time as he talks. Each row: agent glyph (Claude spinner / Codex dot), repo name, task under it, agent +
    ticking counter, and a progress bar. Rows from unrelated repos so it reads as separate projects.
    {"kind": "agentrows", "rows": [{"app": "claude"|"codex", "repo": "tw-lightwork", "task": "edit next reel",
    "at": t, "from": 42}, ...]}"""
    from PIL import Image, ImageDraw, ImageFont
    s = fw / 1080
    rows = p['rows']
    try:
        mono = lambda z: ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', round(z * s))
        mono(10)
    except OSError:
        mono = lambda z: font('Inter.ttf', 'Medium', round(z * s))
    fa, fg = mono(32), mono(40)
    fr, ft = font('Inter.ttf', 'SemiBold', round(38 * s)), font('Inter.ttf', 'Medium', round(32 * s))
    fh_ = font('Inter.ttf', 'Bold', round(42 * s))
    W = round(width * fw)
    head, rh = round(82 * s), round(76 * s)
    Hmax = head + rh * len(rows) + round(14 * s)
    reveal = [max(0.0, r['at'] - start) for r in rows]
    stars = '·✢✳✶✻✽'
    ORG, WHT, GRY = (217, 119, 87, 255), (236, 236, 240, 255), (140, 140, 148, 255)

    def frame(t):
        n = sum(1 for r in reveal if t >= r)
        im = Image.new('RGBA', (W, Hmax), (0, 0, 0, 0))
        if n == 0:
            return im
        u = min(1.0, (t - reveal[n - 1]) / 0.2)
        e = 1 - (1 - u) ** 3
        h = head + rh * (n - 1 + e) + round(14 * s)            # the card grows smoothly to fit the newest row
        card = Image.new('RGBA', (W, round(h)), (20, 20, 23, 245))
        d = ImageDraw.Draw(card)
        label = f'{n} agent' + ('s' if n > 1 else '') + f' · {n} repo' + ('s' if n > 1 else '')
        d.text((round(30 * s), round(20 * s)), label, font=fh_, fill=(255, 255, 255, 255))
        for i in range(n):
            r = rows[i]
            lt = t - reveal[i]
            a = round(255 * min(1.0, lt / 0.2))
            y = head + i * rh
            d.line((round(26 * s), y - round(2 * s), W - round(26 * s), y - round(2 * s)), fill=(45, 45, 50, a),
                   width=max(1, round(2 * s)))
            claude = r['app'] == 'claude'
            g = stars[int(lt * 6 + i * 2) % len(stars)] if claude else '•'
            d.text((round(28 * s), y + round(10 * s)), g, font=fg, fill=(ORG if claude else WHT)[:3] + (a,))
            x = round(74 * s)
            d.text((x, y + round(12 * s)), r['repo'], font=fr, fill=(255, 255, 255, a))
            x += d.textlength(r['repo'] + '  ', font=fr)
            d.text((x, y + round(16 * s)), r['task'], font=ft, fill=GRY[:3] + (a,))
            secs = int(r.get('from', 1) + lt)
            tag = f"{'claude' if claude else 'codex'} {secs}s"
            tw_ = d.textlength(tag, font=fa)
            d.text((W - round(30 * s) - tw_, y + round(14 * s)), tag, font=fa, fill=(ORG if claude else WHT)[:3] + (a,))
            bx0, bx1, by = round(74 * s), W - round(30 * s), y + round(62 * s)
            d.rounded_rectangle((bx0, by, bx1, by + round(5 * s)), round(3 * s), fill=(48, 48, 54, a))
            prog = (0.18 + 0.16 * i + lt * (0.10 + 0.03 * (i % 3))) % 1.0
            d.rounded_rectangle((bx0, by, bx0 + max(round(8 * s), (bx1 - bx0) * prog), by + round(5 * s)), round(3 * s),
                                fill=(ORG if claude else WHT)[:3] + (a,))
        card = rounded(card, round(26 * s))
        im.alpha_composite(card, (0, 0))
        return im

    return (W, Hmax), frame, lambda t: round(t * 15)


def timeline_card(p, fw, width, start):
    """Dark card: a title, a work bar, and the gaps in it lighting up orange + labelled as he names them (his pick
    "B", 2026-12-22). {"kind": "timeline", "title": "Prompt → wait → prompt",
    "gaps": [{"text": "doom scroll", "at": t}, ...]}"""
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    gaps = p['gaps']
    ft, fl = font('Inter.ttf', 'Bold', round(50 * s)), font('Inter.ttf', 'SemiBold', round(38 * s))
    H = round(262 * s)
    x0, x1, by = round(40 * s), W - round(40 * s), round(136 * s)
    n = len(gaps)
    # alternate work / gap segments; the last gap is wider so its label fits
    weights = []
    for i in range(n):
        weights += [0.8, 1.2 + 0.9 * (i == n - 1)]
    tot = sum(weights)
    edges, acc = [], 0.0
    for wgt in weights:
        edges.append((x0 + acc / tot * (x1 - x0), x0 + (acc + wgt) / tot * (x1 - x0) - round(8 * s)))
        acc += wgt
    steps = p.get('mode') == 'steps'
    if steps:
        fl = font('Inter.ttf', 'SemiBold', round(p.get('labelSize', 44) * s))                         # every segment is a step; width follows its label so labels never collide
        d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        lw = [d0.textlength(g['text'], font=fl) + round(24 * s) for g in gaps]
        tot, acc, edges = sum(lw), 0.0, []
        for wl in lw:
            a_ = x0 + acc / tot * (x1 - x0)
            b_ = x0 + (acc + wl) / tot * (x1 - x0) - round(10 * s)
            edges += [None, (a_, b_)]          # keep the odd index = lit segment layout below
            acc += wl
    reveal = [max(0.0, g['at'] - start) for g in gaps]
    ramp = 0.22

    def frame(t):
        im = Image.new('RGBA', (W, H), (22, 22, 25, 242))
        d = ImageDraw.Draw(im)
        d.text((x0, round(34 * s)), p['title'], font=ft, fill=(255, 255, 255, 255))
        bh = round(20 * s)
        for k, ab in enumerate(edges):
            if ab is None:
                continue
            a, b = ab
            if k % 2 == 0:
                d.rounded_rectangle((a, by - bh, b, by + bh), round(12 * s), fill=(235, 235, 235, 255))
                continue
            g = k // 2
            u = (t - reveal[g]) / ramp
            if u <= 0:
                d.rounded_rectangle((a, by - bh, b, by + bh), round(12 * s), outline=(90, 90, 96, 255), width=max(2, round(3 * s)))
                continue
            e = 1 - (1 - min(1.0, u)) ** 3
            fill_to = a + (b - a) * e                                     # the gap fills in left to right
            # "alternate": orange / white / orange / white across steps (his pick for the linear path, 2026-12-22)
            col = (236, 236, 240, 255) if (p.get('alternate') and g % 2) else (255, 122, 26, 255)
            lab = (236, 236, 240) if (p.get('alternate') and g % 2) else (255, 178, 120)
            d.rounded_rectangle((a, by - bh, b, by + bh), round(12 * s), outline=(90, 90, 96, 255), width=max(2, round(3 * s)))
            if fill_to - a > 2 * round(12 * s):
                d.rounded_rectangle((a, by - bh, fill_to, by + bh), round(12 * s), fill=col)
            tw = d.textlength(gaps[g]['text'], font=fl)
            lx = min(max((a + b - tw) / 2, x0), x1 - tw)                  # keep labels inside the card
            d.text((lx, by + round(36 * s) + round((1 - e) * 10 * s)), gaps[g]['text'], font=fl,
                   fill=lab + (round(255 * e),))
        return rounded(im, round(32 * s))

    def key(t):
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 8) / 8)) for r in reveal)
    return (W, H), frame, key


def wrap(d, text, f, maxw):
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if cur and d.textlength(trial, font=f) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    return lines + [cur]


def text_card(p, fw, width):
    """Dark card: optional orange "tag" pill (e.g. "TL;DR"), a big wrapped title, optional bullet lines."""
    from PIL import Image, ImageDraw
    s = fw / 1080
    W = round(width * fw)
    ft, fl = font('Inter.ttf', 'Bold', round(p.get('size', 54) * s)), font('Inter.ttf', 'Medium', round(36 * s))
    fg = font('Inter.ttf', 'Bold', round(36 * s))
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    tl = wrap(d0, p['title'], ft, W - round(80 * s))
    tlh = round(p.get('size', 54) * 1.22 * s)
    y0 = round(40 * s) + (round(76 * s) if p.get('tag') else 0)
    lh = round(54 * s)
    lines = p.get('lines', [])
    H = y0 + tlh * len(tl) + (round(24 * s) + lh * len(lines) if lines else 0) + round(36 * s)
    im = Image.new('RGBA', (W, H), CARD)
    d = ImageDraw.Draw(im)
    if p.get('tag'):
        tw = d.textlength(p['tag'], font=fg)
        d.rounded_rectangle((round(40 * s), round(32 * s), round(40 * s) + tw + round(40 * s), round(92 * s)),
                            round(30 * s), fill=ORANGE)
        d.text((round(60 * s), round(40 * s)), p['tag'], font=fg, fill=(255, 255, 255, 255))
    for k, line in enumerate(tl):
        d.text((round(40 * s), y0 + k * tlh), line, font=ft, fill=(255, 255, 255, 255))
    for k, line in enumerate(lines):
        y = y0 + tlh * len(tl) + round(24 * s) + k * lh
        d.rounded_rectangle((round(40 * s), y + round(14 * s), round(52 * s), y + round(26 * s)), round(3 * s), fill=ORANGE)
        d.text((round(70 * s), y), line, font=fl, fill=(220, 220, 228, 255))
    im = rounded(im, round(28 * s))
    return im.size, lambda t: im, lambda t: 0


# ---------- placement and animation ----------

def placement(img_size, p, video, fw, fh):
    """(scale, centre y) so the decorated card keeps side margins and sits above his eyebrows (at "auto")."""
    sc = min(1.0, 0.84 * fw / img_size[0])
    at = p.get('at', 'auto')
    if at != 'auto':
        return sc, float(at) * fh
    from face import face_at
    f = face_at(video, (p['start'] + p['end']) / 2)
    top, bottom = 0.10 * fh, (f['brow'] if f else 0.45 * fh)
    room = bottom - top
    vis = img_size[1] * sc * 0.86                     # shadow padding may overlap the zone edges
    if vis > room:
        if room > 0.12 * fh:
            sc *= room / vis
        else:
            print(f"  pop-up at {p['start']:.2f}s: little room above the eyes ({room / fh:.0%}); consider 'full'")
    return sc, top + room / 2


def render_seq(size, frame, key, decor, sc, dur, d):
    """Frames for one pop-up on a fixed canvas: content animation x pop-in/out envelope. Repeated frames are links."""
    from PIL import Image
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    n, pop, out = max(1, round(dur * FPS)), POP_IN, POP_OUT
    n_in, n_out = round(pop * FPS), round(out * FPS)
    canvas, saved = None, {}
    for i in range(n):
        t = i / FPS
        env = ('in', i) if i < n_in else ('out', n - i) if i >= n - n_out else ('hold',)
        kk = (key(t), env)
        name = os.path.join(d, f'{i:05d}.png')
        if kk in saved:
            os.symlink(os.path.basename(saved[kk]), name)
            continue
        img = decor(frame(t))
        if sc != 1:
            img = img.resize((round(img.width * sc), round(img.height * sc)), Image.LANCZOS)
        if canvas is None:
            canvas = img.size
        if env[0] == 'in':
            u = 1 - (1 - t / pop) ** 3
            z, al = POP_FROM + (1 - POP_FROM) * u, min(1.0, t / (pop * 0.7))
        elif env[0] == 'out':
            z, al = 1.0, env[1] / (n_out + 1)
        else:
            z, al = 1.0, 1.0
        fr = Image.new('RGBA', canvas, (0, 0, 0, 0))
        w, h = max(1, round(img.width * z)), max(1, round(img.height * z))
        sm = img.resize((w, h), Image.LANCZOS) if z != 1 else img
        if al < 1:
            sm = sm.copy()
            sm.putalpha(sm.split()[-1].point(lambda v: round(v * al)))
        fr.alpha_composite(sm, ((canvas[0] - w) // 2, (canvas[1] - h) // 2))
        fr.save(name)
        saved[kk] = name
    return os.path.join(d, '%05d.png')


def build(proj, p, k, fw, gdir):
    kind, dur = p.get('kind', 'card'), p['end'] - p['start']
    width = p.get('width', {'card': 0.62, 'clip': 0.8, 'profile': 0.8, 'list': 0.8, 'text': 0.76}.get(kind, 0.7))
    if kind == 'card':
        return image_card(os.path.join(proj, p['image']), fw, width)
    if kind == 'clip':
        return clip_card(proj, p, fw, width, dur, gdir, k)
    if kind == 'profile':
        return profile_card(proj, p, fw, width)
    if kind == 'list':
        return {'chips': chips_card, 'swap': swap_card}.get(p.get('style'), list_card)(p, fw, width, p['start'])
    if kind == 'text':
        return text_card(p, fw, width)
    if kind == 'pill':
        return pill_card(p, fw)
    if kind == 'pills':
        return pills_card(p, fw, p['start'])
    if kind == 'agentrows':
        return agentrows_card(p, fw, width, p['start'])
    if kind == 'sessions':
        return sessions_card(p, fw, p['start'])
    if kind == 'agents':
        return agents_card(p, fw, p['start'])
    if kind == 'notify':
        return notify_card(p, fw, width, p['start'])
    if kind == 'timeline':
        return timeline_card(p, fw, width, p['start'])
    if kind == 'status':
        return status_card(p, fw, p['start'])
    if kind == 'jots':
        return jots_card(p, fw, width, p['start'])
    if kind == 'demo':
        return demo_card(p, fw, width, p['start'])
    raise SystemExit(f'unknown pop-up kind {kind}')


def full_frame(path, fw, fh):
    from PIL import Image
    bg = Image.new('RGBA', (fw, fh), NAVY)
    size, frame, _ = image_card(path, fw, 0.86)
    card = Decor(size, fw, -1.5, None, None)(frame(0))
    bg.alpha_composite(card, ((fw - card.width) // 2, (fh - card.height) // 2 - round(0.04 * fh)))
    return bg


def key_times(p):
    """Moments worth showing for one pop-up: every step of an animation, one frame for a static card."""
    s, e = p['start'], p['end']
    if p.get('kind') == 'timeline':
        return [g['at'] + 0.35 for g in p['gaps']]
    if p.get('kind') == 'pills':
        return [it['at'] + 0.3 for it in p['items']]
    if p.get('kind') == 'agentrows':
        return [r['at'] + 0.45 for r in p['rows']]
    if p.get('kind') == 'sessions':
        return [it['at'] + 0.4 for it in p['items']]
    if p.get('kind') == 'agents':
        return [w['at'] + 0.4 for w in p['waves']]
    if p.get('kind') == 'status' and p.get('lines'):
        return [ln['at'] + 0.3 for ln in p['lines']]
    if p.get('kind') in ('list', 'jots', 'notify') and p.get('items'):
        ts = [it['at'] + 0.35 for it in p['items']]
        if p.get('kind') == 'list' and p.get('style', 'swap') == 'swap':
            ts = [s + 0.25] + ts
        return [min(max(t, s + 0.2), e - 0.15) for t in ts]
    if p.get('kind') == 'demo':
        return [p['listen'] + 0.4, p['paste'] + 0.3, p['format'] + 0.4]
    if p.get('kind') in ('status', 'clip'):
        return [s + 0.3, (s + e) / 2, e - 0.3]
    return [(s + e) / 2]


def motion_preview(proj, items, video, fw, fh, gdir, built):
    """graphics-steps.jpg (one row per pop-up, its key states) + graphics-preview.mp4 (each graphic's moment,
    0.6 s either side, with sound, half size). Cheap: never renders the whole video."""
    from PIL import Image, ImageDraw
    rows, clips = [], []
    for k, (p, (size, frame, key, decor, sc, cy)) in enumerate(zip(items, built), 1):
        tiles = []
        for t in key_times(p):
            fr = os.path.join(gdir, f'mf_{k}_{t:.2f}.png')
            run([FF, '-loglevel', 'error', '-y', '-ss', f'{t:.3f}', '-i', video, '-frames:v', '1', fr])
            bg = Image.open(fr).convert('RGBA')
            img = decor(frame(t - p['start']))
            img = img.resize((round(img.width * sc), round(img.height * sc)), Image.LANCZOS)
            bg.alpha_composite(img, ((fw - img.width) // 2, round(cy - img.height / 2)))
            tile = bg.convert('RGB').crop((0, 0, fw, round(fh * 0.62))).resize((fw // 4, round(fh * 0.62) // 4))
            ImageDraw.Draw(tile).text((8, 6), f'{t:.1f}s', fill=(255, 255, 255))
            tiles.append(tile)
            os.remove(fr)
        row = Image.new('RGB', (sum(t.width for t in tiles), tiles[0].height))
        x = 0
        for t in tiles:
            row.paste(t, (x, 0))
            x += t.width
        rows.append(row)
        # the moving clip for this graphic
        a, b = max(0.0, p['start'] - 0.6), p['end'] + 0.6
        seq = render_seq(size, frame, key, decor, sc, p['end'] - p['start'], os.path.join(gdir, f'pseq_{k:03d}'))
        out = os.path.join(gdir, f'pclip_{k:03d}.mp4')
        run([FF, '-loglevel', 'error', '-y', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', video,
             '-framerate', str(FPS), '-i', seq, '-filter_complex',
             f"[1:v]format=rgba,setpts=PTS-STARTPTS+{p['start'] - a:.3f}/TB[g];"
             f"[0:v][g]overlay=x='(W-w)/2':y='{cy:.0f}-h/2':eof_action=pass,scale={fw // 2}:-2[v]",
             '-map', '[v]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p',
             '-c:a', 'aac', '-ar', '48000', '-ac', '2', out])
        clips.append(out)
        shutil.rmtree(os.path.join(gdir, f'pseq_{k:03d}'), ignore_errors=True)
    W = max(r.width for r in rows)
    sheet = Image.new('RGB', (W, sum(r.height for r in rows) + 6 * len(rows)), (12, 12, 12))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 6
    outdir = os.path.join(proj, 'out')
    os.makedirs(outdir, exist_ok=True)
    sheet.save(os.path.join(outdir, 'graphics-steps.jpg'), quality=88)
    ins = sum((['-i', c] for c in clips), [])
    graph = ''.join(f'[{i}:v][{i}:a]' for i in range(len(clips))) + f'concat=n={len(clips)}:v=1:a=1[v][a]'
    run([FF, '-loglevel', 'error', '-y', *ins, '-filter_complex', graph, '-map', '[v]', '-map', '[a]',
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
         os.path.join(outdir, 'graphics-preview.mp4')])
    for c in clips:
        os.remove(c)
    print(os.path.join(outdir, 'graphics-steps.jpg'))
    print(os.path.join(outdir, 'graphics-preview.mp4'))


def still(video, png, cy, t, fw, fh, gdir, k):
    """Preview: the pop-up composited on the frame at time t."""
    from PIL import Image
    frame = os.path.join(gdir, f'frame_{k:03d}.png')
    run([FF, '-loglevel', 'error', '-y', '-ss', f'{t:.3f}', '-i', video, '-frames:v', '1', frame])
    im = Image.open(png).convert('RGBA')
    if cy is None:
        bg = im
    else:
        bg = Image.open(frame).convert('RGBA')
        bg.alpha_composite(im, ((fw - im.width) // 2, round(cy - im.height / 2)))
    out = os.path.join(gdir, f'preview_{k:03d}.jpg')
    bg.convert('RGB').resize((fw // 3, fh // 3)).save(out, quality=85)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--video')
    ap.add_argument('--out')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--preview-motion', action='store_true',
                    help='key-states sheet (each step of animated graphics) + a short video of just the graphic '
                         'moments with sound: out/graphics-steps.jpg, out/graphics-preview.mp4')
    a = ap.parse_args()
    proj = os.path.abspath(os.path.expanduser(a.project))
    video = os.path.abspath(os.path.expanduser(a.video)) if a.video else os.path.join(proj, 'out', 'cut.mp4')
    final = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(proj, 'out', 'graphics.mp4')
    items = load(os.path.join(proj, 'popups.json'), [])
    fw, fh, _, _ = probe(video)
    gdir = os.path.join(proj, 'work', 'popups')
    os.makedirs(gdir, exist_ok=True)
    ins, graph, last, previews, built = [], [], '0:v', [], []
    for k, p in enumerate(items, 1):
        kind, s, e = p.get('kind', 'card'), p['start'], p['end']
        print(f"{k}. {s:6.2f}-{e:6.2f}s  {kind:7s} {p.get('title') or p.get('name') or p.get('image') or p.get('video')}")
        if kind == 'full':
            png = os.path.join(gdir, f'{k:03d}.png')
            full_frame(os.path.join(proj, p['image']), fw, fh).save(png)
            if a.preview:
                previews.append(still(video, png, None, (s + e) / 2, fw, fh, gdir, k))
                continue
            ins += ['-loop', '1', '-t', f'{e - s:.3f}', '-i', png]
            graph.append(f"[{k}:v]format=rgba,setpts=PTS-STARTPTS+{s:.3f}/TB[p{k}]")
            graph.append(f"[{last}][p{k}]overlay=0:0:eof_action=pass[v{k}]")
        else:
            size, frame, key = build(proj, p, k, fw, gdir)
            decor = Decor(size, fw, p.get('tilt', TILT), p.get('label'), p.get('credit'), p.get('labelColor'),
                          shadow=kind not in ('jots',) and not (kind == 'notify' and p.get('stack'))
                          and kind not in ('status', 'pills', 'agents', 'sessions', 'agentrows'))
            sc, cy = placement(decor(frame(0)).size, p, video, fw, fh)
            if a.preview_motion:
                built.append((size, frame, key, decor, sc, cy))
                continue
            if a.preview:
                from PIL import Image
                t = max(0.0, p.get('preview_at', e - 0.3) - s)   # lists: the finished state
                img = decor(frame(t))
                img = img.resize((round(img.width * sc), round(img.height * sc)), Image.LANCZOS)
                png = os.path.join(gdir, f'{k:03d}.png')
                img.save(png)
                previews.append(still(video, png, cy, s + t, fw, fh, gdir, k))
                continue
            seq = render_seq(size, frame, key, decor, sc, e - s, os.path.join(gdir, f'seq_{k:03d}'))
            ins += ['-framerate', str(FPS), '-i', seq]
            graph.append(f"[{k}:v]format=rgba,setpts=PTS-STARTPTS+{s:.3f}/TB[p{k}]")
            graph.append(f"[{last}][p{k}]overlay=x='(W-w)/2':y='{cy:.0f}-h/2':eof_action=pass[v{k}]")
        last = f'v{k}'
    if a.preview_motion:
        motion_preview(proj, [p for p in items if p.get('kind') != 'full'], video, fw, fh, gdir, built)
        return
    if a.preview:
        sheet = os.path.join(gdir, 'preview.jpg')
        ins = sum((['-i', x] for x in previews), [])
        run([FF, '-loglevel', 'error', '-y', *ins,
             *(['-filter_complex', f'hstack={len(previews)}'] if len(previews) > 1 else []), sheet])
        print(sheet)
        return
    script = os.path.join(gdir, 'popups.filter')
    with open(script, 'w') as fh_:
        fh_.write(';\n'.join(graph) if graph else 'null')
    run([FF, '-loglevel', 'error', '-y', '-i', video, *ins, '-/filter_complex', script,
         '-map', f'[{last}]' if graph else '0:v', '-map', '0:a?', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
         '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', final])
    print(f'{final}  ({len(items)} pop-ups)')


if __name__ == '__main__':
    main()
