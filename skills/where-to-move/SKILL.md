---
name: where-to-move
description: Use when someone asks where to move, relocate, emigrate or live abroad, wants countries compared as a place to live, or wants to continue a relocation-plan/ workspace. Ranks every country against their passports, income, budget and priorities and ends with one recommended country and backups, checked on official sources.
---

# where-to-move

Help one person choose a country to move to: a short intake, a 100-point weighting, a ranking of every country, a live check of residence routes, source-checked deep dives, then one pick with backups.

This is research help, not legal or immigration advice. Say so once at the start, and again in the recommendation.

## Ground rules

- Chat in the person's language. Write workspace files in English unless they ask otherwise.
- Never ask for or store ID numbers, passport numbers, passwords or bank account numbers. Nationality, budget bands and savings bands are enough.
- Religion is asked only to check freedom to practise. It stays in their local files.
- Every fact you add to a workspace file carries its source tier [A], [B] or [C] and its date.
- The cached data is a rough filter. Anything that decides pass or fail is confirmed live (see Source rules).
- Wording rule: call no country cheap, expensive, safe, dangerous, strong or weak, in chat or in a file. Give the number and the same number for their home country.

## Questions

- Use the question tool when there is one (`AskUserQuestion` in Claude Code): at most 4 options per question, the tool adds "other" itself, up to 4 questions per screen.
- Without a question tool, ask numbered lists in chat, one screen at a time.
- Free text only for nationalities, current country, job and languages.
- Skip any question an earlier answer already settles.

## Workspace

All state lives in `relocation-plan/` in the person's current folder. Create it on the first run.

| File | Written by | Holds |
| :--- | :--- | :--- |
| `STATUS.md` | you | stage number, last thing done, next step |
| `answers.json` | you | intake answers, exact shape in `references/intake-questions.md` |
| `weights.json` | script, then you if the person changes a number | 100-point split |
| `custom-scores.json` | you | estimates for extra categories, optional |
| `verified-scores.json` | you, after deep dives | scores that override cached ones, optional |
| `ranking.md`, `ranking.json` | script | the ranking |
| `removed.md` | script (its block) and you (below it) | every removed country, reason, information date |
| `comparison.md` | script | each country's numbers next to the home country's |
| `route-screen.md` | you | route check for the top N |
| `deep-dives/NN-<country>.md` | you | one file per country |
| `recommendation.md` | you | the pick and backups |

**Resume:** if `relocation-plan/STATUS.md` exists, read it first and continue from its next step. Do not restart the intake.

**After every stage:** update `STATUS.md` with the stage number, what was done and the next step, so a new chat can pick up.

## The script

The engine is `scripts/wtm.py` in this skill's folder. Run it with `python3`, or `python` on Windows. It needs only the Python standard library (3.9 or newer).

```bash
python3 <skill folder>/scripts/wtm.py weights relocation-plan      # propose the 100-point split
python3 <skill folder>/scripts/wtm.py exclusions relocation-plan   # proposed automatic exclusions
python3 <skill folder>/scripts/wtm.py rank relocation-plan         # write ranking.md, ranking.json, removed.md
python3 <skill folder>/scripts/wtm.py compare relocation-plan      # write comparison.md, --codes PT,MY picks countries
python3 <skill folder>/scripts/wtm.py check-data                   # maintainers: validate the cached data
```

`weights` exits 1 with a plain message when every category is "Doesn't matter". `rank` exits 1 if `weights.json` is missing. Both exit 1 and list the problems when `answers.json` or `weights.json` does not match the documented shape: fix the file and run again. Otherwise both exit 0, even when no country survives. `compare` takes the first 10 of `ranking.json` unless `--codes` is given, and exits 1 when there is neither or a code is not in the data.

## Stages

| # | Stage | Read first | Do | Output |
| :---: | :--- | :--- | :--- | :--- |
| 0 | Start or resume | this file | Read `STATUS.md` if it exists; else create `relocation-plan/` and say what is coming (about 10 question screens) | `STATUS.md` |
| 1 | Intake | `references/intake-questions.md` | Profile, importance for all 16 categories (4 per screen), preferences only for categories not set to "Doesn't matter", extra categories, blacklist | `answers.json` |
| 2 | Reality check | `references/reality-checks.md` | Name wishes that contradict each other, with the trade-off; let the person adjust | updated `answers.json` |
| 3 | Weights | `references/categories-and-scoring.md` | Run `weights`, show each line, let the person change any number; keep the total at 100 | `weights.json` |
| 4 | Exclusions | `references/intake-questions.md` (blacklist) | Run `exclusions`, ask which of the proposed ones to keep in the ranking (`auto_exclusions_kept`); estimate extra categories into `custom-scores.json` | updated `answers.json` |
| 5 | Ranking | `references/categories-and-scoring.md` | Run `rank` and `compare`, show the top 10 with totals and flags; if nothing passed, run the after-ranking reality check | `ranking.md`, `comparison.md` |
| 6 | Route screen | `references/route-screen.md` | Live check of residence routes for the top N (default 20) | `route-screen.md` |
| 7 | Deep dives | `references/deep-dive-template.md` | Ask the scope, research each country, write verified scores, re-run `rank` | `deep-dives/` |
| 8 | Recommendation | `references/recommendation-template.md` | One country, one or two backups, confidence, first steps | `recommendation.md` |

Stages 0 to 5 fit one sitting. Stages 6 to 8 can span many chats; `STATUS.md` carries the thread.

### Stage notes

- **Stage 1:** write `answers.json` exactly in the documented shape. Bands map to fixed numbers; an exact figure typed as "other" replaces the band. When the person gives an exact income or savings figure at any stage, set the value and its `*_band_max` to null, then re-run `rank`.
- **Stage 3:** "Must have" and "Very important" get the same shares on purpose. If asked why: a "must have" already removes every country that fails it, so extra points would count it twice.
- **Stage 4:** extra categories have no cached data. Estimate 0 to 10 for every country that has facts in `data/countries.json`, in one pass, and mark them as estimates [C].
- **Stage 5:** after `rank`, run `compare` and show the numbers next to home. If `rent_now_usd` is not in `answers.json`, offer the rent question from the intake, save the answer and run `compare` again. Flags in `ranking.md` mean: `missing:<category>` (no data, scored 5), `unknown-must:<category>` (a "must have" could not be checked), `stale:<fact>` (older than 18 months), `old-data:<fact>` (the statistic describes a year more than 5 years back), `shared-90-180:<zone>` (short visits in a Schengen or CA-4 country share one 90 days in 180 allowance), `short-visa:<days>` (they may stay that many days, fewer than their visits last), `unknown-visa-length` (they can get in, but the days allowed are not in the data), `near-threshold:<route>` (passes only at the top of their income or savings band), `unknown-minimum:<route>` (a route fits, but the money it asks for is not known), `unknown-route` (no cached routes), `route-no-pr` (no route that fits them leads to permanent residence), `route-funds:<type>:<usd>` (a student's study route or a job seeker's job seeker route asks for that much in savings, in USD, more than theirs; a work permit needs a job offer first), `dual-citizenship:restricted` and `dual-citizenship:no` (they want to keep their nationality, and the country limits or does not allow a second one), `free-movement` (they may live there under an agreement between countries; the conditions are in `data/free-movement.json`, and the jobs and ownership scores still describe other foreigners), `family-route` (their spouse holds that passport or may live there under such an agreement), `over-budget` (the cost for their household is above their budget), `religious-restrictions` (most people share their faith, but the state limits its ordinary worship, or restricts religion strongly and that was never read), `kept-by-you` (brought back by the person), `partial:rule_of_law` (a chosen part of justice has no data, so the score uses the others), `sources-disagree:rule_of_law` (the two indexes on the same law for everyone are 5 points or more apart), `unknown-family-citizenship` (a family citizenship point they picked is not known there), `not-above-home` (rule of law, safety and services all score no higher than in their home country), `no-gain:<reason>` (no better than home on a reason they gave for moving). Mention them; the route screen and deep dives settle them. If the person wants a removed country back (for example they know a route the cache lacks), add its code to `kept_countries` in `answers.json` and re-run `rank`: it skips the route gate and the "must have" filters, gets the flag `kept-by-you`, and the route screen checks it like any other.
- **Stage 7:** when a deep dive changes a score, write it to `verified-scores.json` (`{"PT": {"religion": 7.0}}`) and re-run `rank`. If the person changes weights later, re-run `rank`; finished deep dives stay.

## Source rules

- Tier A: official (immigration authority, law text, embassy, government statistics). Tier B: law firms, official visa centres, reputable news. Tier C: blogs, aggregators, visa agents, social media.
- A verdict (pass, fail, score change) needs tier A. Tier C alone is a lead, marked "unverified".
- Check the opposite: for every "easy" claim, find what contradicts it (extra conditions, nationality lists, quotas, end dates, local tax).
- Note each rule's date and whether it applies to the person's passport. When sources disagree, the official one wins; record the disagreement.
- Full rules: `references/source-rules.md`.

## Data

`data/countries.json` holds cached facts (value, date, source, tier). `data/visa-matrix.csv` is the passport visa table, tier C, dated in `data/visa-matrix.meta.json`. `data/free-movement.json` lists the agreements that let a passport live in another country, with their conditions. Every country has facts, with some gaps (`data/SOURCES.md`); a category with no data scores 5 and is flagged `missing:<category>`. Never write facts into the skill's `data/` folder from a conversation. Maintainers: `references/maintaining-data.md`.

## Common mistakes

- Restarting the intake on resume instead of reading `STATUS.md`.
- Asking a preference question for a category set to "Doesn't matter".
- Treating the visa matrix or a cached route as final. Confirm on an official page before calling a route a pass.
- Writing a deep dive without asking its scope first.
- Leaving `STATUS.md` stale at the end of a stage.
