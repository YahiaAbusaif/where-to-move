# Reality checks

Run these after the intake (stage 2), before proposing weights. For each one that applies, say it plainly in one or two sentences with the trade-off and an example, then ask whether to adjust. Never block: the person decides.

## After the intake

| Check | When it applies | What to say |
| :--- | :--- | :--- |
| Low tax and strong services | `taxes` is `low` and `services` is "must have" or "very important" | Taxes and public services rise together. Low-tax countries (for example the Gulf states) make up for services with private healthcare and schools, which cost money. Ask which matters more. |
| Cheap and Western Europe | `cost` is "must have" or "very important", the budget is under 2,000, and `cultures` is only `western` | Most of Western and Northern Europe costs more than this budget for a household. Southern and Eastern Europe, or Latin America, fit better. |
| Long stay with no route | `stay` is longer than repeated visits, and the income source or funds fit few residence routes (for example a job seeker with savings under 10,000) | Visa-free entry does not allow living there. Without a residence route that fits their income, a long stay is not legal. Suggest the route types that would fit. |
| Citizenship, dual nationality and a strong passport at once | `citizenship_within` is 5, `keep_nationality` is true, and `citizenship` is "must have" | Few countries offer fast citizenship that also allows dual nationality. Expect a short list. |
| Too many "must have" | 6 or more categories set to "must have" | Each "must have" removes countries. Say roughly how many may survive: estimate it from what you know, since there are no weights yet and `rank` cannot run before them. Confirm the count after the ranking. Offer to turn some into "very important", which keeps the points but not the knockout. |
| Job market with remote income | `jobs` is "must have" but `need_local_job` is `no` | A local job market adds little when income does not depend on it. Offer to lower it. |
| Religion majority and culture mismatch | `religion_env` is a majority that rarely occurs in the chosen cultures (for example Muslim majority with only `latin_american`) | Almost no country meets both. Ask which comes first. |

## After the ranking

If `ranking.md` says no country passed all the "must have" filters, read the "Filters that removed countries" table (`knockout_counts` in `ranking.json`) and:

1. Name the filter that removed the most countries and how many.
2. Ask whether to turn that "must have" into "very important", or loosen its preference (budget, accepted visa level, flight hours).
3. Update `answers.json`. Turning "must have" into "very important" keeps the same shares, so `weights.json` stays as it is. For any other importance change, re-run `weights`, then re-apply the numbers the person changed earlier (show them the new split and ask). Re-run `rank`.

Do the same when fewer than 3 countries pass: name the biggest filter and offer to relax it.

Repeated short visits in a shared zone: Schengen allows 90 days in any 180 across all members, CA-4 (Guatemala, El Salvador, Honduras, Nicaragua) 90 days across the four. Run when `stay` is `short_visits` and the top 10 has a `shared-90-180` flag.
