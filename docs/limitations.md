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
