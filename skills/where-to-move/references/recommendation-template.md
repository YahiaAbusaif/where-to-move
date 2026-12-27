# Recommendation template (stage 8)

Write it when the deep dives in scope are done and `rank` has been re-run with `verified-scores.json`. Use the verified scores, not the cached ones. A country with the flag `too-late`, or without a pass in `route-screen.md`, is never the pick or a backup. Countries the route screen skips for repeated visits and a passport they hold need no pass. Run `compare --codes` with the pick and the backups, and take the numbers next to home from `comparison.md`. This overwrites the comparison of the top 10.

File: `relocation-plan/<person>/recommendation.md`

```markdown
# Recommendation (<date>)

This is research help, not legal or immigration advice. Confirm each step on the official pages listed, and with a licensed immigration lawyer for anything binding.

## Pick: <Country>
- Why it fits: the three or four categories with the most weight where it scores well, with numbers from the ranking.
- Next to home: living cost for their way of living (say whether it was read live), housing and the numbers behind those categories, each with the home number.
- Route: <route>, what they need to show, [tier].
- Confidence: high, medium or low (see below).
- What could break it: rule changes, thresholds near their band, open questions from the deep dive.

## Backup 1: <Country>
Same four points, shorter.

## Backup 2: <Country> (optional)
Same four points, shorter.

## How they compare
| Category | Weight | Pick | Backup 1 | Backup 2 |
| :--- | ---: | ---: | ---: | ---: |

## Calendar
Counted back from their date (`move_by`), or forward from today when it is open. Concrete steps in order: documents to gather, where to apply, what to book.

| Month | Step | Latest day | Official link |
| :--- | :--- | :--- | :--- |

The latest day is the last one on which the rest still fits before their date, with the published times of the route screen. Write "not known" where a time is not published.

**Second plan** (only when the date is fixed): what they do if one step is late, for example a backup country with a shorter route or a legal first stay, and the day on which to switch.

## Sources
| Fact | Source | Tier | Date |
| :--- | :--- | :---: | :--- |
```

## Confidence

Count the key facts behind the pick: entry, residence route, permanent residence and citizenship, cost, tax, and each "must have".

- **High:** all key facts tier A and checked this month.
- **Medium:** most key facts tier A; the rest tier B, or older than 6 months.
- **Low:** any key fact rests on tier C only, or a "must have" is still `unknown-must`.

Say why in one line. Update `STATUS.md` to "done" with the date, and suggest re-checking the route page before acting if more than 3 months pass.
