# Orchestrating a batch of edits (main session = orchestrator)

He hands the MAIN session a batch of videos and talks only to it. The main session delegates one worker per video
and relays everything both ways. Workers edit exactly like a solo /edit-video run (same rules, same look).

## Roles
- **Orchestrator (main chat):** briefs workers, watches them, shows him their option sheets and finished videos,
  turns his notes into PREFERENCES.md entries (dated) and worker instructions, commits/pushes the skill. It owns
  PREFERENCES.md and every skill file. It doesn't edit the videos itself.
- **Worker (one per video):** does the edit in its own project, never touches other projects, never edits
  skill files or git, and STOPS at each checkpoint for the orchestrator. It doesn't talk to him directly. If he
  types in its pane, that counts too.

## Launch (herdr panes beside the main chat, so he can watch)
Requires HERDR_ENV=1 in the main session.
1. Make the project dir `~/Movies/edits/<date>-<slug>/` and write `TASK.md` there from `templates/TASK.md`.
   Fill in: input files, his request (verbatim), slug, other running projects to avoid, disk note.
2. Make the pane: `herdr pane split --pane <pane> --direction right|down --cwd ~/Documents/TWLCLAUDE --no-focus`.
   Use the trusted cwd ~/Documents/TWLCLAUDE: a project cwd triggers a "Trust this folder?" prompt that only he can
   answer. Split the main pane right once, then split the worker column down. Read `.result.pane.pane_id`.
3. Start the worker: `herdr agent start <slug> --kind claude --pane <id> -- --permission-mode auto --model opus`.
   Reuse an idle pane instead of opening more: `herdr agent prompt <old> "/clear"`, then
   `herdr agent rename <old> <slug>`. A billing/plan dialog in a worker is HIS decision: ask him. It may
   return agent_not_ready for a few seconds; `herdr agent read <slug>` shows why. If it's a dialog, ask him.
4. Prompt it: `herdr agent prompt <slug> "Read <project>/TASK.md and do it. Start with the /edit-video skill."`
5. Watch: run `herdr agent wait <slug> --until idle --until done --until blocked` in a background Bash, so the main chat is
   notified and doesn't poll. Then read the pane (`herdr agent read`) and the files the worker reports.
   Caveat: a worker shows `idle` while its own background shell (transcription, render) runs, so an idle wake-up
   is often not a checkpoint. Also watch for the checkpoint FILE (`until ls <project>/out/samples/ALL-options-v*.jpg;
   do sleep 30; done` in a background Bash) and the delivered -edited.mp4.

## Checkpoints (the worker stops and waits at each)
At EVERY checkpoint the worker writes its full report to `<project>/out/CHECKPOINT-N.md` (the orchestrator can
only read the last screen of a pane), then stops. Tell workers this in TASK.md.
1. **Cut ready** (only if the cut needed judgement: reordering, dropped takes): post the cut table in the pane.
2. **Graphics options:** ONE labeled contact sheet `out/samples/ALL-options-vN.jpg` (labels 1, 2A, 2B...; each
   option drawn over his real frame at its time, build-ups as small strips). Then stop.
   The orchestrator reads and opens the sheet, asks him which ones he wants, and sends his picks back with
   `herdr agent prompt <slug> "..."`.
3. **Final:** render, check.py frames, deliver to ~/Documents/TWLCLAUDE/<slug>/<slug>-edited.mp4, short report in
   the pane. The orchestrator opens the video for him.
If he's silent at a checkpoint for a long time, the orchestrator decides whether to let the worker go ahead.
Workers never render past checkpoint 2 on their own.

## Showing him things (he's often on his phone or another screen)
- Before showing a sheet, LOOK at it yourself and check it against his ask (e.g. "lower, covering my eyes" but the
  cards stop at the forehead; a quote crop that starts mid-sentence). Say what you'll fix, or send it back first.
- Open every sheet/video under its OWN name: copy to the scratchpad as `<video>-options-vN.jpg` /
  `<video>-final-vN.mp4` and `open -a Preview` each one. Two files with the same name (ALL-options-v1.jpg) open
  as one window, and players cache old files.
- Summarize each sheet as a small table: label, when, what, plus the worker's pick and any accuracy caveat. End
  with the open questions, short. Re-ask still-open questions (one line each) at the end of later replies.
- "Is any ready?" -> a status line per video: done (path) / waiting on him (the exact question) / working.
- When a video is final, also copy it into the batch's finals folder and open the folder when he asks.
- Workers can't hear: pass on their "listen at X s" points (joins inside sentences, sfx levels).

## What he tends to want (learned 2026-12-28..30)
- He iterates after seeing a v1: more graphics, animated ones, a reworked story. So sheets should already offer
  MORE than the minimum (incl. one flat animated option and the one the worker would skip: he often takes it).
- Editors own the story: reorder/trim his takes so the point lands; don't keep his order by default.
- Graphics: real, recent (unless the line is about the past), cite sources, never AI-looking; no sfx ticks.
- Once he likes a format, write it up as a style (styles/news.md, styles/montage.md) so it's used unprompted.

## Relaying his notes
- Each note goes into PREFERENCES.md first (dated), and is then sent to the worker as a short numbered list that
  quotes his words.
- Video-specific choices (which option he picked) go only to the worker.
- Notes that apply to every video in the batch go to every worker.

## Inputs
- Check every input file exists before briefing; he clears Downloads. If one vanished, say so plainly and build
  from what exists (old transcripts/words.json still hold the words for reference).

## Shared resources
- Disk is shared and tight: each worker checks `df -h /System/Volumes/Data` before renders and cleans its own
  intermediates when delivered. At most 3 workers render at once.
- Old renders are deleted only when a video is done entirely (PREFERENCES Delivery): when he signs off, delete
  out/final-v*.mp4 and scratch copies, keep the final + what rebuilds it. Under ~2 GB, list other candidates and
  ask before deleting anything that isn't ours.
- Checkpoint files keep counting up per round (CHECKPOINT-4, -5 ...); watch for the next number.
