# Study search (stage 6 for a degree abroad)

It takes the place of the route screen, because the student permit depends on the scholarship: a check of savings first would drop every country for somebody who needs a full one. Everything here is read live. The stored list only says where to look.

Ask how many countries. The default is the first 5.

## Where to start

| `study.lead` | Start |
| :--- | :--- |
| `scholarship` | The schemes on file that they may apply for, those across many countries included. Then look for scholarships of single universities, also in up to 5 countries that went out only because no scheme is on file. One that is found goes in `study-facts.json`, and `rank` runs again. A scheme on file whose page now says something else goes there whole, with the same `key`: it replaces the stored one |
| `university` | The table `Universities by level` of `ranking.md`, and the QS, THE and Shanghai lists for their subject, read live and linked. Take the first 10 that teach the field at their level in their language, then the steps below for the countries they are in |
| `budget`, `balance`, `value` | The first countries of `ranking.md` |

## For each country, in this order

## 1. Scholarships

Not with `funding` `self`, unless they ask. The schemes on file for them, then those of the universities. On the official page of each: whether their passport and the country they live in may apply, the lowest grade, the language test, years of work, the fields, what it pays, how many are given, the closing date for their start, how to apply, and whether their own government must nominate them, whether its holder may work next to the degree, and whether they must go home after it. With `after` `stay`, a duty to go home is a "does not meet".

Write for each what it does **not** pay, with the amount in USD when a page gives one: application fees, tests, translations, visa, flight, deposit, the first weeks before the first payment. Somebody without money needs this before anything else.

With `funding` `full`: when no full scholarship is left for them, the country stops here (see "When nothing is left").

## 2. Student permit

On the pages of the immigration authority: the money to show and whether a scholarship letter replaces it, the hours of work allowed in term, the stay after the degree, whether years of study count for permanent residence, whether a wife, husband or children may come and may work, the fee and how long a decision takes. A country fails only when neither their money nor a scholarship that is still open to them meets the rule. For a passport with free movement there, check that right instead.

## 3. Programmes

Up to 3 in their field, on the pages of the universities, found through the national list of programmes. For each: the fee for somebody with their passport, the language, what it asks for, whether the university allows a job next to it (some full time programmes and laboratories forbid it or limit the hours), the closing date, the link, and whether the state recognises the university. Leave a private school out when no public register lists it, and say so.

## 4. Related fields

Only those in `study.other_fields`, and only when one is better in a number: a lower fee, a scholarship it opens, a requirement they meet and the first field misses, a longer stay. Write next to it how it fits the reason they gave for the first field.

## 5. Recognition

In the country where they want to work afterwards: is the degree recognised, and by whom? For medicine, pharmacy, nursing, law, teaching and in some countries engineering: does it also give the right to practise, or is there an exam or a year of training? Say which body decides.

## Do they meet it?

Each requirement gets one of three words, next to their value:

- **meets**
- **does not meet**, with what is missing: "asks IELTS 6.5, you have 6.0".
- **not known**, with the place to ask.

Compare grades of two scales only with a table that the university or an official body publishes, else it is not known. A programme with one "does not meet" is shown and is not a main option. The one exception is a language score, when a new test and its result still fit before the closing date: say by which day.

Never say that they will be admitted or chosen. Say what is asked, what they have, and how many places there are when a page says it.

## Dates

Count back from the start, with the published times: the application, the scholarship (often months earlier than the programme), the language test and its result, exam results, legalised and translated papers, the visa.

- A closing date that has passed: say so, and give the next intake. When its dates are not published yet, say that and when they came out last year. Never move last year's date by a year and call it a date.
- **Somebody still at school:** a calendar by month from today to the start, with the results they still wait for marked, and what can be sent before them.
- **A fixed date** always gets a second plan that does not lose the year: a country that applies later, a later intake, a foundation year, or a start at home with a transfer. Check each live.
- **An open date:** say what waiting for the next intake adds, only with something they can name: a scholarship they still reach, a test they can repeat.

## Output

`study-options.md` in their folder:

```markdown
# Study options (<date>, first <N> countries)

| Country | Programme | Scholarship | Fee a year | Left to pay a year, with living | Requirements | Deadline | Source |
| :--- | :--- | :--- | ---: | ---: | :--- | :--- | :--- |
| <country> | <programme>, <university> | <scheme> (full) | <USD> | <USD> | meets 3 of 4, English test not known | <date>, for <month> | <link> [A], read <date> |

## Requirements
<one short list for each programme: what is asked, what they have, meets, does not meet or not known>

## What each scholarship does not pay
## Permit
<country: money to show, work in term, stay after, family, time for a decision, each with tier and link>

## Calendar
| Month | Step | Latest day | Official link |
| :--- | :--- | :--- | :--- |

## Second plan
## Searched and not found, and not known
```

"Left to pay" is the fee and living for their way of living, less what the scholarship pays. A partial scholarship never makes it 0. Wages count only when the permit, the scholarship and the programme all allow work, and then as a separate amount that is not certain. A row with everything read on official pages and no "does not meet" is a **pass** for its country, in the deep dive and the recommendation too.

In chat, show at most 5 rows, over at least 2 countries when there are 2, then the first closing date and what they can do this week. Then offer the deep dive on the country they lean to, for housing, costs and daily life.

## When nothing is left

A country where no programme and no way to pay is left goes in `route_failed` in `answers.json`, with a row in `removed.md` below the script's block, as in `route-screen.md`. Then the next country of the ranking takes its place. After 5 of those in a row stop, and say what keeps failing (the grade, the test, the date, a full scholarship) and which single change opens most, from `what-if`.

Correct a stored fact that turned out different in `study-facts.json` and run `rank` again. General rules you read on the way (residence, citizenship, tax) go in `country-facts.json`, by the part "Facts read for one person" of `research-rubric.md`. Update `STATUS.md`.
