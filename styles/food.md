# Food reviews (his style, from 3 of his reels, 2026-12-25: De2jARHBxh2 Skinny George's, DgD39BouclF Great
# Canadian Poutinerie, DcAJxcJu1Ce Chainsmoker BBQ; numbers in styles/food/report.txt)

The big difference from talking videos: silence is NOT dead air. Eating, showing the food, a cheese pull, a
reaction face are content. Cut the dead air between lines, but keep (short) visual moments.

## Structure
1. HOOK (~4 s): one food overview shot (~1 s), then a fast montage of bites, ~0.45 s each (7-8 shots, his and his
   friends' biggest bites, cheese pulls). A gunshot on every montage cut; the montage's own audio ducked under
   them. `food.py` does the gunshots (synthesized, `sfx.py`) from pieces marked `"hook": true`.
2. INTRO: storefront + him saying the spot's name ("yo <spot>"), a quick inside / haul shot. HE adds the restaurant
   name + address text himself: leave space, don't draw it.
3. PER ITEM: food shot (box opening / close-up) -> him naming it -> the bite (punch-in) -> review lines -> rating.
   EVERY BITE gets a gunshot on the frame the food hits the mouth (`"bite": <source t>` on the piece), and the bite
   piece SHOWS the bite: start ~0.2 s before contact, run through the pull-away (~1-1.5 s). Never only the reach.
   Find contact frame by frame (6 fps strips). Use the bites the footage has (his, the friend's, both together).
   Friends' opinions + banter kept when it's funny ("or is this because I'm really hungry?").
4. WRAP: comparison / verdict, final rating, "we'd go back" + any disagreement about it (keep the back-and-forth that
   matters to the verdict). He adds his own "like and follow for ..." text.

## Pacing (his reels)
- 82-178 s long; ~50 cuts/min, median shot 0.87 s; 3.2 words/s; gaps between words tight like his other videos
  (p50 0.02 s) but quiet visual beats up to ~4-5 s are kept (a bite + chew + reaction).
- Lots of punch-ins (1.2-1.3) on review lines and bites to keep it refreshing; alternate zoom / no zoom.
- Don't keep every line: drop rambling and repeats ("it's extremely loaded, it's extremely loaded" -> once), keep
  the insight (texture, sauce, bun, value, comparison) and the numbers.

## Ratings (the one graphic he wants drawn)
- Plain white number ("8.3", "7.92", "7.5 (generous)"), soft dark shadow, no box, no animation, ~1-1.5 s.
- Placed beside the head of whoever gives it, toward the middle of the frame (or above the head). Size varies,
  roughly a sixth of the frame width. Font: Avenir Next Medium (matched on his Reese's "7.6", 2026-12-26;
  Montserrat looked "a bit off").
- `ratings.json` + `food.py --preview` to check placement, then `food.py` renders.

## Not drawn by us (unless he asks)
Captions, restaurant name/address title, "like and follow" outro text.

## Sound
Gunshot = SK/assets/sfx/gunshot.wav (Mixkit "Game gun shot", real sample; gitignored, see its README). The first
synthesized one "wasn't the best". If he sends his own sound, use that.

## How it was built (Sugar and Slice, 2026-12-25)
Hand cut list in `<project>/work/food_edit.py`: SAY pieces (word ranges, edges snapped to his voice with Voice,
pauses > 0.3 s inside a line split out) and SHOW pieces (fixed times for food shots / bites, kept silent or not).
No autocut/tighten (they drop non-speech). Then assemble.py, then food.py.
Another good short example (a solo snack review): ~/Movies/edits/2026-12-25-reeses-review (bite + cup-to-lens
reveal kept, reaction punch-in, rating line at the end).
