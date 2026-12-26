# Research rubric

For the maintainer. Every research batch and every deep dive uses these definitions. One entry per researched key. Imported keys (`cpi`, `homicide_rate`, `inflation_pct`, `unemployment_pct`, `currency_change_5y_pct`, `political_stability_pct`, `wgi_rule_of_law`, `tax_revenue_pct_gdp`, `import_tariff_pct`, `cost_single_usd`, `healthcare_index`, `schools_index`, `utilities_index`, `forests`, `religion_shares`, `voice_score`, `out_of_pocket_pct`, `housing_level`, `equal_law_index`, `coldest_month_c`, `hottest_month_c`) come from importers. A batch never carries them.

## Rules for every fact

- A fact is `{"value", "date", "source", "tier"}`. `date` is the current month (`YYYY-MM`). Add `"data_year"` when a census or index describes an earlier year.
- Tiers: A official, B law firms and reputable research or news, C guides, blogs and agents. See `source-rules.md`.
- Legal facts (`pr_path`, `pr_years`, `naturalization_years`, `dual_citizenship`, `citizenship_by_birth`, `children_follow`, `spouse_follows`, `residence_routes`, `foreign_property`, `business_without_partner`, `sales_tax_pct`, `income_tax_pct`, `foreign_income_taxed`) need at least one page read in that session, named in `source`. Check the opposite of every "easy" claim.
- Other facts may come from general knowledge. Then the tier is C and `source` is `General knowledge, to verify`, unless the entry below names a source.
- Use the allowed values exactly. The merge tool rejects anything else and lists every problem.

## Legal facts

- `pr_path`: true (bool) when a foreigner can get permanent or indefinite residence by living there, after a period or directly through a route. A title renewed as of right, without re-meeting the conditions that earned it, counts (for example France's or Morocco's 10-year carte de résident). A permit whose renewal needs the investment, job or income kept does not count (for example a golden visa).
- `pr_years`: whole years of legal residence before an ordinary resident (a worker, or anyone living there on a general permit) can apply. When an ordinary path exists, store its wait, even if a narrow group (retirees, investors) can get permanent residence directly; name that direct route in `source`, and its `leads_to_pr` carries it. 0 only when a direct grant is open to ordinary applicants, as in skilled migration to Canada, Australia or New Zealand. Null when the only path is a narrow one (investors, experts, listed nationalities), when `pr_path` is false, or when no page states a wait.
- `naturalization_years`: whole years of residence for ordinary naturalization, not by marriage, descent or investment. Null when ordinary residents cannot naturalize or are practically never granted it.
- `dual_citizenship`: can someone who naturalizes keep their old citizenship? `yes` generally. `restricted` means named nationalities, a treaty that is known to exist, a permit, or an exemption officials may grant an ordinary applicant. `no` must renounce. A declaration of renunciation that the law asks for counts as `no`, also when nobody checks it. A waiver only because the old state gives no release, or only in the public or state interest, stays `no`.
- `citizenship_by_birth`: is a child born there to foreign parents a citizen at birth? `yes`: generally, whatever the parents' status (diplomats aside). `conditional`: only when a parent has lived there legally for a time or holds a residence status. `no`: not at birth. Rules only for stateless children, foundlings, children of parents born there or members of a named group count as `no`, and so does a right that comes later (at 18, after schooling): name it in `source`.
- `children_follow`: do minor children become citizens with a parent who naturalizes the ordinary way? `yes`: automatically or by being named in the parent's application. `later`: only through a separate step after the parent is a citizen. `no`: neither.
- `spouse_follows`: an object with `wife` and `husband` of a person who naturalizes, each `with_you` (gets it together with them), `later` (through marriage to a citizen, on easier terms than an ordinary foreigner) or `no`. Many laws treat wives and husbands differently, so check both.
- `children_follow` and `spouse_follows` are null when the sources do not settle them: `source` starts with `Not settled:` and says why, and the tier is C. `citizenship_by_birth` is never null.
- The three family facts above are imported from the GLOBALCIT Citizenship Law Dataset and corrected by research where the law moved or the dataset is wrong. A researched `source` never names GLOBALCIT, or the next import replaces the fact.
- `residence_routes`: a list with one object per route a foreigner can apply for. Leave out types that do not exist. Allowed `type` values (8): `digital_nomad`, `self_employed`, `retirement`, `passive_income`, `investor`, `job_seeker`, `work_permit`, `study`. Each object has `type`, `min_income_usd_month`, `min_funds_usd`, `min_investment_usd`, `min_age`, `leads_to_pr` (bool) and `excluded_nationalities` (list, may be empty).
  - Thresholds are in USD at the research date. Put the original amount, currency and rate in `source`.
  - Monthly income is for a single applicant. Funds are one sum.
  - A permit only for founders of a start-up that investors, an incubator or a state body must back is not `self_employed`, because no ordinary freelancer or owner gets it. Leave it out and describe it in `source`.
  - `min_age` is a whole number or null. `leads_to_pr` is true when time on this route counts toward permanent residence.
  - `excluded_nationalities` are ISO2 codes named on the official page. When the page names who may apply instead, list everybody else, and leave out of the list a country the page does not settle.
  - `max_months` is the longest total stay on this route in whole months, extensions included. Leave it out when no page says that the stay ends.
  - Every money threshold on an entry must be met, so alternatives (income or savings) are separate entries.
  - An unknown threshold is null, and then the fact's tier is C.
- `foreign_property`: `free` means a foreigner can buy a home in their own name. `restricted` means some types or areas only, a permit, or only through a company or leasehold. `no` means not allowed.
- `business_without_partner`: true (bool) when a foreigner can own 100% of an ordinary small business (a consultancy, a café) without a local partner or sponsor.

## Judgment facts

- `foreign_job_openness`: whole number.
  - 2: skilled foreigners get work permits routinely and English or another major international language is common at work.
  - 1: possible, but with sponsorship hurdles or the local language required.
  - 0: largely closed (quotas, nationals first, or a very weak formal market).
- `conflict_risk`: tier B when a page was read (UCDP, ACLED or reputable news), tier C from general knowledge.
  - `active_war`: armed conflict with over 1,000 deaths in the last 12 months on its territory.
  - `tension`: a smaller armed conflict, a war that ended within 3 years, or a serious open border or territorial conflict.
  - `none`: otherwise.
- `sanctions_daily_life`: true (bool) when sanctions cut ordinary residents off from international card payments or banking.
- `collapsed_services`: true (bool) when the state cannot keep power, water or hospitals running in the capital for long periods.
- `transport_index`: number 0 to 10. Tier C.
  - 9 to 10: metro or rail in major cities plus intercity rail.
  - 6 to 8: good buses and some rail or metro in the capital.
  - 3 to 5: buses and minibuses, little rail.
  - 0 to 2: little public transport outside the capital.

## Culture, religion and language

- `culture_regions`: a non-empty list from the 10 regions, primary first: `western`, `eastern_european`, `middle_eastern_arab`, `east_asian`, `southeast_asian`, `south_asian`, `latin_american`, `african`, `caucasus_central_asian`, `oceanian`. The primary is the region most residents would name. Add a second only when much of daily life comes from it.
- `religion_shares`: imported from Pew Research Center (2025) via Our World in Data, so a batch never carries it. An object of faith to share (0 to 1), rounded to 0.01. Faiths: `muslim`, `christian`, `jewish`, `hindu`, `buddhist`, `none`, `other`. A faith is listed when its share is at least 0.01. Countries the table lacks keep a tier C estimate.
- `worship_access`: an object with one entry for each of `muslim`, `christian`, `jewish`, `hindu`, `buddhist`. Values:
  - `many`: places of worship in every major city.
  - `some`: the capital and a few cities.
  - `one`: one or two in the country.
  - `none`: no public place, or the practice is banned.
- `religious_restrictions`: from the Pew Government Restrictions Index category. Low gives `none`, moderate gives `some`, high or very high gives `high`. Tier B.
- `majority_practice_restricted`: true (bool) when the state limits ordinary worship by ordinary believers of the majority faith, on at least one of six points: (1) attendance (adults, women or minors barred from places of worship), (2) closures (prayers or services stopped, or closures that leave believers in a large part of the country without a place to go, and still so; hours outside prayer times are named, not counted), (3) dress (headscarf or ordinary beard banned in public, schools or state jobs), (4) fasting and personal practice stopped, (5) teaching (ordinary teaching at home or among friends punished; a state that bars faith groups from running schools, shuts their Quran schools and holds the teachers goes past licensing and counts), (6) a branch holding at least a third of the country's believers of that faith is hit by 1 to 5. The state is the power that really controls the place.
  - False when the state only controls the institution (sermons, clergy, foundations, licences for buildings, lessons or religious schools, political religious groups). Say what is controlled.
  - A rule nobody applies is a no. Compelling a practice is a no, but name it. So are a face veil ban on its own, a ban binding only soldiers or police, and limits on a smaller branch: name them.
  - Null when no faith holds half the people (`none` and `other` are not faiths). Read the US State Department religious freedom report, plus a second source when true.
- `languages`: a list of `{"code", "share", "official"}`. `official` is true or false.
  - List every official language, plus any language at least 10% of residents speak well enough for daily life.
  - `share` is rounded to 0.05. English and French are always listed when their share is 0.10 or more.
  - Codes are ISO 639-1, or ISO 639-3 when there is no 639-1 code.
  - Every new code is added to `languages.json` (batch key `languages`) with family, branch and script from Glottolog.

## Taxes

- `sales_tax_pct`: the standard VAT, GST or general sales tax rate on ordinary goods, 0 when there is none. Where it differs by region, a typical combined rate, and `source` says how it was found.
- `income_tax_pct`: an object with `12000`, `36000` and `72000`: the share of that yearly income in USD that income tax takes from a single tax resident without children, from the tax bands in force. Include allowances everybody gets, general surcharges and ordinary local income tax. A tax credit every resident gets counts, credits for special groups and social contributions do not. Null, like `sales_tax_pct`, when no page settles it: `source` starts with `Not settled:` and says why. `source` names the page, the tax year and the bands.
- `foreign_income_taxed`: an object with `work` (a resident who works from home there for a foreign employer or foreign clients) and `pension` (their private pension, dividends and interest from abroad). Ordinary rules, no treaty. `yes`, `remitted` (only what is brought in), `no`, or `unclear` when no page settles it. Most territorial systems count work done inside the country as local income: that is `yes`. `no` needs a law, the tax authority, or no income tax at all. Special visas and newcomer regimes do not change the value: name them in `source` with their length.

## Geography and zones

- `climate`: a non-empty list of every type present in a city of over 100,000 people: `cold`, `mild`, `warm_hot`. Tier C from general knowledge of the Köppen classes, tier B when a climate table was read.
  - `cold`: coldest month average below 0 °C.
  - `mild`: coldest month 0 to 18 °C and warmest below 25 °C.
  - `warm_hot`: warmest month 25 °C or above, or tropical.
- `coast`: true (bool) when the country has a sea coast. Tier C, general knowledge.
- `mountains`: true (bool) when its highest point is over 1,500 m, from Wikipedia's list of elevation extremes by country. Tier C.
- `short_stay_zone`: `schengen` for countries applying the Schengen rules in full, `ca4` for Guatemala, El Salvador, Honduras and Nicaragua, null otherwise. Tier A.

## Batch procedure

Batches are defined in `tools/batches.json`. A batch file lives in `research/<B>.json` (git-ignored).

1. Run `python -m tools.coverage --batch <B>`. It lists the countries and the researched keys each lacks.
2. For each country, research the legal facts first on official immigration and nationality pages, checking the opposite, then the rest. Aim for 3 to 6 searches per country. A batch replaces the researched facts a country already has.
3. Write `research/<B>.json` with every researched key for every country, and `date` the current month. Shape:

   ```json
   {
    "countries": {
     "PT": {
      "facts": {
       "pr_path": {"value": true, "date": "2026-12", "source": "AIMA permanent residence page, read 2026-12", "tier": "A"},
       "short_stay_zone": {"value": "schengen", "date": "2026-12", "source": "EU Schengen page", "tier": "A"}
      }
     }
    },
    "languages": {}
   }
   ```

   The top-level `languages` object is only for new codes, in the shape of `languages.json`. Leave it out or empty otherwise.
4. Run `python -m tools.merge_facts research/<B>.json` until it exits 0. On a problem it writes nothing and lists every one.
5. Run `python -m tools.coverage --batch <B>` until it prints `0 countries missing researched facts`.
6. Report, per country, the tier of `residence_routes` and `naturalization_years`, and anything uncertain.

## Supplements

For a country an importer has no data for, take the figure from the national statistics office (tier A), put it in a batch under the imported key, and merge it with `python -m tools.merge_facts research/<B>.json --supplement`. A supplement only fills a fact that is missing. It never overwrites one. To change a fact that exists, drop it first with `python -m tools.drop_facts <key> "<text in its source>"`, then merge. No importer refreshes a supplement, so check it again every year.
