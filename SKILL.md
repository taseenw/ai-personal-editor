---
name: edit-video
description: "Edit Taseen's short-form videos (TW Lightwork / CS Lightwork: Reels, TikTok, Shorts). Cuts raw talking-head clips with zero dead air (blanks, restarts, 'uh's out), speeds up ~1.05x, and adds confirmed pop-up graphics (profile cards, real clips/screenshots/headlines, jot lists). Also graphics-only on videos he already cut. Use for /edit-video or 'edit these clips', 'cut this video', 'add graphics to this', 'I put a video in ... folder'."
---

# /edit-video

**Read first, every run:** `SK/PREFERENCES.md` (his rules, override everything here), then `SK/styles/taseen.md`
(tech/CS look), `SK/styles/gym.md` (gym videos) or `SK/styles/food.md` (food reviews: own cut rules, see Mode C)
for the kind of video it is.

`SK` = `~/.claude/skills/edit-video` · `PY` = `SK/.venv/bin/python` (3.12: faster-whisper, WhisperX, Pillow,
OpenCV, yt-dlp). Never the system python3. Settings: `SK/config.json`. Projects: `~/Movies/edits/<date>-<slug>/`.

## Batches (several videos at once)
The main chat is the ORCHESTRATOR: one worker per video in herdr panes, notes relayed both ways, option sheets
shown one picture each. Follow `SK/ORCHESTRATE.md`; brief workers from `SK/templates/TASK.md`.

## Hard rules
1. Never modify, move or delete his originals. Deliver to `~/Documents/TWLCLAUDE/<slug>/<slug>-edited.mp4` (`cp -n`),
   even when the clips came from Downloads; if his clips already sit in a TWLCLAUDE folder, deliver there.
2. Cuts: zero dead air and never a clipped word. Measure, don't guess (`pace.py`, frame counts, re-transcribe).
3. Graphics: confirm the plan + preview stills with him BEFORE rendering. Never over his face, never at the
   bottom (his subtitles), >= 8% from the sides.
4. Facts on screen are real and checked (names, handles, articles, tools). No invented examples or stats.
5. Every note he gives goes into PREFERENCES.md (dated) before the re-render.

## Mode A: raw clips -> cut (+ graphics)
1. **Ingest** `PY SK/scripts/ingest.py <project> <clips or folder> --model medium.en --prompt "names, terms"`
   Verbatim transcript (restarts kept so they can be found), word times aligned with WhisperX and shifted by the
   clip's audio offset. Read `transcript.txt`; look at `work/sheets.jpg`.
2. **Cut list** `PY SK/scripts/autocut.py <project>` -> `edl.json`. Cuts every pause > 0.25 s, drops restarts,
   puts each edge where his voice actually starts/stops. Read what it printed (restarts dropped, `check:` lines).
   Then fix by hand what it can't know (in a `work/edits.py` so it re-runs): order of several clips, repeated
   phrases from re-recording, "uh" at an edge, a punch-in (`"zoom": 1.2-1.25`, 0-2 per video).
   Several takes in different rooms: newest complete take only. Post the cut list as a short table.
   Then ALWAYS `PY SK/scripts/tighten.py <project>`: splits out silences hidden inside pieces (Whisper sometimes
   stretches a word over a pause) and trims quiet edges, from the actual audio.
3. **Assemble** `PY SK/scripts/assemble.py <project>` -> `out/cut.mp4` (1080x1920, 30 fps, speed from config).
   It must print matching frame counts.
4. **Check the cut** `PY SK/scripts/captions.py transcribe <project>` (words of the cut, mapped from the source),
   then `PY SK/scripts/pace.py <project>/out/cut.mp4 <project>/words.json`: match his benchmark (0-2 quiet
   stretches > 0.25 s). Re-transcribe the cut with Whisper and diff against words.json if anything is in doubt.
5. Graphics (Mode B steps 2-4) on `out/cut.mp4`, else deliver the cut.

## Mode B: graphics (his already-cut video, or after Mode A)
1. Ingest his file the same way (words with times). No autocut / assemble.
2. **Plan**: few graphics where they earn it, from his own words (PREFERENCES "Kit he loves"). Get real assets:
   avatars + video snips via yt-dlp (`--js-runtimes node` for YouTube), homepages/articles by screenshot at
   phone width (~430 px) with Playwright, crop to the part that matters. Verify any tool he'd recommend.
3. **Preview** write `<project>/popups.json`, run `PY SK/scripts/popups.py <project> [--video <his file>] --preview-motion`
   -> `out/graphics-steps.jpg` (every step of each animation, one row per graphic) + `out/graphics-preview.mp4`
   (only the graphic moments, moving, with sound; ~10 s to make). `open` both, post the plan table, wait for OK.
   (`--preview` = one still per graphic, for a quick look while iterating.)
4. **Render** `PY SK/scripts/popups.py <project> [--video <his file>] --out out/final.mp4`, then
   `PY SK/scripts/check.py <project> out/final.mp4 --at <one time per graphic>` and look at the frames.

popups.json kinds (all have start/end in cut seconds; see the docstring at the top of popups.py):
`profile` (avatar, name, @handle, "what they are" tag) · `card` (image, optional black/orange `label`, `credit`)
· `clip` (snip of a video, cropped, plays in the card) · `list` (style `swap` default, `chips`, bullets; `theme`
`light`) · `text` (title, optional `tag` like TL;DR) · `pill` (one light line) · `jots` (plain text lines; put
them in a bubble next time, plain text was hard to read) · `demo` (dictation demo) · `full` (full-screen cutaway).
`"at": "auto"` (default) places it above his eyebrows from face detection.

## Deliver
Copy `out/final.mp4` to `~/Documents/TWLCLAUDE/<slug>/<slug>-edited.mp4` (one HQ file, no phone copy; overwrite only
our own earlier `-edited` file). Keep old renders in the project as `final-vN.mp4`. Report length, what was cut, what
needs his call. `open` the file/folder when he asks.

## Mode C: food reviews (styles/food.md)
Silence is not dead air here (eating, showing food). Hand cut list `work/food_edit.py` (SAY word pieces snapped to
his voice + SHOW pieces for food shots/bites; copy ~/Movies/edits/2026-12-25-sugar-and-slice/work/food_edit.py),
no autocut/tighten. Hook = food shot + ~0.45 s bite montage with gunshots; punch-ins often; ratings drawn.
`assemble.py`, then `food.py <project> --preview` (ratings.json placement), then `food.py <project>` -> final.mp4.

## Captions / title (only when he asks: he usually adds his own)
`captions.py transcribe` writes `out/captions.srt` (fixes/highlights from `<project>/captions.json`);
`captions.py burn <project> [--video out/final.mp4]` draws them (his style in config.json) plus `notes.json` titles.
His two looks (styles/captions.md): talking videos `--style oneword` on BOTH transcribe and burn (one word at a time)
+ a lowercase header `{"start":0,"end":5.5,"text":"boundaries, ego aside.","style":"header"}` in notes.json.

## Style references
`PY SK/scripts/analyze_ref.py <name> <reel links or files>` -> `SK/styles/<name>/report.txt` (cuts/min, words/s,
pauses) + frame sheets; then write `SK/styles/<name>.md`. Delete the downloaded mp4s afterwards (keep sheets +
report): they are other people's videos.

## Heavier animation (rare)
HyperFrames (`npx --yes hyperframes@0.10.15`, Node 26) + the `hyperframes` skills, only if he asks for more than
popups.py can do. Ideas to borrow: `~/Documents/reel-kit-ref/reel-kit` (Omar Ibrahim, MIT).

## Technical notes
- Renders/transcriptions can take minutes: run them with the Bash tool in the BACKGROUND and wait for the
  completion notification. Never rely on a foreground timeout (it cut off a render mid-way, 2026-12-22).
- check.py seeks to each frame (it used to decode the whole video per frame: ~10 min on a 60 s cut).
- Phone clips' audio starts ~0.2-0.3 s after the video: `common.audio_offset()` shifts transcripts and the
  loudness envelope. Without it every cut lands early (dead air before lines, endings clipped).
- `common.Voice`: per-clip noise floor + speech level -> onset/offset of his voice (follows a word's fade),
  `valley()` = where to cut when a word runs into a dropped restart/"uh" (the latest quiet point, keeps soft
  endings like the "r" in OpenWhispr). Piece fades are 10 ms.
- assemble.py speeds up each piece itself and joins with the concat FILTER (the concat demuxer dropped ~30% of
  frames with pieces from two clips). It flags any frame-count mismatch.
- Homebrew ffmpeg has no subtitles/drawtext filters: all text is drawn with Pillow (fonts in `SK/fonts`, OFL).
- Phone clips are often stored rotated: `common.probe()` handles it.
- Disk is tight (~6 GB free on 2026-12-18): check `df -h /System/Volumes/Data` before big renders;
  `npm cache clean --force` is a safe win.
