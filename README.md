# where-to-move

A free, open source (MIT) skill for AI assistants that helps anyone, of any nationality, choose a country to move to, or to study in. It works in Claude Code, Codex, Antigravity (Google's Gemini) and others that read Agent Skills.

**What you need:** an AI assistant that works with files on your computer, and Python 3.9 or newer. A chat in the browser is not enough. No account, no server, no cost beyond your assistant.

**This is not legal or immigration advice.** Confirm on official pages, and with a licensed immigration lawyer, before you act.

## What it does

It asks about your passports, income, budget and what matters to you. It turns that into 100 points, ranks every country against them, and checks residence routes for your passport on official pages. It can then research the countries you choose and end with one pick and one or two backups. Everything is saved in a private folder on your computer, so you can stop and go on in a later chat.

## How it helps you

| Without a method | With this skill |
| :--- | :--- |
| "Best countries" lists are the same for everybody | 199 countries ranked against your passports, money, family and wishes |
| You find out late that a visa does not fit you | Countries with no residence route on file for you go out first, each with its reason |
| Wishes that cannot be had together stay hidden | It counts how many countries meet each "must have", and says so when none meets all |
| "Cheap" and "safe" | Numbers, next to the same number for the country you live in now |
| "Why not Spain?" has no clear answer | Ask why any country is in or out: every reason, and where it would stand anyway |
| "You can live there on 800 a month", in somebody's shared room | It asks how you want to live (housing, area, food, transport), counts every country for that, and says when it is over your budget |
| The best option needs 9 months and you have 5 | It asks when you want to have moved, checks how long each route takes, and says which come too late |
| Tax rates on paper | How much of every 100 USD you earn goes to income tax, sales tax and customs, for income from abroad or a salary there |
| One guess about the future | Ask "what if I earn 1,000 more?" and see which countries come in and go out |
| Hours of research lost when the chat ends | Every answer, source and reason is saved in your own folder |

**The passport changes the list.** One fictional remote worker, living in Turkey with a child, 4,200 USD a month. Every answer stays the same, only the passport changes:

| Passport | Countries left of 199 | First three |
| :--- | ---: | :--- |
| German | 72 | Germany, France, Norway |
| Brazilian | 56 | Chile, Czechia, Uruguay |
| Turkish | 52 | Uruguay, Lithuania, Moldova |
| Pakistani | 51 | Uruguay, Lithuania, Argentina |

**The way you live changes the list.** One fictional remote worker with a Brazilian passport, who can spend 1,300 USD a month. Only the way of living changes. Living cost a month in USD and place in the ranking, run on 2026-12-27 with version 0.7.0:

| Country | Shared room, cooks, bus | Own flat, ordinary area, eats out half the time, bus | Modern flat, eats out, taxis |
| :--- | ---: | ---: | ---: |
| Chile | 921 (1st) | 1,279 (1st) | 1,781 (3rd) |
| Uruguay | 1,323 (3rd) | 1,812 (2nd) | 2,483 (1st) |
| Italy | 1,251 (2nd) | 1,822 (3rd) | 2,615 (2nd) |
| Argentina | 751 (4th) | 1,131 (4th) | 1,516 (6th) |
| Paraguay | 695 (6th) | 952 (5th) | 1,357 (5th) |
| **Within the budget, of 27** | **20** | **14** | **3** |

This is a model from price levels, not a survey. Against real rents in ten countries it was 10 to 30% too low in the median and far off in some ([the table](skills/where-to-move/data/SOURCES.md)), so the skill reads real rents for the first five.

**Tax in one number.** For the same person with the Turkish passport, income tax, sales tax and customs take about 21 of every 100 USD in Uruguay, 27 in Lithuania and 20 in Moldova, against 33 at home. It is an estimate, without social contributions.

**It says no when the answer is no.** A retired couple asks for a cold country, low corruption, citizenship within 5 years and a life on 900 USD a month:

![The assistant answers that no country meets all four conditions, shows how many countries meet each one, and which single change brings countries back](docs/images/no-country-fits.png)

## Four profiles for a quick start

No time for 35 questions? Pick the profile closest to you. It fills in what people like you usually care about, shows you what it assumed, and you can change any of it.

| Profile | For you if | It puts the most points on | It asks you about |
| :--- | :--- | :--- | :--- |
| **Early career or student** | you look for a first job, study or a better salary | jobs, residence, cost, taxes, language | study first or work first |
| **Family with children** | schools, safety and a future passport for the children decide | residence, citizenship, safety, healthcare and schools | how you earn, and which rights your wife or husband and children need |
| **Retired on savings** | you live on a pension or savings | cost, healthcare, safety, a stable economy | what you can spend a month |
| **Remote worker** | your income comes with you | residence, cost, taxes, power and internet | whether you are employed or freelance |

The same engine gives each of them another list. Four fictional people, run on 2026-12-26 with version 0.6.0. Each family is counted with two children under 14:

| Person | Countries left of 199 | First three | What to know |
| :--- | ---: | :--- | :--- |
| Single, Indian passport, looks for a job, 700 USD a month | 159 | Australia, Singapore, Canada | the way in on file is a work permit, and none of the three costs under 1,900 USD a month |
| Couple with children, Colombian passports, look for jobs, 1,800 USD a month | 153 | Germany, Australia, Canada | a month costs 4,265 to 4,954 USD there, so a local salary decides |
| Retired couple, British passports, 2,600 USD a month, 150,000 USD saved | 98 | Malaysia, Greece, Cyprus | the way into Malaysia leads to no permanent residence |
| Remote worker with a child, Turkish passport, 4,200 USD a month | 52 | Uruguay, Lithuania, Moldova | the way into Lithuania is investing, and Moldova asks for 2,781 USD a month |

Their answers are in `tests/fixtures/personas/` (the files ending in `_quick.json`). These are first rankings from stored data. The route check on official pages comes after, and can remove a country.

This is how a quick start begins, and what a first ranking looks like:

![The person writes what they want, the assistant offers three ways to start and asks only three short questions](docs/images/quick-start.png)

![A ranking of five countries with total, monthly cost and way in, a comparison with home, and an answer to why the first country costs more than the budget](docs/images/first-ranking.png)

The pictures show a real test conversation with a fictional couple, shortened and redrawn for reading.

<details>
<summary>One full example, with its numbers</summary>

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

</details>

## Studying abroad

For a bachelor's or a master's degree the same skill takes another path. Say that you want to study, and it asks for the degree, the field and why, the money, the start, and what comes first for you. That changes the list. One fictional person with a Kenyan passport, a master's in public health, 1,100 USD a month, run on 2026-12-28 with version 0.8.0:

| Starts from | What decides the order | Countries left | First three, with living and fees until graduation (USD) |
| :--- | :--- | ---: | :--- |
| A scholarship | countries with a scholarship on file for that passport | 29 | Ireland (51,129), Australia (98,174), Germany (49,044) |
| A limited budget | living and fees within 1,100 USD a month | 17 | Malaysia (18,204), Tanzania (16,628), India (16,240) |
| The level of the university | research in health, then the total | 70 | Australia (98,174), Singapore (79,640), Hong Kong (42,602) |
| Good value, pays without help | the total, with the cost until graduation next to it | 70 | Singapore (79,640), Australia (98,174), Ireland (51,129) |

Without a scholarship most of these cost more than that person has, and the ranking says so for each. The answers are in `tests/fixtures/personas_study/`.

- **Stored:** teaching languages, fees, work next to the degree, the stay after it and the money to show for 79 countries, 120 scholarship schemes of governments with who may apply, and the research level of 2,546 universities in 110 countries (CWTS Leiden Ranking Open Edition).
- **Always read live, with the link:** single programmes, their fees and closing dates, scholarships of universities, and whether you meet what each one asks.
- **Not covered:** a PhD, exchange semesters, language courses, and most countries at war or under sanctions. The level of a university measures research, not teaching. It never says that you will be admitted.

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

Ask something like "help me decide where to move". The first question is how you want to start:

- **Quick start with a profile** (early career or student, family with children, retired on savings, remote worker): one typed message and 10 to 21 short choices. A degree abroad has its own questions.
- **Full setup:** every question, about 35.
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
- Income and savings can be ranges. It never asks for passport, ID or bank numbers.
- The skill tells the assistant never to put it in a web search, a form, a commit or an upload. Git ignores the folder. Only public facts about countries can be sent back, and only when you say yes (next part).
- The files are not encrypted, and your chat goes to the company behind your assistant, under its terms.
- Ask it to show, change or delete what it saved, or delete the folder yourself.

The rules it follows: [privacy.md](skills/where-to-move/references/privacy.md).

## Send back what you learned

While it works on your plan, the assistant reads rules on official pages. When some are newer than the stored ones, it asks once, at the end, whether you want to send them to this repo, so the next person starts from them. A no is saved and never asked again.

- You see every fact first: country, value on file, value read now, date, link. You can leave out any country.
- It holds rules on residence, citizenship, tax, property and studying, each with its link. Nothing about you, your money or your plan is in it.
- It is public. Your GitHub name stands next to these countries, so somebody may guess that you are interested in them.
- It goes out as a pull request when the GitHub command line `gh` is signed in, else as a filled in issue that you send yourself. Both need a GitHub account.
- What you send is published under the MIT licence of this repo. Nothing enters the data before the maintainer has opened its link.

To do it by hand: `python3 skills/where-to-move/scripts/wtm.py contribute relocation-plan/<person>` shows what could go, and sends nothing. The steps the assistant follows: [contributing.md](skills/where-to-move/references/contributing.md).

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

This renews statistics only. What stays by hand (visa table, laws and other researched facts) is in [maintaining-data.md](skills/where-to-move/references/maintaining-data.md), and so are the steps to add a fact or a category. To redo one country with an assistant that reads web pages, see [refreshing-a-country.md](skills/where-to-move/references/refreshing-a-country.md).

## Map of the files

| Folder | What is in it |
| :--- | :--- |
| `.claude-plugin/` | plugin name, version and icon |
| `docs/` | the pictures of this page |
| `.github/` | the tests that run on every push, and the form for facts people send |
| `skills/` | the skill. `skills/where-to-move/SKILL.md` is what the assistant follows |
| `skills/where-to-move/references/` | questions, scoring rules, research rules, templates |
| `skills/where-to-move/scripts/` | the command line, `wtm.py` |
| `skills/where-to-move/scripts/wtm/` | the engine: filters, scores, ranking, comparison |
| `skills/where-to-move/data/` | facts, visa table, profiles, sources |
| `skills/where-to-move/data/provenance/` | one file per country: where each value came from |
| `tools/` | the installer, and for maintainers: merge, check, report and refresh data |
| `tools/importers/` | one reader for each open data source |
| `tests/` | the tests and their test people, all fictional |

## Run the tests

From the repo root, with `python3` (`python` on Windows). No test uses the network.

```bash
python3 -m unittest discover -s tests -t .
python3 skills/where-to-move/scripts/wtm.py check-data
python3 -m tools.coverage
python3 -m tools.status --check
python3 -m tools.contributions --check
```

## Sources and licences

The code and texts are open source under the MIT licence: use, change, share and sell them, and keep the copyright notice. See [LICENSE](LICENSE). The data comes from the World Bank, Our World in Data, the OECD, Wikidata, GLOBALCIT, the CWTS Leiden Ranking Open Edition 2026 (CC0), Wikipedia, official pages and others, each under its own licence. The visa table is a copy from February 2026 (commit `842d43c` of [imorte/passport-index-data](https://github.com/imorte/passport-index-data)), published under MIT at the time. Its author has since limited MIT to the code. The data comes from Passport Index (Arton Capital), this project is not affiliated with either, and an owner who objects can open an issue. You get this copy under the same MIT text it came with. The owner of the underlying data has not confirmed it, so if you republish the table or sell something with it and want to be sure, delete the file. The skill runs without it, see [LICENSE-passport-index.txt](skills/where-to-move/data/LICENSE-passport-index.txt). Every source and licence: [SOURCES.md](skills/where-to-move/data/SOURCES.md).

## Limits

- It needs at least one passport, so it cannot rank for stateless people, and it covers 199 countries: a few territories, such as the Cook Islands, are missing.
- Stored figures are not live. Each is from its own year, and the visa table is from February 2026.
- Laws were read by an AI from the pages named in the provenance files. It can misread a page, and a law can change the next day.
- Tier C facts are estimates or rest on excerpts and single commercial pages. Living cost is a model from price levels, 13 countries without one take the figure of a neighbour and say so, the tax number leaves out social contributions and special regimes, and some facts rest on general knowledge, which their source says.
- A ranking is a filter, not a decision. Check the route and the costs for your own case.
- It is not legal or immigration advice.
