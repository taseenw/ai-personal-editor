# His caption / header styles (from his posted reels, 2026-12-26: Reese's DhZW1FBh_I_ + the food reels)

He usually adds these himself. Burn them only when he asks ("do the captions", "add a header ...").
Which one: he will usually say. If not, go by the kind of video:

| Kind of video                         | Captions                         | Header (top text)                  |
|---------------------------------------|----------------------------------|------------------------------------|
| Talking / opinion / snack review (solo, car selfie: Take to the Chin, Reese's) | ONE WORD AT A TIME: `--style oneword` | lowercase line with a full stop, ~first 5 s: `"style": "header"` |
| Food reviews (restaurant, friends, styles/food.md) | his food-reel captions (what the 3 food samples show); he adds them himself, don't burn | restaurant name + address: he adds it |
| Tech / CS (styles/taseen.md)          | config "captions" default (Oswald caps, 3 words) | title over the head (notes.json default) |

Videos can mix kinds (a snack review is food AND a talking video): ask if unsure, else follow the closest row.

## One word at a time (`captions.py transcribe/burn <project> --style oneword`)
- One word on screen at a time, ALL CAPS, punctuation kept ("SNACK.", "JELLY,", "7,").
- Arial Black (closest system match), white, hard dark drop shadow (offset ~3,4 px, barely blurred), ~60 px.
- Centred, ~81% down the frame (below the chin, above the app UI). Not moved for the face.
- A word stays until the next word starts; nothing shown in silence/bites.

## Header (`notes.json`: `{"start": 0, "end": 5.5, "text": "boundaries, ego aside.", "style": "header"}`)
- all lowercase, ends with a full stop, short ("another reeces venture.", "boundaries, ego aside.").
- Inter SemiBold ~66 px white, faint shadow, centred at ~22% height (above the head). On screen ~first 5.5 s.

## Rating numbers (food / snack reviews): Avenir Next Medium, plain white, faint shadow (food.py).
