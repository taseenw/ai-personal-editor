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
  jots     {"items": [{"text": "...", "at": t}, ...]}        plain white text lines, no card, appear one by one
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
        d.ellipse((ix, iy, ix + icon, iy + icon), fill=ORANGE)
        d.line((ix + icon * .27, iy + icon * .52, ix + icon * .44, iy + icon * .70, ix + icon * .74, iy + icon * .32),
               fill=(255, 255, 255, 255), width=max(2, round(5 * s)), joint='curve')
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
        d.rounded_rectangle((round(36 * s), round(90 * s), round(106 * s), round(96 * s)), round(3 * s), fill=ORANGE)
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
            col = ORANGE if i <= cur else (70, 72, 82, 255)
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
    d.rounded_rectangle((0, 0, W - 1, h - 1), h // 2, fill=(250, 250, 248, 255))
    d.text((padx, (h - round(p.get('size', 50) * 1.24 * s)) // 2), p['text'], font=f, fill=(18, 18, 20, 255))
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
    lh = round(p.get('size', 50) * 1.35 * s)
    W = min(round(0.84 * fw), max(round(d0.textlength(it['text'], font=f)) for it in items) + round(40 * s))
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
            ds.text((x, y + round(2 * s)), it['text'], font=f, fill=(0, 0, 0, round(150 * e)))
            dt.text((x, y), it['text'], font=f, fill=(255, 255, 255, round(255 * e)))
        out = sh.filter(ImageFilter.GaussianBlur(blur))
        out.alpha_composite(txt)
        return out

    def key(t):
        return tuple(min(1.0, max(0.0, round((t - r) / ramp * 6) / 6)) for r in reveal)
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
    a = ap.parse_args()
    proj = os.path.abspath(os.path.expanduser(a.project))
    video = os.path.abspath(os.path.expanduser(a.video)) if a.video else os.path.join(proj, 'out', 'cut.mp4')
    final = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(proj, 'out', 'graphics.mp4')
    items = load(os.path.join(proj, 'popups.json'), [])
    fw, fh, _, _ = probe(video)
    gdir = os.path.join(proj, 'work', 'popups')
    os.makedirs(gdir, exist_ok=True)
    ins, graph, last, previews = [], [], '0:v', []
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
                          shadow=kind != 'jots')
            sc, cy = placement(decor(frame(0)).size, p, video, fw, fh)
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
