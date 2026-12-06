# Limitations

Known weaknesses. Add to this file whenever one is found.

## Sample size of the evaluation
- Four proposals are a very small sample. No ranking of the approaches from this vote is
  statistically reliable.
- The clean backtest for the silicon sample is two proposals (27 September 2026), both clearly
  rejected initiatives.

## Silicon sample
- Swiss citizens abroad are ignored in the persona population. The official results include
  their votes.
- Party preference and education are sampled independently of the other attributes within a
  canton. Real correlations (for example age and party) are lost.
- Party preference comes from the 2023 National Council election. It describes voters in 2023,
  not all citizens in 2026.
- Education is available for Swiss citizens only by major region, not by canton (open decision).
- Urban or rural type and language region are properties of the municipality, not of the person.
- All prompts are in English, for personas from all language regions.
- The proposal texts are translated and shortened from the German booklet by the engineering
  assistant. They are not official English texts.
- The bootstrap interval covers sampling noise over personas only. It does not cover model bias
  and is too narrow as a prediction interval.
- Small cantons have about 50 personas. Canton yes shares there are noisy (standard error about
  7 points).
- The persona model knows votes before June 2026. Backtests on those votes are inflated.
- Temperature cannot be set on the persona model. Answer variation comes from the personas only.
- The model may also know pre-cutoff campaign coverage of the four proposals (for example the
  parliamentary debates). This is not leakage of the result, but it is information beyond the
  prompt.

## Statistical model
- Canton demographics are measured in 2025 and applied to all past votes, unless historical
  series are added.
- The interval comes from past forward validation residuals and assumes that future errors look
  like past ones.

## Benchmark
- The SRG poll has a mean survey day of 7 November, three weeks before the vote. It measures
  opinion at that time, not a forecast.
- For two proposals the undecided share is not stated in the article and is computed as
  100 - yes - no.

## Data
- Party recommendations for the four proposals are taken from Swissvotes and were not checked
  against the party websites.
- The English admin.ch pages could not be downloaded by script (HTTP 403).

## Added on 22 November (M1 and M2)
- The statistical model is weak. Forward validation 2018 to 2026 (75 proposals): mean absolute
  error 7.6 points, against 8.8 for the legal-form mean and 8.2 for camp strength alone. Its 95
  percent interval is about 41 points wide. It calls the outcome correctly in 80 percent of
  cases.
- The statistical model underestimates yes shares on average (bias -2.3 points).
- Canton demographics are those of 2025 for all past votes.
- The person who wrote the English prompt texts (the engineering assistant) had seen the SRG poll
  values and the results of all past votes. The texts follow a fixed recipe (translation of the
  booklet summary) to limit any influence, and Simone reviews them.
- The persona model was probably trained on text about the parliamentary debates of the four
  proposals (2025 and early 2026).
- Swissvotes and BFS disagree on the national result of vote 677 (30.16 against 30.25 percent).
- Recommendations of Lega and MCG are missing for the four proposals and appear in the prompt
  for past votes only.

## Added after the silicon backtest (22 November)
- The personas vote with their party's recommendation in 96 percent of cases. The silicon
  prediction is close to party-strength arithmetic and adds little beyond the recommendations.
- The bootstrap interval covered the actual result in 1 of 9 backtest votes. It must not be
  presented as a prediction interval.
- The model almost never lets a persona abstain (40 of 9,000). Turnout is not modelled.
- The model's "not known" answers in the knowledge probe do not prove that it has no knowledge of
  those votes.

## Added after the ablations (22 November)
- Without a party in the prompt, the other persona attributes carry almost no party signal: in
  ablation A the SVP and SP personas differed by 3.9 points on votes where the two parties
  recommend opposite sides (97.2 points with the party). Personas without a party give the
  model's own reading of a proposal, which follows neither a party nor the Federal Council
  (59 percent agreement). In ablation A that reading missed the two clean votes by 13.7 points
  on average. About 53 percent of the personas have no party, so the prediction depends on it.
- Without the recommendations in the prompt, personas still vote with their party's
  recommendation in 79 percent of answers, 80 percent on the two clean votes. The model knows
  the party lines on its own, so cutting the recommendations alone does not remove party-following.

## Party tie in prompt v2 (22 November)
- The shares of the party tie (47, 38 and 15 percent) come from Selects 2019, not 2023. The
  share of voters without a party has been rising, and post-election surveys over-represent
  people interested in politics. The true share without a party is probably somewhat above
  15 percent.
- The same shares apply in every canton, to every party and to every age and sex. Since the
  1970s party identification has fallen for all major parties except the SVP, and people
  without a party are more often young and female (LIVES summary of Tresch, Rennwald and
  Lauener 2023). Both are lost.
- The second party is weighted by canton strength, so large parties are drawn more often: in
  the final set SP personas get the FDP as second party 40 times and the Greens 56 times.
- Personas of small parties without recommendations (other, LPS, CSP) get no second party and
  no party recommendation.

## Prompt v3 (22 November)
- v3 was made official after its backtest, against the first condition of the rule written
  before the run (docs/decisions.md). Prompt v1 is reported next to it.
- The probabilities are pulled towards the middle: 91 percent lie between 20 and 80. Votes with
  a low yes share come out too high (Citizen Service Initiative 24 against 16 percent) and the
  yes shares of different parties lie too close together. Mean bias on the backtest +4.0 points.
- The strength of the party tie barely changes the answers: personas close to a party, a little
  closer and without a party give almost the same average probability.
- The bootstrap interval is 1.9 points wide and covered 1 of 9 backtest results. It must not be
  shown as a prediction interval; an interval from the backtest errors is needed.
- The national error of v3 equals that of v1 within noise; the gain is in the canton results.

## Prompt v4, not adopted (22 November)
- Adding the real attitudes of matched ESS respondents made the personas use them in the expected
  direction, but the predictions got worse: national error 7.61 instead of 6.15, canton error
  9.14 instead of 7.69 (worse on all nine votes), bias +5.3. The ESS answers come from all
  citizens of a party, not only from those who vote, and longer persona texts have been found to
  move simulated electorates to the left (Li et al. 2025); which of the two caused it is not known.

## Prompt v4 with Sonnet, official (22 November)
- On the two clean backtest votes Sonnet-v4 is worse than Haiku-v3 (mean error 7.73 against 5.65);
  its overall advantage rests on the seven possibly contaminated votes. Two votes cannot settle this.
- Its national errors still correlate with those of the statistical model (0.75): both approaches
  largely use the same information, the recommendations.
- Large single misses remain: vote 679 (64.0 against 50.4) and the population initiative 686
  (31.0 against 45.2).
- The model was chosen among five prompt and model variants tested on the same nine votes; each
  had a rule written before its run, but the reported backtest error of the chosen variant is
  still optimistic.

## Turnout weighting (22 November)
- The chance of voting comes from the ESS question on the last national election, which people
  over-report (69 percent say they voted). Only the differences between age and education groups
  are used. It is the same for every proposal: mobilisation that differs between proposals is not
  modelled.
- Its effect on the backtest is small (0.1 points on the national error, at most 0.7 points on one
  vote), because age and education change the persona answers much less than party and attitudes do.

## Persona explorer (23 November)
- 234 of the 12,000 reasons of the official run write some accents as two characters, for
  example "Ă©" for "é" or "ĂȘ" for "ê": the UTF-8 bytes of the letter shown in a single-byte code
  page. The model wrote them like that, in several code pages, often next to correct accents in the
  same sentence. The cache stays unchanged. `src/export_web.py` repairs the explorer copy word by
  word: a reading is used when it gives an accented French, German or Italian letter and the word
  is known from the clean reasons, or it is the only reading and no known word contradicts it, or
  the other pairs of the same reason point to its code page. 222 reasons are repaired, 12 keep
  some pairs as written because no rule decides them (for example "mÃame" for "même").
- About 20 further reasons contain single-character slips that are not double encoded, for
  example "trÚs" for "très" or "mˆme" for "même". They are shown as written.
- The mean yes probability in the explorer is a plain mean of the personas shown. It is not the
  prediction, which weights cantons by their share of the votes and personas by turnout.

## Class poll (23 November)
- One answer per phone is enforced only by the browser (`localStorage`). A private window or a
  second browser can answer again. By design there is no IP or device check.
- The summary is public. Someone who reads it just before and just after a single new answer
  learns that person's votes, and from the change in the prediction roughly their cell. Rounding
  the prediction to whole percent makes this harder but does not prevent it. Closing the poll
  before the results are revealed would prevent it and is not built.
- The class is not a sample of Swiss voters, and many classmates cannot vote in Switzerland. The
  comparison with the national result illustrates the method and measures nothing.
- The class answers after the vote of 29 November and knows the result. "How would you have voted" is asked with hindsight.
- The lookup table (`web/data/class_lookup.json`, 29 November) maps parties to left, centre and right by judgement. Ten of the 64 cells, all for Italian-speaking Switzerland, have fewer than 10 simulated voters and use the mean over all ages. With about twenty answers a close prediction can be luck.
- The predicted class vote rests on three coarse categories. Everything else about a person is
  ignored, and the cells `abroad` and "rather not say" have no persona counterpart; what they
  contain is a modelling choice.
- Access logs of the reverse proxy (Traefik) on the server are outside the poll code. If they
  are switched on, they hold IP addresses of the requests to `/api`.

## Added on 23 November (statistical model)
- Five improvements were tried and none beat the simple model measurably (docs/model_handover.md).
  The average miss of about 8 points is close to what published poll-free models achieve.
- The downward bias (-2.3 points on 2018 to 2026) stays in the official model. A shift learned
  from past errors removes most of it but flips several close calls to the wrong side, so it is
  reported only as a sensitivity variant.
- For proposals where FDP and SVP both oppose the Federal Council (as for the AHV VAT proposal,
  690), the simple model was too high on 19 earlier votes (bias +3.7). The variant with coalition
  flags corrects this; it gives 54.9 instead of 56.5 for 690.
- With 75 to 100 validation votes, a difference in mean absolute error below about 0.5 points
  cannot be told apart from noise.
- The combined forecast (50/50 average of silicon and statistical model) has an interval from nine
  backtest votes only. On these votes the statistical model did better than on its 75 test votes
  (MAE 5.6 against 7.6), so the interval is probably too narrow.

## Model research round (24 November)
- 25 candidates were tested on the same votes. Each had a rule written before its run, but with
  that many tries one could pass by chance. None did.
- The economic series (SMI, jobless rate, consumer sentiment) have one value per vote date, so
  they rest on 67 dates, not on 175 votes.
- The media tests are exploratory: the series starts in 2013, so 2018 to 2026 serves both to
  judge and to report. The media sample of fög changed three times. We divide each count by the
  median of earlier votes of the same sample period, which is a rough fix.
- The turnout result (error 6.3 to 4.8 points with media coverage) rests on 22 vote dates. Media
  coverage and turnout may both follow public interest, so it is a forecast signal, not a cause.
- The turnout forecast for 29 November uses the fög interim report (nine campaign weeks) and
  assumes the four proposals keep their position relative to the median proposal. The signature
  speed of three proposals is missing in Swissvotes and replaced by the historical mean.
- The link between turnout and the yes share by type of vote is a plain correlation over dates
  that differ in many ways.
- The literature summary in docs/model_research.md comes from one search on 24 November. Effect
  sizes were not rechecked against the papers a second time.
- The sponsor camp is coded by a keyword list on the German sponsor text of Swissvotes, not by
  hand. 51 texts match no camp and 36 match more than one. Environmental and animal protection
  groups count as "left and green", which is a judgement. Nobody checked the 287 codings one by one.
- Complexity is only approximated by the number of policy fields and the title length. The test
  says nothing about a real count of subjects per proposal.

## Model with poll (24 November)
- Scored on 33 proposals on 12 vote dates, September 2022 to September 2026, with the polls of one institute. The gain of about 2 points is clear in this period; it is not shown for other periods.
- The recalibration shifts the poll down by its past overshoot. In the period it learned from, many initiatives lost support late. A date on which that does not happen is forecast too low.
- A forecast that contains the poll cannot be compared with the poll as an independent forecast.
- The label map from poll labels to votes was written by hand (56 entries). A wrong entry would attach a poll to the wrong vote; the check against 13 polls from SRF covers the last five vote dates only.

## Coded proposal properties (25 November)
- A language model coded the properties from the title alone. It knows how the votes before June 2026 ended, so the coding can carry hindsight; only two votes are free of that.
- Titles say little. Single codings are wrong, for example the War Materiel Act as a restriction. Nobody checked the 344 codings one by one.

## Extra backtest votes and contamination (25 November)
- The simulated voters miss by 4.5 points on 15 votes of 2023 and 2024, by 5.0 on 10 votes of 2025 and early 2026, and by 7.8 on the two votes after the language model's knowledge cutoff. The older and better known a vote, the better they look. Any backtest number for them on votes before June 2026 is an upper bound on their skill, not a measure of it.
- The texts of the 18 extra votes were written from the booklets on 25 November, after the first 13. Simone accepted them on 29 November, after their backtest had run.

## Post hoc check without recommendations (6 December)
- The argument texts come from the Federal Council's booklet. Some lines name the position of the Federal Council and Parliament, for example "For the Federal Council and Parliament the initiative goes too far". The run with `--no-recs` removes the recommendation block and the party line, not these lines. Two of the 20 smoke answers quoted them.
- The neutral texts (`config/proposal_texts_neutral.yaml`) were written after the vote and not reviewed by Simone. They change only who argues in 8 lines; the summaries still say that Parliament decided the AHV financing and the War Materiel Act, which is what those proposals are.
- The check used 1001 of the 3000 personas. With these personas the official run gives 66.3, 41.5, 36.6 and 50.6, within 1.1 points of the full sample.
