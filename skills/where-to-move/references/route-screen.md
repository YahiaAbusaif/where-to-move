# Route screen (stage 6)

A quick live check, before any deep dive, that a residence route exists for this person. It saves deep dives on countries they could not live in.

With the key `study` in `answers.json`, read `study-search.md` in place of this file. Its `study-options.md` then stands for `route-screen.md` in the later stages.

## Scope

The top N countries of `ranking.md`, default 20. Ask whether they want a different N. Skip this stage when `stay` is `short_visits` (the visa level is enough, unless there is no visa table, or a spouse travels on another passport: then read the entry rule of each on an official page, for both passports) and for countries whose passport they hold.

## For each country

Flagged `free-movement`: check the agreement's conditions (`data/free-movement.json`) on an official page instead of a route. Flagged `unknown-minimum:<route>`: find the amount first. Flagged `investor-only`: look for another route first, then confirm what must be invested and in what. Flagged `route-funds:<type>:<usd>`: confirm the amount, which is more than their savings. Flagged `dual-citizenship:restricted` or `dual-citizenship:no`: note the rule, it matters only if they naturalize.

Early career: for the first ten countries also look up the income tax and social contributions on a salary in their field, and add them under Notes. When `income_source` is `student`, also the right to work during study and after it.

1. List the routes that could fit their `income_source`, income band, savings band, age band and family (the cached routes are in `data/countries.json`; also look for routes the cache lacks).
2. For each route, note whether their partner may work and whether their children may come, when they have either. For a couple on one permit (retired, remote): whether the wife or husband may live there on the same permit. For everybody who moves with family: how much more money it asks for each family member, because the stored amounts are for one person.
3. Find the official page for the best candidate route. Note its income or funds threshold, how income is proven (months of statements, contract), nationality restrictions, length, renewal and whether it leads to permanent residence. When they named a date (`move_by`): how long a decision takes, and whether they can apply before that date (see Time).
4. Check the opposite (see `source-rules.md`): quotas, nationality lists, recent changes, end dates.
5. Decide:
   - **pass**: an official page shows a route they meet.
   - **fail**: official pages show no route they meet.
   - **unverified**: only tier B or C sources, or the threshold is close to their band.

Write the rules you read into `country-facts.json` as well: what goes in and its shape are in `research-rubric.md`, "Facts read for one person".

## Time

For every country that passes, count from today to the day they could live there. Skip the count when `move_by` is null, see the last point.

1. Documents (certificates, apostille, translations, proof of income over several months), the wait for an appointment, the decision, then travel and entry. Official times first, for the consulate of the country they live in when the page names one. Note the source of each and add them up.
2. Write one of these in the `Time` column, with the month it leads to:
   - **in time**: a month or more to spare.
   - **tight**: less than a month to spare.
   - **too late**: with the earliest realistic date.
   - **not known**: a step has no published time. Say which one, never guess it.
3. **too late**, and `date_fixed` is true: put the country under `## Later` in the file with its earliest date, and its code in `too_late` in `answers.json`, not in `route_failed`: the route itself fits. `rank` keeps it in the table with the flag `too-late`. It is not offered for a deep dive, and it may be a second step after the move.
4. **too late**, and the date is not fixed: it stays an option. Say how many months more it needs.
5. Open (`move_by` is null): say what waiting gains only when a number shows it (a quota that opens in March, savings that reach the amount in 8 months). Otherwise nothing.

A new date, a move to another country meanwhile, or a new answer the route rests on, empties `too_late`: those countries are counted again.

## Output

Write `relocation-plan/<person>/route-screen.md`:

```markdown
# Route screen (<date>, top <N>)

| Rank | Country | Result | Route | Threshold vs theirs | Time | Tier | Source (date) |
| ---: | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| <n> | <country> | pass | <route> | <amount asked> vs <their band> | in time: about <month>, by <month> wanted | A | <link> (2026-12) |

## Later
- <country>: <route> fits, the earliest realistic date is <month>, the date is fixed at <month>

## Notes
- <anything near a threshold, or a route the cache did not have>
```

For every **fail**, append a row to `removed.md` below the script's block (never inside `<!-- rank.py start -->` ... `<!-- rank.py end -->`):

```markdown
## Removed by the route screen (<date>)

| Code | Country | Reason | Information date |
| :--- | :--- | :--- | :--- |
| XX | Country | no residence route for remote job income under 3,000 USD [A] | 2026-12 |
```

If the person believes a country removed by the cached route gate fits them another way, add it to `kept_countries` in `answers.json`, re-run `rank` and screen it here like the others.

Add the failed codes to `route_failed` in `answers.json` with a note in `STATUS.md`, then re-run `rank` so later stages work from the screened list. Update `STATUS.md`.

Then read the real costs of the first 5 that pass: `live-costs.md`.
