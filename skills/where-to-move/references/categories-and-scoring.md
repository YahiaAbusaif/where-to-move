# Categories and scoring

Every category scores a country from 0 to 10. The weighted total is out of 100: `total = sum(weight x score / 10)`. Use this file to explain any number in `ranking.md`.

## Weights

`wtm.py weights` proposes the split:

- Shares per importance: Must have 3, Very important 3, Nice to have 1, Doesn't matter 0.
- Each "why move" choice adds 1 share to its category: `climate`, `cost`, `services`, `rule_of_law`, `safety` and `jobs` to the category of that name, `health` and `schools` to `services`. A category gets it once, also when several choices point to it.
- A planned stay of over 5 years adds 1 share each to `residence` and `citizenship`.
- Needing a local job adds 1 share to `jobs`.
- Shares are scaled to 100 and rounded so the total is exactly 100. Bonuses never apply to a category set to "Doesn't matter".

The person may change any number; keep the total at 100. One category may get more than 10.

## Scales

| Key | Inputs | Score 0 to 10 | "Must have" fails when |
| :--- | :--- | :--- | :--- |
| `entry` | best visa level over all their passports | own passport or visa-free 10, visa on arrival 8, e-visa 7, visa required 4, no admission 0; at most 5 when the days allowed are fewer than a short visit (see Short visits) | the level is worse than the accepted one (visa-free, then on arrival or e-visa, then visa required). The days allowed are fewer than a short visit. No admission removes the country whatever the importance |
| `residence` | permanent residence path, years to it | no path 0; 3 years or less 10, up to 5 8, up to 8 5, more 3; path with unknown years 5. At most 2 when their way in leads to none (see Residence route gate) | no path to permanent residence, or none through their way in |
| `citizenship` | years to naturalize, dual nationality, passport strength | years part of 5 (up to 5 years 5, up to 8 4, up to 10 3, more 1) + dual part of 3 (allowed 3, restricted 1, not allowed 0) + strength part of 2 (150 or more visa-free or on-arrival destinations 2, 100 or more 1); without the visa table the other two parts are scaled to 10. No path at all scores 0. Family points they pick take part of the score (see Family citizenship). It counts half when their way in leads to no permanent residence | no path, or slower than their limit, or dual nationality not allowed when they must keep theirs |
| `cost` | solo monthly cost in a mid-sized city x household (see Household), divided by budget = r | r up to 0.5 10, 0.6 9, 0.7 8, 0.8 7, 0.9 6, 1.0 5, 1.15 3, 1.3 1, more 0 | r above 1.0 |
| `taxes` | T: how much of every 100 USD they earn goes to income tax, sales tax and customs (see Taxes below) | low: 10 - T / 4; balanced: 10 when T is 20 or less, else 10 - (T - 20) / 2; high is fine: 10. Clamped to 0 to 10 | low: T above 20; balanced: T above 30; high is fine: never |
| `economy` | currency change against the US dollar over 5 years c, inflation i | 2 x the worse of: currency (c from -5 up 5, from -15 4, from -30 3, from -50 1, else 0) and inflation (under 5 5, under 10 4, under 20 3, else 0) | score 0 (currency collapse or inflation of 20% or more) |
| `jobs` | openness of the local market to foreigners o (0 to 2), unemployment u | 3o + (u under 5 4, under 8 3, under 12 2, under 20 1, else 0) | o = 0 (market closed to foreigners) |
| `rule_of_law` | corruption index (CPI), World Bank rule of law score, equality before the law index, freedom to speak score; their `justice` choice | mean of the chosen parts, all three when none is chosen (see Justice) | a checked part is in the lowest third (see Justice) |
| `safety` | homicides per 100,000 h, conflict risk, political stability s (0 to 100) | h part of 5 (under 1 5, under 2 4, under 4 3, under 8 2, under 20 1) + conflict part of 3 (none 3, tension 1, war 0) + stability part of 2 (2 at 71.6 or more, 1 at 57.9 or more; bands in `STABILITY_BANDS`) | homicides over their limit (see Home country), or active war |
| `culture` | the country's cultural regions (main one first), their chosen cultures | main region chosen 10, another listed region chosen 6, else 0 | score 0 |
| `religion` | religion shares, places of worship by faith, restrictions, whether the majority faith's ordinary worship is limited | Muslim or Christian majority wanted: that share 0.5+ 10, 0.2+ 5, else 2. Practise freely: worship for their faith many 10, some 7, one 4, none 0; no faith given or not in the data: restrictions none 10, some 6, high 3. Then capped: some restrictions at most 6, high at most 3 (no cap for the own majority, see Own majority faith) | majority wanted and share under 0.5; or practise freely and no place of worship; or high restrictions, and either practising freely and not the own majority, or the own majority's worship is limited |
| `language` | the country's languages and shares, their languages, their choice | speak, close, learn any: the language score below. A named language or family: 10 when it is official or spoken by half, 6 when it is in the same branch, else 0 | speak: under 8; close: under 6; learn any: never; named: under 10 |
| `services` | healthcare, schools, utilities (power, water, internet), public transport, each 0 to 10; out of pocket share of health spending when asked | mean of the chosen services (all four when none chosen); see Health costs | a chosen service under 4 (healthcare reads coverage only) |
| `climate` | climate types, coast, mountains, forests | 7 if a chosen climate is present, plus 3 x share of chosen nature present; no nature chosen: climate part x 10 / 7 | no chosen climate present |
| `distance` | great-circle distance between capitals | hours = km / 800 + 0.5; up to 2 10, up to 4 8, up to 6 6, up to 9 3, more 1 | hours above their limit |
| `ownership` | foreigners may buy property; business without a local partner | property free 10, restricted 5, no 0; business yes 10, no 0; mean of the chosen rights | a chosen right scores 0 |

Political stability is the World Bank WGI score on its 0 to 100 scale (the WGI percentile ranks were retired in 2025).

## Taxes

T is an estimate for this person, not a tax bill. It adds three parts, each as a share of what they earn:

- Income tax: `income_tax_pct` at their yearly income. It is stored for 12,000, 36,000 and 72,000 USD, for a single person without children, and read in between. Money from abroad follows `foreign_income_taxed`: `work` for remote and freelance income, `pension` for retired people. `no` counts nothing, `remitted` counts only what they need to live on (the budget), `unclear` counts as taxed. Someone who will work there (`job_seeker`, or `need_local_job` is `yes`) counts as earning 36,000 USD there and taxed on all of it.
- Sales tax: `sales_tax_pct` on half of what they spend, because rent, basic food and health mostly carry none.
- Customs: `import_tariff_pct` on a fifth of what they spend. An unknown tariff counts as nothing, and the text says so.

They spend their budget, or what is left after income tax when that is less. Someone who will work there spends all that is left. At home the comparison takes the income they have now, taxed as local income. Without an income only the last two parts count. Social contributions, property tax, tax credits for special groups, treaties and special regimes for newcomers are not in T. The sources of the stored facts name some of those regimes, and the deep dive checks them.

## Household

The first person counts 1.0, each other person aged 14 or more adds 0.5 and each younger child 0.3 (the OECD-modified scale). `adults` holds everybody aged 14 or more, `children` the younger ones. Without them: single 1.0, married 1.5, married with children 2.1, single with children (`single_children`) 1.6, other 1.0, so two children are counted when the number is not known. The scale is about shared costs: a third bedroom or school fees can cost more, and the deep dive looks at real prices.

## Living cost for their way of living

`cost_single_usd` stands for one person in a mid-sized city who lives like this: own flat, ordinary area, cooking and eating out about equally, public transport. Without `lifestyle` in `answers.json` it is used as it is.

With `lifestyle` the number is `cost_single_usd x basket(their way) / basket(the way above)`, both at the prices of that country. A basket is housing, food at home, eating out, transport and the rest, in amounts of the United States (`data/SOURCES.md`, Lifestyle basket). Each part moves with its own price level: `housing_level` for rent, `price_levels` for food, eating out and transport, and the general level for the rest. A modern area takes the higher of the rent level and the general level, the lowest rent takes the lower one, because the stored rent level is what long-standing tenants pay. A part with no level of its own takes the general one, with the flag `general-prices`.

- It is counted for the household, and it is the one number behind the score, `over-budget`, the budget list, `rarity`, `compare` and `what-if`. Home is counted for the same way of living.
- `Your lifestyle and your budget` in `ranking.md` compares it with the budget in the middle one of the first ten: above the budget it is over, above 90% of it tight.
- An amount in `live-costs.json` replaces the model for its country, as long as it was read for the same way of living and the same household.
- With `lifestyle`, a `cost` in `verified-scores.json` is not used, because it was given for one way of living.
- It is a model. How far it is from real rents is in `data/SOURCES.md`, Limits.

## Home country

The home country is `reference_country`, or `current_country` without it. It changes no score and no total.

**No better than home, left out.** Of the reasons for leaving, `health`, `schools`, `services`, `safety` and `rule_of_law` count here, when both countries have the number. A country is no better on a reason when it is at or below home and also below the world's top fifth. A country that is no better on more than half of them is removed, under `not_better_than_home` in the filter table, with the numbers in the reason. One of two or one of three stays, with the `no-gain` flags. Cost, jobs and climate never remove a country this way.

- `health`, `schools` and `services` compare one fact each: healthcare coverage, schools, and power, water and internet (not the whole `services` score). The top fifth starts at healthcare 82 of 100, schools 6.4 of 10 and power, water and internet 96 of 100 (`TOP_FIFTH`).
- `safety` and `rule_of_law` compare the scores as ranked, verified and partial ones included. Their top fifth is cut over all countries under the same answers.
- `kept_countries` brings a country back. A country in `auto_exclusions_kept` skips this rule too, but not the route gate or a "must have"; when one of those removes it, `ranking.md` names it with the reason.
- When the rule leaves fewer than 10 countries, `ranking.md` says so and names the reason that, taken out of `why_move`, brings most of them back.

`safety_limit` sets when the safety "must have" fails on homicides per 100,000, h, against the home rate r. Without a home rate every choice acts as `fixed`.

| `safety_limit` | Fails when |
| :--- | :--- |
| `safer` | h is r or more |
| `same` | h is above the higher of 1.25 r and r + 0.5 |
| `less_ok` | h is above the higher of 2 r and r + 1 |
| `fixed` (default) | h is 8 or more |

Two flags compare a country with the home country under the same answers. A number missing on either side writes no flag, and the home country is never flagged against itself.

- `not-above-home`: `rule_of_law`, `safety` and `services` all score no higher than at home.
- `no-gain:<reason>`, for each `why_move` choice: the five reasons above when the country is no better on them by the same rule, so never in the world's top fifth; `cost` when the solo monthly cost is at or above the home one; `climate` when that category scores no higher, unless home already has the full score, since nothing can be higher. `jobs` writes no flag, because at home the person may work anyway.

## Short visits

This applies when `stay` is `short_visits` and `visit_days` (14, 30, 60 or 90) is given. The visa table holds a number of days for some visa-free pairs and none for visa on arrival or e-visa.

- One passport that gives enough days settles it: no flag.
- Else, when a passport enters visa-free, on arrival or by e-visa with no known number: `unknown-visa-length`. The score and the "must have" stay as they are.
- Else the flag is `short-visa:<days>` with the most days any passport gives. The entry score is at most 5 and the entry "must have" fails.

It is not checked for their own passport, under free movement, or when every passport needs a visa or has no admission. The flags show whatever the weight of `entry`.

## Own majority faith

This applies when at least half the people share their faith (`muslim`, `christian`, `jewish`, `hindu` or `buddhist`) and `religion_env` is "practise freely" or that faith's majority. `majority_practice_restricted` then decides:

| Value | Score | "Must have" |
| :--- | :--- | :--- |
| false | no cap | passes |
| true | capped | fails when restrictions are high; else passes with `religious-restrictions` |
| not on file | capped | passes; `religious-restrictions` when restrictions are high and they chose "practise freely" |

The value reads the majority faith as a whole, not its branches.

## Justice

The `rule_of_law` score is made of three parts: corruption, the same law for everyone, and freedom to speak. Each number gets 10, 7.5, 5, 2.5 or 0 points by the limits below (the world's 80th, 60th, 40th and 20th percentile). A number equal to a limit belongs to it.

| Part (`justice`) | Fact | 10, 7.5, 5, 2.5 from | "Must have" fails at or below |
| :--- | :--- | :--- | :--- |
| `corruption` | `cpi` | 60, 45, 34, 26 | 33 |
| `same_law` | `wgi_rule_of_law` | 72.7, 61.9, 51.1, 41.3 | 48.1 |
| `same_law` | `equal_law_index` | 0.905, 0.807, 0.605, 0.336 | 0.545 |
| `speech` | `voice_score` | 74.3, 62.1, 49.3, 35.1 | 44 |

- The score is the mean of the chosen parts that have data, all three when none is chosen. `same_law` is the mean of the points of the indexes present.
- A "must have" checks each chosen part, and corruption only when none is chosen. `same_law` fails only when every index present is at or below its limit. A checked part with no data does not remove the country; it gets `unknown-must:rule_of_law`.
- `partial:rule_of_law`: a chosen part has no data, so the score is the mean of the others.
- `sources-disagree:rule_of_law`: the two law indexes are 5 points or more apart. The score takes their mean.

## Family citizenship

`family_citizenship` holds the points the person picked. Without it, or with none picked, nothing changes. For a single parent (`single_children`) the `wife` and `husband` points are ignored.

| Point | Fact | Met 1 | Met 0.5 | Met 0 |
| :--- | :--- | :--- | :--- | :--- |
| `birth` | `citizenship_by_birth` | yes | conditional (a parent's legal stay or status) | no |
| `children` | `children_follow` | yes | later | no |
| `wife` | `spouse_follows.wife` | with_you | later | no |
| `husband` | `spouse_follows.husband` | with_you | later | no |

"Later" means a separate step after the person is a citizen.

- The score is `0.7 x the score in Scales + 0.3 x 10 x share`, where share is the mean of the picked points that are known. With none known it stays as in Scales.
- `unknown-family-citizenship`: a picked point is not on file or not settled.
- No path to citizenship still scores 0, and their own passport still scores 10. The "must have" does not read these points.

## Health costs

Healthcare coverage does not mean free care. When `health_costs` is true and healthcare is among the counted services, the healthcare part is `0.7 x coverage + 0.3 x (10 - p / 7)`, the second term kept between 0 and 10, where p is the percent of health spending people pay out of pocket (`out_of_pocket_pct`). Without that number it stays coverage only.

## Language score

The best match over all their languages counts.

| Score | Meaning | Example |
| :---: | :--- | :--- |
| 10 | An official language spoken by at least half the people is one they speak | Arabic speaker in Jordan |
| 8 | One of their languages is spoken by at least 40% | English speaker in the Netherlands |
| 6 | A main local language is in the same branch as one they speak | Spanish speaker in Portugal; Polish speaker in Czechia |
| 3 | Different branch, same script | Arabic speaker in Iran |
| 0 | Unrelated | Arabic speaker in Japan |

Branches and scripts come from `data/languages.json` (Romance, Germanic, Slavic, Semitic and so on). The big family alone is too broad: Hindi and English are both Indo-European.

## Residence route gate

Not a weighted category. It applies when the stay is longer than repeated 90-day visits and the country is not one of their nationalities. Three things are checked in this order:

1. One of their own passports lets them live there under an agreement in `data/free-movement.json` (the EU, for example): the gate passes with the flag `free-movement`. The conditions are in that file. The `residence` and `jobs` "must have" filters then never remove the country. Scores do not change, so jobs and ownership still describe other foreigners.
2. Their spouse holds the country's passport, or may live there under such an agreement: the gate passes with the flag `family-route` (a spouse or family route; the route screen confirms it).
3. Otherwise the country stays in only if at least one cached route fits:

- digital nomad: remote job or freelance income
- self-employed: freelance or own business
- retirement and passive income: retired or passive income; retirement also needs the top of their age band to reach the minimum age
- investor: any income source, never when `invest` is `no`
- job seeker and work permit: they will look for a job there, or they need a local job
- study: they are a student

The five types above also need the money. Every threshold on the route must be met, each on its own: monthly income against the minimum income, savings against the minimum funds, and savings against the minimum investment (never against their sum). Job seeker, work permit and study routes check no money.

A route closed to every passport they hold does not fit. A route that fits with a known minimum, or that checks no money, gives no flag (but see study below). When none does, up to two flags show:

- `near-threshold:<route>`: a minimum is above their band's floor but within the band's top.
- `unknown-minimum:<route>`: the route checks money, but no income, funds or investment minimum is known.

`route-funds:<type>:<usd>` shows the money the person's own way in asks for: the study route for `income_source` `student`, the job seeker route for `job_seeker`, no other income source. It shows when such a route fits, each of them has a known minimum for funds and each minimum is above their savings (the top of their band). It names the smallest. A work permit route does not silence it, because it needs a job offer first. A fitting route whose money is checked and within their reach does.

A student whose study route has no amount on file gets `unknown-minimum:study`, unless a smaller known amount or a money route is within reach.

`invest` is `yes`, `no` or left out ("only if nothing else fits", and people who are not asked). Left out, an investor route still fits, with four differences: when another route fits too, only that other route decides whether their way in leads to permanent residence, an investor route with no known amount never does, a country where every fitting route is an investor route gets the flag `investor-only`, and a remote worker or other route that may fit (near or unknown money) is shown next to an investor route whose money is enough, with its flag.

A country with no cached routes passes with `unknown-route`. **The score follows their own way in.** When a route had to fit and none of the fitting ones (counting an unknown minimum) leads to permanent residence, `residence` scores at most 2 and `citizenship` counts half, because years on a stay that cannot last rarely count. `residence` as a "must have" removes the country: "residence: no route that fits you leads to permanent residence", and `kept_countries` still brings it back. `route-no-pr` shows when `residence` or `citizenship` has weight. None of this applies to their own passport, a spouse's passport, free movement, a country with no cached routes or repeated visits, and verified scores are not changed. The route screen confirms all of this live.

`ranking.md` shows in `Way in` what each country is listed through: a passport, free movement, a spouse's passport, or the routes that fit, each with the smallest money it asks for: "(3,000 USD a month)", "(12,725 USD in savings)", "(85,520 USD)" to invest, or "(amount unknown)". A work permit names no amount. "up to 6 months" is added when the data knows that the stay for that amount ends, extensions included. A longer stay that asks for more money is not shown. `ranking.md` also gives the living cost for their household. `Within your budget` appears when cost is "very important" or "nice to have" and one of the first 10 is over the budget. When no ranked country is within it, the section gives the three with the lowest living costs on file. Its first line says which list is shown first: this one only when their money does not come from a job there, the first ranked country is over the budget, and the first country within it is at most 20 points behind. Totals do not change.

A permit only for founders of a start-up that investors, an incubator or a state body must back is not in the data as a way in. When the person founds one, look at those permits by hand: the text on them is in `residence_routes` in `data/countries.json` (United Kingdom, Lithuania, Malaysia, Qatar, Saudi Arabia, Singapore), and `kept_countries` brings such a country back.

## Their own passport

A country whose passport they hold gets entry `own`, residence 10 and citizenship 10, passes the route gate, and never fails the entry, residence or citizenship "must have" filters.

## Automatic exclusions

Proposed by `exclusions`, in this order: active war, sanctions that affect daily life, collapsed state services, the quality floor. The person may keep any of them.

The quality floor takes a country that is in the world's lowest fifth on at least three of four basics. A value equal to the limit does not count, and neither does a missing number.

| Basic | Fact | Below |
|---|---|---|
| political stability | `political_stability_pct` | 53.1 |
| rule of law | `wgi_rule_of_law` | 41.3 |
| healthcare coverage | `healthcare_index` | 5.2 |
| utilities | `utilities_index` | 5.5 |

## Brought back by the person

Codes in `kept_countries` skip the automatic exclusions, the no admission rule, the route gate and every "must have" filter. They are scored as usual and flagged `kept-by-you`. The blacklist and the current country still remove them.

## Flags

| Flag | Meaning |
| :--- | :--- |
| `missing:<category>` | no data for the category, scored 5 |
| `cost-like:<code>` | no living cost of its own on file: the one of this neighbour stands in, so it is an estimate. Read the real one live before it decides anything |
| `unknown-must:<category>` | a "must have" could not be checked, the country stays |
| `stale:<fact>` | the value is older than 18 months |
| `old-data:<fact>` | the statistic describes a year more than 5 years back |
| `shared-90-180:<zone>` | short visits in Schengen countries share one allowance of 90 days in any 180 |
| `shared-90:<zone>` | short visits in Guatemala, El Salvador, Honduras and Nicaragua (CA-4) share one admission of up to 90 days |
| `short-visa:<days>` | they may stay that many days, fewer than their visits last |
| `unknown-visa-length` | they can get in, the days allowed are not in the data |
| `near-threshold:<route>` | a route fits only at the top of their income or savings band |
| `unknown-minimum:<route>` | a route fits, the money it asks for is not known |
| `unknown-route` | no cached routes for the country |
| `route-funds:<type>:<usd>` | their study or job seeker route asks for more savings than they have |
| `investor-only` | investing is the only way in that fits, and they did not say that they would invest |
| `too-late` | the route screen found that the route takes longer than their fixed date allows; the country keeps its place and is not offered for a deep dive or as the pick |
| `route-no-pr` | no route that fits them leads to permanent residence; `comparison.md` then writes "not by your way in" after the years |
| `free-movement` | an agreement between countries lets them live there (`data/free-movement.json`); jobs and ownership scores still describe other foreigners |
| `family-route` | their spouse holds that passport or may live there under such an agreement |
| `dual-citizenship:restricted`, `dual-citizenship:no` | they want to keep their nationality, and the country limits or does not allow a second one |
| `family-citizenship:<point>:<value>` | a family citizenship point they picked comes `later` or is `no` there, whatever the weight of citizenship, and not for a passport they hold |
| `over-budget` | the cost for their household is above their budget |
| `general-prices` | rent, food, eating out or transport has no price level of its own there, so their way of living is counted with the general price level |
| `religious-restrictions` | most people share their faith, and the state limits its ordinary worship or has high restrictions on religion |
| `kept-by-you` | the person brought the country back |
| `partial:rule_of_law` | a chosen part of justice has no data, the score uses the others |
| `sources-disagree:rule_of_law` | the two indexes on the same law for everyone are 5 points or more apart |
| `unknown-family-citizenship` | a family citizenship point they picked is not known there |
| `not-above-home` | rule of law, safety and services all score no higher than at home |
| `no-gain:<reason>` | no better than home on a reason they gave for moving, and not in the world's top fifth for it |

## Missing and old data

- A fact the dataset lacks scores 5 with the flag `missing:<category>`. `culture` and `climate` also score 5 when they picked nothing to compare with, without the flag.
- A "must have" that cannot be checked never removes the country; it gets `unknown-must:<category>`.
- A fact older than 18 months adds `stale:<fact>`.
- A used fact whose `data_year` is more than 5 years before the run year adds `old-data:<fact>`.
- `over-budget`: the household cost is above their budget. It shows when `cost` has weight and its score is computed, not verified.
- `religious-restrictions`: `religion` is a "must have", at least half the people share their faith, and the state limits its ordinary worship (see Own majority faith). Where that was never read, the flag needs high restrictions and "practise freely".
- `stay` of `short_visits` in a country with a shared short-stay zone adds `shared-90-180:schengen` or `shared-90:ca4`, not for a person who may live there.
- A permit to live on with a known end (`max_months`) before the planned stay (3 years for 3 to 5 years, 5 for longer) and no permanent residence behind it does not open the country. The reason names the months. A stay that a profile assumed removes nothing: `ways in` still says when the permit ends.
- `entry` takes level and allowed days from the same passport, and `short-visa` follows that passport. When a visa is acceptable, a passport that can apply for one counts before one that gives too few days. For short visits as a couple, the harder of the two entries counts.
- `citizenship` uses 2 years in Spain and 7 in Portugal for the nationalities their laws name.
- `too_late` holds countries whose route fits but takes longer than a fixed date allows. They stay in the ranking with the flag `too-late`.
- `route_failed` holds countries that failed the live route check. It is separate from `blacklist`, which holds only what the person does not want.
- `short-visa:<days>` and `unknown-visa-length`: see Short visits.
- `dual-citizenship:restricted` and `dual-citizenship:no`: `keep_nationality` is true, `citizenship` is not "Doesn't matter" and they do not hold that passport. As a "must have", `no` removes the country.
- Scores in `verified-scores.json` replace computed ones; extra categories come from `custom-scores.json`.
