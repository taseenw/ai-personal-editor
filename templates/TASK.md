# Task: edit Taseen's video "<slug>" (worker for the orchestrator)

You are one worker in a batch. The main chat (the orchestrator) talks to Taseen and relays his notes into this pane.
Edit exactly as a solo /edit-video run would.

SKILL: ~/.claude/skills/edit-video (SK). Invoke /edit-video, then read SK/PREFERENCES.md (his rules override
everything), SK/ORCHESTRATE.md (your checkpoints), and the style file for this kind of video (styles/taseen.md,
gym.md, food.md, captions.md). Python: SK/.venv/bin/python.

INPUT (never modify, move or delete): <absolute paths of his clips>
PROJECT: ~/Movies/edits/<date>-<slug>/
DELIVER: ~/Documents/TWLCLAUDE/<slug>/<slug>-edited.mp4 (cp -n; overwrite only our own earlier -edited file)

HIS REQUEST (verbatim): "<his words>"
<orchestrator's notes: what kind of video, mode A/B, captions default, anything known>

EDITOR, NOT TRANSCRIBER: own the story. Read every take, reorder/trim so his point lands hardest (strong hook,
clean ending), his footage only. Graphics: real, recent unless the line is about the past, sources cited on data
cards, nothing AI-looking. Offer more options than the minimum (incl. a flat animated one), mark your pick.
You can't hear audio: list the joins/sfx he should listen to.

CHECKPOINTS (write the full report to out/CHECKPOINT-N.md, then stop and wait; see ORCHESTRATE.md):
1. Cut ready (only if you reordered or dropped takes): post the cut table and stop.
2. Graphics options: ONE labeled contact sheet out/samples/ALL-options-v1.jpg (labels 1, 2A, 2B...; drawn over
   his real frames). Post the label list with one line each, then stop. Don't render the final before his picks.
3. Final: render (background, wait), check.py frames, deliver, short report (length, graphics with times and
   source URLs, anything unverified, skill bugs/notes).

RULES: other workers' projects are off limits: <other projects>. Disk is shared and tight: check
`df -h /System/Volumes/Data` before renders; delete your own intermediates after delivery. No git, no edits to
PREFERENCES.md or other skill files (report notes instead). Delete downloaded third-party videos after snipping.
