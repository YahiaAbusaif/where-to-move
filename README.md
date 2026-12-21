# where-to-move

A free skill for Claude that helps anyone, of any nationality, choose a country to move to.
It asks about your passports, income, budget and what matters to you, turns that into a 100-point weighting, and ranks every country.
Then it checks residence routes for your passport on official sources and ends with one recommended country and one or two backups.

**This is not legal or immigration advice.** Always confirm on official sources, and with a licensed immigration lawyer before you act.

## How it works

1. Intake: about 10 short question screens (passports, work, family, budget, what matters and how much).
2. Reality check: wishes that contradict each other, named plainly.
3. Weights: a proposed 100-point split you can change.
4. Exclusions: your blacklist, plus countries at war or under sanctions if you want them out.
5. Ranking: a script scores every country from cached data and a passport visa table.
6. Route screen: a live check that a residence route exists for you in the top countries.
7. Deep dives: source-checked research on the countries you choose.
8. Recommendation: one pick, backups, confidence and first steps.

Everything is saved in a `relocation-plan/` folder in your current directory, so you can stop and continue in a later chat.

## Install (Claude Code)

```
/plugin marketplace add YahiaAbusaif/where-to-move
/plugin install where-to-move@where-to-move
```

Then ask something like "help me decide where to move". The ranking script needs Python 3.9 or newer (`python3`, or `python` on Windows), standard library only.

## Data

- Full cached facts cover 8 countries for now (Portugal, Netherlands, Georgia, Japan, Uruguay, UAE, Malaysia, Morocco); every other country has its name, capital and visa data, and is listed as "not enough data yet". More countries are coming.
- Each fact has its source, date and a tier: A official, B law firms and reputable news, C aggregators and estimates.
- Sources and licenses: [`skills/where-to-move/data/SOURCES.md`](skills/where-to-move/data/SOURCES.md).

## License

MIT, see [LICENSE](LICENSE). The visa table is MIT licensed by its authors, see `skills/where-to-move/data/LICENSE-passport-index.txt`.
