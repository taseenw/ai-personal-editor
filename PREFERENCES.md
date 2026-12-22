# Taseen's editing preferences

Read this before every edit. It overrides SKILL.md defaults. Append every new note he gives (with the date), and
change config.json too when the note is a number. Rewritten clean on 2026-12-18; later notes go at the end of
their section.

## Scope
- CUTTING rules apply to EVERY video (tech, gym, just yapping, anything).
- GRAPHICS conventions below were learned on tech / CS / academic videos. Other kinds (gym, yapping...) may need
  few or no graphics: don't force the tech kit, propose what fits or none. Not strict, since graphics are always
  confirmed with him before rendering.
- Gym / fitness videos: see styles/gym.md. Brief one-takes, no graphics; only small text asides/footnotes
  (black on the wall, white on his shirt). Clean them up if asked, nothing more.

## Cutting (all videos)
- No downtime, no empty noise, no gaps. Every cut starts as he starts talking and ends as he stops. Out go blanks,
  sighs, "uh"s at cut edges, and restarts ("like, that is- like, that is an example": keep only the second
  attempt; also restarts that begin differently, "I'm telling you, the tiny bit of / I'm telling you even...").
- Otherwise don't cut content. When unsure, only cut blanks.
- Deliberate repetition is content, not a restart: "there's gonna be gaps. Gaps where you can doom scroll, gaps
  where you're waiting", "on top of that, that adds". A restart breaks off mid-phrase; repetition follows a
  finished phrase (punctuation). find_restarts() knows this since 2026-12-22.
- Never clip a word. (His "words cut off" + "half a second of nothing" notes were both caused by the phone-clip
  audio offset bug, fixed 2026-12-18: see SKILL.md technical notes.)
- BENCHMARK = his own manual cut (rustredevelop/v1.mov): word gaps p50 0.02 / p90 0.08 / max 0.36 s, at most ~2
  quiet stretches > 0.25 s in ~45 s, speech from frame 1. After every cut run `pace.py` and match or beat it.
- ★ GOLD STANDARD (2026-12-18): the OpenWhispr cut ("absolutely amazing, perfect cut work"). Reproduce exactly:
  verbatim ingest with the audio-offset fix, autocut defaults (gap 0.25 s, lead 0.02, tail 0.01, edges at the
  measured voice onset/offset incl. the word's fade, cut in the dip when a word runs into a dropped restart/"uh"),
  restarts dropped, assemble with per-piece speed + concat filter, then pace.py = word gaps p90 0.076, 0 quiet
  stretches > 0.25 s. Project: ~/Movies/edits/2026-12-18-openwhispr (edl.json + work/edits.py). Don't loosen it.
- Speed ~1.05x (config "speed"); it varies per video. Sometimes he sends videos already cut + sped up: then the
  job is only graphics.
- Zoom: occasional punch-in (~1.2-1.25) on a punchline or two, not on every cut.
- Several takes of the same video in different rooms: newest complete take only, don't mix rooms.
- A second clip that continues a thought: place it where it fits the script (e.g. right after the line it builds on).

## Captions and title
- DEFAULT: none burned in. He adds subtitles and the title himself. Still write out/captions.srt.
- If he asks for them: match his reels (styles/taseen.md): small condensed ALL CAPS (Oswald) on the chest, a
  bold clean white title over his head (Montserrat Bold, flips to black on bright backgrounds), timed exactly on
  the words, never covering his face.

## Graphics (tech / CS / academic videos)
- Cuts and graphics are the main job. With no instructions, produce something good; often he says what he wants.
- CONFIRM BEFORE RENDERING: plan table (when / what) + `popups.py --preview-motion` (graphics-steps.jpg = every
  step of each animation, one row per graphic + graphics-preview.mp4 = just the graphic moments, moving, with
  sound), wait for his OK. He wants to SEE each step of animated graphics, not one still (2026-12-22).
  He loves this step. Cuts can render without asking.
- Placement: never over his face (popups "auto" = above his eyebrows), >= 8% from the screen sides, never at the
  bottom (his subtitles go there).
- Few, not many: ~1 per 10 s where it earns it. Asides he was "just yapping" about get at most a one-liner.
- Timing: in on the word that triggers it, out slightly early; don't linger. A card never sits empty: a list
  starts with its first item, not a second early with only the title (2026-12-22).
- Animation "slightly less AI": small quick pop (95% -> 100%, 0.14 s), no tilt, soft shadow (popups.py default).
- Don't repeat one look video to video: vary between dark cards and light ones (white pill / white card / black
  tags). R.J. + Rust videos were dark + orange; OpenWhispr was light.
- Plain-text jots (no card) were UNCLEAR over his hair/wall (OpenWhispr ending, 2026-12-18), and the fix of
  stacked dark pill bubbles behind each line he did NOT like either ("we gotta find something nicer", 2026-12-22).
  For a few short points, offer real designs instead (style options he was shown 2026-12-22, in
  ~/Movies/edits/2026-12-22-focus/out/style-options: A iOS-style notifications, B timeline with the gaps
  highlighted, C big type swap, D clean light card with divider rows).
  HIS PICKS (2026-12-22, corrected after I swapped them): steps in order ("implement, debug, test, handle
  issues") -> B timeline as a path ("timeline" kind, "mode": "steps": each step lights up orange + labelled as he
  says it). A list of distractions/things that interrupt -> A notifications ("notify" kind, "stack": true: one
  iOS-style banner per item stacking in, header "Gap"). One "✻ Thinking… (Ns)" status line is enough: he did NOT
    want the stacked Thinking/Cogitating/Pondering lines. Many agents / many things at once -> HIS PICK "A" rows:
  "agentrows" kind, a dark card "N agents · N repos" growing one row per mention; each row = Claude spinner /
  Codex dot, repo name, task beside it in grey, agent + ticking counter, thin progress bar. Rows must read as
  UNRELATED projects: use his real repos where they fit (tw-lightwork, 4ummah-landing) + realistic made-up ones
  (monorepo/server "fix auth middleware", data-pipeline "backfill events"). One line per row so it stays big.
  Rejected: the abstract tile grid ("agents", ugly) and small terminal windows ("sessions"). A run of short results -> ONE green ✓ bubble
  at a time, each replacing the last on its word ("pills" kind, "mode": "swap": ✓ Finished product -> ✓ Tests
  green -> ✓ Fast). (2026-12-22)
- He said "add a couple graphics" after the first plan of 4 on a 63 s video: ~6 is fine when each earns it.
- When he doesn't like a look: mock 3-4 genuinely different options on a plain backdrop first (not his frame),
  show the mid + final state of each, let him pick.
- No made-up examples in graphics ("no need to add example"). Keep text short, in his words.
- Kit he loves:
  - Person he names -> profile card: real profile photo (YouTube avatar via yt-dlp), name, @handle, and a short
    tag of WHAT THEY ARE ("Dev influencer"), never the platform name. Tag on the handle line, not over the name.
  - Their work -> a real snip from their own video/post that shows exactly it (find it; YouTube via yt-dlp
    `--js-runtimes node`). Credit @handle once: if their profile card already showed them, no @ again.
  - A product/tool -> its real homepage hero (screenshot at phone width ~430 px) + short black tag ("Paid", "Free").
  - News he references ("new language", "they're saying X") -> the real article headline, phone-width screenshot
    cropped to the headline. No article -> a small brief joke bubble ("typical propaganda"), never at the bottom.
  - Things he lists -> jots of what HE says, one per point, few words, his wording ("Popular library / tool",
    "Rewrite to enhance"). Default look "swap": title stays, one big bubble replaced as he says each point.
    Dot bullets, never numbered.
  - After a list/explanation: a short TL;DR card naming the takeaway ("Find an active pain point. Solve it.").
  - Alternatives/recommendations: verify they're real + feasible first (GitHub active, license, actually free,
    platforms, setup catches like "needs a free Groq key"); drop ones that contradict his point (paid apps).
    A short note like "OpenWhispr's just the one I use. A few others:" frames it.
- Liked references: @arjay_the_dev and Omar Ibrahim reels for graphics, but NOT their half/half split layout.

## Delivery
- One high-quality file, no phone copies. It goes in ~/Documents/TWLCLAUDE/<slug>/<slug>-edited.mp4 with the
  other finished videos (openwhispr/, rustredevelop/, focus/...), EVEN WHEN the source clips came from Downloads
  (2026-12-22). If his clips are already in a TWLCLAUDE/<folder>/, deliver into that folder. Never overwrite or
  move his originals (cp -n). Working files and old versions stay in ~/Movies/edits/<project>/.
- Long renders: run them in the background and WAIT for them to finish (completion notification). Don't run them
  in the foreground on a timeout (2026-12-22).
- When he asks, `open` the video or its folder for him.

## Style references
- He may send reels (his or others') to match: analyze_ref.py into styles/<name>/, write styles/<name>.md.

## Cost
- Keep it local and cheap: local tools, no paid APIs unless he asks.
