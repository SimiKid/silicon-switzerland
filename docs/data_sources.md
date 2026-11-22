# Data sources

All files were downloaded on 2026-11-22 and are stored unedited in `data/raw/`.
Hashes are SHA-256. Recompute with `shasum -a 256 <file>`.

## Swissvotes

Licence CC BY 4.0. Source page: https://swissvotes.ch/page/dataset

| File | URL | SHA-256 | Use |
|---|---|---|---|
| `swissvotes/swissvotes_dataset.csv` | https://swissvotes.ch/page/dataset/swissvotes_dataset.csv | `52a2d219521d5e03768084f1aff5ee20ab624ce9d3f8118e0ba3fa1290c3066e` | Past votes: results, canton results, recommendations, legal form, policy area. Recommendations for the four proposals. |
| `swissvotes/codebook-de.pdf` | https://swissvotes.ch/page/dataset/codebook-de.pdf | `8f2911a0f18e5d4f96ed4a5e1968cfbeab1fb2eb91e31bec2c90b0ceee6c4767` | Column definitions |
| `proposals/abstimmungsbuechlein_2026-11-29_de.pdf` | https://swissvotes.ch/vote/690.00/brochure-de.pdf | `391b1f2941820c9859b0fef5ac6dd366e325076ebd125f0c5ecd763fea428be2` | Official explanations of the Federal Council (German, 64 pages): neutral description, arguments of both sides, recommendations |

Format: semicolon separated, UTF-8 with BOM, 719 rows, 874 columns. Missing values are `.` or empty.

Columns we use (meaning taken from the codebook):

| Column | Meaning |
|---|---|
| `anr`, `datum` | Vote number, date (dd.mm.yyyy) |
| `rechtsform` | 1 mandatory referendum, 2 optional referendum, 3 popular initiative, 4 direct counter-proposal, 5 tie-break question |
| `d1e1` to `d3e3` | Up to three policy areas, three levels each |
| `br-pos`, `bv-pos`, `nr-pos`, `sr-pos` | Position of Federal Council, Parliament, National Council, Council of States (1 for, 2 against, 3 none) |
| `nrja`, `nrnein`, `srja`, `srnein` | Votes in the two chambers |
| `p-<party>` | Party recommendation: 1 yes, 2 no, 3 none, 4 blank, 5 free vote, 9999 party does not exist |
| `pdev-<party>_<canton>` | Deviating recommendation of a canton section |
| `w-<party>` | National vote share of the party at the last National Council election before the vote |
| `ja-lager`, `nein-lager` | Sum of the vote shares of the parties recommending yes or no (national) |
| `volkja-proz` | National yes share in percent of valid votes |
| `volk`, `stand`, `annahme` | Popular majority, canton majority, legal outcome |
| `<kt>-japroz` | Canton yes share in percent (26 columns) |
| `<kt>-gultig`, `<kt>-berecht` | Valid votes and eligible voters per canton |

## BFS vote results

Dataset "Echtzeitdaten am Abstimmungstag zu eidgenössischen Abstimmungsvorlagen".
Terms of use: opendata.swiss "terms_ask" (free use, commercial use needs permission).
Documentation: https://bfspoku.github.io/wd-poku/codebook_popvotes.html

| File | URL | SHA-256 | Use |
|---|---|---|---|
| `bfs/ckan_package_show.json` | https://ckan.opendata.swiss/api/3/action/package_show?id=echtzeitdaten-am-abstimmungstag-zu-eidgenoessischen-abstimmungsvorlagen | `f6a09ce6f7dc50510ba8d01dc2535ef8945583b3716bcd677b900dd07b86aef7` | List of 137 result files, 1981 to 2026 |
| `bfs/sd-t-17-02-20260927-eidgAbstimmung.json` | https://ogd-static.voteinfo-app.ch/v1/ogd/sd-t-17-02-20260927-eidgAbstimmung.json | `a73eaa0b9571af73d1d65ec77a7f19f25ba99ca3a8b874e4a954a0c13820e737` | Past vote, used to confirm the structure and to test `evaluate.py` |
| `bfs/sd-t-17-02-20261129-eidgAbstimmung.json` | https://ogd-static.voteinfo-app.ch/v1/ogd/sd-t-17-02-20261129-eidgAbstimmung.json | `3dc8f8838d4a1152231a48d4c1b3e0ae3fa5f1c9234d635bf944ce7040543274` | Placeholder for 29 November (all results null). Download again after the vote. |

Structure: `schweiz.vorlagen[]` with `vorlagenId`, `vorlagenArtId`, `doppeltesMehr`, `resultat`
(`jaStimmenInProzent`, `jaStimmenAbsolut`, `neinStimmenAbsolut`, `gueltigeStimmen`), `staende`, and
`kantone[]` (26 entries) with the same `resultat` block, plus districts and municipalities.

## BFS canton data

| File | Table | Reference year | SHA-256 | Use |
|---|---|---|---|---|
| not yet downloaded | STAT-TAB `px-x-0102010000_101`: permanent resident population by year, canton / district / municipality, citizenship category, sex, single year of age. API: https://www.pxweb.bfs.admin.ch/api/v1/de/px-x-0102010000_101/px-x-0102010000_101.px | 2010 to 2025, we use 2025 | n/a | Swiss citizens aged 18+ by canton, age and sex (joint). With the municipality file below also urban or rural and language region. |
| `bfs/gemeinde_levels_2026-01-01.csv` | Spatial typologies per municipality, BFS municipality application. https://www.agvchapp.bfs.admin.ch/api/communes/levels?date=01-01-2026 | Municipalities as of 1 Jan 2026. `STALAN2020` urban/rural typology 2020 (3 classes), `SPRGEB2020` language region 2020 (4 classes) | `1d68b882f68753e6b9667ec630035db5585c467338a2fc400da49335230f8776` | Urban or rural type and language region of each municipality (2,110 rows, 26 cantons) |
| `bfs/px-x-1702020000_104_parteistaerke_2023.csv` | STAT-TAB `px-x-1702020000_104`: National Council elections, party votes, fictitious voters and party strength, Switzerland and cantons | 2023 in this file. The table holds 1971 to 2023. | `5cef22ba99fba54a8d80c39e8b3d6fba2ec8992f289c13b18d25acf2a16743a4` | Party strength per canton. This first download holds "fictitious voters" only. Download "Parteistärke in %" for all election years in M1. Encoding Latin-1. |
| not yet downloaded | STAT-TAB `px-x-1702020000_101`: National Council elections, eligible voters, voters, turnout | 1971 to 2023 | n/a | Turnout 2023 per canton (optional, for a "no party" persona share) |
| `bfs/grossregionen_bildungsstand_nationalitaet_36890552.xlsx` | T 03.02.00.04.01.01: education level of the permanent resident population by major region and nationality (SAKE). https://dam-api.bfs.admin.ch/hub/api/dam/assets/36890552/master | 2010 to 2025, sheet `Suisses-Annuel`, Swiss aged 15+ | `e9af73be0b7ff8c52d0c0a919cabb7e2a8ecc24075d6d90f4c261ecaf0772908` | Education of Swiss citizens. **Only by 7 major regions, not by canton.** See open point in the design proposal. |
| `bfs/je-f-01.08.01.02_langues_principales_canton.xlsx` | T 01.08.01.02: main languages by major region and canton (structural survey), French edition. https://dam-api.bfs.admin.ch/hub/api/dam/assets/36399483/master | 2010 to 2024 | `f8784579efeda26960285de2c0e7527c64d5d17f5a7f1a34f51ee1fe90aa41c5` | Main language by canton. Population: all permanent residents aged 15+, not only Swiss citizens. Kept as a fallback. The language region from the municipality file is preferred. |

Terms of use of the BFS tables: opendata.swiss "terms_by" (free use, source must be named) for
the Excel tables. STAT-TAB: BFS terms, source must be named.

Not found: a current table of the highest completed education by canton restricted to Swiss
citizens. The STAT-TAB tables `px-x-4002000000_161` and `px-x-4003000000_161` have education by
municipality and citizenship, but only for the censuses 1990 and 2000.

## SRG poll, second wave

Copyright SRF. Used as quoted figures with source.

| File | URL | SHA-256 |
|---|---|---|
| `srg/srf_wave2_1.html` | https://www.srf.ch/news/zweite-srg-umfrage-finanzierung-13-ahv-jetzt-doch-ein-kleiner-nein-vorsprung | `2d9659cdc2dddc8dfb78b1aa64760132ef6286663df872f9284ac3ab7fdf1263` |
| `srg/srf_wave2_2.html` | https://www.srf.ch/news/zweite-srg-umfrage-kriegsmaterialgesetz-pattsituation-mit-leichtem-ja-vorteil | `f6ae38e9b7d59af4f4ca391482927323a683c4a079a012fcd7de9dcd31cb8722` |
| `srg/srf_wave2_3.html` | https://www.srf.ch/news/zweite-srg-umfrage-feuerwerksinitiative-ja-anteil-schrumpft-erfolgschancen-nicht | `7013e794bf51c250f3c71d9892394a7030976d5cddee92f0a3752fa8f1e6a9fd` |
| `srg/srf_wave2_4.html` | https://www.srf.ch/news/zweite-srg-umfrage-deutlicher-nein-trend-bei-der-initiative-gegen-die-heiratsstrafe | `24a786d12507f7d5625aad9af6c2ceae99d68b8acd9291ded940dfa43248a3b5` |

Values in `data/benchmarks/srg_wave2.yaml`.

## Not obtained

- The English admin.ch pages of the four proposals: the server answers scripted requests with
  HTTP 403. The same content is in the booklet PDF.
- VOX post-vote surveys (SWISSUbase): access not granted. Not used.

## Model documentation

- Model ID, knowledge cutoff: https://platform.claude.com/docs/en/about-claude/models/overview (read 2026-11-22)
- Prices: https://platform.claude.com/docs/en/about-claude/pricing (read 2026-11-22)
