# Reality checks

Stage 2 is for everyone, before the weights. Never block: the person decides.

## Count first

Run `python3 <skill folder>/scripts/wtm.py rarity relocation-plan` and show what `rarity.md` says:

- each "must have" with how many countries meet it, and how many are left with all of them together;
- how many countries the ranking will list, and how many score 7 or more on every "very important" wish. When that is 0, say that the first places will each miss some wish.

With no "must have" (every quick start) one or two lines are enough.

When the counts show no country, or a ranking with 0 countries, go to "When no country meets every condition".

## Wishes that pull against each other

For each row that applies, say it in one or two sentences with the trade-off, then ask whether to adjust.

| Check | When it applies | What to say |
| :--- | :--- | :--- |
| Low tax and full public services | `taxes` is `low` and `services` is "must have" or "very important" | Taxes and public services rise together. With low taxes, healthcare and schools are often private and paid by the family. Ask which matters more. |
| Budget and the other wishes | `cost` is "must have" or "very important" and `rarity` shows few countries within the budget | Give the count within the budget and the count with the other wishes added. Name countries only from `rarity.md`, not regions. |
| Fast citizenship and dual nationality | `citizenship_within` is 5, `keep_nationality` is true, and `citizenship` is "must have" | Give the `rarity` counts of both conditions, alone and together. |
| Too many "must have" | 6 or more "must have" categories, or `rarity` leaves fewer than 10 countries | Give the counts and name the condition that leaves the fewest. Offer to turn some into "very important", which keeps the points but removes no country. |
| Job market with remote income | `jobs` is "must have" but `need_local_job` is `no` | A local job market adds little when income does not depend on it. Offer to lower it. |
| Religion majority and culture mismatch | `religion_env` is a majority that rarely occurs in the chosen cultures (for example Muslim majority with only `latin_american`) | Give the `rarity` counts. Ask which comes first. |

## When no country meets every condition

Say it in this order. The numbers below are only an example.

1. **The conditions that conflict**, with their counts:
   "No country meets all your conditions. These cannot be had together: living cost within 1,200 USD (31 countries), citizenship within 5 years (57), cold winters (37)."
2. **What each single change brings back**, from the "If you drop" table:
   "Without the budget: 4 countries. Without the cold winters: 6. Without the 5 years: still none."
3. **The countries that miss only a little**, with the number each one misses by:
   "Country A: 1,450 USD a month for your household, 250 above your budget."
   `rarity.md` names up to 5, in alphabetical order, not by how far they miss. Take the numbers from `compare --codes` with those countries, and years to citizenship or to permanent residence from their facts in `data/countries.json`.
4. **These counts are before the route check**, the automatic exclusions and the blacklist, so fewer may remain.
5. Ask which one thing to change. To show what a looser number brings (a budget of 1,500 instead of 1,200), copy `answers.json` to `relocation-plan/what-if/`, change it there and run `rarity` on that folder.

Do not run `compare` without `--codes` when no country passed.

## After the ranking

When no country, or fewer than 3, passed, read "Filters that removed countries" in `ranking.md` (`knockout_counts` in `ranking.json`) and name the largest one with its number.

- A "must have": offer to turn it into "very important", or to loosen its preference (budget, accepted visa level, flight hours).
- `route_gate` is not a "must have", so lowering importance changes nothing. It means no cached residence route fits. Offer what does change it: another income source (for example study, or looking for a job there), shorter repeated visits, or a passport that gives free movement or a spouse's passport, if there is one.

Then update `answers.json`. Turning "must have" into "very important" keeps the same shares, so `weights.json` stays as it is. For any other importance change, re-run `weights`, then re-apply the numbers the person changed earlier (show them the new split and ask). Re-run `rank`.

| Check | When it applies | What to do |
| :--- | :--- | :--- |
| Long stay with few routes | `stay` is longer than repeated visits and `route_gate` is the largest filter | Say how many countries were removed for lack of a route. Entry without a visa does not allow living there. Name the route types that would fit them. |
| Over budget at the top | 5 or more of the top 10 have `over-budget` | State their budget and the cost of those countries for their household. Offer to leave out countries above the budget: that sets `cost` to "must have", and it is their choice. |
| "Safety matters more to me" (or any category) | they say it after seeing the result | "Very important" and "must have" get the same points. A "must have" removes countries that fail it. To count it more, move points to it in `weights.json` and keep the total at 100. |
| Short visits in a shared zone | `stay` is `short_visits` and the top 10 has `shared-90-180` | Schengen allows 90 days in any 180 across all members, CA-4 (Guatemala, El Salvador, Honduras, Nicaragua) 90 days across the four. |
