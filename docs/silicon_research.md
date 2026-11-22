# What others found when simulating voters with language models

Collected on 22 November 2026 to choose the next iteration of the silicon sample. Short
summaries, not full reviews. Numbers are quoted from the papers; preprints are marked.

## Our problem in one paragraph

Prompt v1 (every persona has a party, every party's recommendation): personas follow their
party in 96 percent of answers; national error 6.4 points on nine backtest votes. Prompt v2
(Selects party tie, own party only): party-following 90 percent, better canton pattern
(correlation 0.62 instead of 0.55), but national error 10.6 points and a bias of -6.9 points:
where the party tie is weak, the model's own reading leans towards No.

## Findings

| Paper | What they did | What matters for us |
|---|---|---|
| Argyle et al. 2023, *Out of One, Many*, Political Analysis ([arXiv 2209.06899](https://arxiv.org/abs/2209.06899)) | GPT-3 with first-person backstories of real ANES respondents (party ID, ideology, political interest, church attendance, demographics). Vote read from the next-token probability, not a sampled answer. | Very accurate overall (tetrachoric correlation 0.90 to 0.94), almost perfect for strong partisans (agreement 0.97), weak for weak partisans (0.74 to 0.82) and pure independents (0.53 to 0.62). The party cue does most of the work. This is exactly our pattern: v2 adds weak partisans and independents, where models are weakest. |
| Barmettler 2026, *Progressive in Principle, Centrist in Practice* (preprint, [arXiv 2606.00048](https://arxiv.org/html/2606.00048)) | Nine frontier models vote Ja or Nein on 48 Swiss federal referenda 2021 to 2026 from the booklet text, no personas. | Some models vote Nein on 83 to 94 percent of referenda, the same for progressive and conservative proposals: change-aversion, not ideology. Models agree most with the Centre and FDP. Adding the full pro and contra text rarely changes the vote. Prompt language does not reproduce the real language divide. Haiku was not tested. |
| Kreutner, Lutz and Strohmaier 2026, EACL Findings ([arXiv 2506.11798](https://arxiv.org/abs/2506.11798)) | 710 members of the European Parliament simulated on 47 roll-call votes from short attribute personas. | Party is by far the strongest attribute. Asking for reasoning before the vote improved the large model (weighted F1 0.772 to 0.793). Official press summaries biased the model towards one side, so they used balanced pro and contra speeches. Simulated party cohesion was only slightly higher than real. |
| Lee et al. 2026, *Data-Driven Personas for Survey Simulation* (preprint, [arXiv 2610.05828](https://arxiv.org/html/2610.05828)) | Persona agents answer survey questions; compares a stated probability distribution per agent with a single chosen option. | Stated probabilities, averaged over agents, "consistently outperform" counting single choices. Counting single choices gives peaked distributions in which minority views vanish. Size of the gain only in a figure. |
| Özkan 2026, *Distribution-First Population Simulation* (preprint, [arXiv 2607.18310](https://arxiv.org/html/2607.18310v1)) | Independent persona agents versus one call that states the population distribution, Turkish survey data, three models. | Independent agents collapse onto the model's favourite answer (85 percent of items). Temperature does not help. Stated distributions over-correct and need a calibration step. Backstories written by the model made fidelity worse; real-data attributes made it better. |
| Li et al. 2025, *LLM Generated Persona is a Promise with a Catch* (preprint, [arXiv 2503.16527](https://arxiv.org/abs/2503.16527)) | About one million personas with more and more model-written detail, simulated on US elections. | The more detail the model writes itself, the further the simulated electorate moves to the left. Attributes sampled from real statistics are safe. Asking for neutrality did not help. |
| von der Heyde, Haensch and Wenz 2025, Social Science Computer Review ([arXiv 2407.08563](https://arxiv.org/abs/2407.08563)) | GPT-3.5 personas from the German election study. | Captures broad partisan tendencies, misses the other factors; biased towards Greens and Left. |
| Bisbee et al. 2024, *Synthetic Replacements for Human Survey Data?*, Political Analysis ([doi 10.1017/pan.2024.5](https://www.cambridge.org/core/product/B92267DC26195C7F36E63EA04A47D2FE)) | ChatGPT personas from the US election study. | Synthetic answers have far less variance than real ones and change with small wording changes and model updates (secondary summary, not checked against the full text). |

Not useful: an ETH Zurich page titled *Can LLMs Forecast Swiss Referendum Outcomes?* is a
thesis advertisement without results.

## What this suggests for our setup

1. **Ask for a probability, not a vote.** Each persona states how likely it is to vote yes
   (0 to 100). Average the probabilities instead of counting yes answers. This removes the hard
   0 or 1 that makes party blocks vote as one. As far as we know, the Claude API does
   not return token probabilities (not checked against the docs yet), so the stated percentage
   is the available form.
2. **Reason first, then answer.** Put the one-sentence reason before the choice.
3. **Measure the model's own No lean.** Ask the model without any persona on the nine backtest
   votes. If it votes No on most of them, the bias is in the model, as Barmettler found for
   other models, and a persona wording will not remove it.
4. **Correct the lean only with care.** A post-hoc offset fitted on nine votes is one
   parameter, but it is fitted on the same votes we evaluate on.
5. **Keep personas to real-data attributes.** No model-written backstories. Extra attributes
   such as religion or political interest help only if they come from real data.
6. **Expect weak partisans to stay the weakest part.** Every study shows this.
