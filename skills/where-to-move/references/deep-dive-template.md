# Deep dive template (stage 7)

## First, ask the scope

Deep dives use a lot of research. Ask once:

- Options: Every country that passed the route screen · The top N (you pick N) · K countries per session (you pick K)

Only countries with a pass in `route-screen.md` (for a degree abroad in `study-options.md`) and without the flag `too-late`. Countries the route screen skips for repeated visits and a passport they hold need no pass. One that moves up after a new run and was never screened goes through the route screen first.

Record the choice in `STATUS.md` with the list of countries still to do.

## One file per country

File: `relocation-plan/<person>/deep-dives/NN-<country>.md`, NN = its rank when the dive started (`03-portugal.md`). Follow `source-rules.md`: tier and date on every key fact. Verified facts are scored with the same definitions as the dataset, in `research-rubric.md`.

```markdown
# <Country>: deep dive (<date>)

## Summary
Three to five lines: fits or not, the main reason, the main risk.

## Entry
Visa level for each of their passports, and for the spouse's passport when it differs. Official source.

## Residence route
The route that fits, its conditions (income, funds, proof, insurance, length, renewal) and processing time. What the papers cost, each from an official page: visa, permit and card, insurance and translations, and again at each renewal. Give the total for the first five years for everybody who moves.

## Their work
Whether their licence or diploma is accepted, with the steps, exams and language level. Pay for their job from an official or statistics page, with its year. Whether a partner may work.

## Permanent residence and citizenship
Years to each for their passport (the `source` of `naturalization_years` in `data/countries.json` may name nationalities that wait less or more), language or integration tests, dual nationality. When they chose family citizenship points: what the law says for a child born there, for their children and for their spouse. In some countries only the father passes citizenship to children (the list is in `data/SOURCES.md`, Limits, and each fact's source is in `data/countries.json`): when the person who would naturalize is a woman, check it on the law or an official page.

## Tax
Read on the tax authority's pages, in numbers for their income: income tax, whether income from abroad is taxed, special regimes for newcomers (how long, who qualifies) and treaties with where the money comes from, social contributions, the sales tax rate. Bringing their things: duty on household goods and a car, and up to what value a parcel is free. When they become tax resident.

## Cost in a suitable mid-sized city
Named city, rent from real listings (stored housing figures are averages of long-standing tenants) and monthly costs for their household, by the rules of `live-costs.md`. Three amounts: saver, their way of living, comfortable, each with what it assumes, against their budget and against what they pay now. `comparison.md` has the national numbers next to home: say where the city differs from them.

## How foreigners are treated by the law
Three points, each with its source and tier:
- Sponsorship rules: whether residence or work depends on one employer or sponsor, and what happens when that ends.
- Courts and labour complaints: whether a foreigner can bring a case, and what it costs them to stay while it runs.
- Documented cases where a citizen was, or was not, favoured over a foreigner.

Only tier A or B evidence on these changes the `rule_of_law` score. This is the exception to the tier A rule in `SKILL.md`: here tier B counts also where an official page exists.

## Religion and society
Places of worship for their faith, restrictions, attitudes toward foreigners. Ask which branch of the faith they follow, if any, and check how the state and the majority treat that branch: the cached data reads a faith as a whole.

## Climate
Seasons in the named city, against their climate and nature choices.

## Property and business
Only if they chose ownership: buying property, opening a business without a local partner.

## Re-score
| Category | Cached score | Verified score | Why | Tier |
| :--- | ---: | ---: | :--- | :---: |

## Feasibility
Monthly budget vs cost, setup costs (visa, deposit, flights, insurance), what is left of their savings as a reserve.

## Open questions
What could not be confirmed.

## Sources
| Fact | Source | Tier | Date |
| :--- | :--- | :---: | :--- |
```

## After each dive

1. Write every changed score to `relocation-plan/<person>/verified-scores.json`, for example `{"PT": {"religion": 7.0, "taxes": 6.0}}`. Only tier A (or tier B where no official page exists) changes a score. A cost goes in `live-costs.json` as USD a month (`live-costs.md`), not here as a score.
2. Write the public rules you read (residence, citizenship, tax, property, business) into `country-facts.json`, by the part "Facts read for one person" of `research-rubric.md`, also when they are the same as the stored ones.
3. Re-run `python3 "<skill folder>/scripts/wtm.py" rank "relocation-plan/<person>"` and tell the person if the order changed.
4. If the dive shows the country fails a "must have", add it to `route_failed` when no residence route is left, else to `blacklist`, and to `removed.md` below the script's block with the reason and date.
5. Update `STATUS.md`: dives done, dives left, next step.
