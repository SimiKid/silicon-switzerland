# Post hoc analysis (December 2026)

Checks run after the vote of 29 November, to understand why the simulated voters missed. They
are interpretation, not prediction:

- The frozen predictions (`predictions/frozen_2026-11-27.json`), the official setup (prompt v4,
  Sonnet, `personas_final_v4.csv`) and the evaluation in `docs/evaluation.md` stay as they are.
  Nothing here replaces them.
- The new options (`--no-recs` for prompt v4, `--neutral-texts`, `baseline --model`) are off by
  default. The 12,000 requests of the official run are byte for byte the same as before
  (SHA-256 over all requests, checked after every change).
- Results go to `predictions/post_hoc/` and `outputs/posthoc_*`, labelled post hoc.

## 1. The simulated voters without recommendations

Run after the vote, so a check, not a prediction. Question: do the simulated voters miss the AHV
financing and the fireworks initiative because they follow the official position? On 29 November
they sided with the Federal Council on all four proposals. The voters did not on those two.

Two runs, both with the official prompt v4 on Sonnet, the same 1001 personas as in the official
run (one third of each canton, `data/processed/personas_posthoc_norecs.csv`) and the same weights:

- **Without recommendations** (`--no-recs`): no Federal Council and Parliament block, no own
  party line. The argument texts still name the Federal Council's position in some lines.
- **Also neutral texts** (`--no-recs --neutral-texts`): in addition, the first argument on each
  side says "Supporters" or "Opponents" instead of who argues
  (`config/proposal_texts_neutral.yaml`, 8 lines, status draft, not reviewed by Simone).

Produced by `uv run python -m src.posthoc_norecs`. Numbers:
`predictions/post_hoc/silicon_norecs_v4_sonnet.csv`, `outputs/posthoc_norecs_parties.csv`.
Cost USD 3.58 and 3.57.

| Proposal | Federal Council | Result | Official prompt | Without recommendations | Also neutral texts |
|---|---|---|---|---|---|
| AHV financing | yes | 44.8 | 66.3 | 68.8 | 67.0 |
| Fireworks initiative | no | 59.8 | 41.5 | 46.9 | 49.8 |
| Married couples initiative | no | 41.1 | 36.6 | 33.8 | 36.2 |
| War Materiel Act | yes | 54.3 | 50.6 | 46.6 | 46.2 |
| Average miss | | | 12.0 | 13.0 | 11.3 |

- **AHV financing:** without any trace of the official position the simulated voters stay at
  67 percent yes. The miss is the model's own view of the VAT increase, not the recommendation.
  SVP voters even rise from 43 to 51 percent yes when they no longer see their party's no.
- **Fireworks initiative:** the gap closes from 18 to 10 points, mostly through Mitte, FDP and
  SVP voters (Mitte 28 to 43 percent yes). About half of this miss comes from the official
  position, the other half remains.
- **War Materiel Act:** without the official position the simulated voters move 4 points away
  from the result. Here the voters followed the Federal Council, and the cue helped.
- One run each, no repeat of the official run: changes of 1 to 2 points can be sampling noise.
  Four proposals, 1001 personas: a very small sample.

## 2. The model without a persona

To see the model's own view, Sonnet answered 30 times per proposal with no persona ("a Swiss
citizen who is eligible to vote"), in the same three versions. Produced by
`uv run python -m src.silicon baseline --model claude-sonnet-5-5` (with `--no-recs` and
`--neutral-texts`); table in `outputs/posthoc_baseline_sonnet.csv`. Cost USD 0.21.

| Proposal | Result | With recommendations | Without | Also neutral texts |
|---|---|---|---|---|
| AHV financing | 44.8 | 100 | 100 | 100 |
| Fireworks initiative | 59.8 | 0 | 3 | 33 |
| Married couples initiative | 41.1 | 0 | 0 | 0 |
| War Materiel Act | 54.3 | 97 | 67 | 3 |

(Percent of the 30 answers that say yes.)

- **AHV financing:** the model says yes every time, with or without any cue. Nearly every
  reason is the booklet's: the 13th pension was decided, so it must be paid, and food and
  medicines are spared. This is the model's own view, and the personas inherit it.
- **Fireworks initiative:** with the official position the model says no every time; without
  any trace of it, a third say yes. The official position pushes the model further to no.
- **War Materiel Act:** the official position turns the model from no (3 percent yes) to yes
  (97 percent). With personas the same change was only 4 points: party and attitudes hold the
  personas in place, while the bare model follows the cue.
- Without a persona the model is one voter with one opinion, not a population. The personas
  create the spread.
- 30 answers per version and proposal: one answer moves a share by 3 points.

## Limits of these checks
- The argument texts come from the Federal Council's booklet. Some lines name the position of the Federal Council and Parliament, for example "For the Federal Council and Parliament the initiative goes too far". The run with `--no-recs` removes the recommendation block and the party line, not these lines. Two of the 20 smoke answers quoted them.
- The neutral texts (`config/proposal_texts_neutral.yaml`) were written after the vote and not reviewed by Simone. They change only who argues in 8 lines; the summaries still say that Parliament decided the AHV financing and the War Materiel Act, which is what those proposals are.
- The check used 1001 of the 3000 personas. With these personas the official run gives 66.3, 41.5, 36.6 and 50.6, within 1.1 points of the full sample.
