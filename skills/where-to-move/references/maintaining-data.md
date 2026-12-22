# Maintaining the data

For the maintainer of this repo, not for a person choosing a country.

## Files

| File | What | License |
| :--- | :--- | :--- |
| `data/countries.json` | names, capitals and cached facts | facts with their sources; see `data/SOURCES.md` |
| `data/languages.json` | language family, branch and script | this repo |
| `data/visa-matrix.csv` | passport to destination visa levels | MIT, see `data/LICENSE-passport-index.txt` |
| `data/visa-matrix.meta.json` | the matrix's source, commit and date | |

Every fact is `{"value": ..., "date": "YYYY-MM", "source": "...", "tier": "A" | "B" | "C"}`. The date is the month the value was read from its source (or the source's publication month). Put the data year in the source text when it differs. A fact older than 18 months is stale and flagged on every ranking that uses it.

`date` is the month the value was read. An optional `data_year` (whole year, 1900 to 2100) is the year the statistic describes, for example 2019 for a homicide rate published in 2025. A fact is stale when `date` is more than 18 months before the run. A fact is old data when `data_year` is more than 5 years before the run year. The two are independent, and `check-data` can list both.

## Refresh the visa matrix

The matrix comes from `imorte/passport-index-data` (the maintained successor of `ilyankou/passport-index-dataset`), tidy ISO2 file.

```bash
gh api repos/imorte/passport-index-data/contents/passport-index-tidy-iso2.csv \
  -H "Accept: application/vnd.github.raw" > skills/where-to-move/data/visa-matrix.csv
gh api "repos/imorte/passport-index-data/commits?path=passport-index-tidy-iso2.csv&per_page=1" \
  --jq '.[0] | "\(.sha) \(.commit.committer.date)"'
```

Put the commit and its month in `visa-matrix.meta.json`. Then check it loads (an unknown requirement value raises an error; add it to `wtm/visa.py` if the dataset added a new one):

```bash
python3 -c "import sys; sys.path.insert(0, 'skills/where-to-move/scripts'); from wtm import visa; print(len(visa.load_visa_matrix('skills/where-to-move/data/visa-matrix.csv')))"
```

## Update facts

1. Change the value, its `date`, `source` and `tier` together. Never change a value without its date.
2. Keep each fact's meaning: `tax_revenue_pct_gdp` is total tax revenue including social contributions; `political_stability_pct` is the WGI 0 to 100 score; `cost_single_usd` is a single person's monthly cost including rent in a mid-sized city.
3. Judgment facts (`foreign_job_openness`, `worship_access`, `culture_regions`, the four service indices) are tier C unless a source backs them.
4. Residence routes: official immigration pages are tier A; anything else is C.
5. Add any new language code to `languages.json`.

## Check and release

```bash
python3 skills/where-to-move/scripts/wtm.py check-data
python3 -m unittest discover -s tests -t .
```

`check-data` must print `0 problems` and exit 0; it also lists stale facts to refresh next. Then update `data/SOURCES.md`, bump `version` in `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`, and commit.
