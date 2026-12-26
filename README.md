# where-to-move

A free, open source (MIT) skill for AI assistants that helps anyone, of any nationality, choose a country to move to. It works in Claude Code, Codex, Antigravity (Google's Gemini) and others that read Agent Skills.

**This is not legal or immigration advice.** Confirm on official pages, and with a licensed immigration lawyer, before you act.

## What it does

It asks about your passports, income, budget and what matters to you. It turns that into 100 points, ranks every country against them, and checks residence routes for your passport on official pages. It can then research the countries you choose and end with one pick and one or two backups. Everything is saved in a private folder on your computer, so you can stop and go on in a later chat.

A real run for a fictional couple: British passports, retired, 2,600 USD a month, 150,000 USD saved, can spend 2,200 a month, moving for lower costs and a warmer climate. Their answers are in `tests/fixtures/personas/retired_quick.json`. Run on 2026-12-24 with version 0.3.0, so newer data gives other numbers. Of the 199 countries 98 were ranked and 101 left out, 62 of those because no residence route on file fits this couple. The first five rows, with the columns of points per topic left out:

| Rank | Country | Total | Living cost a month (USD) | Way in | Flags |
| ---: | :--- | ---: | ---: | :--- | :--- |
| 1 | Malaysia | 81.2 | 1,252 | retirement (135,746 USD in savings) | route-no-pr |
| 2 | Greece | 77.8 | 2,458 | passive income (134,694 USD in savings); retirement (134,694 USD in savings) | over-budget |
| 3 | Cyprus | 76.6 | 2,510 | passive income (852 USD a month); retirement (852 USD a month) | over-budget, not-above-home |
| 4 | Indonesia | 76.4 | 1,154 | passive income (108,516 USD in savings) | not-above-home |
| 5 | El Salvador | 76.2 | 1,758 | retirement (1,226 USD a month); passive income (1,635 USD a month); investor (10,000 USD) | not-above-home |

`route-no-pr`: that way in leads to no permanent residence. `over-budget`: living there costs more than they can spend. `not-above-home`: rule of law, safety and services score no higher than at home.

Each country is also set next to home. Some rows for the first one:

| Measure | Malaysia | Home (United Kingdom) | Against home |
| :--- | ---: | ---: | ---: |
| Living cost for the household a month (USD) | 1,252 | 3,464 | 0.4 times |
| Homicides per 100,000 | 0.73 | 1.12 | -0.39 |
| Corruption index, 0 to 100, higher is less corrupt | 50 | 71 | -21 |
| Healthcare coverage, 0 to 100 | 80 | 88 | -8 |
| Health costs patients pay (%) | 37.1 | 14.6 | +22.5 |
| Coldest month (°C) | 25.4 | 4.6 | +20.8 |

## Install

**Codex, Antigravity, Gemini CLI, Cursor and others.** Download it once and copy it to `~/.agents/skills`, the folder they share (`python` on Windows):

```bash
git clone https://github.com/YahiaAbusaif/where-to-move
cd where-to-move
git pull                  # later, to update
python3 -m tools.install  # again after each update
```

Start a new chat and ask your question. For an assistant that reads another folder, add `--to`, for example `--to ~/.cursor/skills`.

**Claude Code:**

```
/plugin marketplace add YahiaAbusaif/where-to-move
/plugin install where-to-move@where-to-move
```

The same from a terminal, and later the update:

```bash
claude plugin marketplace add YahiaAbusaif/where-to-move
claude plugin install where-to-move@where-to-move
claude plugin marketplace update where-to-move
claude plugin update where-to-move@where-to-move
```

The scripts need Python 3.9 or newer and nothing else. The assistant must be able to run commands and read files on your computer, so a chat on the web is not enough. Whole conversations were tested in Claude Code. In Codex and Antigravity the skill was loaded and its first steps were run. Cursor and Gemini CLI follow their documentation and were not tried.

## Your first run

Ask something like "help me decide where to move". The first question is how you want to start, and none of the three is recommended:

- **Quick start with a profile** (early career or student, family with children, retired on savings, remote worker): one typed message and 7 to 17 short choices.
- **Full setup:** every question, about 30.
- **Tell me in your own words:** you write what bothers you and what you want, and it asks only for what is missing.

To run the engine by hand, start in the repo root and type `python3` (`python` on Windows). On Windows the commands are for PowerShell or Git Bash. This repeats the run above:

```bash
python3 skills/where-to-move/scripts/wtm.py person relocation-plan example
cp tests/fixtures/personas/retired_quick.json relocation-plan/example/answers.json
python3 skills/where-to-move/scripts/wtm.py weights relocation-plan/example
python3 skills/where-to-move/scripts/wtm.py rank relocation-plan/example
python3 skills/where-to-move/scripts/wtm.py compare relocation-plan/example
```

## Your private data

- What you tell the assistant is saved in `relocation-plan/<person>/`, in the folder you work in. `facts.md` holds what you said, `answers.json` what the ranking uses.
- Each person has a folder of their own, so you can make a plan for yourself, a friend and a parent.
- The skill tells the assistant never to put it in a web search, a form, a commit or an upload. Git ignores the folder.
- The files are not encrypted, and your chat goes to the company behind your assistant, under its terms.
- Ask it to show, change or delete what it saved, or delete the folder yourself.

The rules it follows: [privacy.md](skills/where-to-move/references/privacy.md).

## How fresh the data is

The ranking uses stored figures, not checked today. Each fact has its source, the month it was read and a tier: A official, B law firms and reputable research or news, C guides, agents and estimates.

[STATUS.md](skills/where-to-move/data/STATUS.md) shows each country's newest month, its count per tier and what is missing. Where every value of a country came from is in `skills/where-to-move/data/provenance/<CODE>.md`.

## How to refresh it

From the repo root, with `python3` (`python` on Windows):

```bash
python3 -m tools.refresh --dry-run              # show what would change, write nothing
python3 -m tools.refresh                        # World Bank, Our World in Data and OECD
python3 -m tools.refresh --only worldbank,owid  # some of them
```

This renews statistics only. What stays by hand (visa table, laws and other researched facts) is in [maintaining-data.md](skills/where-to-move/references/maintaining-data.md). To redo one country with an assistant that reads web pages, see [refreshing-a-country.md](skills/where-to-move/references/refreshing-a-country.md).

## Map of the files

| Folder | What is in it |
| :--- | :--- |
| `.claude-plugin/` | plugin name, version and icon |
| `.github/` | the tests that run on every push |
| `skills/` | the skill. `skills/where-to-move/SKILL.md` is what the assistant follows |
| `skills/where-to-move/references/` | questions, scoring rules, research rules, templates |
| `skills/where-to-move/scripts/` | the command line, `wtm.py` |
| `skills/where-to-move/scripts/wtm/` | the engine: filters, scores, ranking, comparison |
| `skills/where-to-move/data/` | facts, visa table, profiles, sources |
| `skills/where-to-move/data/provenance/` | one file per country: where each value came from |
| `tools/` | the installer, and for maintainers: merge, check, report and refresh data |
| `tools/importers/` | one reader for each open data source |
| `tests/` | the tests and their test people, all fictional |

## How to add a fact or a category

A fact researched by reading pages:

1. `skills/where-to-move/scripts/wtm/constants.py`: add its shape to `FACT_SPECS`.
2. `skills/where-to-move/references/research-rubric.md`: add a line saying what it means (`test_docs` fails without it).
3. Put a value for every country in `research/<name>.json`, then run `python3 -m tools.merge_facts research/<name>.json` (`test_real_data` fails while one is missing).
4. `skills/where-to-move/data/SOURCES.md`: add its source.
5. `python3 -m tools.status` (`test_status` fails without it).

A statistic from open data differs in steps 2 and 3: add the key to `IMPORTED_KEYS` in `tools/common.py`, read it in `tools/importers/`, and list the countries it lacks under "Known gaps" in `SOURCES.md` (`test_real_data` checks the list). A new fact changes no ranking until `scoring.py`, `knockouts.py` or `home.py` reads it. `compare.py` only shows it next to home.

A category (for one person, a custom category needs no code):

1. `constants.py`: add it to `CATEGORY_KEYS` and `CATEGORY_FACTS`.
2. `scoring.py`, `knockouts.py` and `rarity.py`: write its score, its "must have" filter and the words that name its condition (tests stop with `KeyError`).
3. `data/personas.json`: give every profile a level (`test_persona`).
4. `references/intake-questions.md` and `categories-and-scoring.md`: add it, and change the number 16 there and in `SKILL.md` (`test_docs`).
5. `validate.py`: let an `answers.json` without it still pass, or old ones stop working (`test_real_data`).
6. Tests that hold a copy: the split in `tests/test_weights.py`, the table in `tests/test_persona.py`, and the levels in the four fixtures of `tests/fixtures/personas/` that `test_real_data` names.

## Run the tests

From the repo root, with `python3` (`python` on Windows). No test uses the network.

```bash
python3 -m unittest discover -s tests -t .
python3 skills/where-to-move/scripts/wtm.py check-data
python3 -m tools.coverage
python3 -m tools.status --check
```

## Sources and licences

The code and texts are open source under the MIT licence: use, change, share and sell them, and keep the copyright notice. See [LICENSE](LICENSE). The data comes from the World Bank, Our World in Data, the OECD, Wikidata, GLOBALCIT, Wikipedia, official pages and others, each under its own licence. The visa table is a copy from February 2026 (commit `842d43c` of [imorte/passport-index-data](https://github.com/imorte/passport-index-data)), published under MIT at the time. Its author has since limited MIT to the code. The data comes from Passport Index (Arton Capital), this project is not affiliated with either, and an owner who objects can open an issue. You get this copy under the same MIT text it came with. The owner of the underlying data has not confirmed it, so if you republish the table or sell something with it and want to be sure, delete the file. The skill runs without it, see [LICENSE-passport-index.txt](skills/where-to-move/data/LICENSE-passport-index.txt). Every source and licence: [SOURCES.md](skills/where-to-move/data/SOURCES.md).

## Limits

- Stored figures are not live. Each is from its own year, and the visa table is from February 2026.
- Laws were read by an AI from the pages named in the provenance files. It can misread a page, and a law can change the next day.
- Tier C facts are estimates or rest on excerpts and single commercial pages. Living cost is a model from price levels, and some facts rest on general knowledge, which their source says.
- A ranking is a filter, not a decision. Check the route and the costs for your own case.
- It is not legal or immigration advice.
