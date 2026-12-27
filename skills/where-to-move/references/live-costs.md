# Live costs (after the route screen)

The living cost in the ranking is a model from price levels. For the first 5 countries that passed the route screen and are not `too-late`, read what their way of living really costs, before any deep dive. Skip it for repeated visits. When `answers.json` has no `lifestyle` (an older plan), ask screen 5 of `intake-questions.md` first.

## What to look up

One city for each country: the one they named, else a mid-sized city that fits their wishes. All amounts are USD a month, for the whole household, so that the total holds the same things as the model:

| Part | What to read |
| :--- | :--- |
| Rent and utilities | the housing and the area of `lifestyle`, with rooms for everybody who moves. Three listings or more from a listings site, or a rent report that names the city |
| Food | what they cook and eat out, in the split of `lifestyle.food` |
| Transport | a monthly pass, rides, or a car with fuel, insurance and parking |
| The rest | phone, health insurance, clothes, leisure. When it is not found, take a third of `cost_single_usd` (`data/countries.json`) times the household number in the `Household` line of `ranking.md`, and mark it "model" |

## Which figures count

Follow `source-rules.md`, and for costs also this:

- Write what each figure assumes: shared or alone, which area, which city, which year, with or without utilities.
- A figure for a shared room is never used for a flat, and a figure for a flat never for a room.
- A figure that does not say what it assumes is not used alone. "Living in <city> costs 600 a month" is often a shared room and home cooking.
- Prices from people or listings are tier C. That is enough for this step, and for nothing that decides a permit.
- A search names the city and the kind of housing ("one bedroom flat rent <city> 2026"), never the person's budget, name or family.

## Output

Write `living-costs.md` in the person's folder, for reading:

```markdown
# Living costs, read live (<date>)

## <City>, <country>
| Part | USD a month | Assumes | Source (date) | Tier |
| :--- | ---: | :--- | :--- | :---: |
| Rent and utilities | <amount> | own flat, modern area, 2 people, utilities included | <links> | C |
| Food | <amount> | ... | ... | ... |
| Transport | <amount> | ... | ... | ... |
| The rest | <amount> | ... | model | C |
| **Total** | <amount> | | | |

Model: <amount>. Difference: <percent>.
```

The model amount for their way of living is "your way" in what `explain --codes` prints.

When the total is more than 20% above or below the model, add the country to `live-costs.json`. `usd_month` is the total for the whole household and `for` says which answers it was read for:

```json
{
  "PT": {"usd_month": 2350,
         "for": {"housing": "own_flat", "area": "modern", "food": "mixed", "transport": "public",
                 "adults": 2, "children": 0}}
}
```

Take the four parts from `lifestyle` (a missing part is `own_flat`, `ordinary`, `mixed` or `public`), `adults` as everybody aged 14 or more and `children` as the younger ones, as the `Household` line of `ranking.md` counts them. When they later change how they want to live or who moves, the amount no longer counts and `rank` says so: read it again.

Then run `rarity`, `rank` and `compare` again and say what moved: "The model said 1,250 for Malaysia, real rents make it 1,600, so it is now over your budget and goes from 2 to 6." A country that moves up into the first places and was not in the route screen is screened before anything else.
