# Studying abroad

Read this only when the person wants a bachelor's or a master's degree abroad, that is, when `answers.json` has or will have the key `study`. Nobody else hears anything of it.

## When it opens

Three ways, and none adds a question for anybody else:

1. Their first message says it ("I want a master's in Germany", "is there a scholarship for me?"). Send the first line about research help and the line about where answers are kept, skip the question how to start, and go to the typed message under "Questions", then screen 1.
2. Quick start with the profile "Early career or student", and then "Study first".
3. Full setup or own words, and they want a degree: "Student" as the source of income, or a wish to study. Keep what they already answered.

Not covered: a PhD, an exchange semester, a language course, a school. Say so in one line and offer the full setup, which reads student permits without fees and scholarships. Somebody who wants a degree and lives on remote work stays on this path and keeps their own `income_source`: routes for a student and for their work both count.

## Questions

One typed message first, for what is still missing: passports, the country they live in now, and the spouse's passport when it differs (`nationalities`, `current_country`, `spouse_nationalities`). Then the screens. What they already said is not asked. "I do not know" is an answer: leave the key out and say it is not known. Never guess it.

**Screen 1: what leads, and the language**

- What matters most to you? → `study.lead`
  Options: Getting a scholarship · Staying within a small budget · The level of the university · A good university and a good life
  Values: `scholarship`, `budget`, `university`, `balance`. "I pay and want to know what I get for it" is the fifth, `value`: name it in the question ("or type: I pay and want to know what I get").
- And what second? → `study.then`
  Options: Getting a scholarship · Staying within a small budget · The level of the university · Nothing else
  The same values. "Nothing else" leaves the key out, and so does the same answer twice. Both questions stand on one screen, so show all the options.
- In which languages could you study for a degree? (typed) → `languages`, codes from `data/languages.json`
- Do you have a language test? Which, with what score and when? (typed) → `study.language_tests`, text. Without a test their own estimate goes there, marked as an estimate.

**Screen 2: the degree**

- Which degree? → `study.degree`
  Options: Bachelor's · Master's
  Values: `bachelor`, `master`.
- Which field, and why this one? (typed) → `study.field`, `study.field_why`. You add `study.field_group` and `study.field_area` from the table below, without asking.
- Would you look at a related field if it gives you better chances? → `study.other_fields`
  Options: No · Yes, I name them · Suggest some
  "No" is an empty list. After "Suggest some" propose at most 3 that fit the reason they gave, and write only those they pick.
- When do you want to start? → `study.start`, a month such as `2027-09`, left out when it is open. Then: what if it takes longer? → `date_fixed`
  Options: The date is fixed · I would wait for a better option
  Values: true, false. This is the date of this path: do not ask when they want to have moved.

**Screen 3: money**

- How will you pay? Skip it when `study.lead` is `value`, which is `self`. → `study.funding`
  Options: I or my family pay · A scholarship would help · I can only go with a full scholarship
  Values: `self`, `partial`, `full`. With `full`, `study.lead` cannot be `budget`: take `scholarship`.
- What can you spend a year, fees and living together? (USD, not asked with `full`) → `budget_usd` = the yearly amount divided by 12
  Options: Up to 5,000 · Up to 10,000 · Up to 20,000 · Up to 40,000
  Values: 417, 833, 1667, 3333, or their exact amount divided by 12.
- How much can you or your family show in a bank account? → `savings_usd`, `savings_band_max`, with the bands of `intake-questions.md`
- Where would you live? → `lifestyle.housing`, and whether they would give some of it up → `lifestyle.flex`, both as in screen 5 of `intake-questions.md`. A student who wants a flat alone gets the cost of a flat alone, never the one of a shared room.

**Screen 4: what they bring, and after**

- Your last grade, with its scale (typed: "3.1 of 4", "78 of 100", "still at school") → `study.grade`. Still at school: also ask which average they expect and in which month the final results come, and write both there.
- Only for a master's: the field of your first degree and years of work (typed) → `study.background`, and the number alone in `study.work_years`
- Would you spend a year learning a language first? → `study.learn_first`
  Options: Yes · No
  Values: true, false. Say that yes brings in countries where degrees are taught only in a language they would have to learn.
- After the degree? → `study.after`
  Options: Stay there · Go back home · Open
  Values: `stay`, `return`, `open`.

Then, on one more screen, only what is missing of `family`, `age_band` (`needs` of a scholarship can name an age) and what matters most to them besides studying. Their level goes in `importance`, as everywhere.

`study.lead`, `study.degree`, `study.field`, `study.funding` and `study.after` are needed. Everything else may be missing.

| Their field | `study.field_area` |
| :--- | :--- |
| Medicine, dentistry, nursing, pharmacy, public health, biomedicine, psychology | `health` |
| Biology, farming, food, environment, geology, geography | `life_earth` |
| Mathematics, statistics, computing, data, artificial intelligence, software | `maths_computing` |
| Physics, chemistry, engineering, architecture, materials, energy | `physical_engineering` |
| Business, economics, law, languages, arts, education, politics, media | `social_humanities` |

`study.field_group` is `medicine` for medicine and dentistry, `other` for everything else.

Write only what they told you, then run `persona student "relocation-plan/<person>"`. It adds the rest and records it under `assumed`. Show the table of what you understood, then go on with stage 2 as usual.

```json
{
  "nationalities": ["KE"], "current_country": "KE", "languages": ["en", "sw"], "family": "single",
  "savings_usd": 0, "savings_band_max": 10000, "date_fixed": false,
  "lifestyle": {"housing": "own_room", "flex": "some", "flex_on": ["housing"]},
  "study": {
    "lead": "scholarship", "then": "university", "degree": "master",
    "field": "data science", "field_why": "wants to work on crop forecasts",
    "field_group": "other", "field_area": "maths_computing", "other_fields": ["statistics"],
    "language_tests": "IELTS 6.0, May 2026", "grade": "3.3 of 4",
    "background": "bachelor's in mathematics, two years as an analyst", "work_years": 2,
    "learn_first": false, "funding": "full", "start": "2027-09", "after": "open"
  }
}
```

## What the ranking counts

- Only countries with study facts take part. The others are one line: how many, and "name one and I look it up".
- A country goes out when no degree at that level is taught in a language they can study in.
- `lead` decides the start. `scholarship`: only countries with a scheme on file that they may apply for. `budget`: only those whose living cost and lowest fees fit what they can spend. `university`: ordered by the level of the universities in the field, the country's total comes after it. `balance` and `value`: ordered by the total.
- `then` orders what the first leaves equal.
- A category "Study" is added. Its score is the mean of the parts that count for them: teaching in their language, scholarships, work during term, level of the universities, stay after the degree.
- The cost is living for their way of living plus a twelfth of the lowest yearly fees for them. With `full` it is not counted and still shown, because a full scholarship pays for living there.
- A job during term needs three yeses: the permit, the scholarship and the university. The score knows only the permit. When a scheme forbids work, never add wages to it, and say so to somebody whose plan needs both.
- Residence scores at most 6: study, then a job, then permanent residence. The student permit alone almost never leads there.

University level comes from open data on research in five broad fields. It says nothing about teaching, and a university that is not in it is not in the data, which is not a judgement. Rankings by QS, THE and Shanghai are read live for their field and linked, never copied into a file.

## Showing the result

Use "Showing a result" in `SKILL.md`, with these changes. The numbers are in the part `Study` of `ranking.md`.

1. Medicine only, before everything: "Medicine has its own fees, often several times those of other fields, its own admission and often another language than the one in the list. The list counts living only. I look the rest up for the first countries."
2. One line for what the list starts from, one for how many countries have no study facts, and, with a scholarship in play, one for the schemes across many countries, because they belong to no single row.
3. The rows, 5 in a quick start and 10 otherwise: rank, country, total, living a month next to the home number, fees a year apart from it, taught in their language, schemes they may apply for ("no paid work" when the scheme forbids it, "go home after" when it asks its holder to leave), work in term, which is what the permit allows ("none off campus" can still allow a job at the university or in the breaks), stay after. With `value`, also the cost until graduation. With `university`, the table of universities first and the countries after it.
4. "Next round" when a scheme for their date has already closed: name it, and say that a later start would reach it. The line "Usually closed by now" is the same for somebody who can wait: these schemes still count in the list, so say which of them are only for a later start.
5. Somebody who wants to stay: say which schemes ask them to go home after the degree, before they build a plan on one. A scheme without the mark was not checked for it on every page, so the live search asks.
6. The last line: "These are stored figures, not checked today. Before you apply I read each scheme and each programme on its official page."

Say "you may apply for", never that they will receive it. Grades and language are not in the list yet, so say that too.

The offers after the ranking are the usual ones. "Go on with this list" is `study-search.md` in place of the route screen.

## Flags

| Flag | Meaning |
| :--- | :--- |
| `partial:study` | a part of the study score has no data, the score uses the others |
| `no-known-scholarship` | no scheme on file that they may apply for, which does not say that there is none |
| `learn-first` | degrees there are taught only in languages they would have to learn first |
| `unknown-fees` | the fees for them are not on file, so the cost is for living only |
| `fees-live` | medicine has its own fees, which are looked up live, so the cost is for living only |
| `fees-near-budget` | the lowest fees fit the budget and the highest do not |
| `route-after-study` | the student permit leads to no permanent residence, a permit after the degree and a job can |

## A country that is not covered

When they name one, read its facts live by the part "Study facts" of `research-rubric.md`, from the official pages first, and write them to `study-facts.json` in their folder. Then run `rank` again: the country is ranked like the others and passes the same filters. A fact that no page gives is null, with `Not found:` and where you looked. Do not use `kept_countries` for this, it switches every filter off.

```json
{
  "countries": {
    "RW": {
      "facts": {
        "teaching": {"value": {"bachelor": [{"language": "en", "offer": "widely", "low": 900, "high": 1600}], "master": []},
                     "date": "2026-12", "tier": "A", "source": "University of Rwanda, fees 2026/27: https://ur.ac.rw"},
        "work_hours": {"value": null, "date": "2026-12", "tier": "C",
                       "source": "Not found: the immigration office names no limit, https://www.migration.gov.rw"}
      }
    }
  },
  "scholarships": []
}
```

The same file holds what the live search corrects: it replaces the stored value for this person alone. A scheme found live goes in `scholarships`, in the shape of `data/scholarships.json`.
