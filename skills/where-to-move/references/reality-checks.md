# Reality checks

Stage 2 is for everyone, before the weights. Never block: the person decides.

## Count first

Run `python3 "<skill folder>/scripts/wtm.py" rarity "relocation-plan/<person>"` and show what `rarity.md` says:

- each "must have" with how many countries meet it, and how many are left with all of them together;
- the line about the budget, when cost is a wish;
- how many countries the ranking will list, and the line "Left out before your conditions count": name the largest reason with its number;
- the line "Also left out": how many are no better than home on most of what they leave for, and how many have a way in that leads to no permanent residence;
- how many of the countries that meet every "must have" score 7 or more on every "very important" wish. This count includes countries the ranking leaves out, so say it about the wishes, not about the list. When it is 0, the first places will each miss some wish.

With no "must have" (usual in a quick start) one or two lines are enough.

Then take the section that fits:

- No country meets every condition: "When no country meets every condition".
- Some countries meet every condition, but the ranking will list fewer than 5: "When the list is short or empty".

## Wishes that pull against each other

For each row that applies, say it in one or two sentences with the trade-off, then ask whether to adjust. Before the ranking, give counts, and name only countries `rarity.md` prints. Other names come after it, from `ranking.md`.

| Check | When it applies | What to say |
| :--- | :--- | :--- |
| Low tax and full public services | `taxes` is `low` and `services` is "must have" or "very important" | Taxes and public services rise together. With low taxes, healthcare and schools are often private and paid by the family. Ask which matters more. |
| Budget and the other wishes | few countries are within the budget: the "must have" count when cost is one, else the "within your budget" line | Give that count next to the counts of the other wishes. After the ranking, follow the first line under `Within your budget` in `ranking.md`, as "Showing a result" in `SKILL.md` says. |
| The way they want to live and the budget | `Your lifestyle and your budget` in `ranking.md` says over the budget, after the ranking | Say it with the numbers. With `keep`: it is over the budget there, by this much, and it fits in these countries. With `some` or `save`: what each part they would give up saves. Ask which they change: the budget, the way of living or nothing. `what-if --set lifestyle.housing=own_room` shows what it moves. |
| Fast citizenship and dual nationality | `citizenship_within` is 5, `keep_nationality` is true, and `citizenship` is "must have" | Give the `rarity` counts of both conditions. |
| Too many "must have" | 6 or more "must have" categories, or `rarity` leaves fewer than 10 countries | Give the counts and name the condition that leaves the fewest. Offer to turn some into "very important", which keeps the points but removes no country. |
| Job market with remote income | `jobs` is "must have" but `need_local_job` is `no` | A local job market adds little when income does not depend on it. Offer to lower it. |
| Religion majority and culture mismatch | `religion_env` is a majority that rarely occurs in the chosen cultures (for example Muslim majority with only `latin_american`) | Say that few countries have both. Give the `rarity` counts only when they are a "must have". Ask which comes first. |

## When no country meets every condition

Say it in this order. The numbers below are only an example.

1. **The conditions that conflict**, with their counts:
   "No country meets all your conditions. These cannot be had together: living cost within 1,200 USD (31 countries), citizenship within 5 years (57), cold winters (37)."
2. **What each single change brings back**, from the "If you drop" table (before the route check and the exclusions) and from `What would fill the list` (what the ranking would really list). Give the second when they differ, with the names, and say what those countries miss (point 3 of the next section).
3. **The closest countries**, with the number each one misses by, as `rarity.md` lists them with their total:
   "7 countries miss only the budget. Country A: 250 USD a month above it."
   For years to citizenship or other numbers, run `compare --codes` with those countries.
4. Ask which one thing to change. To show what a looser number brings (a budget of 1,500 instead of 1,200), run `what-if` with `--set budget_usd=1500`. It changes no file.

Do not run `compare` without `--codes` when no country passed.

## When the list is short or empty

Some countries meet every condition and the ranking still lists fewer than 5 of them. Say, from `rarity.md`:

1. How many meet every condition and how many the ranking lists.
2. The countries that are "still left out", each with its reason. One that is out by an automatic exclusion can be kept if they ask.
3. `What would fill the list`, one row for each "must have", with the number and the first three countries by total. A country that a change adds fails the very wish that was changed, because that wish kept it out. Say it before they choose, with their numbers from `compare --codes`, for example: "Climate brings 5 countries, first Zambia, Rwanda and Benin, and none of these five is cold." Then ask which one to make "very important". When every row is small, say that one change is not enough.

After an empty list, offer only ways that fit their life: no study or job search for a retired person, no retirement route for someone who works.

## After the ranking

When the ranking lists fewer than 5 countries and they set a "must have", read `rarity.md` first (the two sections above). Then, and at once when they set none, "Filters that removed countries" in `ranking.md` (`knockout_counts` in `ranking.json`) and name the largest one with its number.

- `not_better_than_home`, and a residence "must have" where their way in leads to no permanent residence: said for every ranking (`SKILL.md`, "Showing a result"). Here too, they can bring one back. When the rule about home left fewer than 10, `ranking.md` names the reason that brings most of them back: offer to take it out of their reasons for moving.
- A "must have": offer to turn it into "very important", or to loosen its preference (budget, accepted visa level, flight hours).
- `route_gate` is not a "must have", so lowering importance changes nothing. It means no cached residence route fits, and countries counted there may also fail a "must have". Offer what changes it and fits their life: another income source they could really have, investing when they said no to it, shorter repeated visits, or a passport that gives free movement or a spouse's passport, if there is one.

Then update `answers.json`. Turning "must have" into "very important" keeps the same shares, so `weights.json` stays as it is. For any other importance change, re-run `weights`, then re-apply the numbers the person changed earlier (show them the new split and ask). Re-run `rank`.

| Check | When it applies | What to do |
| :--- | :--- | :--- |
| Long stay with few routes | `stay` is longer than repeated visits and `route_gate` is the largest filter | Say how many countries were removed for lack of a route. Entry without a visa does not allow living there. Name the route types that would fit them. |
| Over budget at the top | the first ranked country or 5 of the top 10 are over the budget | Show `Within your budget` from `ranking.md`, in the order `SKILL.md` gives. State their budget. Offer to leave out countries above it: that sets `cost` to "must have", and it is their choice. Do not offer it to somebody who has just taken it down from "must have". |
| "Safety matters more to me" (or any category) | they say it after seeing the result | "Very important" and "must have" get the same points. A "must have" removes countries that fail it. To count it more, move points to it (`SKILL.md`, Stage 3). |
| Short visits in a shared zone | `stay` is `short_visits` and the top 10 has `shared-90-180` or `shared-90` | Schengen allows 90 days in any 180 across all members, CA-4 (Guatemala, El Salvador, Honduras, Nicaragua) 90 days across the four. |
