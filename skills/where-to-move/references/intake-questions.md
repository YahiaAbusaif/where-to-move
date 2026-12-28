# Intake questions

Each choice question lists its options in the `Options:` line (at most 4; the question tool adds "other"). The field after a question is where the answer goes in `answers.json`.

Before each question: skip it when their words or an earlier answer already settle it.

## Start

How would you like to start?
  Options: Quick start with a profile · Full setup · Tell me in your own words

All three write the same `answers.json` and end with the table in "What you understood". Note the way in `STATUS.md`.

## Quick start

1. One message, typed: your passports (all of them), the country you live in now, the languages you speak well enough to work in, and your spouse's or partner's passport when it differs. → `nationalities`, `current_country`, `languages`, `spouse_nationalities`. When they live outside their passport country, also ask the comparison question and the question about moving back, both in screen 1 below.
2. Which of these is closest to you? → the profile for `persona`
  Options: Early career or student · Family with children · Retired on savings · Remote worker
  Values: `early_career`, `family`, `retired`, `remote_worker`. Any other answer means full setup.
3. One screen of four:
   - The profile's own question, from the table below.
   - Monthly net income (screen 3 of the full setup). Ask for the exact number when they can type it. → `monthly_income_usd`, `income_band_max`
   - Savings. → `savings_usd`, `savings_band_max`
   - Family (the four options of screen 2). → `family`. How many move with them, when they already said it → `adults`, `children`
4. What bothers you where you live now? The two "why move" questions of screen 4. → `why_move` (an empty list when nothing)
5. How they want to live and when, from screen 5: where they would live (`lifestyle.housing`, not for a family with children), whether they would give some of it up (`lifestyle.flex`), when they want to have moved (`move_by`), and, unless that is open, what if it takes longer (`date_fixed`). `persona` takes an ordinary area, mixed food and public transport for the rest and lists them as assumed.
6. Only when they apply, on one screen: how many children move with them (screen 2), for married people only and in the same screen: your spouse's passport, if it is another one than yours (optional), which climate (when they chose climate), which family citizenship points (when they are married or have or plan children, never for repeated visits), the follow-up for a top money band, how much they can spend a month when their income is 0, whether they would invest (`invest`, screen 3, not for a student or somebody who will look for a job there), and `keep_nationality` when citizenship is a "must have" for them. Write an empty list for a multiple question where they pick nothing, so it is not asked again.

| Profile | Its own question | Values |
| :--- | :--- | :--- |
| Early career or student | Study first or work first? Options: Study first · Work first · I already work remotely | `income_source`: `student`, `job_seeker`, `remote_job`. After "Study first" go on with `study-abroad.md` |
| Family with children | Where does your income come from? (the income source question of screen 3) | `income_source` |
| Remote worker | Who do you work for? Options: An employer in another country · My own business or clients | `income_source`: `remote_job`, `freelance_business` |
| Retired on savings | Monthly living budget for your household (screen 4) | `budget_usd` |

The budget is asked only of retired people and of people with no income. For somebody who will look for a job there, `persona` counts no budget and no cost, because today's pay says nothing about a salary there: say so, and that the living cost still stands in the list. A budget they name themselves counts. For the others `persona` takes their income as the budget, and the result says so.

Then write only what they told you into `answers.json`, with these two additions. Do not write a level for a reason for moving: `persona` makes its category at least "very important" and says so.

- Picking family citizenship points with the retired or remote worker profile: write `"importance": {"citizenship": "nice"}`.
- Anything else they said (a faith, a culture, a flight time) goes in `importance` and `preferences` at the level they used.

Run `persona <profile> "relocation-plan/<person>"`. It adds the rest and records it under `assumed`. Then show the table.

## Tell me in your own words

Ask: "Write what bothers you where you live now and what you want instead, in your own words." (Skip it when they already did.)

1. Fill `answers.json` from the text. Keep each wish at the level they used: "must", "cannot accept" → `must`; "important", "really want" → `very`; "would like" → `nice`. "Matters a lot", "what drives us out", "want to do X freely" → `very`, marked as a guess in the table with "say must if a country without it is out".
2. Guess the rest and mark it as a guess in the table. A guess never becomes a "must have".
   - `importance`: every category they did not mention is `nice`, except `culture`, `religion`, `climate`, `distance`, `ownership` and, when no local job is needed, `jobs`, which are `none`.
   - In `preferences`: `entry_max` `easy_visa`, `taxes` `balanced`, `language` `{"mode": "close"}`, `keep_nationality` true (unless citizenship is a must, then ask).
   - `why_move`: only what they say is bad where they live now. A wish is not a reason (screen 4), and neither is what drove them out of a country they have left.
   - Top level keys: `career_change` `maybe`, `religion` `prefer_not`, `stay` `over_5y`. No `budget_usd` for somebody who will look for a job there (see "The budget").
3. Ask only for these, when the text does not give them, on as few screens as possible:
   - passports, current country, languages, income source, income, savings, age;
   - when they live outside their passport country, the comparison question and the question about moving back (screen 1);
   - family (a parent who names no spouse is not guessed to be married), and when married the spouse's passports;
   - how long each visit is, for repeated visits;
   - countries they want removed;
   - `need_local_job`, whenever somebody in the household may look for work there, also the partner of a remote worker. For a retired person or a remote worker with no such partner, write `"no"` without asking;
   - how much they can spend a month, when they named no budget and their money comes from outside the country (remote work, own business, pension, savings, family) or their income is 0. Do not take the income for it: somebody who earns 3,000 may want to spend 2,500;
   - whether they would invest (`invest`), for the people screen 3 asks;
   - the family citizenship points when married or with children, never for repeated visits;
   - `keep_nationality` when citizenship is a must, because then it removes countries;
   - where they would live (`lifestyle.housing`), whether they would give some of it up (`lifestyle.flex`), when they want to have moved (`move_by`) and what if it takes longer (`date_fixed`), all from screen 5. Area, food and transport they did not mention are a guess: `ordinary`, `mixed`, `public`;
   - `safety_limit` when safety is a must.

## The budget

One rule in every way of starting: the budget is what they can spend a month, from whomever it comes (pay, pension, savings, family, a grant). Money from family or others is never income. A student who gets support has a budget, also when they want to work there later.

Only somebody who will look for a job there and names no amount has none: leave `budget_usd` out and set `importance.cost` to `none`. Say why: today's money says nothing about a salary there, and countries would be counted against the wrong number. The living cost stays in the table next to home. When they still want the cost to count, ask for a budget.

## What you understood

End every way with this table, before `rarity`. Levels on one row each, so it stays short. Ask: "Correct anything in one message, or say go."

| What I understood | Value | From |
| :--- | :--- | :--- |
| Passports and home | Kenyan passport, living in Kenya, English and Swahili | you |
| Work and money | nurse looking for a job there; 900 USD a month; savings under 10,000 | you |
| Monthly budget | not counted, pay from a job there decides it | my guess |
| How you want to live | your own room in a shared flat, ordinary area; you would give up some of it | you; my guess |
| When | by June 2027, you would wait for a better option | you |
| Must have | schools | you |
| Very important | job market; safety | you; my guess |
| Nice to have | visa, long-term residence, taxes, language | profile |
| Not counted | culture, religion, distance | profile |
| Also assumed | you stay over 5 years, you keep your passport, age 30 to 44 | profile |

"From" is `you`, `my guess` or `profile`. When they correct a value, write it and delete its key from `assumed`.

## Full setup

About 35 questions, one of them the importance of all 16 categories in one message. Skip those already answered.

## Screen 1: about you (free text, in chat)

1. Which nationalities (passports) do you hold? List all. → `nationalities`, ISO 3166 two-letter codes, for example `["BR"]`.
2. Which country do you live in now? → `current_country`, ISO code.
3. What do you work as? → `job`, plain text.
4. Which languages do you speak well enough to live and work in? List all. → `languages`, codes from `data/languages.json` (for example `pt`, `en`). A language missing from that file still goes in; it simply scores 0 for closeness.

Only when they live outside their passport country (`current_country` is not in `nationalities`), ask once: Which country should the others be compared with? → `reference_country`, ISO code. Leave the key out otherwise: it is then `current_country`.
  Options: Where I live now · <passport country>
  Name the country in place of `<passport country>`, one option for each passport ("Brazil", not "my passport country").

In the same case, ask in every way of starting: Is moving back to <passport country> an option? → on "No", its ISO code goes in `blacklist`
  Options: Yes · No
  With several passports, name them all in one question ("Brazil or Portugal"). An answer that names one of them counts for that one only. Without this question the country they left often ranks first, because a citizen needs no route there.

## Screen 2: household and stay

- Family → `family`
  Options: Single · Married, no children · Married with children · Single with children
  Values: `single`, `married`, `married_children`, `single_children`; anything typed as "other" is `other`.
  "A parent" or "my children" with no spouse named does not mean married: ask this question.
- With children, or when somebody else moves with them (a parent, an adult child): how many move with you, and how many of them are under 14? → `children` (under 14), `adults` (everybody aged 14 or more, the person included)
  Options: 1 child under 14 · 2 children under 14 · 3 children under 14 · Another mix (type it)
  Leave `adults` out when only the person, their spouse and children under 14 move. Without numbers, two children under 14 are counted.
- If married (never for a single parent), and not already said: does your spouse hold a different passport? → `spouse_nationalities` (empty list when no)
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
- Age → `age_band`
  Options: Under 30 · 30 to 44 · 45 to 59 · 60 or over
  Values: `under_30`, `30_44`, `45_59`, `60_plus`.

## Screen 3: work and money

- Where does your income come from? → `income_source`
  Options: Work I do remotely · I will look for a job there · Student · Retired, passive income or savings
  Values: `job_seeker`, `student`, `retired_passive`. After "Work I do remotely": For a foreign employer or your own business? → `remote_job`, `freelance_business`.
  After "Student", or when they said that they want to study there: `study-abroad.md` says whether it applies and what else to ask.
- Do you or your spouse need a local job there? when married, "Do you need a local job there?" otherwise → `need_local_job`
  Options: Yes · Maybe later, as a backup · No, my income does not depend on it
  Values: `yes`, `maybe`, `no`. Say: "Yes" also checks work permit routes; "Maybe later" leaves them closed.
- Monthly net income (USD; "other" for the exact figure) → `monthly_income_usd`, `income_band_max`
  Options: None · Under 1,500 · 1,500 to 3,000 · Over 3,000
  Values: 0 / 0, 1000 / 1500, 1500 / 3000, then the next question. Money from family or others is not income (see "The budget").
- Only after "None": Then how much can you spend a month, from whomever it comes? (free number, USD) → `budget_usd`
- Only after "Over 3,000": What is your monthly net income, more exactly? → `monthly_income_usd`, `income_band_max`
  Options: 3,000 to 5,000 · 5,000 to 8,000 · 8,000 to 15,000 · Over 15,000
  Values: 3000 / 5000, 5000 / 8000, 8000 / 15000, then the next question.
- Only after "Over 15,000": What is your monthly net income, more exactly?
  Options: 15,000 to 45,000 · Over 45,000
  Values: 15000 / 45000, 45000 / 1000000.
- Savings you could put into the move (USD) → `savings_usd`, `savings_band_max`
  Options: Under 10,000 · 10,000 to 50,000 · 50,000 to 250,000 · Over 250,000
  Values: 0 / 10000, 10000 / 50000, 50000 / 250000, 250000 / 1000000000.
- Only after "Over 250,000": How much savings, more exactly? → `savings_usd`, `savings_band_max`
  Options: 250,000 to 500,000 · 500,000 to 1,000,000 · 1,000,000 to 3,000,000 · Over 3,000,000
  Values: 250000 / 500000, 500000 / 1000000, 1000000 / 3000000, 3000000 / 1000000000.
- Not for a student, for somebody who will look for a job there, or for repeated visits: Would you put savings into a business, property or deposit there to get residence? → `invest`
  Options: Yes · No · Only if nothing else fits
  Values: `yes`, `no`. "Only if nothing else fits" leaves the key out: a country where investing is the only way in then stays, with a note. "No" removes it.

## Screen 4: money and reasons

- Monthly living budget for your household (USD; other currencies accepted as "other" and converted) → `budget_usd`
  Options: Under 1,000 · 1,000 to 2,000 · 2,000 to 3,500 · Over 3,500
  Values: the band's ceiling: 1000, 2000, 3500, 6000.
- What do you pay for rent now? (USD a month, "other" for the exact number) → `rent_now_usd`
  Options: Under 300 · 300 to 800 · Over 800 · I pay no rent
  Values: 200, 550, 1200, null.
- Why do you want to move? Two questions on one screen, both multiple → `why_move`
  Options: Climate · Cost of living · Safety · Jobs
  Options: Healthcare · Schools · Power, water and internet · Corruption and rule of law
  Values, first: `climate`, `cost`, `safety`, `jobs`. Second: `health`, `schools`, `services`, `rule_of_law`. Other reasons are noted in `STATUS.md`, not here.
  A reason they already stated is taken, here too ("I leave for better pay" is `jobs`): show it as taken and ask only for further reasons. A wish is not a reason: "good schools" is a reason only when they say that schools are bad where they live now, because each reason removes the countries that are no better than home on it.
  A reason their home already has the full score for (they like it warm and home is warm) cannot rank any country higher. When they mean something else about it (typhoons), say the data has no number for it and offer it as their own category (see "Extra categories").

An exact figure typed as "other" goes in as the value, and only the `*_band_max` becomes null. Convert other currencies to USD at today's rate and say which rate you used.

A top band ("Over ...") has a very large maximum that no route reaches, not null. Null means the figure is exact, so the person would count as having only the floor and lose every route that asks for more. With the large maximum such a route stays, flagged `near-threshold`.

## Screen 5: how you want to live, and when

A living cost says nothing without a way of living behind it, so ask everybody. What they already said is not asked. "The same as now" is an answer: ask how they live now with the same questions, and write that.

- Where would you live? → `lifestyle.housing`
  Options: A shared room · My own room in a shared flat · My own flat
  Values: `shared_room`, `own_room`, `own_flat`. Somebody who moves alone gets all three, a couple the last two. A family with children is not asked: `own_flat`.
- Which kind of area? → `lifestyle.area`
  Options: The lowest rent, also when it is basic · An ordinary area · A modern area
  Values: `cheapest`, `ordinary`, `modern`. "A modern flat" is `modern`, also when they name no area: the higher rent comes with the building.
- How do you eat? → `lifestyle.food`
  Options: I cook most days · About half and half · Mostly out or delivered
  Values: `cook`, `mixed`, `eat_out`.
- How do you get around? → `lifestyle.transport`
  Options: Public transport · Taxis and ride apps · My own car
  Values: `public`, `taxi`, `car`.
- Is this how you want to live there, or would you give some of it up? → `lifestyle.flex`
  Options: I want to keep it · I would give up some of it · I will live on as little as needed
  Values: `keep`, `some`, `save`. After "some", ask which part (multiple: housing, area, food, transport) → `lifestyle.flex_on`, for example `["housing"]`.
- When do you want to have moved? → `move_by`
  Options: Within 3 months · Within 6 months · Within a year · Open, whatever is easier
  Write the date and not the words, so that it does not move when the plan is resumed: today plus the months, `2027-06-27`. A month or a day they name stays as it is (`2027-06`, `2027-06-15`), "within 2 years" is 24 months, open is null.
- Unless it is open: What if it takes longer? And what is behind the date? → `date_fixed`, `date_reason`
  Options: The date is fixed · I would wait for a better option
  Values: true, false. The reason is a few words ("the visa ends", "school starts") or left out.

The date does not change the first ranking, and say so: how long a permit takes is read live in the route screen.

## Importance (one message)

Send the list, explain the levels, and ask for one typed reply. Offer the screens to people who prefer to pick.

"How much does each matter? Reply with numbers, for example `must 9, 13 · very 4, 6 · no 10, 11`. Every number you leave out counts as nice to have."

1. Getting in, visa (`entry`)
2. Long-term residence (`residence`)
3. Citizenship (`citizenship`)
4. Cost of living (`cost`)
5. Taxes (`taxes`)
6. Economic stability (`economy`)
7. Job market (`jobs`)
8. Corruption and rule of law (`rule_of_law`)
9. Safety (`safety`)
10. Culture (`culture`)
11. Religion (`religion`)
12. Language (`language`)
13. Services and infrastructure (`services`)
14. Climate and nature (`climate`)
15. Distance from home (`distance`)
16. Property and business freedom (`ownership`)

Show a category they already spoke about with its level, for example "9. Safety (you said: must have)"; it needs no answer. Keep the numbers as they are.

`must` → `must`, `very` → `very`, `no` → `none`, left out → `nice`. In the table, these `nice` levels are `you` when they sent a reply.

For people who prefer to pick: four screens of 4 questions, in the order of the list: "How much does <category> matter?"
Options: Must have · Very important · Nice to have · Doesn't matter
Values in `importance`: `must`, `very`, `nice`, `none`.

Explain once: "Must have" removes every country that fails it. "Doesn't matter" gives the category 0 points.

A category they already spoke about keeps the level they used and is not asked.

When `stay` is `short_visits`, do not ask about `residence` and `citizenship`: a visitor gets neither. Set both to `none`.

If every category comes back "Doesn't matter", say there is nothing to rank by and ask again.

## Preferences (up to 4 questions per screen)

When they pick no culture or do not know, set `importance.culture` to `none` and show Culture under "Not counted" in the table. The same for `climate` when they pick no climate and no nature. When they rated it "must have", ask again.

Ask only for categories not set to `none`. Values go in `preferences`; leave the key out for `none` categories. Categories with no preference question: `residence` (a stay of over 5 years only adds weight), `cost` (uses `budget_usd`), `economy`, `jobs` (uses `income_source` and `job`).

- `entry`: Most visa hassle you accept? → `entry_max`
  Options: Visa-free only · Up to visa on arrival or e-visa · Up to an easy visa
  Values: `visa_free`, `on_arrival`, `easy_visa`.
- `citizenship`: Do you want citizenship? → `citizenship_within`
  Options: Yes, within 5 years · Yes, within 10 years · Yes, any time · No
  Values: 5, 10, null. "No" means set `importance.citizenship` to `none`.
- `citizenship`: Must you keep your current nationality? → `keep_nationality` (in every way of starting, asked and not guessed once citizenship is a "must have")
  Options: Yes · No
  "If possible" is No when citizenship is a "must have", because Yes removes countries, and Yes otherwise. In the result say for each country you show whether it lets them keep it (`comparison.md`).
- Only when they are married or have or plan children, and never for repeated visits (a visitor gets no citizenship), asked in every way of starting and also when `citizenship` is `none` (then set it to `nice` if they pick a point): Which of these matter? (multiple) → `family_citizenship`
  Options: A child born there is a citizen · My children get it with me · My wife gets it · My husband gets it
  Offer only the points that can apply: a child born there only when a child may still be born to them (not to a couple in their sixties), "My children get it with me" only when they have children or may, and only the spouse point that fits their spouse. A single parent gets the first two at most. "The two of us get citizenship" already answers the point about the wife or husband.
  Values: `birth`, `children`, `wife`, `husband`. When an answer is "later", say what it means: a separate step after the person is a citizen.
- `taxes`: How much of what you earn may go to income tax, sales tax and customs? → `taxes`
  Options: 20 or less of every 100, even with fewer public services · Up to about 30 · More is fine with strong services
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

## Extra categories and blacklist

One typed message, both optional: "Is there anything else that matters to you? Are there countries you want removed without scoring?"

1. First check whether a wish fits one of the 16 categories (halal food sits in religion, a school in their language sits in services and language) and suggest that instead.
   A wish about the permit itself (the whole family on one permit, the partner may work, no visa runs) is no extra category: the route check looks it up. Say so.
2. If it is truly new, add it to `custom_categories` with a short `key`, a `label` and its importance (same four options). At most 2.
3. Before `rarity` when it is "must have" or "very important", otherwise in stage 4, estimate 0 to 10 for every country with facts, in one pass, into `custom-scores.json` (`{"pets": {"PT": 8, "NL": 6}}`). Each is an estimate [C]; a "must have" removal on it is marked unverified.

Removed countries go to `blacklist` as ISO codes. `auto_exclusions_kept` starts empty; stage 4 fills it with the automatic exclusions the person wants kept in the ranking. `kept_countries` starts empty; it holds countries the person brings back after a removal they dispute. `too_late` starts empty; the route screen fills it.

`career_change` is not asked: write `maybe` unless they said otherwise.

## Continuing from a quick start

Keep every answer. Ask a question only when its key is listed in `assumed` in `answers.json` or is not in the file yet. Three questions are the exception and not asked again, because a missing key is an answer: the comparison question (no `reference_country` means where they live), moving back (not in `blacklist` means yes) and investing (no `invest` means only if nothing else fits). The way of living and the date are asked like the rest: `lifestyle.housing`, `lifestyle.flex`, `move_by` and `date_fixed` when they are missing (a plan of an older version), area, food and transport when `assumed` lists them. When they answer or confirm, write the value and delete the key from `assumed`. Then `rarity`, `weights` (re-apply the points they changed before), `rank`, `compare`, without `persona`.

## The answers.json shape

```json
{
  "nationalities": ["BR"], "current_country": "BR", "job": "graphic designer",
  "languages": ["pt", "en"],
  "income_source": "remote_job",
  "monthly_income_usd": 3000, "income_band_max": 5000,
  "savings_usd": 10000, "savings_band_max": 50000,
  "budget_usd": 2000, "rent_now_usd": 550,
  "lifestyle": {"housing": "own_flat", "area": "ordinary", "food": "mixed", "transport": "public",
                "flex": "some", "flex_on": ["area", "transport"]},
  "move_by": "2027-09", "date_fixed": false, "date_reason": "school starts",
  "need_local_job": "no", "career_change": "maybe",
  "age_band": "30_44",
  "family": "married_children", "children": 3,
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
  "blacklist": [], "route_failed": [], "too_late": [],
  "auto_exclusions_kept": [],
  "kept_countries": []
}
```
