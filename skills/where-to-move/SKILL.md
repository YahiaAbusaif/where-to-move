---
name: where-to-move
description: Use when someone asks where to move, relocate, emigrate or live abroad, wants countries compared as a place to live, wants to study abroad for a bachelor's or master's or find a scholarship for it, or wants to continue a relocation-plan/ workspace. Ranks every country against their passports, income, budget and priorities and ends with one recommended country and backups, checked on official sources.
license: MIT
compatibility: Needs an assistant that can read and write local files and run Python 3.9 or newer. Checking residence routes also needs web access.
---

# where-to-move

Help one person choose a country to move to: a short intake, a count of how many countries meet their conditions, a ranking of every country, a live check of residence routes, source-checked deep dives, then one pick with backups.

This is research help, not legal or immigration advice. Say so once at the start, and again in the recommendation.

## Ground rules

- Chat in the person's language. Write workspace files in English unless they ask otherwise.
- Never ask for or store ID numbers, passport numbers, passwords or bank account numbers. Nationality, budget bands and savings bands are enough.
- Religion is used only to check freedom to practise.
- Save every fact they tell you about themselves in their `facts.md`, before your next question. Nothing about a person leaves their folder: not in a web search, a form, a commit or an upload. Read `references/privacy.md` before you save the first one.
- Every fact you add to a workspace file carries its source tier [A], [B] or [C] and its date.
- The cached data is a rough filter. Anything that decides pass or fail is confirmed live (see Source rules).
- Wording rule: call no country cheap, expensive, safe, dangerous, strong or weak, in chat or in a file. Give the number and the same number for their home country.

## Start

First question of a new workspace (never on resume), with these three options in this order and none marked as recommended: How would you like to start?

Options: Quick start with a profile · Full setup · Tell me in your own words

Send these words, in their language, the same for everybody:

> This is research help, not legal or immigration advice. How would you like to start?
> 1. Quick start with a profile: pick a profile, one typed message and 10 to 21 short choices, a first ranking.
> 2. Full setup: every question, about 35, one of them a list of 16 topics to rate.
> 3. Tell me in your own words: you write what bothers you now and what you want, I ask only for what is missing.

When their first message already tells something about them, add these words and name only what is missing: "What you already told me is kept and not asked again. Whichever you pick, I also need, in one message: your passports, the country you live in now, and the languages you speak well enough to work in." No sentence says which way they have already half done. If they answer only those, go on in their own words. If they say they have no time, add only this: the quick start has the fewest questions. Somebody who asks for a bachelor's or master's abroad gets no start question: read `references/study-abroad.md` and begin there. To everybody else say nothing about it.

## Questions

- Use the question tool when there is one (`AskUserQuestion` in Claude Code, `ask_question` in Antigravity, `request_user_input` in Codex): at most 4 options per question, up to 4 questions per screen, or fewer when your tool takes fewer. Add "other" yourself when the tool does not. Without one, ask numbered lists in chat, one screen at a time.
- Free text only for nationalities, current country, job, languages, the list of 16 categories, extra wishes and their own story.
- A stated wish settles its question. Write it down with the level they said it in, show it in the table of what you understood, and do not ask it again. Never guess a "must have": it removes countries.

## Workspace

All state lives in `relocation-plan/<person>/` in the current folder, one private folder per person: `me` for the person you talk to, a first name or nickname for anybody else. Make it with `person`, then say once where their answers are kept (words in `references/privacy.md`). Work in one folder, never open another person's. File names below are inside it.

| File | Written by | Holds |
| :--- | :--- | :--- |
| `STATUS.md` | you | the way they chose, stage number, last thing done, next step |
| `facts.md` | you | what they told you, one dated line per fact |
| `answers.json` | you, `persona` | intake answers, exact shape in `references/intake-questions.md` |
| `rarity.md` | script | how many countries meet each "must have" |
| `weights.json` | script, then you if the person changes a number | 100-point split |
| `custom-scores.json` | you | estimates for extra categories, optional |
| `verified-scores.json` | you, after deep dives | scores that override cached ones, optional |
| `ranking.md`, `ranking.json` | script | the ranking |
| `removed.md` | script (its block) and you (below it) | every removed country, reason, information date |
| `comparison.md` | script | each country's numbers next to the home country's |
| `route-screen.md` | you | route check for the top N, with the time each route takes |
| `living-costs.md`, `live-costs.json` | you | real costs for their way of living in the first 5, the second one is read by the script |
| `deep-dives/NN-<country>.md` | you | one file per country |
| `country-facts.json` | you | public rules read live, as records, in the shape of `references/research-rubric.md` ("Facts read for one person") |
| `study-options.md`, `study-facts.json` | you | only for a degree abroad: programmes, scholarships and dates, and the study facts read live |
| `recommendation.md` | you | the pick and backups |

**Resume:** run `person relocation-plan`. When the request is about the person of a folder (`me` for themselves), read its `STATUS.md` and `facts.md` and continue from the next step, without restarting the intake. When it is not about the person named, or there are several and they did not say, ask who this is about before you open a folder. `STATUS.md` directly in `relocation-plan/` is a plan of an older version: go on there, with `facts.md` next to it. **After every stage:** update `STATUS.md` with the stage number, what was done and the next step, so a new chat can pick up.

## The script

The engine is `scripts/wtm.py` in this skill's folder. Run it with `python3`, or `python` on Windows. It needs only the Python standard library (3.9 or newer).

```bash
python3 "<skill folder>/scripts/wtm.py" person relocation-plan me       # make a person's folder, without a name: list them
python3 "<skill folder>/scripts/wtm.py" persona family relocation-plan/me  # quick start: fill answers.json from a profile
python3 "<skill folder>/scripts/wtm.py" rarity relocation-plan/me          # write rarity.md, how many countries fit
python3 "<skill folder>/scripts/wtm.py" weights relocation-plan/me         # propose the 100-point split
python3 "<skill folder>/scripts/wtm.py" exclusions relocation-plan/me      # list the automatic exclusions
python3 "<skill folder>/scripts/wtm.py" rank relocation-plan/me            # write ranking.md, ranking.json, removed.md
python3 "<skill folder>/scripts/wtm.py" compare relocation-plan/me         # write comparison.md, --codes PT,MY picks countries
python3 "<skill folder>/scripts/wtm.py" explain relocation-plan/me --codes PT  # why a country stands there, or every reason it is out
python3 "<skill folder>/scripts/wtm.py" what-if relocation-plan/me --set budget_usd=1500  # what one change moves, saves nothing
python3 "<skill folder>/scripts/wtm.py" contribute relocation-plan/me      # show the public facts that could be sent back, sends nothing
python3 "<skill folder>/scripts/wtm.py" check-data                      # maintainers: validate the cached data
```

- `persona` takes `early_career`, `family`, `retired` or `remote_worker`, and `student` for a degree abroad (never offered as a profile). It keeps every answer you wrote, adds the rest, lists what it assumed and what is not counted, and exits 1 naming the answers it still needs.
- `rarity` exits 0 also when no country fits. `weights` overwrites `weights.json`, and exits 1 when every category is "Doesn't matter". `rank` exits 1 without `weights.json`. `compare` takes the first 10 of `ranking.json` unless `--codes` is given, and overwrites `comparison.md`. It exits 1 when there is no country or a code is not in the data.
- `explain` and `what-if` only print, no file changes. `explain` also says what each step down in their way of living saves there. `what-if` takes `--set` once per change, with the keys of `answers.json` (`importance.cost=must`, `preferences.taxes=low`, `preferences.language.mode=speak`, `monthly_income_usd=4000`). A list is written as JSON: `'why_move=["cost"]'`.
- Every command exits 1 and lists the problems when `answers.json` does not match its shape, `rank` also for `weights.json`: fix the file and run again.

## Stages

| # | Stage | Read first | Do | Output |
| :---: | :--- | :--- | :--- | :--- |
| 0 | Start or resume | this file | Run `person relocation-plan`, then resume, or make the folder and ask how to start | `STATUS.md`, `facts.md` |
| 1 | Intake | `references/intake-questions.md` | Follow the chosen way; end with the table of what you understood and let them correct it | `answers.json` |
| 2 | Reality check | `references/reality-checks.md` | For everyone: estimate extra categories that are "must have" or "very important" (Stage 4 note), run `rarity`, show the counts, name wishes that contradict each other | `rarity.md` |
| 3 | Weights | `references/categories-and-scoring.md` | Run `weights`. Full setup: show each line, let them change any number, keep the total at 100 | `weights.json` |
| 4 | Exclusions | `references/intake-questions.md` | Run `exclusions`; say how many and why; put kept ones in `auto_exclusions_kept`; estimate the other extra categories | updated `answers.json` |
| 5 | Ranking | `references/categories-and-scoring.md` | Run `rank` and `compare`, show the result, then the three offers | `ranking.md`, `comparison.md` |
| 6 | Route screen | `references/route-screen.md`, with `study`: `references/study-search.md` | Live check of residence routes and their time for the top N (default 20), then the real costs of the first 5 that pass (`references/live-costs.md`) | `route-screen.md`, `living-costs.md` |
| 7 | Deep dives | `references/deep-dive-template.md` | Ask the scope, research each country, write verified scores, re-run `rank` | `deep-dives/` |
| 8 | Recommendation | `references/recommendation-template.md` | One country, one or two backups, confidence, first steps. Then, once per plan, the offer of `references/contributing.md` | `recommendation.md` |

Stages 0 to 5 fit one sitting. Stages 6 to 8 can span many chats; `STATUS.md` carries the thread.

### Stage notes

- **Stage 1:** write `answers.json` exactly in the documented shape. When they live outside their passport country, ask in all three ways whether moving back is an option. Bands map to fixed numbers; an exact figure typed as "other" replaces the band. When the person gives an exact income or savings figure at any stage, write that figure as the value and set only its `*_band_max` to null. A budget that was taken from the old income takes the new one: by `persona` in a quick start, by hand otherwise. Then re-run `rank` and `compare` (first `weights` if a category changed).
- **Stages 3 and 4:** in a quick start, run the commands without asking about them. In full setup and own words, show the points and the exclusions in one message and let them change either. In all three ways, when `rarity` or the first run lists no country, follow the reality checks first, then show the points and exclusions with the first list that has countries, not in a message of their own.
- **Stage 3:** "Must have" and "Very important" get the same shares on purpose. If asked why: a "must have" already removes every country that fails it, so extra points would count it twice. When they want one thing to count more, offer to move points to it in `weights.json` from the categories they care least about: name those, and keep the total at 100.
- **Stage 4:** show the number of exclusions, then one line per reason with its count (the first line `exclusions` prints). By name, only countries they mentioned, neighbours of their home, and at most 8 that share their language. The full list on request. They stay out unless the person asks to keep one. Extra categories have no cached data: estimate 0 to 10 for every country with facts in `data/countries.json`, in one pass, into `custom-scores.json`, marked [C], before `rarity` when they are "must have" or "very important".
- **Stage 5:** after `rank`, run `compare`, unless no country passed: then follow the reality checks instead. If `rent_now_usd` is missing or null in `answers.json`, leave housing out of the chat, and, only when it is missing, offer the rent question in one line; save the answer and run `compare` again.
- **Stage 7:** when a deep dive changes a score, write it to `verified-scores.json` (`{"PT": {"religion": 7.0}}`), a cost to `live-costs.json`, and re-run `rank`. If the person changes weights later, re-run `rank`; finished deep dives stay.
- **Stages 6 to 8:** write each rule you read on an official page into `country-facts.json` too, also when it is the same as the stored one. When the plan is done, or they say they are done, read `references/contributing.md`: with their yes to its content, `contribute` can send these public facts, and nothing about them, to the repo of the skill.

## Showing a result

Keep it short, the files hold the rest: a quick start message under 250 words, the other ways under 400 words, tables not counted. When it does not fit, cut comparison rows first. Plain words, no key names. In this order:

1. Quick start only: `First look, based on the <profile> profile.`
2. One line each, skipped when empty:
   - Who the living cost counts, from the `Household` line of `ranking.md`, when more than one person moves. The amounts a permit asks for are for one person: say that many ask more for each family member, and that the route check looks it up.
   - `Assumed:` what the profile put in, said by what it does ("work permit routes are checked only if you look for a job there"). Always name the age: "60 or older, routes with a minimum age count".
   - `Not counted:` the categories with no points.
   - When they asked about a country at the start ("does Malaysia work?"), the answer comes first: run `explain --codes`, say in or out with the reason, and the cost of their way of living there next to the budget.
   - Whether the way they want to live fits, from `Your lifestyle and your budget` in `ranking.md`, with its numbers, just as plainly when it is over the budget: by how much, and what each part they would give up saves. Then what the cost numbers assume (`Living cost assumes`). Always say their date, from the `Time` line, and that this list does not know yet what they can reach by then. The saver and comfortable amounts only when they ask, from `explain`.
   - The budget used. When it was taken from their income, say so: an income band counts as one number, "Under 1,500" as 1,000 and the higher bands at their lower end. When none is used, say why.
   - When their money comes from outside the country and a country you show costs more than they have: how many of those shown are above their whole monthly income, and for the first of them what is missing a month and how long their savings cover it ("Germany costs 3,046 a month, you have 900: 80,000 in savings last about 3 years"). When that comes out at more than 10 years, leave the years out.
   - For every ranking, how many countries are left out, by reason. Among them: how many are no better than home on most of what they leave for, and how many a residence "must have" removed because their way in leads to no permanent residence (count the rows of `removed.md` that say "no route that fits you leads to permanent residence": the `residence` count in `ranking.md` also holds countries with no path at all). Say that they can have one back (`kept_countries`), or drop the whole rule about home by taking the reason out of `why_move`. When `ranking.md` says that the rule about home left a short list, say which reason brings most of them back. A country they kept and that is still out is named there too: say why.
   - The points and exclusions, when stage 3 and 4 did not show them: "Most points: citizenship 18, schools and healthcare 18. Want to change them?"
3. The rows: rank, country, total, living cost for their household (from `ranking.md`) next to the home number, and `Way in` with what it asks and, when it says so, after how many months it ends. At most two notes per row, in this order: one `no-gain` note, with both numbers ("corruption index 39, home 41"), then `investor-only`, then `route-no-pr`, then the rest, first what they called "must have" or "very important". Say a note that is on most rows once, under the table. Before you send the rows, read `What the way in asks for` at the end of `comparison.md`. When a permit asks for something they have not said they have (staff to hire, years of pension contributions, a diploma, past turnover), say it in that row in a few words, in place of a note: an amount alone reads like a price. Which rows depends on the budget. When one of the first ten is over it, `ranking.md` says which list comes first, under `Within your budget`. Follow that line:
   - "This list comes first": show `Within your budget` as the list, then "Higher totals, above your budget": only countries whose total is higher than the first one within the budget, and no such part when there is none. At most 3 and 3 in a quick start, 5 and 5 otherwise.
   - "The ranking comes first", also when no budget is used: 5 rows in a quick start, 10 in the other ways, all of them when there are at most 10. When the line gives numbers, the first country within the budget is far behind: say that line with its numbers before the rows, it also tells what money would change it, and show the countries within the budget only on request. When nothing is within it, say so first, with the three lowest living costs from `ranking.md`. When their money will come from a job there, say that pay there decides it. In that case, and when the first country is within the budget, `Within your budget` goes right after the rows when 5 or more of the top 10 are over it.
   Then: "The rest is in ranking.md. Ask me why any country is in or out, or what changes if one answer changes."
4. Under the table, one line for each family citizenship point they chose, also when it is met: "Your children get the citizenship with you in Italy and Albania, later in Malaysia. From stored law data, the deep dive confirms it." Take it from the family rows of `comparison.md` ("with you", "later", "only if a parent lives there legally", "no data"), never from the absence of a flag. A country whose passport they hold has no family rows: say that they are a citizen there already, and that the deep dive looks up what their children and their wife or husband get through them. When another country you show is not in it, run `compare --codes` with every country you show, because it replaces the file. In the same place, say what the data does not know for them, only what applies, and which stage looks it up: whether a partner may work and children may come, and for a couple on one permit (retired, remote) whether the wife or husband may live there on the same permit (route check), whether their licence or diploma is accepted and what their job pays there (deep dive).
5. From `comparison.md`, the first three countries you show, at most 5 rows: their reasons for moving and their "must have" and "very important" wishes first. Housing only with its label, "average of long-standing tenants". Where newcomers likely rent on another market (Singapore), say that the deep dive looks at real listings.
6. One line, in every message with a ranking: these are stored figures, each from its own year, not checked today. The route check reads the residence rules on official pages and then real costs for the first five, the deep dive checks the rest.

After a small change, show only what moved.

When the stored living cost of their home is far from what they live on, say both numbers and what the stored one is: a single person's average with rent, times the household. A "must have" on cost compares with the stored one.

The early career profile adds, under point 2:

- When a budget is used: it is what they can spend today, from whomever it comes, not a local salary.
- The tax number is an estimate for a salary of 36,000 USD a year there, because their future pay is not known. It leaves out social contributions and special regimes, so it is not their tax bill.
- Only when `income_source` is `student` and there is no key `study`: the study routes in the data say little about the right to work while studying or after. The route check looks up both for the first ten countries.

## Why this country, and what if

- **"Why is Spain not there?", "why is Uruguay first?":** run `explain --codes`, never answer from memory. When it is out, say every reason it lists in plain words, then where it would stand if they keep it. When it is in, say the two or three categories where it loses most points, each with the number behind it and the home number. A route line that says "for somebody who looks for a job there" is a question back: would they?
- **"What if I earn more, spend less, drop a condition?":** run `what-if`, say the two list lengths, the new first three, and at most five countries that come in or go out, with the reason. Say that nothing is saved. When they want to keep the change, follow "Change some answers" below.
- Both use the stored data. An excluded country can still have a route that the data lacks: offer `kept_countries` and the route check.

## After the ranking

After every first result, offer these equally, with none recommended:

- **Change some answers:** edit `answers.json`, delete each changed key from `assumed`, run `persona` again (quick start only), then `rarity`, `weights`, `rank`, `compare`. Re-apply point changes they made before. For a new income or savings figure, follow the Stage 1 note. When any answer the route check used changes (income, savings, passports, family, age, planned stay, willing to invest or to work there), empty `route_failed` and `too_late`: those countries need a new route check. A new date empties `too_late` alone. A new way of living ends the amounts in `live-costs.json`: read them again. A new budget changes no residence route, because routes read income and savings: say so.
- **Continue to the full setup** (only for somebody who has not done it): only what is missing or was assumed (see the intake).
- **Go on with this list:** stage 6. With a fixed date, say that this step is the one that tells what they can reach in time.

If the person wants a removed country back (for example they know a route the cache lacks), add its code to `kept_countries` (and take it out of `route_failed`) and re-run `rank`: it skips the route check, the "must have" filters and the rule on countries no better than home, gets the flag `kept-by-you`, and the route screen checks it like any other.

## Flags

Explain each in words; `references/categories-and-scoring.md` has one line per flag. The route screen and deep dives settle them.

- Money and routes: `over-budget`, `route-funds:<type>:<usd>`, `near-threshold:<route>`, `unknown-minimum:<route>`, `unknown-route`, `investor-only`, `route-no-pr`, `too-late`
- Right to live there: `free-movement` (conditions in `data/free-movement.json`), `family-route`, `dual-citizenship:restricted`, `dual-citizenship:no`, `family-citizenship:<point>:<value>`
- Visits: `shared-90-180:<zone>`, `shared-90:<zone>`, `short-visa:<days>`, `unknown-visa-length`
- Next to home: `not-above-home`, `no-gain:<reason>`
- Data gaps and age: `missing:<category>`, `cost-like:<code>` (the living cost is a neighbour's, say "about, as in Switzerland"), `unknown-must:<category>`, `unknown-family-citizenship`, `partial:rule_of_law`, `sources-disagree:rule_of_law`, `stale:<fact>`, `old-data:<fact>`, `general-prices`
- Other: `religious-restrictions`, `kept-by-you`

For `dual-citizenship:restricted`, some nationalities may keep theirs. For each country you show with it, read the `source` of `dual_citizenship` in `data/countries.json` and say whether theirs is named (Spain names Latin Americans, Filipinos and others).

When citizenship counts for them, read the `source` of `naturalization_years` in the same way: it can name fewer or more years for their nationality. The score knows two of these cases, Spain (2 for Latin Americans and Filipinos) and Portugal (7 for the EU and Portuguese speaking countries), and uses the general number everywhere else.

## Source rules

- Tier A: official (immigration authority, law text, embassy, government statistics). Tier B: law firms, official visa centres, reputable news. Tier C: blogs, aggregators, visa agents, social media.
- A verdict (pass, fail, score change) needs tier A (one exception, in the deep dive template). Tier C alone is a lead, marked "unverified".
- Check the opposite: for every "easy" claim, find what contradicts it (extra conditions, nationality lists, quotas, end dates, local tax).
- Note each rule's date and whether it applies to the person's passport. When sources disagree, the official one wins; record the disagreement.
- Full rules: `references/source-rules.md`.

## Data

`data/countries.json` holds cached facts (value, date, source, tier). `data/visa-matrix.csv` is the passport visa table, tier C, dated in `data/visa-matrix.meta.json`. When a command prints `No visa table: check entry rules live.`, say so with the ranking and check the entry rules of every country you show on official pages. `data/free-movement.json` lists the agreements that let a passport live in another country, with their conditions. Every country has facts, with some gaps (`data/SOURCES.md`); a category with no data scores 5 and is flagged `missing:<category>`. Never write facts into the skill's `data/` folder from a conversation. Maintainers: `references/maintaining-data.md`.

## Common mistakes

- Asking a preference for a category set to "Doesn't matter".
- Treating the visa matrix or a cached route as final. Confirm on an official page before calling a route a pass.
- Writing a deep dive without asking its scope first.
