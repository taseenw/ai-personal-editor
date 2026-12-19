# Taseen's own style (TW Lightwork) — the default for his videos
Measured 2026-12-18 from his reels (styles/taseen/report.txt): DgoiZ63P0tP (car talk, 47 likes),
De-fTJxOCgf (Ottawa food list, 172 likes: performed on the Ottawa topic), Dex-8ehOoEk (PHP/cybersecurity: "good
balance, I like the speed and cuts, popups could be better").

## Pace (match these)
- Talks ~4.5 words/s after his speed-up (our 1.05x cuts land at 4.48: matches).
- First word within 0.05 s of the start: no dead air at the top.
- Pauses left between words: 90% under 0.10 s, longest ~0.45 s. autocut `--gap 0.3` lands at p90 0.14: fine.
- Talking pieces: ~22 cuts/min, median shot 1.5 s. List videos (Ottawa): 78 cuts/min with photo cutaways.
- Punch-ins: occasional and strong on a punchline (~1.25-1.3), not on every cut. Use autocut `--punch 1` then add
  `"zoom": 1.25` by hand on 1-3 key lines.
- Car/one-take rants: 1 cut is fine; captions carry it (one word at a time: `--words 1`).

## Two text layers
1. Spoken captions (config.json "captions"): condensed bold ALL CAPS (Oswald SemiBold), small (~50 px at 1080),
   white with a soft shadow, no outline, 2-4 words (1 word for rants), centred on the chest around y 0.83, under
   the chin. Not colour-highlighted.
2. Title + asides (notes.json, config "notes"): Instagram-native text look (Montserrat Medium, sentence case,
   soft shadow). A short punchy title over his hair for the first ~2-3 s ("PHP cooked. / Cybersecurity bullish.",
   "past you is ALWAYS stupid", "my OTTAWA picks"): lowercase-ish, caps for one emphasis word. Asides on the chest
   mid-video for his commentary ("this is a hypothesis, btw.", "(because this is an engineering issue)").
   Titles/asides are HIS voice: suggest them, flag them as suggestions, never invent facts in them.

## Pop-ups (his manual ones were flat screenshots in the centre; do them better)
- What he pops: article/news screenshots, Google Maps listing cards, photos of the thing, another creator's frame
  (credited @handle).
- Do: popups.py cards (rounded, shadow, slight tilt, pop-in), timed to the word that names the thing, 1.5-3 s,
  card centre ~0.40, never over the caption band. Text cards for facts/diagrams ("Python -> Rust").
  For list videos: full-screen cutaways (kind "full") on each item, like his Ottawa video.

## Graphics kit he loves (2026-12-18, R.J. video: see PREFERENCES.md for the rules)
profile card (avatar + name + @handle + "what they are" tag) -> list card of his own words as jots, dot bullets,
revealed as he says them -> snips from the creator's own video in cards, credited. All pop in above his eyebrows.
Template: ~/Movies/edits/2026-12-17-rj-maccready/popups.json
