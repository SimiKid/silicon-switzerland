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

Voting booklets (URL pattern `https://swissvotes.ch/vote/<number>.00/brochure-de.pdf`, numbers 677, 678, 680, 683, 686, 688, 690):

| File | SHA-256 |
|---|---|
| `proposals/abstimmungsbuechlein_2023-06-18_de.pdf` (vote 662, downloaded 2026-11-25) | `84cee11c92a75e92348e1a08c8bdf845f3f9be873097dd4da51f553d4399a1f2` |
| `proposals/abstimmungsbuechlein_2024-03-03_de.pdf` (vote 665, downloaded 2026-11-25) | `53c7cc72c28f80969ed56d7813ad8c05e505b1817923418d0dfa45368a6bd07e` |
| `proposals/abstimmungsbuechlein_2024-06-09_de.pdf` (vote 667, downloaded 2026-11-25) | `b5ced6e09502bf5956ce6219c8332a1611566b19a8d8ff7ddf3beb6c44924f92` |
| `proposals/abstimmungsbuechlein_2024-09-22_de.pdf` (vote 671, downloaded 2026-11-25) | `d8e0047ae589df3bdaa91c93fcb0f6dd0cbb5e36f7aab00fe293ad996a9bfed4` |
| `proposals/abstimmungsbuechlein_2024-11-24_de.pdf` (vote 673, downloaded 2026-11-25) | `f5d6a20633d371e6452e13e78b589c6e69965dce709eb6098213d42c220c493c` |
| `proposals/abstimmungsbuechlein_2025-02-09_de.pdf` | `3d5e7a10a8b3b67e6c1dfd069746a735e6b150933537ef292a757c91505ccbca` |
| `proposals/abstimmungsbuechlein_2025-09-28_de.pdf` | `c279d9f7ff9961a706a7e5631d67f7bad30578b582eda8ccd3b05f64262f3a61` |
| `proposals/abstimmungsbuechlein_2025-11-30_de.pdf` | `dcc85c00d34f7a40a9bd87026c35ebf4ffc778515286b30a5ff9109d5d8e0b2e` |
| `proposals/abstimmungsbuechlein_2026-03-08_de.pdf` | `f63141cf7e25dae2ae9b3efe631286a15963bc8bad43a5b0ed379d2b977cc73a` |
| `proposals/abstimmungsbuechlein_2026-06-14_de.pdf` | `1867b70021509f17792b0b0e5f3b0a093b383de02536aa66de513609d17e3610` |
| `proposals/abstimmungsbuechlein_2026-09-27_de.pdf` | `6d27a4c6c5ed0e8583a49864979dcc2ddeeb4c65e895b97a2df3fa1d089dbc15` |
| `proposals/abstimmungsbuechlein_2026-11-29_de.pdf` | `391b1f2941820c9859b0fef5ac6dd366e325076ebd125f0c5ecd763fea428be2` |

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

All result files in the repository (URL pattern `https://ogd-static.voteinfo-app.ch/v1/ogd/<file name>`). Swissvotes has no canton results after 3 March 2024, so the files from June 2024 on supply the canton results of those votes.

| File | Vote day | SHA-256 |
|---|---|---|
| `bfs/sd-t-17-02-20240609-eidgAbstimmung.json` | 2024-06-09 | `7bf3e268c46ed9c19cf6fdd97611155e739381bd501acbf9678361365431bec1` |
| `bfs/sd-t-17-02-20240922-eidgAbstimmung.json` | 2024-09-22 | `fb09870c326bfc9199e5b53d3f85b8387285fd59168dfafe7cadca24b3497668` |
| `bfs/sd-t-17-02-20241124-eidgAbstimmung.json` | 2024-11-24 | `ad04ad35c9ecb6bebc08ac2b60942b06a368f641bdcb38262dbb78a611bb891d` |
| `bfs/sd-t-17-02-20250209-eidgAbstimmung.json` | 2025-02-09 | `8f233cbe90608a3635461c036033a9549515c6b21feb8c2134062252661e50c8` |
| `bfs/sd-t-17-02-20250928-eidgAbstimmung.json` | 2025-09-28 | `f6d28110a13f9754e8b50d2288075e5f9a3aad4665d6128a0f93aad485f6fba3` |
| `bfs/sd-t-17-02-20251130-eidgAbstimmung.json` | 2025-11-30 | `fb67ce111645b5ad3f65217cf71b05e84c47501858217ac6595ef4c9432e3d54` |
| `bfs/sd-t-17-02-20260308-eidgAbstimmung.json` | 2026-03-08 | `e5432f8301cc5bcd233a29545f7492e09c08ef308795830d5e3ad911c31f1e31` |
| `bfs/sd-t-17-02-20260614-eidgAbstimmung.json` | 2026-06-14 | `04a69f0d7b154ac63ee4a7090622b5808edbfc48c8862fbf366cd32293cc1b58` |
| `bfs/sd-t-17-02-20260927-eidgAbstimmung.json` | 2026-09-27 | `a73eaa0b9571af73d1d65ec77a7f19f25ba99ca3a8b874e4a954a0c13820e737` |
| `bfs/sd-t-17-02-20261129-eidgAbstimmung.json` | 2026-11-29 | `3dc8f8838d4a1152231a48d4c1b3e0ae3fa5f1c9234d635bf944ce7040543274` |

Structure: `schweiz.vorlagen[]` with `vorlagenId`, `vorlagenArtId`, `doppeltesMehr`, `resultat`
(`jaStimmenInProzent`, `jaStimmenAbsolut`, `neinStimmenAbsolut`, `gueltigeStimmen`), `staende`, and
`kantone[]` (26 entries) with the same `resultat` block, plus districts and municipalities.

### Official result of 29 November 2026

| File | URL | Content | SHA-256 |
|---|---|---|---|
| `bfs/result_20261129_as_of_20261129T152557.json` | https://ogd-static.voteinfo-app.ch/v1/ogd/sd-t-17-02-20261129-eidgAbstimmung.json, downloaded 2026-11-29 about 17:00 | Result of the four proposals, national, cantons and municipalities. Timestamp in the file 2026-11-29T15:25:57, all cantons counted, `provisorisch: true` | `c03b8fb63a5b8916346858b61e3ea5b1b57a6ab64fadc56f4d1d1928a6a9d5fe` |

The same URL served the pre-vote file `bfs/sd-t-17-02-20261129-eidgAbstimmung.json` on 22 November (titles only). Each download is kept under its own name.

## BFS canton data

| File | Table | Reference year | SHA-256 | Use |
|---|---|---|---|---|
| `bfs/px-x-0102010000_101_swiss_18plus_2025.csv` | STAT-TAB `px-x-0102010000_101`: permanent resident population by year, canton / district / municipality, citizenship category, sex, single year of age. API: https://www.pxweb.bfs.admin.ch/api/v1/de/px-x-0102010000_101/px-x-0102010000_101.px | 2025 (table holds 2010 to 2025). Swiss citizens, permanent residents, ages 18 to 100+, by municipality and sex | `71b27278f2c060ac76e7a946d13b1053dd2e2ec1aa7434442594e58368eb2c34` | Swiss citizens aged 18+ by canton, age and sex (joint). With the municipality file below also urban or rural and language region. |
| `bfs/gemeinde_levels_2025-12-31.csv` | Spatial typologies per municipality, BFS municipality application. https://www.agvchapp.bfs.admin.ch/api/communes/levels?date=31-12-2025 | Municipalities as of 31 Dec 2025 (matches the population table; the 1 Jan 2026 state lacks 7 merged municipalities). `STALAN2020`: 1 urban, 2 intermediate, 3 rural. `SPRGEB2020`: 1 German, 2 French, 3 Italian, 4 Romansh | `a2fc9e70a3458d824c4341ad1d9d26b0d6e0a53e60c464ecc3f0f31edb0ae290` | Urban or rural type and language region of each municipality (2,115 rows) |
| `bfs/px-x-1702020000_104_parteistaerke_1971-2023.csv` | STAT-TAB `px-x-1702020000_104`: National Council elections, party strength in percent, Switzerland and cantons | 14 elections, 1971 to 2023 | `bb512a29eac9ed20b712c53845ea40ddb2483bfddcd8374301f3b8044b2f8714` | Party strength per canton at the last election before each vote. Encoding Latin-1. |
| `bfs/px-x-1702020000_101_wahlbeteiligung_1971-2023.csv` | STAT-TAB `px-x-1702020000_101`: National Council elections, eligible voters, voters and turnout in percent, Switzerland and cantons. API: https://www.pxweb.bfs.admin.ch/api/v1/de/px-x-1702020000_101/px-x-1702020000_101.px. Downloaded 2026-11-22. | 14 elections, 1971 to 2023. "..." marks elections without a ballot (silent elections) and Jura before 1979. Encoding Latin-1. | `454396bb4da6ca622828c3bebdfce913e89168183bd3cafe60b3e9cfa90827e7` | Share of personas without a party: 100 minus the 2023 turnout of the canton (national turnout 2023: 46.66 percent). Eligible voters include registered Swiss abroad. |
| `bfs/grossregionen_bildungsstand_nationalitaet_36890552.xlsx` | T 03.02.00.04.01.01: education level of the permanent resident population by major region and nationality (SAKE). https://dam-api.bfs.admin.ch/hub/api/dam/assets/36890552/master | 2010 to 2025, sheet `Suisses-Annuel`, Swiss aged 15+ | `e9af73be0b7ff8c52d0c0a919cabb7e2a8ecc24075d6d90f4c261ecaf0772908` | Education of Swiss citizens. **Only by 7 major regions, not by canton.** See open point in the design proposal. |
| `bfs/je-f-01.08.01.02_langues_principales_canton.xlsx` | T 01.08.01.02: main languages by major region and canton (structural survey), French edition. https://dam-api.bfs.admin.ch/hub/api/dam/assets/36399483/master | 2010 to 2024 | `f8784579efeda26960285de2c0e7527c64d5d17f5a7f1a34f51ee1fe90aa41c5` | Main language by canton. Population: all permanent residents aged 15+, not only Swiss citizens. Kept as a fallback. The language region from the municipality file is preferred. |

Terms of use of the BFS tables: opendata.swiss "terms_by" (free use, source must be named) for
the Excel tables. STAT-TAB: BFS terms, source must be named.

Not found: a current table of the highest completed education by canton restricted to Swiss
citizens. The STAT-TAB tables `px-x-4002000000_161` and `px-x-4003000000_161` have education by
municipality and citizenship, but only for the censuses 1990 and 2000.

## FORS, Swiss Election Study (Selects)

| File | URL | SHA-256 | Use |
|---|---|---|---|
| `fors/forsguide_12_measuring-party-affiliation.pdf` | https://forscenter.ch/wp-content/uploads/2020/12/forsguides_measuring-party-affiliation_final.pdf (Lutz and Lauener, FORS Guide No. 12, 2020) | `0fb6fa5e3296034676bafcedcb1e7b87f42cb4f11ac2280bf791537c9df9650e` | Party attachment of voters, Selects 2019 post-election survey, pages 14 and 15: 47 percent feel close to a party, 38 percent feel a little closer to one party than the others, 15 percent indicate no party (non-voters 18, 41, 41; all respondents 38, 39, 23). Questions in the CSES format, page 9. Sets the persona shares close, a little closer and none. |

Not used: the Selects 2023 figures. They are in the Selects dataset on SWISSUbase, which needs a
login. No published 2023 share was found.

## European Social Survey, round 11 (attitudes for prompt v4)

Licence CC BY-NC-SA 4.0, free for non-commercial use after registration at the ESS Data Portal
(https://ess.sikt.no). Source: ESS ERIC, ESS11 integrated file, edition 4.2.

| File | How to get it | SHA-256 | Use |
|---|---|---|---|
| `ess/ESS11e04_2/ESS11e04_2.csv` (and `ESS11e04_2 codebook.html`) | Log in at https://ess.sikt.no, open "ESS11 - integrated file, edition 4.2", download as CSV, unzip into `data/raw/ess/`. Downloaded 2026-11-22. | `4b0bfa73fa86bcf9f868b0a6145f96504a40d7e3f2deeb3e822555993ab32dc8` | Swiss citizens aged 18+ (cntry CH, ctzcntr 1): party closeness (clsprty, prtclhch), BFS major region (region CH01 to CH07), weight pspwght, and the answers copied into the v4 personas: lrscale, euftf, imwbcnt, trstprl, gincdif, wrclmch, rlgblg, rlgdnach, rlgdgr. |

Not in git: the raw file is 83 MB, and the derived respondent table `data/processed/ess_ch.csv`
holds survey answers. Each teammate downloads the file and runs `uv run python -m src.ess`. The
persona files of prompt v4 hold only the ESS respondent id (`ess_idno`), not the answers.

In git: `data/processed/turnout_propensity.csv`, 12 rows of aggregated turnout chances by age band
and education (no respondent rows), so the official turnout-weighted numbers can be rebuilt
without the ESS download. Derived from ESS11 edition 4.2 (ESS ERIC), licence CC BY-NC-SA 4.0.

## Model research round (24 November 2026)

Downloaded 2026-11-24 by `uv run python -m src.download`. Used only in `src/research.py`, not in
the official model.

| File | URL | Content | SHA-256 | Use |
|---|---|---|---|---|
| `snb/capchstocki.csv` | https://data.snb.ch/api/cube/capchstocki/data/csv/en (Swiss National Bank data portal, release of 2026-11-23) | Swiss stock indices, daily from 1989-01-03 to 2026-11-13. Series `SMISMIDR`: SMI without dividend reinvestment. Series labels from https://data.snb.ch/api/cube/capchstocki/dimensions/en | `7ac6b4465ff2408713b81512ce73f5191635563c38e65d1729976c1c9230a855` | SMI return over 3 and 12 months before a vote |
| `snb/amarbma.csv` | https://data.snb.ch/api/cube/amarbma/data/csv/en (release of 2026-11-23) | Labour market, monthly. Series `T1`: jobless rate in percent, not seasonally adjusted, 1984-01 to 2026-10 | `eccd592d416c89a00d6b1dae9efabb52b6c950b0ec87824bebbd4903edb70f12` | Jobless rate and its change over a year |
| `seco/ks-seco.csv` | https://scheduler.swissdatas.ch/scheduled/ks-seco.csv, linked as "Time series data, machine-readable" on https://www.seco.admin.ch/en/consumer-sentiment (page read in a browser) | SECO consumer sentiment, long format. Used: `ks_i63_index_q`, type `index`, `seas_adj` = `na`, quarterly 1972-10 to 2026-10 | `e2660ae5898c114c70f986ac341b1045df736fcb05ecf178f97fc59218725553` | Consumer sentiment and its change over a year |
| `seco/ch-seco-ks.json` | https://scheduler.swissdatas.ch/scheduled/ch-seco-ks.json | Metadata of the file above | `6d7604c028961a8880c4324cacb3f8b252299fa108530685ebe858d22e0359aa` | Series names |
| `foeg/Abstimmungsmonitor_ZB_November_2026.pdf` | https://www.foeg.uzh.ch/dam/jcr:e8ca7528-b6fb-4e9a-a866-fe3ed2273e9d/Abstimmungsmonitor_ZB_November_2026.pdf (fög, University of Zurich, interim report dated 18.11.2026) | Figure 1: number of media items in nine campaign weeks for 74 proposals since September 2018, including the four of 29 November 2026 (window 7 September to 8 November 2026) | `3ed230c85ad38e52f3a097d3a2ca3f2a5a065a9dab13985526b893fdb747ba0b` | Media coverage of the four proposals for the turnout forecast |

Derived by hand-run script, not by the pipeline: `data/manual/foeg_interim_2026-11_resonance.csv`
holds the 74 labels and counts of figure 1, read from the PDF text. The counts sum to 16,852, the
total in the figure caption. **Leakage note:** the report text also mentions polls. Only the
counts were taken. Nothing from this report enters a persona prompt or the official model.

Swissvotes columns newly used in the research round (codebook read on 2026-11-24): `anzahl`,
`sammeltempo`, `bet`, `mediares-tot`, `mediaton-tot`. The media counts are comparable only within
four media-sample periods (codebook, `mediares-tot`).

## SRG trend polls 2021 to 2026 (gfs.bern)

Benchmark data. Used only by `src/poll_model.py` and `src/poll_history.py`, never by the official
model or a persona prompt. Collected 2026-11-24 by `uv run python -m src.polls`.

| What | URL | Content |
|---|---|---|
| `gfs/sitemap_cockpit.xml` | https://cockpit.gfsbern.ch/de/wp-sitemap-posts-cpt_cockpit-1.xml | List of the cockpit pages of gfs.bern |
| `gfs/<page>.html` (58 pages) | https://cockpit.gfsbern.ch/de/cockpit/<page>/ | One page per vote date and poll of the SRG trend survey, March 2021 to November 2026 |
| `gfs/<page>__<chart>.csv` (12 files) | https://datawrapper.dwcdn.net/<chart>/1/dataset.csv | Chart data "Stimmabsichten" of the pages from June 2023 on: both polls per proposal, shares bestimmt dafür, eher dafür, weiss nicht/keine Antwort, eher dagegen, bestimmt dagegen |
| `gfs/<page>__infogram_<id>.html` (7 files) | https://e.infogram.com/<id>?src=embed | The same table for the pages of 2021 and 2022, which embed Infogram charts (chart titled "Übersicht") |

SHA-256 of every file: `data/raw/gfs/manifest.csv`. Which label means which vote:
`data/benchmarks/srg_polls_label_map.yaml` (written by hand). Result:
`data/benchmarks/srg_polls_history.csv`, 57 votes with both polls. Copyright gfs.bern and SRG SSR;
the numbers are used as quoted figures with source, the pages are kept only as evidence.

## Canton borders for the website map

| File | URL | Content | SHA-256 | Use |
|---|---|---|---|---|
| `swisstopo/swissboundaries3d_2026-01_2056_5728.shp.zip` | https://data.geo.admin.ch/ch.swisstopo.swissboundaries3d/swissboundaries3d_2026-01/swissboundaries3d_2026-01_2056_5728.shp.zip (Federal Office of Topography swisstopo, found through the STAC API https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissboundaries3d). Downloaded 2026-11-24. | swissBOUNDARIES3D, edition 2026-01, shapefiles in Swiss coordinates LV95. Used: layer `TLM_KANTONSGEBIET`, fields `KANTONSNUM` and `NAME`. | `a467d7eec8395d746253c68095c75a2540b52064bc83a6b35cf101efb625733d` | Shapes of the 26 cantons for the map on the results page |

Not in git (36 MB). `uv run --with pyshp --with "shapely>=2.1" python -m src.build_map` turns it
into `web/data/cantons_map.json` (50 kB, borders simplified to about 500 metres), which is in git.
swisstopo publishes its geodata as open government data; the site names the source under the map.
The licence text was not read in full: the STAC entry only says "proprietary", so check the terms
of use at swisstopo before the site is used beyond this course.

## SRG poll, second wave

Copyright SRF. Used as quoted figures with source.

| File | URL | SHA-256 |
|---|---|---|
| `srg/srf_wave2_1.html` | https://www.srf.ch/news/zweite-srg-umfrage-finanzierung-13-ahv-jetzt-doch-ein-kleiner-nein-vorsprung | `2d9659cdc2dddc8dfb78b1aa64760132ef6286663df872f9284ac3ab7fdf1263` |
| `srg/srf_wave2_2.html` | https://www.srf.ch/news/zweite-srg-umfrage-kriegsmaterialgesetz-pattsituation-mit-leichtem-ja-vorteil | `f6ae38e9b7d59af4f4ca391482927323a683c4a079a012fcd7de9dcd31cb8722` |
| `srg/srf_wave2_3.html` | https://www.srf.ch/news/zweite-srg-umfrage-feuerwerksinitiative-ja-anteil-schrumpft-erfolgschancen-nicht | `7013e794bf51c250f3c71d9892394a7030976d5cddee92f0a3752fa8f1e6a9fd` |
| `srg/srf_wave2_4.html` | https://www.srf.ch/news/zweite-srg-umfrage-deutlicher-nein-trend-bei-der-initiative-gegen-die-heiratsstrafe | `24a786d12507f7d5625aad9af6c2ceae99d68b8acd9291ded940dfa43248a3b5` |

Values in `data/benchmarks/srg_wave2.yaml`.

### Second SRG poll for the nine backtest votes (collected 2026-11-24)

Benchmark only, like the poll above. Used by `src/poll_history.py` to see how far the poll was
from the result on the votes of our backtest. Values in `data/benchmarks/srg_wave2_history.yaml`,
with a note per vote on whether both shares are stated in the text. SRF shows the shares in a
chart and often writes only one of them; for votes 678, 679 and 681 the other share is derived
or taken from a second saved page (see the notes in the YAML file). `srf_wave2_history_2025-09-28.html`,
`srf_wave2_history_2025-11-30.html`, `srf_wave2_history_2026-09-27.html` and
`srf_wave1_history_anr681.html` were read but supply no number.

| File | URL | SHA-256 |
|---|---|---|
| `srg/srf_wave2_history_2025-02-09.html` | https://www.srf.ch/news/schweiz/abstimmungen-9-februar-2025/umweltverantwortungsinitiative/klares-nein-in-srg-umfrage-umweltverantwortungsinitiative-droht-absturz-an-der-urne | `00d13c19efcb80477b4ff4d48f699d846f333c828fd8c4566937234dd1fa29f4` |
| `srg/srf_wave2_history_2025-09-28.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-auf-einen-blick-beim-eigenmietwert-wird-es-spannend-die-e-id-ist-stabil-im-ja | `c11cb16c3cbfcf68e3da55c94d9f87d70a7d34b37cdce7f9908343df8962ad8e` |
| `srg/srf_wave2_history_2025-11-30.html` | https://www.srf.ch/news/schweiz/abstimmungen-30-11-2025/2-srg-umfrage-auf-einen-blick-erbschaftssteuer-bleibt-im-tief-buergerdienst-kippt-ins-nein | `8c0db9d06d0970c94411b0e0657a44edd99b538beacf3d7e3f59679911a4b562` |
| `srg/srf_wave2_history_2026-06-14.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-auf-einen-blick-nein-trend-bei-10-mio-schweiz-naegelkauen-beim-zivildienstgesetz | `0bfc9808d70c764426be271969a8377732f68c026529cd3cb0413ec4819c632a` |
| `srg/srf_wave2_history_2026-09-27.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-auf-einen-blick-komfortable-nein-trends-bei-beiden-volksinitiativen | `c2b92e61e41bf5d054a3b7dabcdda0f3c213ee0b67baedeb5eabd396a8266060` |
| `srg/srf_wave2_history_anr678.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-noch-51-prozent-abschaffung-des-eigenmietwerts-auf-der-kippe | `a8b7c335891d0caf72604af14d4c455c824b2fabd4f9a949e376b3dfd0c2c807` |
| `srg/srf_wave2_history_anr679.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-ja-zur-e-id-bleibt-stabil-mehrheit-mit-gefestigter-meinung | `a4bd41b0a82296d77cd87f4f598b552fc76ba614a1082d7d3b59823ecfac3e30` |
| `srg/srf_wave2_history_anr680.html` | https://www.srf.ch/news/2-srg-umfrage-aus-einem-patt-wird-ein-nein-zur-service-citoyen-initiative | `462bdb83190b47867268955ac38cf3257f9b2b4f25743efbfe23a3015132c13d` |
| `srg/srf_wave2_history_anr681.html` | https://www.srf.ch/news/2-srg-umfrage-klares-verdikt-die-erbschaftssteuer-initiative-ist-chancenlos | `8afca94b7f00ffcd8c75759cf67c5acb0d9ade61116e5b51a5f6330217158700` |
| `srg/srf_wave2_history_anr688.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-klarer-nein-trend-bei-der-neutralitaetsinitiative | `a13f0cda5a9e6533fc63c99116091da15dd106fd88041a8d3f43919f97881980` |
| `srg/srf_wave2_history_anr689.html` | https://www.srf.ch/news/schweiz/2-srg-umfrage-ernaehrungsinitiative-verliert-deutlich-an-zustimmung | `ebfd8ce872ca768dbb94b16e0809e6a96af842c6eafc61f3e87e842d5561c04d` |
| `srg/srf_wave1_history_anr678.html` | https://www.srf.ch/news/schweiz/abstimmung-ueber-eigenmietwert-klares-ja-mit-potenzial-fuer-ein-nein | `9ae3ddb445733c28d0c930c642b6711d119e447a426b279215bc5c1883dbcf44` |
| `srg/srf_wave1_history_anr681.html` | https://www.srf.ch/news/1-srg-umfrage-der-erbschaftssteuer-initiative-droht-ein-fiasko | `ac3115690ccd8aa12dcaee8c063a3cd42f9cfd995568e83ee9dd8d624f358d38` |
| `srg/bilanz_wave2_history_anr681.html` | https://www.bilanz.ch/unternehmen/juso-initiative-vor-historischer-niederlage-bei-abstimmung/pswm7wt | `572c331ea5b7a90daf4baf96a479e86050a342f3be1a2220dfdbcc3145d705d0` |

## LeeWas post-vote survey, 29 November 2026 (post hoc only)

Benchmark data for the post hoc analysis (`docs/posthoc_analysis.md`). Used only by
`src/posthoc_groups.py`, never by the official model, a persona prompt or the frozen predictions.

| File | Source | Content | SHA-256 |
|---|---|---|---|
| `leewas/real_swiss_voting_data.csv` | Compiled by Ben on 2026-12-06 from the LeeWas post-vote survey of 20 Minuten and Tamedia, https://swissvotes.ch/vote/691.00/ergebnisse-der-leewas-nachbefragung.pdf, and the official result (BFS) as reported by SRF | 526 rows, long format: yes and no share per proposal (four proposals of 29 November) by sex, age, education, settlement type, party, left-right scale, income and trust in the Federal Council, with the margin of error per row; sample size (15,283 answers, online, 25 to 29 November, modelled by LeeWas on demographic, geographic and political variables); one question on AHV priorities | `3e325d6a830f3fd2c387c518f4da79eee6d848eaa09c4f1e251b51e45b28c040` |

The file says where a question text is a paraphrase. LeeWas age bands (18-34, 35-49, 50-64, 65+)
and its left-right scale (1 to 10) do not match the persona bands exactly. Copyright 20 Minuten,
Tamedia and LeeWas; the numbers are used as quoted figures with source.

## Turnout by age, St. Gallen (post hoc only)

Proxy for the age of people who actually voted, used only by `src/posthoc_groups.py` (slide 14).
Licence CC BY 4.0, Amt für Daten und Statistik des Kantons St.Gallen.

| File | URL | Content | SHA-256 |
|---|---|---|---|
| `sg/stimmbeteiligung-nach-alter-und-geschlecht-9-gemeinden-des-kantons-stgallen.csv` | https://daten.sg.ch/api/explore/v2.1/catalog/datasets/stimmbeteiligung-nach-alter-und-geschlecht-9-gemeinden-des-kantons-stgallen/exports/csv (dataset page https://daten.sg.ch/explore/dataset/stimmbeteiligung-nach-alter-und-geschlecht-9-gemeinden-des-kantons-stgallen/). Downloaded 2026-12-07, dataset modified 2026-10-26. | Voted and did not vote, per vote date, municipality, age class (18-24 to 75+, unknown) and sex, from the scanned voting cards. Separator `;`. 5,818 rows. Used: vote of 27 September 2026, 8 municipalities with data, 39,287 voters (448 of unknown age left out) | `0c246ee1b69209ba301b7e24eced833a89a9e194114f2d902e0565a94bc6f6e4` |

Eight municipalities of one canton are not Switzerland, and 27 September is not 29 November: this is
a rough proxy until national data (VOX) exists.

## Not obtained

- The English admin.ch pages of the four proposals: the server answers scripted requests with
  HTTP 403. The same content is in the booklet PDF.
- VOX post-vote surveys (SWISSUbase): access not granted. Not used.

## Model documentation

- Model ID, knowledge cutoff: https://platform.claude.com/docs/en/about-claude/models/overview (read 2026-11-22)
- Prices: https://platform.claude.com/docs/en/about-claude/pricing (read 2026-11-22)
