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
