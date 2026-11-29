# Model research round (24 November 2026)

Question from Simone: can the model trained on past votes get better with more data? This file
records what the literature says, which data we downloaded, what we tested and what came out.
Code: `src/research.py`. Result files: `outputs/research/`. Rules: `docs/decisions.md`, rows of
24 November, each written before its run.

## Result in short

- **The forecast of the yes share did not get better.** We tested 38 candidates. None lowers the
  error by the 0.5 points we set as the bar. The official model and its four forecasts are
  unchanged.
- **Finer categories of proposals come closest.** With the 45 second-level policy fields the
  error falls by 0.44 points, just under the bar. It would move the forecast for the AHV
  financing from 56.5 to 51.3. See section 4b.
- **The SMI has no measurable link to vote results.** Its correlation with the results is between
  0.00 and 0.05.
- **Media coverage predicts turnout.** With the coverage of the most covered proposal of a date,
  the turnout error falls from 6.3 to 4.8 points (22 vote dates, 2018 to 2026). This confirms
  Simone's idea and matches a 2025 study.
- **Turnout shifts results in different directions by type of vote.** Higher turnout goes with
  more yes for initiatives and less yes for referendums. But even the real turnout does not
  improve the forecast of the yes share.
- **Turnout forecast for 29 November: about 46 to 49 percent**, with a wide band of plus or minus
  7 points. Media attention for this date is weak.
- **The most promising lead is the tone of the media coverage.** It gains 0.4 points, which is
  inside the noise. It also sits close to our rule against media forecasts, so it needs a decision.

All of this rests on 175 past votes on 67 vote dates, and the four proposals of 29 November are a
very small sample.

## 1. What the literature says

The papers were opened during the literature search on 24 November, unless marked "not opened".
Effect sizes are as reported there. Reread a paper before quoting a number on a slide.

### What moves the yes share

| Factor | Finding | Source | In our model? |
|---|---|---|---|
| Size of the party coalition behind the government | The strongest documented factor. Even so, national models explain only about a quarter to a third of the variation. | Jaquet, Sciarini and Gava (2021), West European Politics, 323 votes 1981 to 2019. https://archive-ouverte.unige.ch/unige:148423 | Yes, as voter share of the yes and no camps. Tested again in their form: no gain. |
| Yes share in the National Council | About half a point of popular yes share per point in the council. | Hessami (2016), Kyklos, 153 votes 1978 to 2010. https://kops.uni-konstanz.de/server/api/core/bitstreams/55fcd0f5-6012-44dd-bcd8-9017660f2b16/content | Yes. |
| Campaign spending (newspaper ads) | Small effects. The government side usually outspends on initiatives. | Jaquet, Sciarini and Gava (2021) | No. The ad series in Swissvotes ends in 2023. |
| Recommendations of associations | Mostly not significant. | Hessami (2016) | Ben tested them on 23 November: no gain. |
| Turnout | 0.5 to 0.9 points less yes per point of turnout. | Hessami (2016) | Tested here, see section 6. |
| Number of proposals on the day | With more proposals, voters follow Parliament more. | Stadelmann and Torgler (2013), PLoS ONE. Abstract only, not opened. | Tested here: no gain. |
| Complexity of the proposal | Inverse U shape. Hand-coded from the booklets. | Hessami (2016) | Not tested, needs hand-coding. |
| Economy | In California, good times lower support for redistribution. The effect depends on the topic. No study on a stock index and vote results was found. | Brunner, Ross and Washington (2011), abstract. https://www.nber.org/papers/w14091 | Tested here: no gain. |

Other forecasts without polls: SwissRef (Jean-Luc Jucker) reports a mean error of 8.4 points and
29 of 36 outcomes right, as of 27 September 2026 (self-reported, code not public,
https://sites.google.com/view/jeanlucjucker/swissref). Our model misses by 7.6 points on 2018 to
2026. An error of about 8 points seems to be what a model without polls reaches.

### What moves turnout

| Factor | Finding | Source |
|---|---|---|
| The most important proposal of the day | It drives turnout for all proposals of that day. Plus 8.4 points per standard deviation of the top proposal's importance. | Foellmi, Heim and Schmid (2025), Political Science Research and Methods, 68 vote days 1988 to 2016. https://www.cambridge.org/core/product/EC79C51B5ADD31C105AB16B80FA05752/core-reader |
| Campaign intensity | Raises turnout, mostly among people who vote only sometimes. | Goldberg, Lanz and Sciarini (2019), Electoral Studies. Abstract. https://archive-ouverte.unige.ch/unige:112914 |

Foellmi and co-authors measure importance in surveys after the vote. We use media coverage
before the vote, which a forecast can use.

## 2. Data we downloaded

All files are in `data/raw/` with URL, date and SHA-256 in `docs/data_sources.md`.

| Data | Source | Covers | Used for |
|---|---|---|---|
| SMI, daily | Swiss National Bank data portal, cube `capchstocki`, series `SMISMIDR` | 3 January 1989 to 13 November 2026 | SMI return over 3 and 12 months |
| Jobless rate, monthly | Swiss National Bank data portal, cube `amarbma`, series `T1` | 1984 to October 2026 | Level and change over a year |
| Consumer sentiment, quarterly | SECO (link on seco.admin.ch) | October 1972 to October 2026 | Level and change over a year |
| Media coverage and tone per proposal | Swissvotes columns `mediares-tot`, `mediaton-tot` (from fög, University of Zurich) | 124 proposals, March 2013 to September 2026 | Media tests, turnout model |
| Media coverage of the four proposals | fög interim report of 18 November 2026 (PDF), figure 1 | 74 proposals since September 2018, nine campaign weeks each | Turnout forecast for 29 November |
| Turnout, signatures, proposals per date | Swissvotes columns `bet`, `sammeltempo`, `anzahl` | 1990 to 2026 | Turnout model and candidates |

The 74 numbers from the fög figure were read from the PDF text by a script and stored in
`data/manual/foeg_interim_2026-11_resonance.csv`. Check: they sum to 16,852, the total printed in
the figure caption, and the four values match the method page of the report.

Looked at and not used:

- **Newspaper ads** (Swissvotes `inserate-*`): the series ends in June 2023.
- **Campaign budgets** (Swissvotes `finanz-*`): only 23 proposals since 2024, and final accounts
  come after the vote.
- **GDELT, Wikipedia page views, Google Trends**: possible attention measures. Not downloaded,
  because the fög series already measures media attention and is curated.
- **Swissdox**: needs a licence.

## 3. How we tested

- Same forward validation as the official model. Every vote is forecast by a model trained only
  on earlier votes. Window from 1990 and penalty 3000 as in the official model, no new tuning.
- A candidate is "recommended" only if it lowers the mean absolute error on 2005 to 2017 by at
  least 0.5 points and does not raise it on 2018 to 2026. Below 0.5 points, differences are noise.
- Every feature uses only data that was public before the vote. Two tests guard this
  (`tests/test_research.py`).
- The research code first rebuilds the official forecasts and stops if they differ. They match
  on all 175 votes.
- "Gain" below is the official error minus the candidate's error on the same votes. Positive
  means better. The range is a 90 percent interval from resampling vote dates.

## 4. Results for the yes share

Official model: error 8.62 points on 2005 to 2017 (100 votes), 7.63 on 2018 to 2026 (75 votes).

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Verdict |
|---|---|---|---|---|
| SMI return over 12 months | -0.02 | -0.08 to 0.05 | 0.01 | no gain |
| SMI return over 3 months | 0.01 | -0.15 to 0.17 | 0.13 | no gain |
| Both SMI returns | -0.01 | -0.19 to 0.16 | 0.14 | no gain |
| Jobless rate and its change | -0.07 | -0.19 to 0.05 | 0.03 | no gain |
| Consumer sentiment and its change | -0.07 | -0.25 to 0.09 | -0.19 | no gain |
| Number of proposals on the date | -0.07 | -0.13 to -0.02 | -0.02 | no gain |
| Number of proposals times National Council share | -0.12 | -0.25 to 0.00 | -0.05 | no gain |
| Size of the government camp | -0.09 | -0.40 to 0.21 | -0.11 | no gain |
| Council of States yes share | 0.07 | 0.02 to 0.12 | 0.01 | no gain |
| Signature speed | 0.10 | 0.00 to 0.20 | -0.03 | no gain |
| Time trend | -0.12 | -0.25 to 0.01 | 0.10 | no gain |
| Real turnout of the date (upper bound, not usable) | -0.31 | -0.55 to -0.08 | -0.04 | no gain |
| All of the above at once (without the upper bound) | -0.07 | -0.49 to 0.32 | -0.04 | no gain |
| Shift by policy field | -0.46 | -0.79 to -0.14 | -0.05 | no gain |
| Shift by policy field and legal form | -0.42 | -0.82 to -0.02 | 0.16 | no gain |
| Gradient boosting instead of ridge | -0.80 | -1.69 to 0.07 | -0.77 | no gain |

Each economic series was entered alone, times "Federal Council recommends yes" and times "popular
initiative".

Robustness: we repeated the data candidates with a ten times weaker and a ten times stronger
penalty. No verdict changes. The largest gain anywhere is 0.26 points (signature speed with the
weak penalty), and it turns negative on 2018 to 2026.

### 4b. Categories of proposals

Simone asked on 24 November whether categorising the proposals improves the model. The official
model already has categories: the 12 first-level policy fields of Swissvotes (state, foreign
policy, security, economy, agriculture, public finances, energy, transport, environment, social
policy, education, culture), each alone and times French-speaking and urban. Swissvotes also
assigns 45 second-level fields, for example 10.2 social insurance, and up to three fields per
proposal.

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Outcomes right 2018 to 2026 | Verdict |
|---|---|---|---|---|---|
| Official model | | | | 80% | |
| Without any policy field | 0.15 | -0.15 to 0.48 | -0.04 | 75% | no gain |
| Plus the 45 second-level fields | **0.44** | -0.11 to 1.00 | 0.16 | 81% | no gain, just under the bar |
| Plus all up to three assigned fields | -0.15 | -0.37 to 0.07 | 0.15 | 79% | no gain |
| Plus each field times popular initiative | -0.07 | -0.32 to 0.14 | -0.23 | 73% | no gain |
| Plus each field times Federal Council yes | 0.07 | -0.12 to 0.25 | -0.03 | 79% | no gain |

- **The 12 broad fields are worth almost nothing.** Without them the model is as good as with
  them. A field like "social policy" holds 55 votes that have little in common.
- **The finer fields help a little.** The second level gains 0.44 points on 2005 to 2017 and 0.16
  on 2018 to 2026. That is the largest gain of all 38 candidates, but it is under our bar of 0.5
  and its range includes zero. By the rule it is "no gain".
- **Where the gain comes from:** on the 23 social insurance votes since 2005 the official model
  was 3.1 points too high on average. With the second-level fields this falls to 0.2.
- A first run of this test had a bug: the new columns were picked up by the official model's own
  feature list, so the comparison row was wrong (it showed 0.53 for the second level). The run
  now stops unless the comparison row equals the official forecasts. The numbers above are from
  the corrected run.

What the second-level variant would forecast for 29 November
(`outputs/research/categories_second_level_2026-11-29.csv`, information only, not official):

| Proposal | Second-level field | Earlier votes in it | Official | With second level |
|---|---|---|---|---|
| 690 AHV financing by VAT | 10.2 social insurance | 42 | 56.5 | 51.3 |
| 691 Fireworks initiative | 9.3 environment | 13 | 36.0 | 34.7 |
| 692 Married couples initiative | 10.3 social questions | 25 | 43.6 | 48.0 |
| 693 War Materiel Act | 2.6 foreign trade policy | 3 | 51.3 | 47.8 |

The variant would turn the War Materiel Act from a narrow yes into a narrow no, on the basis of
3 earlier votes in its field. That shows how fragile the finer level is.

**Decided by Simone on 24 November:** the second-level forecast is reported as a sensitivity
variant, next to Ben's flags variant. The official model and its forecasts stay as they are. The
variant is not in the frozen file's official numbers and not on the site. In the presentation it
answers one question: how far does the forecast move if we sort the proposals more finely?

### 4c. Who launched it, and how complex it is

Both were first listed as "needs hand-coding of about 350 votes". On 24 November Simone asked to
try them anyway. We coded them by rule from Swissvotes, which is rougher than hand-coding but
reproducible, and the rules were written without looking at results.

- **Sponsor camp:** Swissvotes names who launched each initiative and each optional referendum
  (column `urheber`, 287 of 348 votes since 1990). A keyword list sorts each text into left and
  green (141), national-conservative right (71), centre and business (62) or other (51). 36 texts
  fall into more than one camp. The full coding is in `outputs/research/sponsor_coding.csv`, the
  keywords in `SPONSOR_KEYWORDS` in `src/research.py`.
- **Complexity:** Hessami counted the subjects of each proposal by hand in the booklets. As a
  stand-in we use the number of policy fields Swissvotes assigns to a proposal (1 to 3) and the
  length of the official title in words.

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Verdict |
|---|---|---|---|---|
| Sponsor camp, initiatives and referendums | -0.47 | -0.92 to -0.04 | -0.31 | no gain, worse |
| Sponsor camp, initiatives only | -0.18 | -0.59 to 0.22 | 0.02 | no gain |
| Number of policy fields | -0.04 | -0.13 to 0.05 | -0.07 | no gain |
| Length of the title | -0.10 | -0.39 to 0.17 | -0.35 | no gain |
| Both complexity proxies | -0.12 | -0.42 to 0.17 | -0.38 | no gain |

What the sponsor coding shows on its own, 2005 to 2026:

| Type | Sponsor | Votes | Mean yes share | Accepted | Mean error of the official model |
|---|---|---|---|---|---|
| Initiative | left and green | 37 | 37.4 | 11% | -2.7 |
| Initiative | right | 19 | 38.9 | 26% | -4.1 |
| Initiative | centre and business | 16 | 33.3 | 12% | +2.5 |
| Initiative | other | 19 | 39.4 | 26% | -4.1 |
| Optional referendum | left and green | 34 | 53.2 | 62% | -0.6 |
| Optional referendum | right | 23 | 57.1 | 83% | -3.9 |
| Optional referendum | centre and business | 18 | 57.5 | 83% | -6.6 |

- Referendums launched by the left succeed more often: the proposal is accepted in only 62
  percent of cases, against 83 percent for referendums from the right or the centre.
- Initiatives from all camps get between 33 and 39 percent yes on average. The camp of the
  sponsors tells little beyond what the party recommendations already say, because the sponsoring
  party is also among the parties that recommend yes.
- That is why adding the camp makes the model worse: it adds eight features that mostly repeat
  the recommendations.
- The complexity stand-ins are weak. A slogan title can be short for a complex proposal. A hand
  count of subjects as in Hessami (2016) might still help; our test cannot rule that out.

For 29 November the coding gives: fireworks initiative left and green (animal protection
groups), married couples initiative centre and business (Die Mitte), War Materiel Act referendum
left and green plus centre (SP, Greens, EVP and others).

### 4e. Splits inside the parties and what a yes would do (25 November)

Two more ideas without polls, aimed at the model's known weakness: votes where people leave the
party line. Rules in `docs/decisions.md`, fixed before the runs.

**Splits inside the parties.** Swissvotes records every cantonal section that deviates from its
national party. We counted them over the six large parties (`uv run python -m src.research splits`).

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Range | Verdict |
|---|---|---|---|---|---|
| Sections deviating to yes, to no, to a free vote | 0.11 | -0.13 to 0.36 | 0.09 | -0.16 to 0.33 | no gain |
| Per governing party: sections to yes minus to no | -0.09 | -0.37 to 0.19 | 0.15 | -0.14 to 0.42 | no gain |
| Both | -0.10 | -0.39 to 0.21 | 0.14 | -0.18 to 0.43 | no gain |

The signal points the right way: the more sections deviate towards yes, the more the result lies
above the forecast (correlation 0.20). But it is weak, and the canton-level camps already use the
same deviations canton by canton. For 29 November only a handful of deviations are recorded, and
more can still be added before the vote.

**What a yes would do.** A language model (Claude Haiku 5.5) read the official title, keyword and
type of each of the 344 votes since 1990 and coded eight properties of a yes
(`src/proposal_coding.py`, cost USD 0.06, answers cached in `outputs/research/proposal_coding.jsonl`).

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Range | Two votes after the cutoff | Verdict |
|---|---|---|---|---|---|---|
| Official model | | | | | 3.1 | |
| Gives money, costs money, cuts a benefit | -0.12 | -0.40 to 0.14 | 0.12 | -0.16 to 0.42 | 3.1 | no gain |
| All eight properties | 0.24 | -0.19 to 0.67 | 0.18 | -0.23 to 0.60 | 5.8 | no gain |

- No gain by the rule. On the two votes the language model cannot know, the version with all
  eight properties is clearly worse (5.8 against 3.1), which fits the warning written before the
  run: a small gain on older votes may be hindsight.
- The coding is useful as a description of where the model misses
  (`outputs/research/proposal_properties_errors.csv`, 2005 to 2026):

| A yes would... | Votes | Result minus forecast, with | without |
|---|---|---|---|
| be tougher on migration or security | 29 | +8.3 | +1.6 |
| tie Switzerland closer to, or move it away from, other countries | 19 | +6.2 | +2.3 |
| ban or restrict behaviour | 78 | +4.4 | +1.3 |
| cut an existing benefit | 11 | -4.4 | +3.2 |
| cost most voters money | 21 | -0.8 | +3.2 |
| give most voters money | 39 | +0.8 | +3.3 |

  The model underrates proposals that are tougher on migration or security by about 8 points, and
  it overrates proposals that cut a benefit. That is a finding for the presentation even though
  it does not improve the forecast: with so few votes per property the model cannot learn it
  reliably forward in time.
- A title is thin evidence. The War Materiel Act, which loosens export rules, was coded as
  "restricts behaviour". Reading the booklets would be better, but they exist as files for seven
  vote dates only.

### 4f. Changing the model's structure, and where its floor is (25 November)

All earlier candidates added data to the same model. Simone did not accept that nothing helps,
so we changed what the model can express (`uv run python -m src.research structure`).

| Candidate | Gain 2005 to 2017 | Range | Gain 2018 to 2026 | Range | Verdict |
|---|---|---|---|---|---|
| S1 each large party with its own weight | -0.88 | -1.43 to -0.37 | -0.36 | -0.70 to -0.03 | worse |
| S2 mean result of earlier votes with the same coalition pattern | 0.01 | -0.01 to 0.04 | 0.05 | -0.01 to 0.10 | no gain |
| S3 earlier votes count less (half-life 10 years) | -0.14 | -0.43 to 0.15 | -0.12 | -0.41 to 0.16 | no gain |
| S4 one row per vote, national share directly | -0.09 | -0.33 to 0.14 | -0.02 | -0.33 to 0.33 | no gain |
| S1 and S2 | -0.84 | -1.39 to -0.34 | -0.34 | -0.69 to 0.00 | worse |
| S1, S2 and S3 | -0.55 | -1.01 to -0.13 | -0.21 | -0.62 to 0.22 | worse |

None helps. But this test explains why nothing does.

**The model already equals "what usually happens with this party line-up".** Its forecasts
correlate 0.94 with the plain mean of earlier votes that had the same type and the same
recommendations of SVP, SP, FDP and Centre.

**And results with the same line-up spread widely** (`outputs/research/coalition_patterns.csv`,
votes since 1990):

| Line-up | Votes | Mean yes | Lowest | Highest |
|---|---|---|---|---|
| Initiative, SP for it, SVP, FDP and Centre against | 84 | 36.3 | 18.0 | 68.0 |
| Referendum, SP against, the other three for it | 49 | 52.3 | 27.3 | 78.4 |
| Referendum, SVP against, the other three for it | 31 | 55.6 | 27.6 | 68.7 |
| Initiative, SVP for it, the other three against | 31 | 40.3 | 23.7 | 63.5 |
| Mandatory referendum, all four for it | 27 | 72.7 | 45.6 | 91.6 |
| Initiative, all four against | 15 | 23.4 | 8.0 | 32.4 |

**The floor.** Even with hindsight, knowing every result, a vote lies on average 7.9 points from
the mean of its own line-up (335 votes). The model's forward error is 7.6 to 8.6 points, and
scored on the very votes it was fitted on it is 8.3. So the model is at the floor of what party
positions can tell. Thirty-six candidates did not fail by bad luck: there is nothing left in this
kind of information.

What is left is how the public sees the specific proposal. Two left-wing initiatives against the
same opponents ended at 18 and at 68 percent. That difference is not in the recommendations. It
shows in polls (section 11: about 2 points gained), and the simulated voters are our attempt to
get at it without one.

### 4g. A neural network as the model (25 November)

Simone asked why we do not use a neural network. We tested two fixed versions on the official
features (`uv run python -m src.research network`, scikit-learn MLPRegressor).

| Model | Error 2005 to 2017 | Error 2018 to 2026 | Gain 2018 to 2026 | Range |
|---|---|---|---|---|
| Ridge regression (official) | 8.62 | 7.63 | | |
| Small network, 8 hidden units | 8.47 | 7.90 | -0.27 | -0.85 to 0.31 |
| Medium network, 32 and 16 hidden units | 9.46 | 8.44 | -0.82 | -2.06 to 0.44 |

No gain, and the larger network is clearly worse. A network learns interactions a linear model
cannot, but it has to learn them from 335 votes, and the canton rows of one vote are not
independent examples. With that little data the extra freedom fits noise. Gradient boosting
showed the same. And section 4f shows there is little to find: the model is already at the floor
of what its inputs can tell.

For the weights of a combination the case is even clearer. Two weights from 9 or 27 votes are
two numbers. A linear fit is exactly a network with no hidden layer; anything larger would have
more weights than votes.

### 4d. Everything that helped a little, combined

Simone asked on 24 November how much better the model would be with every approach that improved
it without passing the bar, ours and Ben's. Two combinations, defined before the run
(`uv run python -m src.research combined`, `outputs/research/combined.csv`):

- **A, the fair one:** all candidates that helped on 2005 to 2017, at once: Council of States,
  signature speed, SMI over 3 months, the 45 second-level fields, field times Federal Council
  position. The choice uses only 2005 to 2017, so 2018 to 2026 is still an honest test.
- **B, the best case:** all candidates that helped on 2018 to 2026, then Ben's coalition flags,
  his past-error shift and the media tone. These are chosen on the test period itself, so the
  result is too optimistic by construction.

| Combination | Error 2005 to 2017 | Error 2018 to 2026 | Gain 2018 to 2026 | Range | Outcomes right |
|---|---|---|---|---|---|
| Official model | 8.62 | 7.63 | | | 80% |
| A, picked on 2005 to 2017 | 7.94 | 7.33 | 0.29 | -0.39 to 0.95 | 81% |
| A plus media tone | | 7.60 | 0.03 | -0.71 to 0.80 | 81% |
| B1, picked on 2018 to 2026 | 8.48 | 7.21 | 0.41 | -0.32 to 1.12 | 79% |
| B2, plus coalition flags | 9.02 | 7.12 | 0.50 | -0.27 to 1.26 | 79% |
| B3, plus past-error shift | 8.68 | 7.15 | 0.48 | -0.44 to 1.43 | 77% |
| B4, plus media tone | | 7.31 | 0.32 | -0.52 to 1.19 | 77% |

- **The honest answer is about 0.3 points.** Combination A lowers the error on 2018 to 2026 from
  7.63 to 7.33. The range includes zero, so even combined the gain is not secured.
- **The best case is about 0.5 points,** and that number is flattered, because its ingredients
  were picked on the very votes it is scored on. It also calls fewer outcomes right.
- A's gain of 0.68 on 2005 to 2017 looks larger, but its ingredients were picked on that period.
- The small gains do not add up. Most of A comes from the second-level fields alone (0.16 on
  2018 to 2026). The media tone adds nothing on top of A.
- The model stays at 7 to 8 points whatever we add. That supports the reading that the limit is
  the missing view of the campaign, not a missing variable.

What the combinations would forecast for 29 November
(`outputs/research/combined_2026-11-29.csv`, information only, not frozen, not official):

| Proposal | Official | A | B3 |
|---|---|---|---|
| 690 AHV financing by VAT | 56.5 | 51.0 | 50.1 |
| 691 Fireworks initiative | 36.0 | 31.6 | 38.6 |
| 692 Married couples initiative | 43.6 | 45.4 | 47.6 |
| 693 War Materiel Act | 51.3 | 43.6 | 50.8 |

Both move the AHV financing down to about 50 to 51, which is closer to the SRG poll (47.4) than
the official 56.5. A also moves the War Materiel Act to a clear no, again on the basis of the 3
earlier votes in its second-level field. These numbers were produced after the freeze and after
we had seen the poll, so they must not replace anything.

### The SMI in detail

| Series | Correlation with the share voting with the Federal Council | With the yes share of initiatives | With the model's error |
|---|---|---|---|
| SMI, 12 months | 0.00 | 0.04 | -0.05 |
| SMI, 3 months | 0.05 | 0.03 | -0.08 |
| Jobless rate | -0.06 | 0.11 | -0.02 |
| Jobless rate, change | -0.11 | 0.05 | 0.12 |

175 votes on 67 vote dates, 2005 to 2026. The stock market and the labour market tell us nothing
about how a vote ends. This fits the literature, where economic effects depend on the topic of a
proposal and no study links a stock index to results.

## 5. Media coverage and tone

The fög series starts in 2013, so it cannot be tested on 2005 to 2017. We tested it as a
correction of the official forecast, forward in time, on the 75 votes of 2018 to 2026. This is
exploratory, because the same period serves to judge and to report.

| Correction | Error | Gain | Range | Outcomes right |
|---|---|---|---|---|
| Official model | 7.63 | | | 80% |
| Plain shift by the mean past error (no media) | 7.49 | 0.14 | -0.50 to 0.77 | 76% |
| Tone of the coverage | 7.23 | 0.39 | -0.62 to 1.45 | 76% |
| Tone, own slope for initiatives | 7.22 | 0.41 | -0.68 to 1.53 | 77% |
| Amount of coverage | 7.49 | 0.13 | -0.36 to 0.64 | 75% |
| Tone and amount | 7.35 | 0.27 | -0.52 to 1.05 | 77% |

- The tone correlates 0.71 with the real yes share and 0.31 with the model's error. So it holds
  information the model lacks, but most of it repeats what the party recommendations already say.
- The gain of 0.4 points is below our bar and its range includes zero. By our rule it does not
  become a variant.
- A second run without the small penalty on the tone slope gives 0.35. It was run after the first
  result was seen and is reported for that reason only.
- **Decision needed:** the tone measures whether articles carry more arguments for or against. It
  is not a forecast, but it is close to our rule "no media forecasts", and articles also report
  polls. It was not used for any forecast. With more votes it may become useful.

For 29 November the fög interim report gives a tone of +5 for the AHV financing, -1 for the War
Materiel Act, -14 for the married couples initiative and -5 for the fireworks initiative. All four
are close to zero, so a tone correction would move the forecasts very little.

## 6. Turnout

### Can we predict turnout?

One number per vote date, since all proposals of a date have nearly the same turnout. The
baseline is the mean turnout of the eight dates before.

| Model | Period | Dates | Baseline error | Model error |
|---|---|---|---|---|
| Structure: past turnout, number and type of proposals, signature speed, split in Parliament and among parties | 2005 to 2017 | 40 | 6.4 | 5.8 |
| Structure | 2018 to 2026 | 27 | 7.1 | 6.5 |
| Structure, trained from 2013 | 2018 to 2026, dates with media data | 22 | 6.8 | 6.3 |
| Structure plus coverage of the most covered proposal | same 22 dates | 22 | 6.8 | **4.8** |
| Structure plus summed coverage of all proposals | same 22 dates | 22 | 6.8 | 5.1 |
| Past turnout plus coverage of the most covered proposal | same 22 dates | 22 | 6.8 | 4.9 |

- Without media the model barely beats the baseline. What is known from the proposals themselves
  says little about turnout.
- With media coverage the error falls by about a quarter. The correlation between forecast and
  real turnout rises from 0.16 to 0.65.
- The most covered proposal alone does as well as the sum. One hot proposal lifts the whole date,
  as Simone expected and as Foellmi, Heim and Schmid (2025) found with survey data.
- Limits: 22 dates. The media sample of fög changed three times, so we divide each count by the
  median of earlier votes in the same sample period. Media coverage and turnout may both follow
  how much people care, so this is a signal for a forecast, not proof of a cause.

### Forecast for 29 November 2026

fög writes that all four proposals get little attention. The AHV financing is the most covered
one and ranks 29th of 74 proposals since 2018. Its coverage is 1.17 times the median proposal.

| Model | Turnout forecast | 80 percent of past errors within |
|---|---|---|
| Past turnout plus top coverage | 45.5% | 7.2 points |
| Structure plus top coverage | 47.8% | 7.3 points |
| Structure plus summed coverage | 48.8% | 8.0 points |
| Structure without media | 47.9% | 10.0 points |
| Mean of the last eight dates | 47.7% | |

So we expect a turnout of about 46 to 49 percent, an ordinary date. This uses the interim report
(nine campaign weeks) under the assumption that the four proposals keep their position relative
to the median until the end. The signature speed of the three proposals with a signature
collection is not in Swissvotes yet and is replaced by the historical mean.

### Does turnout change the result?

Real turnout of the date against the real yes share, 2005 to 2026:

| Type of vote | Votes | Correlation of turnout with the yes share | Yes points per point of turnout | Correlation with the model's error |
|---|---|---|---|---|
| Popular initiative | 85 | 0.32 | +0.51 | 0.29 |
| Optional referendum | 66 | -0.16 | -0.23 | -0.17 |
| Mandatory referendum | 14 | -0.33 | -0.58 | -0.20 |
| All | 175 | -0.02 | -0.04 | 0.04 |

- High turnout goes with more yes for initiatives and less yes for proposals of the authorities.
  In both cases the side against the Federal Council gains. Hessami (2016) reports the negative
  sign for all votes together.
- These are loose links. Dates with high turnout are dates with a hot proposal, and hot proposals
  differ from quiet ones in many ways.
- The upper-bound test: we gave the model the real turnout of each date, which no forecast can
  know. The error got worse (8.94 instead of 8.62 on 2005 to 2017). By our rule the predicted
  turnout was therefore not tested as a feature.
- For 29 November the expected turnout is ordinary, so there is no reason to move a forecast.

## 7. Where the model misses

`outputs/research/largest_misses.csv` lists the 15 largest errors since 2005. They are votes where
the public went against the parties: the 13th AHV pension 2024 (58 percent yes, forecast 37), the
minaret ban 2009, the rip-off initiative 2013, the pension reforms of 2010 and 2024 (27 and 33
percent yes, forecasts 54 and 57). Pension votes appear several times.

That matters for proposal 690, the VAT increase for the AHV. The three earlier VAT increases for
social insurance all ended below the model's forecast:

| Vote | Result | Forecast at the time | Difference |
|---|---|---|---|
| 2009, VAT for invalidity insurance | 54.6 | 62.8 | -8.2 |
| 2017, VAT for old-age insurance | 50.0 | 54.9 | -4.9 |
| 2022, VAT for old-age insurance | 55.1 | 61.2 | -6.1 |

The official forecast for 690 is 56.5. Three votes are an anecdote, not a correction. We did test
a general version of this idea (shift by policy field) and it made the model worse. But it is
worth saying in the presentation that the model has been too optimistic on exactly this kind of
proposal.

## 8. What we did not test

- **Hand-coded complexity** (number of subjects in the booklet, as in Hessami 2016) and a
  **hand-checked sponsor coding**. Section 4c tests rule-based versions of both, without gain.
- **Campaign spending**: no series that covers both the past and 29 November.
- **Other attention measures** (GDELT, Wikipedia, Google Trends): would be a second opinion on
  the fög series for the turnout model.
- **Turnout per canton**: the turnout model is national only.

## 9. For the presentation

1. We asked what else could explain votes and tested 38 ideas under rules written down before
   each run. None helped. A model without polls seems to stop at about 8 points error, and a
   published model of the same kind is at 8.4.
2. The SMI says nothing about votes. That is a clean negative result.
3. Media coverage does predict how many people vote, and one hot proposal lifts the whole date.
4. Higher turnout helps the side against the Federal Council, but it does not make the forecast
   of the yes share better.
5. The model cannot see the campaign. Its largest misses are votes where the public left the
   party lines, and pension votes are among them.

### Turnout in the presentation and on the site

Simone decided on 24 November to show the turnout forecast in both places, as a side result.

- **Number to show:** 47.8 percent, likely between 40 and 55 (80 percent of past errors within
  7.3 points). Model: past turnout, structure of the date and coverage of the most covered proposal.
- **One slide:** the question (does a hot proposal bring more people to vote?), the backtest
  (error 6.3 to 4.8 points with media coverage, 22 dates), the forecast for Sunday, and after the
  vote the real turnout next to it.
- **What to say with it:** fög reports weak media attention for all four proposals, so we expect
  an ordinary turnout. The forecast rests on 22 vote dates. It is not an input of the yes-share
  forecasts.
- **On the site:** the section "Turnout" appears with the freeze, from the block `turnout` of the
  frozen file (`docs/frontend.md`). The real turnout is added with the results.

## 10. How far off is the SRG poll?

Simone asked on 24 November how far the SRG poll normally is from the result. The poll is our
benchmark and never an input.

**Published figure.** SRF wrote on 30 September 2025 that since 2020 the last polls of the two
institutes (gfs.bern for SRG, LeeWas for Tamedia) were on average just under 5 points from the
result. gfs.bern says it is stronger on proposals of the authorities than on initiatives.
https://www.srf.ch/news/schweiz/umfragen-vor-abstimmungen-wie-zuverlaessig-sind-umfragen-vor-abstimmungen

**Our own count on the nine backtest votes** (`uv run python -m src.poll_history`,
`outputs/poll_backtest.csv`, poll numbers in `data/benchmarks/srg_wave2_history.yaml`). Poll
converted by our fixed rule, yes divided by yes plus no.

| Votes | SRG poll | Simulated voters | Statistical model |
|---|---|---|---|
| All nine | 7.0 | 6.0 | 5.6 |
| Six initiatives | 7.8 | 6.2 | 6.8 |
| Two clean votes (after the persona model's knowledge cutoff) | 5.9 | 7.8 | 3.1 |

- The poll was 5.7 points too high on average. Initiatives lose support in the last weeks, and
  the second poll is taken about three weeks before the vote. Its largest miss is the Service
  Citoyen Initiative: 33 percent in the poll, 16 percent in the vote.
- All three called all nine outcomes right.
- With the raw yes share (undecided not shared out) the poll's error is 6.8. That measure gives
  8.6 and 6.7 points for the E-ID and the imputed rental value, where SRF reported 9 and 7.
- The comparison flatters the simulated voters: the persona model may know the result of seven
  of these nine votes. On the two votes it cannot know, the poll (5.9) beats them (7.8). The
  statistical model has no such advantage, since every forecast uses earlier votes only.
- Nine votes, six of them initiatives that were all rejected, are a very small and one-sided
  sample. It does not show that our approaches beat the poll in general.

### The poll as a predictor of the model (evaluation only)

Simone asked on 24 November how the model would do with the SRG poll as an extra input. We have
the poll for nine votes only, so the full model cannot be retrained with it. Small models were
fitted on the nine votes and scored by leaving out one vote date at a time
(`outputs/poll_as_predictor.csv`, rule in `docs/decisions.md`).

| Variant | Miss, all nine | Miss, two clean votes | Outcomes right |
|---|---|---|---|
| Model alone (official) | 5.6 | 3.1 | 9 of 9 |
| Poll alone | 7.0 | 5.9 | 9 of 9 |
| Plain average of model and poll | 5.8 | 2.6 | 9 of 9 |
| Poll recalibrated | 6.1 | 3.2 | 8 of 9 |
| Model plus poll as predictors | 7.3 | 4.7 | 8 of 9 |
| Model corrected by the gap to the poll | 6.3 | 3.0 | 9 of 9 |

- On these nine votes the poll does not improve the model. Every variant that learns from the
  poll is worse than the model alone.
- Fitted on all nine votes, the best correction moves the model only 0.12 of the way towards the
  poll. The poll carried little that the model did not already have, and their errors correlate
  0.74.
- This is weak evidence. Nine votes on five dates, six of them rejected initiatives, where the
  poll ran too high. With the polls of 50 to 100 past votes the answer could differ, and most
  published forecasting models do rely on polls.

## 11. A model that sees the campaign: the poll history (24 November, evening)

The model's limit is that it cannot see the campaign. Simone asked to change that. The most
direct campaign signal is the poll and how it moves between the first and the second wave.

**Data.** gfs.bern publishes every SRG trend poll on its cockpit site, and the chart data behind
each page can be read directly. `src/polls.py` collects both polls for every federal vote from
7 March 2021 to 29 November 2026: 53 past proposals and the four of 29 November
(`data/benchmarks/srg_polls_history.csv`, raw pages and chart data in `data/raw/gfs/`). The 13
polls we had collected from SRF by hand all equal these numbers.

**Test.** Forward in time, as always: each vote date is forecast by a small model fitted only on
earlier vote dates with polls, once 20 earlier proposals exist. That leaves 33 proposals on 12
vote dates, September 2022 to September 2026. The rule and the variants were fixed before the run.

| Forecast | Average miss | Direction | Initiatives | Other votes | Largest miss | Outcomes right | Gain over the official model | Range |
|---|---|---|---|---|---|---|---|---|
| Official model, no poll | 7.09 | +0.2 | 7.5 | 6.7 | 23.9 | 29 of 33 | | |
| P1 second poll as it is | 6.34 | +5.3 | 7.8 | 5.0 | 17.5 | 29 | 0.75 | -1.06 to 2.57 |
| P5 average of model and poll | 5.17 | +2.8 | 5.6 | 4.8 | 18.1 | 28 | 1.93 | 0.27 to 3.48 |
| P2 poll recalibrated | 4.48 | -0.2 | 4.6 | 4.4 | 12.1 | 28 | 2.61 | 1.20 to 4.15 |
| P3 poll and trend | 4.86 | -0.2 | 4.7 | 5.0 | 13.2 | 29 | 2.23 | 1.00 to 3.63 |
| P4 model with poll and trend (main candidate) | 5.15 | -0.1 | 5.0 | 5.3 | 14.5 | 28 | 1.95 | 0.59 to 3.40 |

- **Seeing the campaign helps, clearly.** The main candidate lowers the miss from 7.1 to 5.2
  points, and the whole range of its gain is above zero. This is the first idea of all that
  passes our bar of 0.5 points.
- **The simplest version is the best.** The second poll, shifted down by its usual overshoot,
  misses by 4.5 points. The raw poll runs 5.3 points too high; once that is removed, little is
  left to add.
- **Our model adds almost nothing once the poll is known.** Fitted on all 53 votes, the weight of
  the poll is 0.94 and the weight of the official model 0.12. What the model knows (parties,
  Parliament) is already in people's answers to the pollster.
- **The trend adds nothing measurable** beyond the level of the second poll, except a little for
  initiatives.
- The poll-based forecasts call no more outcomes right than the official model (28 or 29 of 33).
  They are closer on average, not better at close calls.
- **This corrects section 10.** On nine votes the poll seemed not to help. That was the small
  sample: nine votes cannot teach a model how far the poll overshoots. Fifty-three can.

What the variants would say for 29 November (`outputs/poll_model/forecast_2026-11-29.csv`, not
frozen, not official):

| Proposal | Official model (frozen) | Second poll | P2 recalibrated | P4 model with poll | P4, 80 percent range |
|---|---|---|---|---|---|
| 690 AHV financing by VAT | 56.5 | 47.4 | 43.8 | 43.9 | 35 to 53 |
| 691 Fireworks initiative | 36.0 | 64.3 | 56.2 | 56.5 | 48 to 65 |
| 692 Married couples initiative | 43.6 | 42.6 | 35.2 | 33.2 | 25 to 42 |
| 693 War Materiel Act | 51.3 | 51.6 | 47.8 | 47.3 | 39 to 56 |

Limits: 33 scored proposals on 12 vote dates. The polls of one institute over five years. The
recalibration is one shift for all votes of a type, learned from a period in which many
initiatives lost support late. A forecast with the poll cannot be compared with the poll as an
independent benchmark. The official model, the simulated voters and the frozen file do not use
any of this.

## 12. More backtest votes for the simulated voters, and a learned combination (25 November)

Nine votes were too few to learn how to combine the model and the simulated voters. Simone
approved 18 more: every federal vote from June 2023 to March 2026 not yet in the backtest,
without the cash initiative and its counter-proposal. Same official setup (prompt v4, Sonnet 5.5,
1,000 personas, turnout weighting). Texts from the official booklets
(`config/proposal_texts_extra.yaml`, draft, not yet reviewed by Simone). 18,000 answers, none
failed, USD 15.69, total spend USD 37.43 of 50.

**The simulated voters look much better on older votes** (`outputs/silicon_backtest_by_period.csv`):

| Votes | Number | Simulated voters, average miss | Model, average miss |
|---|---|---|---|
| June 2023 to November 2024 | 15 | 4.5 | 9.3 |
| February 2025 to June 2026 | 10 | 5.0 | 6.0 |
| September 2026, after the language model's knowledge cutoff | 2 | 7.8 | 3.1 |

On the 18 new votes alone they miss by 4.4 points against 8.6 for the model, and they call 17 of
18 outcomes right against 14. They get exactly the votes right that surprised everyone: the 13th
AHV pension (54.0 against a result of 58.3, model 36.7), the occupational pension reform (38.3
against 32.9, model 56.8), the OECD minimum tax (77.6 against 78.5, model 58.1).

**This is most likely hindsight, not skill.** All 18 votes lie before June 2026, and the famous
surprises are the ones a language model has read most about. The further a vote lies before the
cutoff, the better the simulated voters look; on the two votes after it they are worse than the
model. Their errors are unrelated to the model's on the old votes (correlation 0.03), which also
fits a source that knows the answer. Two clean votes cannot prove it, but the pattern is the one
contamination would produce.

**The learned combination fails the rule.** Fitted forward in time and scored on the 12 votes
that have at least 12 earlier ones:

| Forecast | Average miss | Two votes after the cutoff |
|---|---|---|
| Model alone | 5.55 | 3.10 |
| Simulated voters alone | 5.46 | 7.77 |
| 50/50 average | 5.29 | 5.44 |
| Learned combination | 6.12 | 6.49 |

The learned combination is 0.83 points worse than the plain average. It learns from the old,
contaminated votes to trust the simulated voters almost completely (weights fitted on all 27:
simulated voters 0.78, model 0.06) and then fails on the recent ones. **The 50/50 average stays**
in the frozen file, as the rule fixed before the run requires.

For the presentation this is one of the clearest results of the project: a backtest of simulated
voters on past votes cannot be trusted, because the language model may know how they ended. Only
votes after its knowledge cutoff count, and that is why Sunday matters.

## Reproduce

```bash
uv run python -m src.download          # adds the SNB, SECO and fög files if missing
uv run python -m src.research all      # all tests, about two minutes, writes outputs/research/
uv run pytest -q
```

The 74 media counts in `data/manual/` were read from the fög PDF by a script on 24 November.
