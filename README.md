# ai-personal-editor

> **Inspired by [reel-kit](https://github.com/omaribrahim6/reel-kit) by Omar Ibrahim**
> ([@omaribrahim6](https://github.com/omaribrahim6) on GitHub · [@ibronkey](https://x.com/ibronkey) on X ·
> [omaribrahim.me](https://omaribrahim.me)). This project started as an attempt to set up reel-kit, and many
> of its core ideas come from it. Go check it out and give it a ⭐ (full credits below).

A Claude Code skill that edits short-form talking-head videos (Reels / TikTok / Shorts) the way
[TW Lightwork](https://www.instagram.com/tw.lightwork/) (@tw.lightwork) cuts them: **zero dead air**, restarts gone, pacing tweaked to my editing, and a few
pop-up graphics that are confirmed before anything renders. Runs fully local and free (ffmpeg, Whisper,
Pillow, OpenCV). No editor, no paid APIs.

Raw clips in → `<name>-edited.mp4` out, next to your originals.

**Clone it and make it yours.** Everything that makes it edit like *me* lives in plain text files you can rewrite:
`PREFERENCES.md` (your rules: a template with examples, fill it in or let Claude fill it from your feedback),
`config.json` (speed, caption looks), and `styles/*.md` (notes on a look: mine are left in as worked examples of
tech talking-heads, gym clips, food reviews and caption styles). Tweak the scripts too: it's your editor now.

## What it does

**Cutting (every video)**
- Word-for-word transcript (restarts kept on purpose so they can be found) with word edges aligned by WhisperX.
- Cuts every pause > 0.25 s and drops restarts ("it was a Python- it was a Python library" → the second one).
- Puts each cut exactly where the voice starts and stops, measured against each clip's own noise floor and
  speech level, not a fixed gap. When a kept word runs straight into a dropped restart or an "uh", it cuts at the
  latest quiet point so soft endings survive.
- Corrects for phone clips whose audio track starts ~0.25 s after the video (otherwise every cut lands early).
- A final pass (`tighten.py`) re-checks every piece against the actual audio, so silence Whisper hid inside a
  word is still cut, and deliberate repetition ("gaps. Gaps where you...") is kept, never treated as a restart.
- Checks itself: frame counts after assembling, a pause report (`pace.py`) against a benchmark taken from a
  hand-edited cut, and a re-transcription diff to catch clipped words.

**Graphics (when the video calls for it)**
- Pop-ups drawn with Pillow and timed to the words: profile cards (real avatar, name, @handle, "what they are"
  tag), screenshots and homepages, clips cut from a creator's own video, real article headlines, lists that
  swap one point at a time, step timelines that light up, iOS-style notification stacks, a growing
  "N agents · N repos" card, Claude Code-style "✻ Thinking… (5s)" lines, swapping result bubbles, TL;DR cards.
- Face-aware: cards sit above the eyebrows (OpenCV YuNet face detection), never over the face, never in the
  bottom subtitle zone, with side margins for phone UI.
- Preview before rendering (`popups.py --preview-motion`): a sheet with every step of each animation plus a
  short clip of just the graphic moments; render only after the creator approves.

**Learning a style**
- `analyze_ref.py` downloads reference reels and measures cuts/min, words/s, pauses and dead air, plus frame
  sheets, so a creator's own pace can be matched.
- `PREFERENCES.md` is where every note the creator gives is saved, so the next edit starts from it.

**Food reviews (Mode C)**
- A different cut: silence while eating or showing the food is content, not dead air. Hand-built cut list of
  "say" pieces (lines, edges snapped to the voice) and "show" pieces (food shots, bites).
- Bite montage up top with a gunshot on every cut, a gunshot on every bite through the video (on the frame the
  food hits the mouth), punch-ins, and ratings drawn as plain white numbers beside whoever gives them (`food.py`).

**Captions (when asked)**
- Named looks in `config.json`: e.g. one word at a time (`captions.py ... --style oneword`) and a lowercase header.

## Make it yours
1. Clone (below), run `setup.sh`.
2. Open `PREFERENCES.md`: replace the example bullets with your own rules, or leave it and give Claude notes as you
   go: every note gets saved there, dated, and is read before the next edit.
3. Teach it your look: `scripts/analyze_ref.py mystyle <links to your reels>` measures your pacing and makes frame
   sheets; ask Claude to write `styles/mystyle.md` from them.
4. Sound effects: put your own in `assets/sfx/` (e.g. `gunshot.wav`); without one, `sfx.py` synthesizes a stand-in.

## Setup (macOS)

```sh
brew install ffmpeg python@3.12 node
git clone https://github.com/taseenw/ai-personal-editor ~/.claude/skills/edit-video
sh ~/.claude/skills/edit-video/setup.sh      # Python env, fonts, face model -> "edit-video: READY"
```
Then in Claude Code: "edit the clips in ~/Downloads/my-video". `SKILL.md` is the playbook Claude follows.

## Layout
```
SKILL.md          the workflow (Mode A: raw clips -> cut + graphics, Mode B: graphics on a finished cut, Mode C: food)
PREFERENCES.md    your rules, read first every run (template with examples: replace with your own)
config.json       speed, caption + title style
scripts/          ingest, autocut, tighten, assemble, pace, popups, captions, food, sfx, check, analyze_ref, face, common
styles/           notes on a creator's looks (tech, gym, food, captions): examples, write your own
assets/sfx/       your sound effects (not included: bring your own)
setup.sh          one-time install
```

## Credits

This started as an attempt to set up **Omar Ibrahim**'s [reel-kit](https://github.com/omaribrahim6/reel-kit)
([@omaribrahim6](https://github.com/omaribrahim6), [@ibronkey](https://x.com/ibronkey) on X) and grew into its own thing. Huge thanks to Omar: reel-kit
showed what an agent-driven editing pipeline can be, and a lot of the ideas here come straight from reading it:
- WhisperX forced alignment for tight word edges (`tools/transcribe.py`)
- cutting on word edges with a pause threshold, and punch-in zooms (`tools/auto_keep.py`, `tools/cut.py`)
- studying a reference reel through stamped frame sheets before copying a style (`tools/ref_frames.py`,
  "Adding a new format from a reference reel")
- pop-ups and cards keyed to word timestamps, closing gaps so the face doesn't flash
- a running notes file of creator feedback that overrides defaults (`NOTES.md` → `PREFERENCES.md` here)
- the font set (Inter, Montserrat, Oswald)

No reel-kit code is copied: this repo is a separate Python/Pillow implementation, not a fork. If you want
HyperFrames-based layouts (whiteboard, splitcard, cutout, editorial), use reel-kit.

Thanks also to **Marc** ([@tenfoldmarc](https://github.com/tenfoldmarc)), whose
[video-edit-skill](https://github.com/tenfoldmarc/video-edit-skill) showed the "skill + scripts" shape,
picking the best take per line, and checking cuts frame by frame.

Built on [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [WhisperX](https://github.com/m-bain/whisperX),
[FFmpeg](https://ffmpeg.org), [Pillow](https://python-pillow.org), [OpenCV](https://opencv.org) (YuNet face
detector, Apache-2.0), [yt-dlp](https://github.com/yt-dlp/yt-dlp), and Google Fonts (SIL OFL).

## License
MIT. See `LICENSE`. Fonts and the face model are downloaded by `setup.sh` under their own licenses.
