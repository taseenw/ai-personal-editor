# Editing preferences (TEMPLATE: replace with your own)

This file is the creator's rulebook. Claude reads it before every edit and it **overrides SKILL.md defaults**.
Every time you give a note ("that cut was too tight", "never put graphics there"), Claude appends it here with the
date, so the next edit starts from everything you've taught it. Numbers (speed, caption size) also go in
config.json.

The bullets below are EXAMPLES of the kind of thing that goes in each section. Delete them and write your own, or
just start editing and let Claude fill this in from your feedback.

## Scope
<!-- Which rules apply to which kinds of video. -->
- e.g. Cutting rules apply to every video. Graphics only on tech/explainer videos; vlogs get none.
- e.g. Food reviews are their own category (styles/food.md): silence while eating is content, not dead air.

## Cutting (all videos)
<!-- How tight, what to remove, what to keep. -->
- e.g. Zero dead air: every cut starts when I start talking and ends when I stop. Drop restarts, keep the 2nd take.
- e.g. Deliberate repetition is content ("gaps. Gaps where you...") - don't treat it as a restart.
- e.g. BENCHMARK: my own hand cut, word gaps p50 0.02 / p90 0.08 s (measure yours with `scripts/pace.py`).
- e.g. Speed ~1.05x. One or two punch-ins (1.2x) on punchlines, not every cut.
- e.g. Several takes in different rooms: newest complete take only.

## Captions and title
<!-- Burned in or not, and what they look like (see styles/captions.md for named looks). -->
- e.g. DEFAULT: none burned in, I add my own. Still write out/captions.srt.
- e.g. When asked: one word at a time (`--style oneword`) + a lowercase header at the top for the first ~5 s.

## Graphics
<!-- What kinds of pop-ups you like, where they go, what to avoid. Always previewed before rendering. -->
- e.g. Few graphics, only where they earn it, from my own words. Never over my face or in the subtitle zone.
- e.g. Kit I like: profile card for a person/tool I mention, real screenshot or headline, a TL;DR card at the end.
- e.g. Avoid: plain text with no background (hard to read), rows of pills for numbers.

## Delivery
- e.g. One HQ file next to the originals as `<name>-edited.mp4`. Never touch the originals.

## Style references
- e.g. My reels to match: <links>. Run `scripts/analyze_ref.py <name> <links>` and save notes in styles/<name>.md.

## Cost
- e.g. Free/local tools only, ask before anything paid.
