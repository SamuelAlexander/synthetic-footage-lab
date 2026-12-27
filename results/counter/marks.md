# The counter example, bought once: marks written before the purchase

27 December 2026. A single run of the guide's own steps with `--buy`, from a fresh clone (commit 1d1c676 of my private working copy): two person sheets and one take, 5 s at 720p.
It answers two questions: does `scripts/repaint.py --buy` still work after the cleanup, and is the counter prompt any good?

**Price:** $1.00 for the take and $0.01 for each sheet, so $1.02. The script runs with `--limit 1.02`, so it can't go over.
**What ends it:** this run, pass or fail. There is no second take.

## The buy step
- **B1.** The clerk's sheet, the customer's sheet and the take each arrive as a file, with a line in the spend log.
- **B2.** What Runway took from the balance equals what the log says, $1.02 at most.

## The clip

| # | Mark | Judge |
|---|---|---|
| M1 | Exactly two people from the first frame to the last. No other person, hand or foot, also not at an edge, and nobody has an extra or merged limb | me on every frame, and an AI model that sees only the clip; both have to agree |
| M2 | Each looks like their sheet all the way through: gray hair, gray beard and dark blue shirt; long dark brown hair, mustard yellow sweater, olive trousers, white shoes | the same |
| M3 | The parcel stands on the counter within 0.3 s of 2.9 s, and after she lets go it stays where it is | the frames, by eye |
| M4 | The still background moves 3 px or less | `scripts/check_clip.py` |
| M5 | A stock person detector (YOLOX-S) finds each of the two in at least 95% of the frames checked, overlapping the layout's box by half or more. It counts from 0.5 s, because before that little more than her hand is in the picture | `scripts/check_clip.py --boxes` |
| M6 | No readable text, logo or time stamp | me on every frame, and the AI model |

**On the plain layout, before the purchase:** the background moves 0.10 px. YOLOX-S finds the clerk in 120 of 120 frames, but the yellow figure in only 54 of 120. So for this scene the detector isn't ready on plain figures, and M5 is a real question.

If a mark fails, the clip fails. It goes into the guide either way.

## Result, 27 December 2026 (written after the run)

- **B1 passes:** three files, three finished tasks in `spend.tsv`. The sheets took 15 s each and the take 321 s.
- **B2 passes:** the balance went down by 102 credits, $1.02, which is what the log says (`buy.log`).
- **M1 passes:** two people in all 120 frames, nobody else at an edge, no extra limb. Codex (GPT-6.3 Astra), which got all 120 frames as pictures and no hint of what to expect, agrees (`blind-reader.txt`). Gemini was asked first, with the video file: the first try ran into my time limit, the second ended in an error, and neither gave an answer.
- **M2 passes:** hair, beard and clothes match the sheets from start to end. Codex sees no change of person or clothes either.
- **M3 passes:** the parcel stands still from 2.92 s, by eye and by tracking a corner of it (`parcel_time.py`). It doesn't move after that. Codex says about 3.0 s.
- **M4 passes:** 0.37 px at worst (`check.log`).
- **M5 passes:** both people found in 108 of 108 frames from 0.5 s on. Over the whole clip the customer is missed in 3 of 120 frames, all while she comes in at the edge.
- **M6 passes:** nothing readable. The marks on the box are tape.

**All six marks pass on this take, the only one.** Not a mark, but worth knowing: Codex still suspects synthetic footage (85% certain). It names the clerk, who hardly moves, the stiff way the woman carries the box, her blurry shoes, and a room that is too empty. The first and the last are in my layout, so that's my doing.
