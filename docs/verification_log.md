# Verification log

What was checked, against what, with what result.

| Date | What | Checked against | Result |
|---|---|---|---|
| 2026-11-22 | Legal form of the four proposals | Swissvotes `rechtsform` vs BFS `vorlagenArtId` and `doppeltesMehr` | Agree. AHV decree: mandatory referendum, double majority. Fireworks and married couples: popular initiatives, double majority. War Materiel Act: optional referendum, popular majority only. The two "likely" statements in the brief are confirmed. |
| 2026-11-22 | Position of Federal Council and Parliament, chamber votes | Swissvotes vs official booklet pages 5, 7, 9, 11 | Agree for all four, including all vote counts (for example AHV: NR 108 to 85, SR 28 to 13). |
| 2026-11-22 | The four proposals are listed in Swissvotes | CSV rows with `datum` 29.11.2026 | Listed as anr 690 to 693, results empty. |
| 2026-11-22 | BFS file for 29 November exists | CKAN resource list | Exists, timestamp 2026-11-13, all results null, 26 cantons per proposal. |
| 2026-11-22 | BFS canton structure on a past vote | File of 27 September 2026 | 2 proposals, 26 cantons each, yes share and counts present. |
| 2026-11-22 | Swissvotes national yes share vs BFS | 27 September 2026: Swissvotes 29.85 and 27.48, BFS 29.845 and 27.473 | Agree to rounding. |
| 2026-11-22 | SRG wave 2, AHV funding | SRF article text | 46 yes, 51 no, 3 undecided. Brief value confirmed. |
| 2026-11-22 | SRG wave 2, War Materiel Act | SRF article text | 49 yes, 46 no. Confirmed. Undecided not stated (5 by subtraction). |
| 2026-11-22 | SRG wave 2, fireworks | SRF article text | 63 yes, 35 no, 2 undecided. Confirmed. |
| 2026-11-22 | SRG wave 2, married couples | SRF article text | 40 yes, 54 no. Confirmed. Undecided not stated (6 by subtraction). |
| 2026-11-22 | SRG survey period | Method box in all four articles | 4 to 11 November 2026, mean day 7 November, 13,527 respondents, error ±2.8 points. |
| 2026-11-22 | Persona model ID and knowledge cutoff | Anthropic models overview | `claude-haiku-5-5`, reliable knowledge cutoff and training data cutoff both "Jun 2026". |
| 2026-11-22 | Prices | Anthropic pricing page | Haiku 5.5 USD 0.10 / 0.50, batch 0.05 / 0.25. Sonnet 5.5 USD 2 / 10, batch 1 / 5. Brief values confirmed. Batch and caching discounts stack. |
| 2026-11-22 | Temperature setting | Anthropic SDK reference bundled with the tooling | Haiku 5.5 rejects non-default sampling parameters. The brief's "temperature in config" cannot be implemented. Not yet tested with a live call. |
| 2026-11-22 | Municipality file | Row and class counts | 2,110 municipalities, 26 cantons. Urban/rural classes 1: 509, 2: 580, 3: 1,021. Language regions 1: 1,374, 2: 606, 3: 115, 4: 15. Superseded by the 31 Dec 2025 file, see below. |

## Not verified

- Party recommendations against party websites.
- A live API call. No key was available.

## 22 November, M1 and M2

| Date | What | Checked against | Result |
|---|---|---|---|
| 2026-11-22 | Municipality codes | Known municipalities | Zurich urban and German, Geneva French, Lugano Italian, Scuol Romansh, Zwischbergen rural. Codes confirmed. |
| 2026-11-22 | Population table matches municipality file | Join on municipality number | 100 percent of persons matched with the 31 Dec 2025 municipality state. The 1 Jan 2026 state missed 7 municipalities (0.15 percent of persons). |
| 2026-11-22 | Swiss adults in the persona population | Sum of the table | 5,426,825 Swiss citizens aged 18+. BFS reported 5,677,306 eligible voters on 27 Sep 2026, which includes Swiss abroad. |
| 2026-11-22 | Canton results reproduce national results | Valid-vote weighted canton mean vs Swissvotes national share, 395 votes since 1981 | Largest difference 0.09 points (vote 677), otherwise at most 0.02. |
| 2026-11-22 | Canton results after March 2024 | Swissvotes has none. Filled from 9 BFS files, matched by date and number. | 25 proposals filled, all with 26 cantons. |
| 2026-11-22 | BFS vs Swissvotes national share | 25 proposals 2024 to 2026 | One difference above 0.02 points: vote 677, Swissvotes 30.16, BFS 30.25. Logged in `data/processed/bfs_swissvotes_differences.csv`. |
| 2026-11-22 | Party strength table | Swissvotes national strengths 2023 | Identical (SVP 27.93, SP 18.27, FDP 14.25, Mitte 14.06). |
| 2026-11-22 | Deviating canton sections | Vote 690, Geneva | SP Geneva recommends no, so the yes camp in Geneva is 30.7 percent instead of about 49. Applied as intended. |
| 2026-11-22 | Persona sample of 3,000 | Marginals | 53 percent women, 29 percent aged 65+, 74 percent German region, SVP 29 percent. Smallest canton 54 personas. |
| 2026-11-22 | Forward validation uses only earlier votes | Test `test_forward_validation_never_trains_on_the_test_date` | Passes. 7 tests pass. |
| 2026-11-22 | Prompt texts contain no poll information | Keyword scan and reading | Only hits are "pollution" and "pollutants". |
| 2026-11-22 | Dashboard pending state | Browser at 375 px light, 375 px dark and 800 px dark | Renders without horizontal scroll, dates come from `web/data/proposals.json`. Not checked at projector width (1280 px screenshot failed). |
| 2026-11-22 | Live API settings | Smoke test, 20 calls | Thinking off, effort low, no temperature and JSON schema all accepted. 20 of 20 valid answers. Measured about 1,315 input tokens (678 from cache) and 90 output tokens per call. |
| 2026-11-22 | Silicon backtest completeness | 9,000 requests | 9,000 succeeded, 0 failed, 0 unparseable. Batch finished in 12 minutes. |
| 2026-11-22 | Cost estimate vs actual | Design proposal estimated USD 1.05 for a 12,000-call backtest | 9,000 calls cost USD 0.34. Cumulative spend USD 0.34. |
| 2026-11-22 | Do personas just follow party cues? | Share of answers equal to the party recommendation | 96.1 percent of 8,409 answers. Yes. |
| 2026-11-22 | Bootstrap interval coverage | 9 backtest votes | Covers the actual result once. Too narrow. |
| 2026-11-22 | Official names of the four proposals per language | admin.ch overview pages in de, fr, it, en (read in a browser) against the BFS result file | Short names taken from admin.ch. The full titles in the BFS file are consistent with them. English differs slightly between the two official sources: admin.ch writes "by increasing the VAT rate", BFS "by increasing the Rate of VAT". The page uses the BFS wording. |
| 2026-11-22 | Language switch | Browser at 375 px, all four languages | Every text filled, no horizontal scroll, dates and times localised, choice kept in the URL. French and Italian interface text not yet read by a native speaker. |
| 2026-11-22 | Party-following rate of the approved prompt | Recomputed from outputs/responses/backtest.jsonl with backtest_silicon.follows_party | 96.1 percent of 8,409 answers, same as the backtest report. |
| 2026-11-22 | Prompt v1 unchanged by the new prompt versions | build_params of main vs the branch, 9 votes x 60 personas x 3 ablation settings | All 1,620 requests byte-identical; later re-checked after v4 and the --model option. |
| 2026-11-22 | New persona files change only what they should | personas_*_v2.csv and _v4.csv against personas_backtest.csv and personas_final.csv | All other columns identical; party changed only to none; tie shares 47, 38 and 15 percent. |
| 2026-11-22 | Selects party attachment shares | FORS Guide No. 12, pages 14 and 15 (extracted text) | Voters 47, 38, 15 percent; all respondents 38, 39, 23 percent. |
| 2026-11-22 | ESS round 11 file | SHA-256 and codebook (ESS11 edition 4.2) | Hash 4b0bfa73...c8. Swiss citizens 18+: 1,081; 1,060 after dropping 21 without party information. Fieldwork 2023 (1,364) and 2024 (20). |
| 2026-11-22 | Swissvotes association columns | Codebook pages 22 and 23 | 1 Yes, 2 No, 3 no recommendation, 4 blank, 5 free vote, 9999 organisation does not exist, . unknown. |
| 2026-11-22 | Booklet prints the vote counts in Parliament | Booklet of 27 September 2026 (extracted text) | Yes, for example 194 No, 0 Yes, 0 abstentions in the National Council. |
| 2026-11-22 | Sonnet 5.5 settings | platform.claude.com models overview (22 November) | Knowledge cutoff June 2026 as Haiku; USD 2 / 10 per million tokens; thinking disabled is rejected, between_tools used. |
| 2026-11-22 | Cost estimate vs actual, Sonnet backtest | Smoke-based estimate from cached calls only vs cost log | Estimate USD 8.02, actual USD 7.86. |
| 2026-11-22 | Final comparison runs parse | silicon.parse_answer on final_v1_haiku and final_v3_haiku | 24,000 answers, none unparseable, all stop reasons end_turn. |
| 2026-11-22 | Official Sonnet run on the four proposals | silicon.parse_answer, cost log | 12,000 answers, none unparseable; USD 10.58, cumulative USD 21.63. All four proposals present in the prediction file. |
| 2026-11-23 | Persona explorer data | `export_web --personas-preview` on the official run, page in a browser | 3,000 personas, 12,000 answers, 0 unparseable, 0 missing. Accent repair: 234 reasons with double-encoded accents, 222 repaired, 12 left partly as written; no reason without broken pairs changed. Three repaired French reasons found on the page by persona id and shown with correct accents. Files 250 kB and 600 to 630 kB. Checked at 390 and 1280 px, light and dark, all four languages: no horizontal scroll, no console errors, filters, show more, reset and the closed state before the freeze work. |

## 23 November, class poll

| Date | What | Checked against | Result |
|---|---|---|---|
| 2026-11-23 | Poll API rules | `uv run pytest -q tests/test_poll_api.py` | 16 pass. Invalid categories, missing or extra fields, wrong content type and oversized bodies rejected and not counted; under 5 answers the summary is only the count; prediction weighted by cell counts and dropped for an incomplete table; the file holds aggregates only and survives a restart; reset needs the header key, a key in the URL is refused. |
| 2026-11-23 | End to end in Chromium (Playwright) | `api/server.py --static web`, answers sent through the phone page | Six answers through the real page in English, German and French. With 4 answers the API returned `{"count": 4}` and the presenter showed no class vote; after 6 it updated live to 4 yes, 2 no without a reload. Offline it showed the stored snapshot and said so. A wrong key was refused, the right one deleted everything and the stored snapshot. A phone that had answered could answer again after the reset. |
| 2026-11-23 | QR code | jsQR decoding of the rendered code | Decodes to the phone page address. |
| 2026-11-23 | Layout | Phone 390 px, projector 1280x720 and 1920x1080, light and dark | No horizontal scroll, the presenter views fit without vertical scroll, no console errors apart from the expected 404 for the missing `results.json`. |
| 2026-11-23 | Container layout | `api/server.py` run under Python 3.12 from a copy of the image's folder layout | Starts with the default paths, serves no static files, reset off without `PRESENTER_KEY` (503), exits cleanly on SIGTERM. The Docker image itself was not built (no Docker on the build machine). |
| 2026-11-23 | Official statistical model after the restructure equals main | outputs/statmodel_forward.csv on main against the branch, 175 votes | Identical: largest difference in forecast and camp baseline 0.0. Forecasts for 690 to 693 unchanged (56.5, 36.0, 43.6, 51.3). |
| 2026-11-23 | Coverage of the statistical interval | Each vote from 2010 (144 votes) with an interval built only from earlier forward errors | Logit method: 95 percent interval covers 94.4 percent, 80 percent covers 79.9 percent. Old method in points: 95.1 and 77.1 percent. |
| 2026-11-23 | Association recommendation codes | Swissvotes codebook-de.pdf, pages 21 to 22 | 1 yes, 2 no, 3 no recommendation, 4 blank, 5 free vote, "." unknown. economiesuisse for 690: free vote; for 691: unknown. |
| 2026-11-24 | Research loop equals the official model | src/research.py forward loop against outputs/statmodel_forward.csv, 175 votes | Largest difference 0.000000. The run stops if this fails. |
| 2026-11-24 | Official forecasts unchanged by the research round | uv run python -m src.statmodel --predict after all research runs | 56.5, 36.0, 43.6, 51.3 as before. |
| 2026-11-24 | SMI series | SNB cube capchstocki, dimension labels from the API; value check on a known date | SMISMIDR = SMI without dividends. 12-month return before the vote of 30 November 2008: -31.8 percent, as expected for the financial crisis. |
| 2026-11-24 | Economic features use only earlier months | tests/test_research.py with made-up series | Changing every later month leaves the features unchanged. |
| 2026-11-24 | Relative media coverage uses only earlier votes of the same sample period | tests/test_research.py | Passes. |
| 2026-11-24 | SECO consumer sentiment source | seco.admin.ch consumer sentiment page read in a browser | The page links the CSV at scheduler.swissdatas.ch as its machine-readable time series, dated 6 November 2026. |
| 2026-11-24 | fög media counts | Figure 1 of the interim report, parsed from the PDF text | 74 counts, ascending as in the figure, sum 16,852 = caption total. The four values (219, 162, 117, 111) equal those on the method page. AHV financing ranks 29th of 74, as the report says. |
| 2026-11-24 | Swissvotes columns anzahl, sammeltempo, bet, mediares-tot, mediaton-tot | codebook-de.pdf (extracted text) | sammeltempo: 0 for mandatory referendums, "." missing. Media counts comparable only within four sample periods. Tone from -100 to +100. |
| 2026-11-24 | Tests | uv run pytest -q | 43 pass (2 new). |

| 2026-11-24 | Turnout section on the dashboard | Local preview at 375 px with a temporary preview file built from today's outputs (deleted afterwards), English and German | Section shows the forecast 47.8 percent with the range 40 to 55, the bar fills to 47.8 percent of its width, no horizontal scroll. Hidden without a frozen file. French and Italian text not read by a native speaker. |
| 2026-11-24 | Category test, comparison row | src/research.py categories, check against outputs/statmodel_forward.csv | First run failed this in hindsight: new columns named pa_* entered the official feature list (comparison row 8.67 and 7.87 instead of 8.62 and 7.63). Columns renamed, check added to this test, rerun: largest difference 0.000000. |
| 2026-11-24 | Swissvotes policy field columns d1e1, d1e2, d2e1, d3e1 | codebook-de.pdf (extracted text) | Three levels (for example 10, 10.2, 10.21) and up to three fields per proposal. 12 first-level and 45 second-level fields in use since 1990, median 5 votes per second-level field. |
| 2026-11-24 | Sponsor coding | All texts that matched no camp were read once; the four proposals of 29 November checked by eye | 287 texts: left and green 141, right 71, centre and business 62, other 51. 691 left and green, 692 centre, 693 left and green plus centre (EVP). Coding in outputs/research/sponsor_coding.csv. |
| 2026-11-24 | Swissvotes columns urheber, titel_off_d, dauer_bv | codebook-de.pdf (extracted text) and fill rates | urheber only for initiatives and optional referendums. dauer_bv is empty for the four proposals of 29 November, so it was not used. |

| 2026-11-24 | Swissvotes re-download before the freeze (M3) | https://swissvotes.ch/page/dataset/swissvotes_dataset.csv downloaded 2026-11-24 20:29 CET, compared with data/raw/swissvotes/swissvotes_dataset.csv | Same SHA-256 (52a2d219...066e), 0 cells changed. No recommendation changed, so no model or silicon run is repeated. |
| 2026-11-24 | Frozen file | uv run python -m src.freeze, then --check; tests/test_freeze.py | Written 2026-11-24T20:30:44+01:00, SHA-256 25d590e6eaa42ea129a1cb780aae31cfac790316424ee276c81be5fb575dfc8b. The check confirms the outputs still give the frozen predictions. A second run without --replace refuses to overwrite. Values per proposal and canton equal the output files (test). |
| 2026-11-24 | Site copy of the frozen file | shasum of web/data/frozen.json and predictions/frozen_2026-11-27.json | Identical. The dashboard computes the same hash in the browser. |
| 2026-11-24 | Dashboard and persona explorer in the frozen state | Local preview at 375 px, English | Status box states the real freeze time (Tuesday, 24 November 2026, 20:30). Four cards with silicon, model and poll, turnout 47.8 percent, canton map shown, proof section shows file, tag and hash, no horizontal scroll. Explorer loads 3,000 personas. |
| 2026-11-24 | Persona explorer export | src.export_web | 3,000 personas, 12,000 answers, none unparseable or missing. 234 reasons with double-encoded accents, 222 repaired, 12 left as written. The files hold the persona facts and answers only, no ESS survey answers. |
| 2026-11-24 | Second SRG poll for the nine backtest votes | SRF articles saved in data/raw/srg/, sentences with the shares read from the page text | Both shares stated for 677, 680, 686, 687, 688, 689. 679: yes 59 and 3 percent undecided stated, no 38 by subtraction. 678: yes 51 stated, no 45 = 33 in the first poll plus the stated rise of 12. 681: no 68 stated by SRF, yes 30 from the Bilanz report on the same poll (states 30 and 68). |
| 2026-11-24 | Poll comparison against SRF's own figures | outputs/poll_backtest.csv, raw yes share minus result | E-ID 8.6 and imputed rental value 6.7 points; SRF reported 9 and 7 for gfs.bern on these two votes. |
| 2026-11-24 | Method page, navigation, overview, scoreboard, presentation view | Local preview at 375 px and 1280 px; a temporary results file with made-up numbers for the scoreboard (deleted afterwards) | Method page: nine sections, six tables, no unfilled placeholder, no horizontal scroll, German and English; French and Italian show the English text with a note. Overview fits a phone in German and English with and without results; French and Italian scroll sideways inside the table by up to 10 px once the result column is there. Scoreboard and faded wrong calls shown with the test file. Presentation view: two columns of cards, intro text hidden. No console errors. |
| 2026-11-24 | Frozen file unchanged by the web work | shasum of web/data/frozen.json | Still 25d590e6...dfc8b. |
| 2026-11-24 | French and Italian removed | Local preview: results, method, persona explorer and class poll page opened with ?lang=fr and ?lang=it | Every page shows only DE and EN, loads in English in an English browser, and has no console error. proposals.json holds German and English titles only. |
| 2026-11-24 | Stale styles after the deploy of the method page | Simone's screenshot of the live page; the files served by the live site | The live site served the new index.html, app.js and styles.css (all with the new code). Her browser showed the new page with the old cached script and style sheet: unstyled navigation, no overview table, the deadline in place of the real freeze time. Fixed with version stamps on the links. |
| 2026-11-24 | Combination test | src/research.py combined; comparison row checked against outputs/statmodel_forward.csv | Largest difference 0.000000. Fair combination 7.94 and 7.33 against 8.62 and 7.63; best case 7.12 on 2018 to 2026. Official forecasts unchanged. |
| 2026-11-24 | Poll as a predictor, evaluation only | src/poll_history.py, leave one vote date out, nine votes on five dates | Model alone 5.6; with the poll as predictor 7.3; gap correction 6.3; recalibrated poll 6.1. Nothing written to the frozen file. |
| 2026-11-24 | SRG poll history from gfs.bern | src/polls.py; data/benchmarks/srg_polls_history.csv against the 13 polls collected from SRF and against data/benchmarks/srg_wave2.yaml | 57 votes, two polls each, five shares add up to 100 within 1.5. The nine backtest polls equal the SRF values exactly (largest difference 0.0). The four polls of 29 November equal the benchmark file (47.42, 64.29, 42.55, 51.58). Every federal vote from 7 March 2021 on has a poll except the tie-break question of 8 March 2026. |
| 2026-11-24 | Model with poll uses only earlier vote dates | tests/test_poll_model.py: every result from a cut date on is rewritten | Forecasts up to the cut date do not change. |
| 2026-11-25 | Party splits and proposal coding | src/research.py splits and properties, comparison row against outputs/statmodel_forward.csv; codebook entry pdev read; cost log | Largest difference 0.000000 in both. 344 proposals coded, all with stop reason end_turn, USD 0.06, cumulative USD 21.68. Official forecasts unchanged. |
| 2026-11-25 | Structural candidates and the floor | src/research.py structure, comparison row against outputs/statmodel_forward.csv | Largest difference 0.000000. Mean distance from the own coalition pattern's mean 7.85 points over 335 votes; official model in-sample 8.33; forecasts correlate 0.94 with the pattern mean. |
| 2026-11-25 | Proposal texts for 18 extra backtest votes | config/proposal_texts_extra.yaml, written from the official booklets (five downloaded on 2026-11-25 from swissvotes.ch, hashes in docs/data_sources.md) | 18 entries, each with a summary and exactly three arguments per side, loaded by src.silicon.load_texts next to the 13 reviewed texts. Status draft: not yet read by Simone. Points to check: thin arguments for 662; "among them 10 cantons" in 685. |
| 2026-11-25 | ESS file on Simone's laptop | SHA-256 against docs/data_sources.md; src.ess; src.predict_silicon for the official run; src.freeze --check | Hash 4b0bfa73...2dc8, identical. 1,060 Swiss respondents as logged. Official forecast reproduces (65.3, 40.4, 37.7, 51.4). The rebuilt turnout table differs from the committed one in the 16th decimal; the committed file was restored and the freeze check passes. |
| 2026-11-25 | Extra silicon backtest, 18 votes | outputs/responses/backtest_v4_sonnet_extra.jsonl; cost log; smoke run | 18,000 answers, all with stop reason end_turn, 1,000 per vote. USD 15.69, cumulative USD 37.43. Smoke run: 20 of 20 valid. Prompt of one vote read: no poll, no result. |
