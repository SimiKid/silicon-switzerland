# Model handover (22 November 2026)

For whoever continues the modelling work. It explains what the backtest found, why it matters
and which decisions are open. Numbers come from `outputs/backtest_report.md` and
`outputs/silicon_backtest.csv`. Nothing here is decided yet unless it says so.

## Where things stand

- Both approaches are backtested on the same nine past proposals (2025 and 2026).
- Mean absolute error of the national yes share: silicon sample 6.5 points, statistical model
  5.6 points. Both called all nine outcomes correctly.
- Only two of the nine proposals are after the persona model's knowledge cutoff (June 2026).
  On those two: silicon 5.9, statistical model 3.1. Two proposals cannot rank anything.
- Spend so far: USD 0.34 of the USD 50 cap.

To reproduce the scoring without any API call:

```bash
uv run python -m src.backtest_silicon --run backtest --personas data/processed/personas_backtest.csv
uv run python -m src.statmodel
```

## Finding 1: the personas vote with their party

**What we saw.** In 96.1 percent of 8,409 answers where the persona's party had a yes or no
recommendation, the persona voted with that recommendation. Within a party the yes share is
close to 0 or 100 percent. Example, vote 677: SVP personas 0 percent yes, SP personas 100
percent yes.

**Why it matters.** The prompt gives each persona a party and lists the party recommendations.
The model then mostly matches the two. The silicon prediction is therefore close to
"sum of the strengths of the parties that recommend yes", which is one of our baselines. Real
party supporters deviate much more often. The research question asks whether simulated voters
add something. With this prompt they add little beyond the recommendations.

**It also explains two misses.** Sustainability Initiative (686): only the SVP recommended yes,
so the personas gave 32.9 percent, the real result was 45.2. Citizen Service Initiative (680):
personas gave 27.5, the real result was 15.9.

### Options

| Option | What it means | For | Against |
|---|---|---|---|
| A. Keep the prompt | The approved prompt stays the official configuration. The finding becomes a result we present. | Nothing is tuned after seeing results. Simple to defend. | The silicon prediction stays close to a baseline. |
| B. Run the two planned ablations first, then decide | Same personas on the nine backtest votes, once without party in the persona, once without the recommendations in the prompt. About USD 0.70 and one hour. | Shows whether the model has any signal beyond party cues. This is the stretch work from the brief. | Costs time before the freeze. |
| C. Change the prompt | For example describe the party as a loose leaning, or drop the party recommendations. | Might reduce the party-following. | Tuning on nine votes, seven of them contaminated. Any wording we add carries our own assumptions about voters. |

Recommendation from the backtest work: B as a diagnostic, then A for the official run unless the
ablations show something clearly broken. Rule from the brief that still holds: the official
prediction is never chosen after seeing ablation results on the four proposals.

Commands for option B (paid, about USD 0.35 each):

```bash
uv run python -m src.silicon run --run backtest_noparty --no-party --anr 677 678 679 680 681 686 687 688 689 --personas data/processed/personas_backtest.csv --mode batch
uv run python -m src.silicon run --run backtest_norecs --no-recs --anr 677 678 679 680 681 686 687 688 689 --personas data/processed/personas_backtest.csv --mode batch
uv run python -m src.backtest_silicon --run backtest_noparty --personas data/processed/personas_backtest.csv --out outputs/silicon_backtest_noparty.csv
uv run python -m src.backtest_silicon --run backtest_norecs --personas data/processed/personas_backtest.csv --out outputs/silicon_backtest_norecs.csv
```

## Finding 2: the bootstrap interval is too narrow

**What we saw.** The 95 percent bootstrap interval contains the actual result in 1 of 9 votes.
Its half-width is 3.1 points. The typical error is 6.5 points.

**Why.** The bootstrap resamples personas. It measures how much the answer would change with a
different sample of personas. It does not measure whether the model is wrong about voters, and
that is the larger error.

### Options

| Option | What it means |
|---|---|
| A. Report it as is | Label it "sampling noise only". Honest, but readers will read it as a prediction interval. |
| B. Add an error-based interval | Next to the bootstrap, report the prediction plus and minus the backtest errors, as the statistical model does. With nine votes this is rough. |
| C. Report only the error-based interval | Simplest for the dashboard. Loses the brief's requirement to bootstrap over personas. |

Recommendation: B. The brief asks for the bootstrap, and the dashboard should not show an
interval that is known to be too narrow without a second one next to it.

## Finding 3: no turnout signal

**What we saw.** 8,960 of 9,000 personas said they take part in the vote. Real turnout is around
45 to 50 percent.

**Consequence.** The sensitivity check "every persona votes" differs from the main number by at
most 0.3 points. It carries no information. Report it in one line and move on. Modelling turnout
would need a different prompt or external turnout data and is out of scope.

## Finding 4: the statistical model is only slightly better than its baselines

**What we saw.** Forward validation on 75 proposals from 2018 to 2026: model 7.6 points mean
absolute error, legal-form mean 8.8, yes-camp strength 8.2. The 95 percent interval is about 41
points wide. The model predicts 2.3 points too low on average.

**Ideas, none tried yet.**

- Gradient boosting on the same features and the same forward split. This is the one upgrade the
  brief allows. The official model is the one with the lower forward validation error, and the
  choice with both errors goes into `docs/decisions.md` before the freeze.
- The share of yes votes in the Council of States is in the data (`sr_yes`, `sr_no`) but not
  used as a feature.
- Recommendations of associations (economiesuisse, trade unions, farmers) are in Swissvotes
  (`p-eco`, `p-sgb`, `p-sbv`) but not in `votes.csv` yet.
- Canton demographics are those of 2025 for all past votes.

Whatever is tried: keep the forward split, select on 2005 to 2017 and report 2018 to 2026 once.
Otherwise the reported error is optimistic.

## Finding 5: what the model remembers

Asked without persona for the nine results, the model gave a number only for vote 677 (29.7
against 30.2) and said "not known" for the other eight. This does not prove the other eight
left no trace. Keep the labels contaminated, possibly contaminated and clean as they are.

## What must not change

- No poll numbers and no media forecasts in any prompt or feature.
- Freeze on Friday 27 November 2026, 18:00. Later runs go to `predictions/post_hoc/`.
- Ask Simone before any batch above USD 10.
- Every decision goes into `docs/decisions.md` with a one-line reason.
