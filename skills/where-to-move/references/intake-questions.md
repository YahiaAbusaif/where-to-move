# Intake questions

Ask in this order. Each choice question lists its options in the `Options:` line (at most 4; the question tool adds "other"). The field after each question is where the answer goes in `answers.json`. Skip any question an earlier answer already settles.

## Screen 1: about you (free text, in chat)

1. Which nationalities (passports) do you hold? List all. → `nationalities`, ISO 3166 two-letter codes, for example `["BR"]`.
2. Which country do you live in now? → `current_country`, ISO code.
3. What do you work as? → `job`, plain text.
4. Which languages do you speak well enough to live and work in? List all. → `languages`, codes from `data/languages.json` (for example `pt`, `en`). A language missing from that file still goes in; it simply scores 0 for closeness.

Only when they live outside their passport country (`current_country` is not in `nationalities`), ask once: Which country should the others be compared with? → `reference_country`, ISO code. Leave the key out otherwise: it is then `current_country`.
  Options: Where I live now · My passport country

## Screen 2: work and age

- Where does your income come from? → `income_source`
  Options: Remote job for a foreign employer · Freelance or own business · I will look for a job there · Retired, passive income or savings
  Values: `remote_job`, `freelance_business`, `job_seeker`, `retired_passive`. A student answering "other" gets `student`.
- Do you need a local job market there? → `need_local_job`
  Options: Yes, I need a local job · Maybe later, as a backup · No, my income does not depend on it
  Values: `yes`, `maybe`, `no`.
- Are you open to changing career? → `career_change`
  Options: Yes · Maybe · No
- Age → `age_band`
  Options: Under 30 · 30 to 44 · 45 to 59 · 60 or over
  Values: `under_30`, `30_44`, `45_59`, `60_plus`.

## Screen 3: household and stay

- Family → `family`
  Options: Single · Married, no children · Married with children
  Values: `single`, `married`, `married_children`; anything typed as "other" is `other`.
- If married: does your spouse hold a different passport? → `spouse_nationalities` (empty list when no)
  Options: No · Yes (type it)
- Your religion (used only to check freedom to practise; stays in your local files) → `religion`
  Options: Muslim · Christian · None · Prefer not to say
  Values: `muslim`, `christian`, `none`, `prefer_not`; another faith typed as "other" goes in lowercase (for example `hindu`).
- How long do you plan to stay? → `stay`
  Options: Repeated visits of up to 90 days each · Up to 3 years · 3 to 5 years · More than 5 years
  Values: `short_visits`, `up_to_3y`, `3_to_5y`, `over_5y`.
- Only after repeated visits: How long is each visit? → `visit_days`
  Options: Up to 2 weeks · 1 month · 2 months · 3 months
  Values: 14, 30, 60, 90. Another length typed as "other" takes the next value up (45 days is 60).

## Screen 4: money and reasons

- Monthly living budget for your household (USD; other currencies accepted as "other" and converted) → `budget_usd`
  Options: Under 1,000 · 1,000 to 2,000 · 2,000 to 3,500 · Over 3,500
  Values: the band's ceiling: 1000, 2000, 3500, 6000.
- Savings you could put into the move (USD) → `savings_usd`, `savings_band_max`
  Options: Under 10,000 · 10,000 to 50,000 · 50,000 to 250,000 · Over 250,000
  Values: 0 / 10000, 10000 / 50000, 50000 / 250000, 250000 / 1000000000.
- Only after "Over 250,000": How much savings, more exactly? → `savings_usd`, `savings_band_max`
  Options: 250,000 to 500,000 · 500,000 to 1,000,000 · 1,000,000 to 3,000,000 · Over 3,000,000
  Values: 250000 / 500000, 500000 / 1000000, 1000000 / 3000000, 3000000 / 1000000000.
- Monthly net income (USD; "other" for the exact figure) → `monthly_income_usd`, `income_band_max`
  Options: Under 1,500 · 1,500 to 3,000 · 3,000 to 5,000 · Over 5,000
  Values: 1000 / 1500, 1500 / 3000, 3000 / 5000, 5000 / 1000000.
- Only after "Over 5,000": What is your monthly net income, more exactly? → `monthly_income_usd`, `income_band_max`
  Options: 5,000 to 8,000 · 8,000 to 15,000 · 15,000 to 45,000 · Over 45,000
  Values: 5000 / 8000, 8000 / 15000, 15000 / 45000, 45000 / 1000000.
- What do you pay for rent now? (USD a month, "other" for the exact number) → `rent_now_usd`
  Options: Under 300 · 300 to 800 · Over 800 · I pay no rent
  Values: 200, 550, 1200, null.
- Why do you want to move? (multiple) → `why_move`
  Options: Better climate · Cheaper living · Better infrastructure and services (power, water, internet) · Rule of law without corruption
  Values: `climate`, `cost`, `services`, `rule_of_law`. Other reasons are noted in `STATUS.md`, not here.

An exact figure typed as "other" sets the value and the `*_band_max` to null. Convert other currencies to USD at today's rate and say which rate you used.

A top band ("Over ...") has a very large maximum that no route reaches, not null. Null means the figure is exact, so the person would count as having only the floor and lose every route that asks for more. With the large maximum such a route stays, flagged `near-threshold`.

## Screens 5 to 8: importance (4 categories per screen)

Same question for each category: "How much does <category> matter?"
Options: Must have · Very important · Nice to have · Doesn't matter
Values in `importance`: `must`, `very`, `nice`, `none`.

Explain once: "Must have" removes every country that fails it. "Doesn't matter" gives the category 0 points.

When `stay` is `short_visits`, do not ask about `residence` and `citizenship`: a visitor gets neither. Set both to `none`.

| Screen | Categories (key, how to name it) |
| :---: | :--- |
| 5 | `entry` (getting in: visa), `residence` (long-term residence), `citizenship` (citizenship), `cost` (cost of living) |
| 6 | `taxes` (taxes), `economy` (economic stability), `jobs` (job market), `rule_of_law` (corruption and rule of law) |
| 7 | `safety` (safety), `culture` (culture), `religion` (religion), `language` (language) |
| 8 | `services` (services and infrastructure), `climate` (climate and nature), `distance` (distance from home), `ownership` (property and business freedom) |

If every category comes back "Doesn't matter", say there is nothing to rank by and ask again.

## Screens 9 and 10: preferences

Ask only for categories not set to `none`. Values go in `preferences`; leave the key out for `none` categories. Categories with no preference question: `residence` (a stay of over 5 years only adds weight), `cost` (uses `budget_usd`), `economy`, `jobs` (uses `income_source` and `job`).

- `entry`: Most visa hassle you accept? → `entry_max`
  Options: Visa-free only · Up to visa on arrival or e-visa · Up to an easy visa
  Values: `visa_free`, `on_arrival`, `easy_visa`.
- `citizenship`: Do you want citizenship? → `citizenship_within`
  Options: Yes, within 5 years · Yes, within 10 years · Yes, any time · No
  Values: 5, 10, null. "No" means set `importance.citizenship` to `none`.
- `citizenship`: Must you keep your current nationality? → `keep_nationality`
  Options: Yes · No
- `citizenship`, only when they are married or have or plan children: Which of these matter? (multiple) → `family_citizenship`
  Options: A child born there is a citizen · My children get it with me · My wife gets it · My husband gets it
  Values: `birth`, `children`, `wife`, `husband`. When an answer is "later", say what it means: a separate step after the person is a citizen.
- `taxes`: Which fits you? → `taxes`
  Options: Low tax even with fewer public services · Balanced · High tax is fine with strong services
  Values: `low`, `balanced`, `high_ok`.
- `rule_of_law`: What matters most here? (multiple) → `justice`
  Options: Low corruption · The same law for everyone, rich or poor · Freedom to speak
  Values: `corruption`, `same_law`, `speech`. All three count in the score when none is chosen; a "must have" then checks corruption only.
- `safety`, when it is "must have": Compared with where you live now? → `safety_limit` (name the `reference_country` instead when they chose another one)
  Options: Safer than now · About the same or safer · A little less safe is fine · A fixed limit
  Values: `safer`, `same`, `less_ok`, `fixed`. The limit is on homicides per 100,000; "fixed" is 8. Active war always removes a country.
- `culture`: Which cultures suit you? (multiple) → `cultures`
  Options: Western · Middle Eastern or Arab · East Asian · Latin American
  Values: `western`, `middle_eastern_arab`, `east_asian`, `latin_american`. Map "other" to the closest of `eastern_european`, `southeast_asian`, `south_asian`, `african`, `caucasus_central_asian`, `oceanian`.
- `religion`: Which fits you? → `religion_env`
  Options: Muslim majority · Christian majority · Any majority, as long as I can practise freely
  Values: `muslim_majority`, `christian_majority`, `practise_freely`.
- `language`: Which fits you? → `language`
  Options: A language I already speak · A language close to one I speak (easier to learn) · I am happy to learn any language
  Values: `{"mode": "speak"}`, `{"mode": "close"}`, `{"mode": "learn_any"}`. A named language or family typed as "other" becomes `{"mode": "target", "target": "es"}` or `{"mode": "target", "target": "branch:romance"}` (branch names are in `data/languages.json`).
- `services`: Which matter most? (multiple) → `services`
  Options: Healthcare · Schools · Power, water and internet · Public transport
  Values: `healthcare`, `schools`, `utilities`, `transport`.
- `services`, when healthcare is chosen: Do the health costs you pay yourself matter? → `health_costs`
  Options: Yes · No
  Values: true, false. Say that healthcare coverage does not mean free care: a country can cover many services and still leave people to pay much of the bill themselves.
- `climate`: Which climate? (multiple) → `climate`
  Options: Cold winters · Mild, four seasons · Warm or hot
  Values: `cold`, `mild`, `warm_hot`.
- `climate`: Which nature do you want nearby? (multiple, optional) → `nature`
  Options: Sea or coast · Mountains · Green and forests
  Values: `coast`, `mountains`, `forests`.
- `distance`: Longest flight home you accept? → `max_flight_hours`
  Options: 1 to 2 hours · Up to 4 hours · Up to 6 hours · Doesn't matter
  Values: 2, 4, 6, null.
- `ownership`: Which rights do you need? → `ownership`
  Options: Buy property · Open a business without a local partner · Both
  Values: `["property"]`, `["business"]`, `["property", "business"]`.

## Extra categories

Ask: "Is there anything else that matters to you that we did not ask about?" (free text, optional).

1. First check whether it fits one of the 16 categories (halal food sits in religion, a school in their language sits in services and language) and suggest that instead.
2. If it is truly new, add it to `custom_categories` with a short `key`, a `label` and its importance (same four options). At most 2.
3. In stage 4, estimate 0 to 10 for every country with facts, in one pass, into `custom-scores.json` (`{"pets": {"PT": 8, "NL": 6}}`). Each is an estimate [C]; a "must have" removal on it is marked unverified.

## Blacklist

Ask: "Any countries you want removed without scoring?" (free text, optional) → `blacklist`, ISO codes.

`auto_exclusions_kept` starts empty; stage 4 fills it with the proposed automatic exclusions the person wants kept in the ranking. `kept_countries` starts empty; it holds countries the person brings back after a removal they dispute (see `categories-and-scoring.md`).

## The answers.json shape

```json
{
  "nationalities": ["BR"], "current_country": "BR", "job": "graphic designer",
  "languages": ["pt", "en"],
  "income_source": "remote_job",
  "monthly_income_usd": 3000, "income_band_max": 5000,
  "savings_usd": 10000, "savings_band_max": 50000,
  "budget_usd": 2000, "rent_now_usd": 550,
  "need_local_job": "no", "career_change": "maybe",
  "age_band": "30_44",
  "family": "single",
  "spouse_nationalities": [],
  "religion": "prefer_not",
  "why_move": ["cost", "rule_of_law"],
  "stay": "over_5y",
  "importance": {"entry": "must", "residence": "very", "citizenship": "nice", "cost": "very",
                 "taxes": "nice", "economy": "nice", "jobs": "none", "rule_of_law": "very",
                 "safety": "very", "culture": "nice", "religion": "none", "language": "nice",
                 "services": "nice", "climate": "nice", "distance": "none", "ownership": "none"},
  "preferences": {
    "entry_max": "easy_visa",
    "citizenship_within": null, "keep_nationality": true,
    "taxes": "balanced",
    "justice": ["corruption", "speech"],
    "cultures": ["western", "latin_american"],
    "language": {"mode": "close"},
    "services": ["healthcare", "utilities"], "health_costs": true,
    "climate": ["mild", "warm_hot"], "nature": ["coast"]
  },
  "custom_categories": [],
  "blacklist": [],
  "auto_exclusions_kept": [],
  "kept_countries": []
}
```
