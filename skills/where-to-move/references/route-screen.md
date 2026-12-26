# Route screen (stage 6)

A quick live check, before any deep dive, that a residence route exists for this person. It saves deep dives on countries they could not live in.

## Scope

The top N countries of `ranking.md`, default 20. Ask whether they want a different N. Skip this stage when `stay` is `short_visits` (the visa level is enough, unless there is no visa table, or a spouse travels on another passport: then read the entry rule of each on an official page, for both passports) and for countries whose passport they hold.

## For each country

Flagged `free-movement`: check the agreement's conditions (`data/free-movement.json`) on an official page instead of a route. Flagged `unknown-minimum:<route>`: find the amount first. Flagged `investor-only`: look for another route first, then confirm what must be invested and in what. Flagged `route-funds:<type>:<usd>`: confirm the amount, which is more than their savings. Flagged `dual-citizenship:restricted` or `dual-citizenship:no`: note the rule, it matters only if they naturalize.

Early career or student: for the first ten countries also look up the income tax and social contributions on a salary in their field, and the right to work during study and after it. Add both under Notes.

1. List the routes that could fit their `income_source`, income band, savings band, age band and family (the cached routes are in `data/countries.json`; also look for routes the cache lacks).
2. For each route, note whether their partner may work and whether their children may come, when they have either. For a couple on one permit (retired, remote): whether the wife or husband may live there on the same permit. For everybody who moves with family: how much more money it asks for each family member, because the stored amounts are for one person.
3. Find the official page for the best candidate route. Note its income or funds threshold, how income is proven (months of statements, contract), nationality restrictions, length, renewal and whether it leads to permanent residence. When they named a date (a visa that ends in August): how long a decision takes, and whether they can apply before that date.
4. Check the opposite (see `source-rules.md`): quotas, nationality lists, recent changes, end dates.
5. Decide:
   - **pass**: an official page shows a route they meet.
   - **fail**: official pages show no route they meet.
   - **unverified**: only tier B or C sources, or the threshold is close to their band.

## Output

Write `relocation-plan/<person>/route-screen.md`:

```markdown
# Route screen (<date>, top <N>)

| Rank | Country | Result | Route | Threshold vs theirs | Tier | Source (date) |
| ---: | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | Portugal | pass | D8 digital nomad | 3,940 USD/month vs 3,000 to 5,000 band | A | <link> (2026-12) |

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
