# Refreshing one country

For anyone who wants newer facts about one country and has an assistant that can read web pages, such as Claude Code, Codex, Antigravity or Cursor. Open the repo in it, paste the block below and put the country in the first line.

Statistics come from open data and need no assistant: from the repo root, `python3 -m tools.refresh` (`python` on Windows, see `maintaining-data.md`).

## Paste this

```text
Refresh the researched facts of COUNTRY in this repo.

First read, in skills/where-to-move/:
- references/research-rubric.md: what each fact means and its allowed values
- references/source-rules.md: the source tiers
- data/provenance/<CODE>.md: what is stored now and where it came from
  (<CODE> is the two letter code, listed in data/STATUS.md)

You may not:
- write a value without a page you read in this session
- use general knowledge for a law
- edit `countries.json` by hand or with your own script
- add a value for a fact you could not check: leave the old one and tell me

Check these:
- Laws: pr_path, pr_years, naturalization_years, dual_citizenship,
  citizenship_by_birth, children_follow, spouse_follows, residence_routes,
  foreign_property, business_without_partner
- Situation: conflict_risk, sanctions_daily_life, collapsed_services,
  religious_restrictions, majority_practice_restricted, short_stay_zone
- Studying there, when the country is in data/study.json: teaching,
  equal_treatment, work_hours, stay_after_months, proof_funds_usd,
  degree_years. They go in a file of their own, research/<CODE>-study.json,
  merged with python3 -m tools.merge_study research/<CODE>-study.json
- Any other researched fact whose source says general knowledge, where you
  find a page for it

Sources: A is official (immigration authority, law text, government), B is law
firms and reputable research or news, C is guides, blogs and agents. Use the
highest you can read. A page that only a search excerpt showed is tier C.

The opposite check: for every claim that makes the country look easy or open,
search for what contradicts it (extra conditions, nationality lists, quotas,
end dates, a newer law).

Write research/<CODE>.json with only the facts you confirmed (date is this
month, source names the page):

{
 "countries": {
  "<CODE>": {
   "facts": {
    "pr_years": {"value": 5, "date": "YYYY-MM", "source": "Page name and URL, read YYYY-MM", "tier": "A"}
   }
  }
 }
}

Then run, from the repo root, with `python3` (`python` on Windows):

1. python3 -m tools.merge_facts research/<CODE>.json
   It replaces the researched facts you list. On a problem it writes nothing.
2. Only for a statistic filled by hand (a gap the open data leaves), in a
   second file that holds nothing else:
   python3 -m tools.drop_facts <key> "<text only that source has>"
   python3 -m tools.merge_facts research/<CODE>-gaps.json --supplement
   drop_facts removes the fact in every country whose source holds the text,
   so read the codes it prints.
3. python3 -m tools.coverage
4. python3 skills/where-to-move/scripts/wtm.py check-data
5. python3 -m tools.status

Report: each fact that changed (old value, new value, page), each you checked
and kept, and each you could not check.
```

## Afterwards

Read the report and open the pages behind anything that matters to you. `git diff` shows exactly what changed. Commit `countries.json`, `data/STATUS.md` and `data/provenance/` together. Keep `research/` out of git.
