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
| 2026-11-22 | Municipality file | Row and class counts | 2,110 municipalities, 26 cantons. Urban/rural classes 1: 509, 2: 580, 3: 1,021. Language regions 1: 1,374, 2: 606, 3: 115, 4: 15. Code labels still to be confirmed from the BFS documentation. |

## Not verified

- Party recommendations against party websites.
- The meaning of the numeric codes in `STALAN2020` and `SPRGEB2020` (assumed 1 urban, 2
  intermediate, 3 rural and 1 German, 2 French, 3 Italian, 4 Romansh from the class sizes).
- A live API call. No key was available.
| 2026-11-22 | Dashboard pending state | Browser at 375 px light, 375 px dark and 800 px dark | Renders without horizontal scroll, dates come from `web/data/proposals.json`. Not checked at projector width (1280 px screenshot failed). |
| 2026-11-22 | Official names of the four proposals per language | admin.ch overview pages in de, fr, it, en (read in a browser) against the BFS result file | Short names taken from admin.ch. The full titles in the BFS file are consistent with them. English differs slightly between the two official sources: admin.ch writes "by increasing the VAT rate", BFS "by increasing the Rate of VAT". The page uses the BFS wording. |
| 2026-11-22 | Language switch | Browser at 375 px, all four languages | Every text filled, no horizontal scroll, dates and times localised, choice kept in the URL. French and Italian interface text not yet read by a native speaker. |
