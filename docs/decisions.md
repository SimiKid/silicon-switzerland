# Decisions

Every methodological decision with date and a one-line reason.

| Date | Decision | Reason | Decided by |
|---|---|---|---|
| 2026-11-20 | Poll conversion: poll yes share = yes / (yes + no) | Makes the poll comparable with a yes share of valid votes. Fixed before the vote. | Simone (brief) |
| 2026-11-20 | Spending cap USD 50 for persona API calls | Budget | Simone (brief) |
| 2026-11-22 | Recommendations for both approaches are taken from Swissvotes, cross-checked with the official booklet | One source, already coded, covers past votes and the four proposals | proposed |
| 2026-11-22 | Raw downloads are committed to the repository | Small files, teammates can reproduce without re-downloading, hashes stay valid | proposed |
| 2026-11-22 | Git: work on branches, pull requests into `main`, one-line Conventional Commits | Team rule | Simone |
| 2026-11-22 | Persona model `claude-haiku-5-5`, thinking off, effort low | Cheapest current model, cutoff June 2026 documented | Simone |
| 2026-11-22 | Education: distribution of the BFS major region (Swiss citizens 15+, 2025) applied to every canton of that region | No canton table for Swiss citizens found | Simone |
| 2026-11-22 | Party preference: every persona gets a party drawn from the canton's 2023 National Council strengths | Participants in federal votes resemble election voters more than non-voters | Simone |
| 2026-11-22 | Final run: 3,000 personas, floor of 50 per canton, rest proportional to canton weight | Cost is not a limit, sampling error 0.9 points nationally | Simone |
| 2026-11-22 | Simone reviews the English proposal texts before the first paid run | Texts are translated and shortened by the assistant from the German booklet | Simone |
| 2026-11-22 | M1 and M2 both due 22 November | Brief was two days behind the calendar | Simone |
| 2026-11-22 | Hosting: static files served by nginx in a Docker Compose stack on Simone's home server, deployed from git by Dockhand, at https://siliconswitzerland.simimartinecz.ch | Existing setup of the server | Simone |
| 2026-11-22 | The freeze commit goes through a reviewed pull request like every other change | Team rule, a teammate reviews on Friday before 18:00 | Simone |
| 2026-11-22 | The first commit (M0) is pushed as the initial `main` of the new GitHub repository. All later changes use branches and pull requests. | A new repository needs a base branch for pull requests | proposed |
| 2026-11-22 | Canton weights: share of valid votes per canton, averaged over the last 12 proposals before the vote being predicted | "Recent federal votes" made concrete. Using only earlier votes keeps backtests honest. | proposed |
| 2026-11-22 | National result of a past vote = valid-vote weighted mean of the canton results | One definition for all votes. Differs from the Swissvotes figure by at most 0.02 points, except vote 677 (0.09). | proposed |
| 2026-11-22 | Statistical model: ridge regression, training window from 1990, penalty 3000 | Lowest forward validation error on the selection period 2005 to 2017 among windows 1971, 1981, 1990, 2000 and five penalties | proposed |
| 2026-11-22 | Statistical model interval: 2.5 and 97.5 percent quantiles of the forward validation errors 2005 to 2026 | Empirical, no distribution assumed | proposed |
| 2026-11-22 | Prompt texts: English translation of the booklet's two "In Kürze" pages, same recipe for every vote. Three points per side. | Least editorial freedom for the translator, balanced by construction of the booklet | Simone (texts approved 2026-11-22) |
| 2026-11-22 | The order of the two argument blocks alternates by a hash of persona and vote | Balances order effects, reproducible | proposed |
| 2026-11-22 | The persona always states a choice, also when it abstains | Gives the "every persona votes" sensitivity check without extra calls | proposed |
| 2026-11-22 | Silicon backtest set: votes 677 to 681 and 686 to 689 (9 proposals). The five proposals of 8 March 2026 are left out. | Time. The March set includes a counter-proposal with tie-break question. | proposed |
| 2026-11-22 | The dashboard shell, Dockerfile and compose.yaml are pushed straight to `main` without a reviewed pull request | Simone's explicit instruction for the first deploy. The rule stays in force for everything else. | Simone |
| 2026-11-22 | Website in German, French, Italian and English. Full titles from the BFS result file, short names from the admin.ch overview pages. English has no official short names and shows full titles. | Official wording in every language, nothing translated by hand except the interface text | Simone |
| 2026-11-22 | Rule relaxed: the official silicon configuration may change after the backtest diagnostics. It is fixed before any run on the four proposals. The approved prompt of 22 November is also run on the four proposals and reported as a comparison. | The personas follow their party's recommendation in 96 percent of answers, so the prediction is close to a baseline. Simone allowed Ben to relax the starter rules to improve the model. The four proposals stay an untouched test. | Ben (with Simone's go) |
| 2026-11-22 | Two ablations on the nine backtest votes, with the approved prompt and the 1,000 backtest personas: A without party in the persona, B without the recommendations block. No run without both. | A shows how voters without a party behave, B shows whether the model knows the party lines without the list | Ben |
| 2026-11-22 | Decision rule, fixed before the runs. Ablation B: if more than 85 percent of answers still follow the party's recommendation, change the party wording first and keep the recommendations block. If less than 70 percent, also cut the block to Federal Council, Parliament and the persona's own party. From 70 to 85 percent, do both. | Written before the results, so the results cannot steer the reading | Ben |
| 2026-11-22 | Decision rule, fixed before the runs. Ablation A: SVP minus SP gap (`svp_sp_gap`, mean over votes with opposite recommendations). Below 10 points: the other attributes carry almost no party signal, so the share of no-party personas moves the result mechanically; this goes into the limitations. 10 to 20 points: weak signal, reported. 20 points or more: real signal, reported. | Shows how the no-party personas will behave | Ben |
| 2026-11-22 | The national error of the ablations is reported but no decision uses it. Ablations never run on the four proposals. | Nine votes, seven possibly known to the model, cannot rank variants | Ben |
| 2026-11-22 | No-party personas: in each canton, the share of personas without a party equals the 2023 non-turnout in the National Council election (BFS `px-x-1702020000_101`). Replaces the entry "every persona gets a party". | Official count per canton. Selects 2019 (FORS Guide No. 12: voters 47 percent close to a party, 38 percent a little closer, 15 percent none) was not used: older than wanted, and post-election surveys over-represent people interested in politics. | Ben |
| 2026-11-22 | In the prompt, the party is a leaning that does not decide every vote. Wording to be approved by Ben. | The approved wording made personas follow their party almost always | Ben |
| 2026-11-22 | Commit messages: Conventional Commits header, then plain paragraphs, a "Technical:" list and a "Checked:" line. Replaces the one-line rule. | Easier to follow the reasoning of each change | Ben |
| 2026-11-22 | Ablation results applied by the rules: B gives 79.2 percent party-following (70 to 85), so both the party wording and the recommendations block change. A gives an SVP minus SP gap of 3.9 points (below 10), so it goes into the limitations. | Rules fixed in 9f87c18 before the runs | Ben |
