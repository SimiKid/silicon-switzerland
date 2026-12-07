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

## 3. Which voters the simulated sample missed

The official run (3000 personas, official weights) against the LeeWas post-vote survey of
20 Minuten and Tamedia (`data/raw/leewas/real_swiss_voting_data.csv`, see
`docs/data_sources.md`). Produced by `uv run python -m src.posthoc_groups`. Tables:
`outputs/posthoc_groups.csv` (yes share per group) and `outputs/posthoc_group_gaps.csv`.

The gap is the yes share of one group minus that of another, for each proposal. The table shows
the mean of the absolute gaps over the four proposals.

| Gap | Simulated voters | LeeWas |
|---|---|---|
| Women minus men | 4.0 | 12.2 |
| Youngest minus oldest (18-29 vs 65+; LeeWas 18-34 vs 65+) | 8.2 | 10.5 |
| Tertiary minus compulsory school | 2.8 | 8.1 |
| Urban minus rural | 2.9 | 8.5 |
| SP minus SVP voters | 44.9 | 36.2 |
| Left minus right (ESS scale 0 to 10, LeeWas 1 to 10) | 44.0 | 40.6 |

- The social gaps (sex, education, settlement) are about a third of the real size. The political
  gaps are right or too large. The model sees voters mainly through their party.
- Largest case: on the War Materiel Act, women voted 21 points less yes than men (LeeWas). The
  simulated women voted 5 points less.
- The miss is in every group. On the fireworks initiative, every age band of the simulated voters
  is between 38 and 43 percent yes, against 53 to 67 percent in LeeWas.
- LeeWas is a weighted online survey (15,283 answers, 25 to 29 November). Its margin of error is
  2 to 17 points for a group in this file. The age bands and the left-right scales do not match
  exactly. Where two LeeWas categories fall into one persona group (education, left-right), the
  real value is their plain average.

## 4. The age mix

Did we simulate the right people? `outputs/posthoc_age_mix.csv`, in percent:

| Age band | Swiss citizens 18+ (BFS 2025) | Personas | Personas weighted by turnout |
|---|---|---|---|
| 18-29 | 15.5 | 16.3 | 11.6 |
| 30-44 | 21.9 | 20.7 | 18.3 |
| 45-64 | 33.1 | 33.7 | 34.9 |
| 65+ | 29.4 | 29.3 | 35.2 |

- The personas match the electorate. The other persona features (sex, canton, settlement,
  language region) come from the same BFS table by design.
- The turnout weighting moves the sample towards older voters, as expected.
- There is no national data yet on who actually voted on 29 November (VOX comes about 6 to 8
  weeks after a vote), and LeeWas gives no sample composition. As a proxy, the open data of the
  canton of St. Gallen give the age of people who voted on 27 September 2026 in 8 municipalities
  (39,287 voters; `outputs/posthoc_sg_voter_age.csv`):

| Age band | People who voted, St. Gallen | Turnout, St. Gallen | Personas weighted by turnout |
|---|---|---|---|
| 18-44 | 29.4 | 33.5 | 29.9 |
| 45-64 | 31.9 | 50.3 | 34.9 |
| 65+ | 38.7 | 61.9 | 35.2 |

- Our weighted personas are close to the people who voted, slightly too few aged 65 and over.
  Eight municipalities of one canton and an earlier vote: a rough proxy only.

## 5. What the personas said

Keyword search in the reasons of the official run (3000 answers per proposal),
`outputs/posthoc_reasons.csv`. A reason can name several themes. The yes side is a yes probability
of 50 or more. The patterns are in `THEMES` in `src/posthoc_groups.py`.

| Proposal | Theme | All | Yes side | No side |
|---|---|---|---|---|
| AHV financing | 13th pension decided, must be paid | 82 | 85 | 73 |
| AHV financing | food and medicines exempt | 63 | 77 | 13 |
| AHV financing | structural reform first | 29 | 17 | 70 |
| AHV financing | save elsewhere or cut spending | 0.7 | 0.1 | 2.8 |
| Fireworks | tradition or celebration | 68 | 60 | 73 |
| Fireworks | animals | 53 | 66 | 47 |
| Fireworks | already regulated, cantons decide | 38 | 2 | 55 |

- The personas argue almost only with the booklet arguments that are in the prompt.
- LeeWas asked AHV voters which measures Switzerland should take for the pension. The first
  choice (53 percent) was that the state should save in other areas. Less than 1 percent of the
  personas say anything like it, and it is not in the booklet. (The question text in the LeeWas
  file is a paraphrase; the exact German wording was not retrieved.)
- A keyword search is rough: a word can appear in a sentence that says the opposite.

## 6. How sure are the shifts in section 1

Paired bootstrap: personas resampled within each canton, the same draw for all three runs, 2000
draws (`outputs/posthoc_norecs_bootstrap.csv`). In points of yes share:

| Proposal | Without recommendations | Also neutral texts |
|---|---|---|
| AHV financing | +2.6 (2.0 to 3.1) | +0.7 (0.2 to 1.2) |
| Fireworks initiative | +5.4 (4.9 to 6.0) | +8.3 (7.7 to 8.9) |
| Married couples initiative | -2.8 (-3.4 to -2.2) | -0.4 (-1.0 to 0.2) |
| War Materiel Act | -4.0 (-4.6 to -3.5) | -4.4 (-4.9 to -3.8) |

These intervals cover only which personas were drawn. They do not cover the chance in the
model's answers: a repeat of the official run was not made, so changes of 1 to 2 points may still
be noise.

## 7. Why the backtest did not warn us

The mean miss of the simulated voters grows with the date of the vote. Backtest periods from
`outputs/silicon_backtest_by_period.csv`, 29 November from `outputs/evaluation.csv`:

| Votes | Number | Simulated voters | Statistical model |
|---|---|---|---|
| June 2023 to November 2024 | 15 | 4.5 | 9.3 |
| February 2025 to June 2026 | 10 | 5.0 | 6.0 |
| September 2026, after the model's knowledge cutoff | 2 | 7.8 | 3.1 |
| 29 November 2026 | 4 | 11.5 | 10.2 |

The model's knowledge cutoff is June 2026 (`CLAUDE.md`). On the older votes it may know the
result, so the backtest looks better than the method is. Only 6 votes are after the cutoff.

## 8. The model choice

The Haiku comparison runs (`outputs/silicon_final_v1_haiku.csv`, `silicon_final_v3_haiku.csv`)
gave 53.5 and 56.0 percent yes on the AHV financing, a miss of 8.7 and 11.2 points. The official
Sonnet run missed it by 20.5. Haiku is a smaller model with older prompts, so this does not show
that a smaller model is better. It shows that the result depends on the model, and that we chose
the model but not its opinions.

## 9. For the presentation (10 December 2026)

Slides 13 to 18 of the team deck
(https://docs.google.com/presentation/d/1unEHMyP5glu9Rgf5J3yIO_lRn5RAIfm5ttC_ychzCrA/edit). The
speaker notes of each slide hold the script and the backup numbers.

| Slide | Question | Answer on the slide | Source here |
|---|---|---|---|
| 13 | Where did our sample fall short? | Three checks: the people, the recommendations, the model | |
| 14 | Did we represent the people well? | Yes, the age mix matches | Section 4 |
| 15 | Were the recommendations too strong? | No, the result changed only a little | Section 1 |
| 16 | How much did the model choice matter? | The model picked the side; the personas only changed the margin | Sections 2 and 8 |
| 17 | What would make it better? | More detail about each person, and a model that follows the persona | Sections 3 and 5 |
| 18 | What are the limits? | Its own opinion, people too alike, trusted too much | Sections 2, 3 and below |

Slide 18 maps our results to three of the eleven problems in the course lecture ("AI and
Simulated Users", UZH, fall 2026):

- **Its own opinion** (default opinion skew): Santurkar, S., Durmus, E., Ladhak, F., Lee, C.,
  Liang, P., & Hashimoto, T. (2023). Whose opinions do language models reflect? ICML 2023.
  Ours: Sonnet alone said yes to the AHV financing 30 of 30 times (section 2).
- **People too alike** (flattening): Wang, A., Morgenstern, J., & Dickerson, J. P. (2025). Large
  language models that replace human participants can harmfully misportray and flatten identity
  groups. Nature Machine Intelligence, 7, 400-411. Ours: the social gaps in section 3.
- **Trusted too much** (illusions of understanding): Messeri, L., & Crockett, M. J. (2024).
  Artificial intelligence and illusions of understanding in scientific research. Nature, 627,
  49-58. Ours: the forecast looked confident and was wrong on two of four proposals.

Bottom line on the slide: use a silicon sample to explore ideas, not to make the final call.
Four proposals and one official model are a very small test: this is a case study, not proof.
