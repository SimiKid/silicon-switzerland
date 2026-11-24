# Model handover (22 November 2026)

For whoever continues the modelling work. It explains what the backtest found, why it matters
and which decisions are open. Numbers come from `outputs/backtest_report.md` and
`outputs/silicon_backtest.csv`. Nothing here is decided yet unless it says so.

## Update, 24 November: research round with more data (branch `feat/statmodel-more-data`)

Simone asked whether more data improves the statistical model. 20 candidates were tested under
rules written before each run: SMI, jobless rate, consumer sentiment, Council of States, signature
speed, number of proposals, government camp, time trend, shift by policy field, gradient boosting,
media tone and coverage, and turnout. None improves the forecast of the yes share by the 0.5
points we require, so the official model is unchanged. Two things did come out: media coverage
predicts turnout (error 6.3 to 4.8 points), and turnout shifts initiatives and referendums in
opposite directions. Finer proposal categories (45 second-level fields) came closest with 0.44
points and are reported as a second sensitivity variant: 690 51.3, 691 34.7, 692 48.0, 693 47.8
(`outputs/research/categories_second_level_2026-11-29.csv`). Full write-up with literature, data
and tables: `docs/model_research.md`.

## Update, 23 November: a combined forecast (branch `feat/combined-forecast`)

Next to the two approaches we report a third forecast: the plain average of the official
silicon forecast and the official statistical forecast, 50/50. The weights are fixed in advance;
nine backtest votes are far too few to estimate them. The two approaches are still reported and
compared on their own; the combined forecast does not replace either.

| Nine backtest votes | Silicon | Statistical | Combined |
|---|---|---|---|
| MAE | 5.97 | 5.64 | 5.52 |
| Bias | +0.2 | +2.4 | +1.3 |
| MAE on the 2 clean votes | 7.77 | 3.10 | 5.44 |

The errors of the two approaches correlate 0.74, so they mostly miss together and the average
gains little. Its interval follows the silicon rule (plus or minus 1.96 times the backtest RMSE,
13.3 points). It rests on nine votes that were easier than usual for the statistical model
(MAE 5.6 there against 7.6 on 2018 to 2026), so it is probably too narrow.

`combined_final.csv` also reports the disagreement, the absolute gap between the two forecasts.
It changes no number; a large gap means the combined forecast is less sure. For 29 November the
gap is largest for the AHV VAT proposal (690: 8.8 points), the proposal where FDP and SVP oppose
the Federal Council. Smarter ensembles (learned weights, bias correction per model, weights by
vote type) were considered and not used: nine shared backtest votes cannot support them.

```bash
uv run python -m src.statmodel --predict   # writes outputs/statmodel_final.csv
uv run python -m src.combined              # writes outputs/combined_final.csv
```

## Update, 23 November: improving the statistical model (branch `feat/statmodel-legal-form`)

Ben tried five ways to improve the statistical model, chosen from a literature review
(`reports/Swiss vote forecasting prior work.md`, not in git). None beat the simple model
measurably, so the official model stays the simple one. The only change to the official output
is the interval: it is now computed on the logit scale and reported at 80 and 95 percent.

How each idea was judged: forward validation as before (each vote forecast only from earlier
votes), on 2005 to 2017 (100 votes) and 2018 to 2026 (75 votes). With this many votes, a
difference in mean absolute error (MAE) below about 0.5 points is noise.

| Idea | What it does | MAE 2005-2017 | MAE 2018-2026 | Verdict |
|---|---|---|---|---|
| Simple model (official) | as on main | 8.62 | 7.63 | kept |
| G: legal form freed | weaker penalty on the vote type, own slopes per vote type | 8.64 | 7.68 | no gain, removed |
| B: past-error shift | subtract the mean error of all earlier forecasts | 8.67 | 7.51 | bias -2.3 to -0.8, MAE unchanged, wrong calls up |
| H: coalition flags (with B) | which governing parties oppose the Federal Council | 8.76 | 7.43 | no overall gain; better on the 19 FDP+SVP votes (MAE 9.8 to 8.1) |
| A: associations | economiesuisse and farmers' union recommendations | 8.70 | 7.66 | no gain, not in the code |
| Tuning again | 8 alphas, 4 windows, on the reported forecast | | | same choice (1990, 3000); flat optimum |
| E: logit interval | interval from past errors on the logit scale, 80 and 95 percent | | | adopted: same coverage, clean bounds, the 80 percent interval is easier to read |

Over all 175 votes: simple model MAE 8.20, correct outcome 80 percent; flags plus shift MAE
8.19, correct outcome 77 percent. The shift moves every forecast up about 2 points, which flips
several close optional referendums to the wrong side.

What we learned:

- The model is not limited by its algorithm or its tuning. A poll-free model cannot see the
  campaign, and published poll-free models also miss by about 8 points.
- The variant that matters for the four proposals is the FDP+SVP split. On such votes the simple
  model was too optimistic, and 690 (AHV VAT) has this split. The variant gives 690 at 54.9
  instead of 56.5; it is reported as a sensitivity result.

Commands:

```bash
uv run python -m src.statmodel                             # official: forward validation, outputs/statmodel_*
uv run python -m src.statmodel --predict                   # official forecasts with 80 and 95 percent intervals
uv run python -m src.statmodel --variant flags_shift       # sensitivity variant, outputs/statmodel_variant_flags_shift_*
uv run python -m src.statmodel --predict --variant flags_shift
```

## Update, evening of 22 November: the silicon sample was improved (branch `feat/silicon-realism`)

Findings 1 and 3 below led to a series of changes. Each version was judged on the same nine
backtest votes by a rule written into `docs/decisions.md` before its run. The research behind
the changes is in `docs/silicon_research.md`.

| Version | What changed | National error | Bias | Canton error | Canton corr. | Party-following | Clean votes (2) |
|---|---|---|---|---|---|---|---|
| v1 Haiku (approved) | every persona has a party, every party's recommendation | 6.45 | +1.9 | 11.1 | 0.55 | 96.1% | 5.87 |
| ablation A | v1 without party | 13.1 | +2.2 | 16.1 | 0.56 | 58.9% | 13.7 |
| ablation B | v1 without recommendations | 13.5 | +2.0 | 14.8 | 0.47 | 79.2% | 13.65 |
| v2 Haiku | party tie from Selects (47% close, 38% a little closer with a second party, 15% none), only the own party's recommendation, no turnout question | 10.6 | -6.9 | 13.6 | 0.62 | 90.2% | 12.25 |
| v3 Haiku | v2, reason first, then a probability 0 to 100; canton share = mean probability | 6.15 | +4.0 | 7.7 | 0.65 | 98.8% (70.8% of probability) | 5.65 |
| v4 Haiku | v3 plus real attitudes of a matched Swiss ESS 2023/24 respondent | 7.61 | +5.3 | 9.1 | 0.58 | 98.7% | 6.53 |
| **v4 Sonnet 5.5** | same prompt as v4, larger model | 6.08 | +0.3 | 7.65 | 0.70 | 93.9% | 7.73 |
| **v4 Sonnet, turnout-weighted (official)** | each persona weighted by its ESS chance of voting (age x education) | **5.97** | +0.2 | 7.57 | 0.71 | | 7.77 |
| statistical model | for comparison | 5.64 | | 8.0 | | | 3.10 |

What we learned:

- The approved prompt made personas copy their party (96 percent). Without the party list they
  still follow it 79 percent of the time: the model knows the party lines. Without a party, Haiku
  falls back on its own reading, which leans to No (without any persona: -16.8 points, the same
  answer in almost every call).
- Asking for a probability instead of a yes or no removed that collapse and gave the best canton
  fit with Haiku. Real attitudes only helped once the larger model used them: with Sonnet the
  answers spread out (58 percent between 20 and 80 instead of 91), the bias almost vanished and the
  canton fit is the best of all versions.
- Not solved: on the two clean votes Sonnet-v4 (7.7) is worse than v3 (5.7) and the statistical
  model (3.1). Its errors still correlate 0.75 with the statistical model's: both miss the same
  votes (E-ID 679 too high, population initiative 686 too low, Neutrality 688 too high), where
  voters went against the consensus of the authorities and associations. A prompt with association
  recommendations (v5) was not tried for that reason.
- Five variants were compared on the same nine votes. Each had a rule written before its run, but
  the reported backtest error of the chosen one is still somewhat optimistic.

Official silicon configuration, locked on 22 November: prompt v4, Claude Sonnet 5.5, 3,000
personas (`personas_final_v4.csv`), turnout weighting. Comparison runs on the four proposals:
Haiku-v1 and Haiku-v3. All three runs are done (spend USD 21.63 of the USD 50 cap); predictions
in `outputs/silicon_final_*.csv` from `src/predict_silicon.py`. Interval: prediction plus or minus
1.96 times the RMSE of the backtest errors (15.3 points for the official configuration, a 95
percent interval resting on nine votes). Still open: the script that writes the frozen
prediction file.

## Where things stand (afternoon of 22 November)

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

## Options for more data

Checked on 22 November 2026. "Verified" means checked against the files in `data/raw/`.
"Not verified" means the source is known but was not downloaded or inspected.

### Already downloaded, not used yet (verified)

| Data | Where | Coverage | Filled for 29 November? | Effort | Assessment |
|---|---|---|---|---|---|
| Recommendations of associations: economiesuisse, trade unions (SGB, Travail.Suisse), farmers (SBV), small-business association (SGV), employers (SAV) | Swissvotes columns `p-eco`, `p-sgb`, `p-travs`, `p-sbv`, `p-sgv`, `p-sav` | 66 to 84 percent of votes since 1990 (SAV 51 percent) | Mostly. Some are empty or "no recommendation". | About one hour | Best option. New information from the same source as the party recommendations. |
| Vote counts in the Council of States | Swissvotes `srja`, `srnein`. Already in `data/processed/votes.csv` as `sr_yes`, `sr_no`. | Recent decades | Yes | Minutes | Trivial to add as a feature next to the National Council share. |
| Signature counts and collection speed | Swissvotes `unter_g`, `unter_u`, `sammeltempo`, `sammelfrist` | 78 to 92 percent since 1990 | Signatures for 3 of 4. Collection speed for 1 of 4. | About one hour | Proxy for mobilisation. The gaps for our proposals weaken it. Does not exist for mandatory referendums. |
| Share of parties with a free vote or unknown recommendation | Swissvotes `freigabe-summe`, `unbekannt-summe` | 100 percent | Yes | Minutes | Small signal. |
| Municipality results | BFS result files, `kantone[].gemeinden[]`. 137 vote days since 1981, about 2,100 municipalities per proposal. Only 11 of the files are downloaded. | Since 1981 | It is the target, not a feature | About half a day (download about 126 more files, rebuild the tables) | Many more rows. Lets the model learn urban, rural and language patterns directly. Unlikely to move the national error much. |

### Already downloaded, not usable for prediction (verified)

| Data | Why not |
|---|---|
| Newspaper ad counts and media tone (Swissvotes `inserate-*`, `mediaton-*`, `mediares-*`) | 29 to 37 percent coverage since 1990 and empty for the four proposals. They are compiled after the vote. |
| Campaign budgets (Swissvotes `finanz-*`) | Filled for 23 past votes only. The totals for the four proposals are empty. The links to the federal register are there (`finanz-link-de`), so declared budgets could be read by hand as a descriptive extra, not as a trained feature. |

### Not downloaded (not verified)

| Data | Source | Effort | Assessment |
|---|---|---|---|
| How each party voted in Parliament (final votes per member) | Open data service of the Federal Assembly. The business numbers are in Swissvotes (`gesch_nr`, `curiavista-de`). | About one day | Probably the most valuable new source. Shows how united each party was. A split party follows its recommendation less. |
| Canton data over time | Population by age and citizenship for 2010 to 2025 is in STAT-TAB `px-x-0102010000_101`, the table we already use for 2025. Unemployment (SECO), income and religion (BFS) by canton. | Half a day to a day | The model uses 2025 values for all past votes. Fixing this is cleaner but probably a small gain. |
| VOX post-vote surveys | SWISSUbase. Access was requested and is pending. | Unknown | Would give real party loyalty rates. Useful to judge the silicon sample's 96 percent party-following. Not on the critical path. |
| Other polls (Tamedia, 20 Minuten) | n/a | n/a | Ruled out by the brief, as features and as extra benchmarks. |

### Recommendation

1. Add the association recommendations and the Council of States share. Low effort, available for
   all four proposals, and new information is what the model lacks.
2. If a full day is available: party cohesion in Parliament.
3. Skip before the freeze: municipality results and canton time series.

## Options for the model itself

The brief asks for a regularised linear model first and allows one upgrade (gradient boosting)
as gated stretch work. Simone can relax this. Until she does, ask her for a go.

| Option | What it is | Assessment |
|---|---|---|
| Gradient boosting | Same features, same forward split | The upgrade named in the brief. With 335 votes it may gain little. |
| Multilevel model with canton effects | Each canton gets its own leaning, possibly per policy area | Fits the data structure (26 correlated rows per vote). More work to explain. |
| Similar past votes | Find the most similar earlier proposals by policy area and coalition and predict from their results | Easy to explain and gives a story per proposal. |
| Text similarity of the booklets | Compare the booklet text of a proposal with past booklets | Brings a language model into approach B, which blurs the comparison of the two approaches. |
| Better interval | Quantile regression or an ensemble | The current interval is about 41 points wide. |

Expectation: a new algorithm on the same features will probably gain little. New information is
more likely to help.

Rule for every option, data or model: judge it on the selection period 2005 to 2017 and report
2018 to 2026 once at the end. The more variants are tried on the same test years, the more
optimistic the reported error becomes.

## What must not change

- No poll numbers and no media forecasts in any prompt or feature.
- Freeze on Friday 27 November 2026, 18:00. Later runs go to `predictions/post_hoc/`.
- Ask Simone before any batch above USD 10.
- Every decision goes into `docs/decisions.md` with a one-line reason.
