# Design proposal (M0, 22 November 2026)

Status: approved by Simone on 22 November 2026 with the recommended options (see `docs/decisions.md`).
Hosting is settled: static files served by nginx in a Docker Compose stack at
https://siliconswitzerland.simimartinecz.ch. Presentation: Thursday 10 December 2026, 15 minutes.

## 1. Personas

Population: Swiss citizens aged 18+ living in Switzerland, reference year 2025.

| Attribute | Categories | Source | Joint with |
|---|---|---|---|
| Canton | 26 | stratification variable | n/a |
| Age band | 18-29, 30-44, 45-64, 65+ | STATPOP `px-x-0102010000_101` | sex, municipality |
| Sex | female, male | same table | age, municipality |
| Urban or rural | urban, intermediate, rural | municipality of residence, `STALAN2020` | age, sex |
| Language region | German, French, Italian, Romansh | municipality of residence, `SPRGEB2020` | age, sex |
| Party preference | SVP, SP, FDP, Mitte, Greens, GLP, EVP, EDU, other | NR election 2023, canton strength, `px-x-1702020000_104` | independent |
| Education | compulsory, upper secondary, tertiary | SAKE, Swiss 15+, by major region only | independent |

Better than the brief assumed: STATPOP has Swiss citizens by municipality, sex and single year of
age. Age, sex, urban or rural and language region can be sampled jointly within a canton. Only
party preference and education are sampled independently.

**Decision 1, education.** No current table gives education by canton for Swiss citizens. Options:
(a) use the major-region distribution for every canton of that region (my recommendation, one line
in the limitations), (b) drop education, (c) search further for a canton table of all residents.

**Decision 2, party preference.** Party strength describes voters in 2023, not all citizens.
Options: (a) every persona gets a party from the canton's 2023 strengths (simple), (b) a share
equal to the canton's 2023 non-turnout gets "no party preference". I recommend (a) for the main
run because federal-vote participants resemble election voters more than non-voters.

## 2. Number of personas

Proposal: **3,000** for the final run. 50 per canton as a floor (1,300), the remaining 1,700 in
proportion to the canton weight. Zurich gets about 340.

- Sampling error: the binomial standard error of a national share near 50 percent is 1.1 points
  at n = 2,000 and 0.9 points at n = 3,000, before the design effect of the canton floor.
  A canton with 50 personas has a standard error of about 7 points.
- Cost does not limit n (section 5). The limit is that more personas do not reduce model bias.
  The bootstrap interval only covers sampling noise and will be too narrow. This goes into the
  limitations.

## 3. Prompt template, draft version 1 (English)

Shared block first (cacheable), persona last.

```
SYSTEM
You take part in a research simulation of the Swiss federal vote of 29 November 2026.
You answer as one specific Swiss voter, described below. Stay in that person's perspective.
Answer only with the JSON object described at the end.

USER
## The proposal
{official title}
Type of vote: {legal form}. {Double majority sentence if it applies.}

### What it is about
{neutral summary, about 150 words, from the booklet section "In Kürze"}

### Arguments in favour
{3 points, equal length to the block below}

### Arguments against
{3 points}

### Recommendations
Federal Council: {yes/no}. Parliament: {yes/no} (National Council {x} to {y}, Council of States {x} to {y}).
Parties recommending yes: {list}. Parties recommending no: {list}. Free vote: {list}.

## Who you are
You are a {age band} year old {sex} Swiss citizen living in a {urban/intermediate/rural}
municipality in the {language} speaking part of the canton of {canton}.
Your highest completed education is {education}. The party you feel closest to is {party}.

## Your answer
Decide as this person would. Not everyone takes part in every vote.
Return JSON: {"votes": true|false, "choice": "yes"|"no"|null, "reason": "<one sentence>"}
```

No poll numbers, no media forecasts, no campaign news. Output enforced with a JSON schema.
The order of the two argument blocks is randomised per call with a fixed seed, to avoid an order
effect. The booklet is German. I translate and shorten it. **Decision 3:** Simone reviews the four
English proposal texts before the first paid run.

Model settings: `claude-haiku-5-5`, thinking disabled, effort low, no tools. **Temperature cannot
be set on this model** (the API rejects non-default sampling parameters). The config records this.

## 4. Statistical model

- Unit: past vote × canton. Target: logit of the canton yes share.
- Vote features: legal form, first-level policy area, position of Federal Council and Parliament,
  yes share in the National Council, national yes-camp party strength.
- Canton features: language region shares, urban share, age structure, party strengths at the
  last National Council election before the vote.
- Key interaction: canton strength of the parties recommending yes (canton strength × `p-` code).
- Model: ridge regression, penalty chosen by forward validation. Baselines: historical mean by
  legal form, yes-camp strength alone.
- Validation: expanding window, grouped by vote date. Training window: compare starts 1971, 1990,
  2000, 2010 on the forward validation error and justify the choice with it.
- Rows available with results: 710 votes in total, 339 since 1990, 239 since 2000.
- Interval: empirical quantiles of the forward validation residuals of the national yes share.
- Tie-break questions (`rechtsform` 5) are excluded. Counter-proposals (4) are kept.

## 5. Cost estimate (Haiku 5.5, Batch API)

Assumption: 1,300 input and 90 output tokens per call, thinking off. Batch prices USD 0.05 and
0.25 per million tokens. This gives USD 0.0000875 per call. The smoke test replaces the assumption
with measured tokens.

| Run | Calls | USD |
|---|---|---|
| Smoke tests (20 and 50 personas, not batched) | 70 | 0.01 |
| Knowledge probe, no persona, about 15 past votes | 15 | 0.01 |
| Backtest, 1,000 personas × 12 votes (2025 and 2026) | 12,000 | 1.05 |
| Final run, 3,000 personas × 4 proposals | 12,000 | 1.05 |
| **Core total** | | **2.12** |
| Stretch: 2 ablations × 500 personas × 4 proposals | 4,000 | 0.35 |
| Stretch: 2 ablations × 500 personas × 2 clean votes | 2,000 | 0.18 |
| Class poll lookup table: 60 attribute cells × 4 proposals × 25 repeats | 6,000 | 0.53 |
| **Everything** | | **3.18** |

Even with a threefold error in the token assumption the total stays under USD 10 of the USD 50
cap. No single batch comes near the USD 10 ask threshold. Prompt caching would save about 70
percent of the input cost, which is less than one dollar in total. I enable it because it is free
to do, not because it matters. The budget would also allow one Sonnet 5.5 comparison run on the
four proposals (about USD 21 in batch mode). Not proposed for the core.

## 6. Backtest and leakage

Model knowledge cutoff: June 2026 (documentation, verified).

| Vote date | Proposals | Status for the silicon sample |
|---|---|---|
| 9 Feb 2025, 28 Sep 2025, 30 Nov 2025 | 5 | contaminated |
| 8 Mar 2026 | 5 (one is a tie-break question) | contaminated |
| 14 Jun 2026 | 2 | possibly contaminated (cutoff month) |
| 27 Sep 2026 | 2 (both initiatives, 29.9 and 27.5 percent yes) | clean |
| 29 Nov 2026 | 4 | clean, the real test |

The clean backtest is two proposals, both clearly rejected initiatives. It can show gross
failure. It cannot show skill on close votes. The report must say so.

## 7. Web stack and hosting

- Dashboard and persona explorer: static HTML, CSS and plain JavaScript reading JSON. No build
  step, no framework. Runs on any host under `/silicon-switzerland/`.
- Class poll backend: depends on the host (question below). If it runs PHP: one PHP file with
  SQLite. If it is static only: a free serverless function with a key-value store, or the hosted
  poll tool fallback.

| View | Effort |
|---|---|
| Dashboard, predictions and later results | 0.5 day |
| Canton tile grid | 0.25 day |
| Live class poll with presenter view and snapshot fallback | 1 day |
| Persona explorer | 0.5 day |

## 8. Risks for the timeline

1. The brief is dated Friday 20 November. The system date is Sunday 22 November. M0 is two days
   late and M1 is due today. Proposal: M1 by Monday 23 November evening, M2 by Wednesday 25
   November noon, final batch submitted Wednesday evening. Stretch work is then unlikely.
2. Batch results can take up to 24 hours. The final batch must be submitted by Wednesday 25
   November evening, with a non-batch fallback on Thursday (cost about USD 2).
3. `ANTHROPIC_API_KEY` is not set in this environment. No paid run is possible until it is.
4. The freeze needs a tagged commit on `main`. With the pull request rule a teammate must review
   and merge on Friday before 18:00.
5. Party recommendations in Swissvotes may still change. Re-download before the freeze.
6. Education is not available by canton (Decision 1).
7. The `frontend-design` skill is not installed. Needed only when web work starts.
