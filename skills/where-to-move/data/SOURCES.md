# Sources

Where the cached data comes from. Each fact in `countries.json` names its own source, date and tier: A official, B law firms and reputable research or news, C guides, blogs, agents and estimates. "Read" is the month the value was taken. "Data" is the year it describes.

| Data | Source | License | Date |
| :--- | :--- | :--- | :--- |
| Visa level by passport (`visa-matrix.csv`), tier C | [imorte/passport-index-data](https://github.com/imorte/passport-index-data), successor of [ilyankou/passport-index-dataset](https://github.com/ilyankou/passport-index-dataset), commit `842d43c` | The copy we took (commit 842d43c, 18 February 2026) was published under MIT (`LICENSE-passport-index.txt`). Since 23 December 2026 its author applies MIT to the code only and claims no ownership of the data, which comes from [Passport Index](https://www.passportindex.org) (Arton Capital). Not affiliated with either. An owner who objects can open an issue. | 2026-02 |
| Free movement agreements (`free-movement.json`) | Official pages (EU, Switzerland, Norway, UK, New Zealand, UAE, India, OECS, Saint Vincent, US, Mercosur hosts), Wikipedia, Newland Chase and others, named per agreement | cited as facts, Wikipedia CC BY-SA 4.0 | read 2026-12 |
| Country names, capitals, coordinates, ISO codes | [Wikidata](https://www.wikidata.org) | CC0 | read 2026-12 |
| `cpi` | [Transparency International](https://www.transparency.org/en/cpi) Corruption Perceptions Index, via [Our World in Data](https://ourworldindata.org) | CC BY-ND 4.0, scores unchanged | data 2024 (BN 2020) |
| `homicide_rate` | [UNODC](https://dataunodc.un.org), via [Our World in Data](https://ourworldindata.org) | CC BY 4.0 | data 1994 to 2025 |
| `inflation_pct`, `unemployment_pct`, `currency_change_5y_pct`, `healthcare_index`, `schools_index`, `utilities_index`, `forests` | [World Bank indicators](https://data.worldbank.org) | CC BY 4.0 | data 2011 to 2025 |
| `political_stability_pct`, `wgi_rule_of_law`, `voice_score` | [World Bank Worldwide Governance Indicators](https://www.worldbank.org/en/publication/worldwide-governance-indicators) | CC BY 4.0 | data 2025 |
| `out_of_pocket_pct`, share of health spending paid out of pocket | [World Bank](https://data.worldbank.org/indicator/SH.XPD.OOPC.CH.ZS), from the WHO Global Health Expenditure Database | CC BY 4.0 | data 2021 to 2024 |
| `housing_level` (United States = 100), tier C | Model of this repo: the [World Bank ICP 2021](https://www.worldbank.org/en/programs/icp) price level of actual housing, water, electricity, gas and other fuels, moved to the latest year with the change in the consumer price level | CC BY 4.0 | data 2021 |
| `price_levels` for food, eating out and transport (United States = 100), tier C | Model of this repo: the [World Bank ICP 2021](https://www.worldbank.org/en/programs/icp) price levels of food and non-alcoholic drinks, of restaurants and hotels, and of transport, moved to the latest year like `housing_level` | CC BY 4.0 | data 2021 |
| `equal_law_index`, tier B | [V-Dem](https://v-dem.net) (2026) individual liberties and equality before the law index, via [Our World in Data](https://ourworldindata.org/grapher/individual-liberties-and-equality-before-the-law-index) | CC BY 4.0 | data 2025 |
| `coldest_month_c`, `hottest_month_c` | [Copernicus Climate Change Service](https://cds.climate.copernicus.eu) ERA5, via [Our World in Data](https://ourworldindata.org/grapher/average-monthly-surface-temperature). Contains modified Copernicus Climate Change Service information | CC BY 4.0 | mean of 2016 to 2025 |
| `tax_revenue_pct_gdp`, 139 countries | [OECD Global Revenue Statistics](https://www.oecd.org/en/data/datasets/global-revenue-statistics-database.html) | CC BY 4.0 | data 2016 to 2025 |
| `tax_revenue_pct_gdp`, other countries | [World Bank](https://data.worldbank.org/indicator/GC.TAX.TOTL.GD.ZS); [IMF](https://www.imf.org) country reports (KW OM ME XK); Taiwan finance ministry, reported by Taipei Times (TW) | World Bank CC BY 4.0, others cited as facts | data 2016 to 2025 |
| `import_tariff_pct` | [World Bank](https://data.worldbank.org/indicator/TM.TAX.MRCH.WM.AR.ZS): average tariff applied, weighted by what the country imports | CC BY 4.0 | data 2014 to 2025 |
| `sales_tax_pct`, `income_tax_pct`, `foreign_income_taxed` | Tax authorities, tax laws, finance ministries and tax firms' pages about one country, named per fact with the tax year and the bands. We computed the shares from the bands. Read by two AI engines, 38 countries by both | cited as facts | read 2026-12 |
| `cost_single_usd`, tier C | Model of this repo: a 2,500 USD US budget times the [World Bank](https://data.worldbank.org/indicator/PA.NUS.PRVT.PP) consumer price level. GDP price level for BG BI IR LR SY ZW. TW uses GDP figures from [Wikipedia](https://en.wikipedia.org/wiki/Economy_of_Taiwan) | CC BY 4.0 (World Bank), CC BY-SA 4.0 (Wikipedia) | data 2021 to 2025 |
| Single gaps in the statistics above (AD KG LI MO TW XK) | National offices, central banks and others, named per fact | cited as facts | read 2026-12 |
| `religion_shares`, 187 countries | [Pew Research Center](https://www.pewresearch.org) (2025), via [Our World in Data](https://ourworldindata.org/grapher/share-of-population-by-religious-affiliation) | CC BY 4.0 (Our World in Data), Pew figures cited as facts | data 2020 |
| `religion_shares`, the other 12 (AD AG DM KN LI MC MH NR PW SM TV VA), tier C | General knowledge, no page read | this repo (MIT) | written 2026-12 |
| `religious_restrictions` | [Pew Research Center](https://www.pewresearch.org) Government Restrictions Index 2022: 133 countries read from the published table, 66 written from memory and tier C | cited as facts | data 2022 |
| `majority_practice_restricted`, 60 countries with a majority faith: the 44 with high restrictions, the 15 Muslim majority ones with some, and NI | [US State Department](https://www.state.gov) religious freedom reports, read through their copies on [ecoi.net](https://www.ecoi.net), with a second source where true, named per fact. BN has no such copy: State Department human rights report and search excerpts | cited as facts | read 2026-12 |
| `majority_practice_restricted`, all other countries, tier C | Model of this repo: false where a faith holds half the people and restrictions are below high (no report read), unknown where no faith does | this repo (MIT) | written 2026-12 |
| `conflict_risk` | [UCDP](https://ucdp.uu.se) (often via Our World in Data), [ACLED](https://acleddata.com), CFR and news, named per fact. About half (92 of 199) are from general knowledge, tier C | cited as facts | read 2026-12 |
| `citizenship_by_birth`, `children_follow`, `spouse_follows`, tier B unless corrected | Vink, Maarten, Luuk van der Baaren, Rainer Bauböck, Jelena Dzankic, Iseult Honohan and Bronwen Manby (2026). GLOBALCIT Citizenship Law Dataset, v3.1, Country-Year and Country-Year-Mode (Acquisition) Data. Global Citizenship Observatory. Retrieved from EUI Research Data, https://hdl.handle.net/1814/73190. Changed: we grouped its modes of acquisition into these three facts. Corrections and countries it does not code: laws and official pages where they could be read, otherwise law publishers, research, news or search excerpts, named per fact | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), researched facts cited as facts | law on 1 January 2024 |
| `naturalization_years`, `dual_citizenship` | Official pages, law texts, law firms, news and guides, named per fact. Checked against the [GLOBALCIT Citizenship Law Dataset](https://hdl.handle.net/1814/73190) v3.1 (law on 1 January 2024): a row that agreed and rested on a weak source moved to tier B and says so, and where they differed 44 countries were read again, on the law or an official page where one could be read. LY and SY `dual_citizenship` come from the dataset. Every row still at tier C says it is not settled or names both values | researched facts cited as facts, dataset [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | read 2026-12 |
| `short_stay_zone` | [European Commission](https://home-affairs.ec.europa.eu) Schengen pages; CA-4 agreement as described on Wikipedia | cited as facts | read 2026-12 |
| Residence, permanent residence, citizenship, property and business rules | Official pages, law firms, Visa Atlas, news and guides, named per fact. Where no page settled them, many property (53) and business ownership (78) rules rest on general knowledge | cited as facts | read 2026-12 |
| Many of the rules above, `conflict_risk` entries and others | [Wikipedia](https://www.wikipedia.org), named per fact | CC BY-SA 4.0 | read 2026-12 |
| `climate`, `coast`, tier C | General knowledge of geography and the Koeppen climate classes, no page read (one climate fact cites Wikipedia and is tier B) | this repo (MIT) | written 2026-12 |
| `mountains`, tier C | Highest point over 1,500 m, from [Wikipedia](https://en.wikipedia.org/wiki/List_of_elevation_extremes_by_country) | CC BY-SA 4.0 | read 2026-12 |
| `culture_regions`, `languages`, `worship_access`, `transport_index`, `foreign_job_openness`, and most of `collapsed_services` and `sanctions_daily_life` | General knowledge, no page read (parts of `languages` for IL SS US cite pages). The rest of the last two name news and other pages | this repo (MIT) | written 2026-12 |
| Study facts (`study.json`): teaching languages, fees, who pays the fees of residents, work in term, stay after the degree, money to show, length of degrees | Immigration authorities, ministries, national study portals and universities, named per fact with the academic year and the exchange rate. Read by an AI engine, 15 countries by a second one that did not see the first answers | cited as facts | read 2026-12 |
| Scholarship schemes (`scholarships.json`): who may apply, hard rules, what it pays, work next to it, link | The official page or call of each scheme, named per scheme. Read by one AI engine, then most of them again by a second one, and what they disagreed on was read a third time or left unknown. Not a full list: government schemes for a whole bachelor's or master's degree that take several nationalities | cited as facts | read 2026-12 |
| Groups of countries behind the schemes (`country-groups.json`) | [OECD list of aid recipients](https://www.oecd.org/en/topics/sub-issues/oda-eligibility-and-conditions/dac-list-of-oda-recipients.html), [Commonwealth](https://thecommonwealth.org/our-member-countries), [ASEAN](https://asean.org/member-states/), [UN regions](https://unstats.un.org/unsd/methodology/m49/) | cited as facts | read 2026-12 |
| University level (`universities.json`): 2,546 universities in 110 countries, by share of publications in the top 10 percent of their field | [CWTS Leiden Ranking Open Edition 2026](https://zenodo.org/records/23598718), Centre for Science and Technology Studies, Leiden University. We took five fields and all sciences, core publications, fractional counting, and left out numbers that rest on fewer than 500 publications in the field. CWTS does not endorse this skill | CC0 1.0 | data 2021 to 2024 |
| Language families, branches and scripts (`languages.json`) | Compiled from general knowledge, following [Glottolog](https://glottolog.org) families, not checked entry by entry | Glottolog CC BY 4.0 | written 2026-12 |

## Known gaps

Statistics still missing, by two letter country code. Every other kind of fact has an entry for all 199 countries, though some say unknown and many do not come from a page.

- `cpi`: AD AG BZ FM KI KN LI MC MH MO NR PS PW SM TO TV VA WS
- `homicide_rate`: BF BJ CD CF CG CI DJ GA GM GN GQ KM KP LA LY MG ML NR SD SN SO TD TG TW
- `inflation_pct`: CU ER KP MC MH SO TM VA
- `unemployment_pct`: AG DM FM GD KI KN LI MC MH NR PW SC SM TV VA
- `currency_change_5y_pct`: CU KP PS TM VA
- `political_stability_pct`: TW VA
- `wgi_rule_of_law`: TW VA
- `tax_revenue_pct_gdp`: BJ BN DJ DM DZ ER HT IR KM KP LY MC PS QA SS ST SY TM TV VA VE YE
- `import_tariff_pct`: AD ER FM IQ KI KP LI LU MC MH SM SO SS TM TW VA XK
- `cost_single_usd`: AF CU GN KP LI MC MM PS SO TM VA VE YE
- `healthcare_index`: HK LI MO TW VA XK
- `schools_index`: AD BB BO BS BZ CU CV DJ ER GQ GW KP LI LY MC MV NR SM SO SR ST SY TM TW VA VE
- `utilities_index`: TW VA XK
- `forests`: HK VA XK
- `religion_shares`: none
- `voice_score`: TW VA
- `out_of_pocket_pct`: HK KP MO TW VA XK
- `housing_level`: AD AF AR BB BG BI BS CD CU ER FM GN HR HT IR KI KP LB LI LR LY MC MH MM MO NP NR PG PS PW RU SB SM SO SS SY SZ TL TM TO TV TW VA VE VU WS XK YE ZW
- `price_levels`: AD AF AR BB BG BI BS CD CU ER FM GN HR HT IR KI KP LB LI LR LY MC MH MM MO NP NR PG PS PW RU SB SM SO SS SY SZ TL TM TO TV TW VA VE VU WS XK YE ZW
- `equal_law_index`: AD AG BN BS BZ DM FM GD KI KN LC LI MC MH MO NR PS PW SM TO TV VA VC WS
- `coldest_month_c`: BB DM FM GD KN LC LI MC MH MO MT MV NR PW SG SM TO TV TW VA
- `hottest_month_c`: BB DM FM GD KN LC LI MC MH MO MT MV NR PW SG SM TO TV TW VA
- Not settled, stored as unknown: `children_follow` for GT and MV, `spouse_follows` for MV. SC `children_follow` rests on search excerpts.
- A husband's `no` where the wife has a route was not checked, unless the source names a law or page.
- A `later` for children or a spouse says nothing about how many years.
- Laws in motion, worth reading again soon: AR (the 2025 decree on citizenship is contested in court), BB (the 2026 Act is not yet proclaimed), BW (the dual citizenship amendments were not read), TH (practice asks more than the Act does).
- `naturalization_years` counts from arrival. GLOBALCIT counts what the law states, often from permanent residence, so the two can differ without either being wrong.
- The 12 countries the skill proposes to leave out by itself where the two sources differ were not read again. Their rows are tier C and name both values, except LY and SY `dual_citizenship`, which took the dataset's value at tier B.

## Lifestyle basket

What one person spends a month in the United States, in USD, by way of living (`scripts/wtm/lifestyle.py`). Each part is priced at the level of the other country, and the result scales `cost_single_usd`. An amount more than 15% away from its source was replaced by the source. Read 2026-12.

| Part | Amount | Source |
| :--- | ---: | :--- |
| Own flat | 1,100 | [HUD Fair Market Rents 2027](https://www.huduser.gov/portal/datasets/fmr/fmr2027/FY2027_FMR_Schedule.pdf), one bedroom with utilities: Columbus 1,346, Kansas City 1,366, Pittsburgh 1,146, mean 1,286. Ours is 14% lower, for a flat outside the centre |
| Own room in a shared flat | 650 | [PadSplit](https://www.padsplit.com/impact/) 2026, a room with utilities at one operator: 729. No national median found |
| Shared room | 400 | Assumption, tier C. The one price found, 800 in downtown Los Angeles, is not typical |
| Area with the lowest rents, modern area | 0.8 and 1.4 times | [RealPage](https://www.realpage.com/analytics/asset-class-occupancy-october-2025/), October 2025: lowest class of buildings 18% below the mean rent, highest class 28% above it |
| Food, about half and half | 300 at home, 200 out | [BLS Consumer Expenditure Survey 2025](https://fred.stlouisfed.org/release/tables?eid=1215380&rid=479), one person: 282 at home, 192 out |
| Food, cooks most days | 380 at home, 60 out | [USDA food plans](https://www.fna.usda.gov/sites/default/files/resource-files/CostofFoodNov2026LowModLib.pdf), November 2026, one adult: low cost 333 to 383, moderate 407 to 480. The 60 is an assumption |
| Food, eats out | 120 at home, 560 out | Assumption, tier C |
| Public transport | 70 | 30 or 31 day passes in 2026: [Chicago](https://www.transitchicago.com/fares/) 75, [Columbus](https://www.cota.com/riding-cota/fare-overview/) 62, [Minneapolis](https://www.metrotransit.org/fares-passes/go-to-card/) 65, [Pittsburgh](https://rideprt.org/fares-and-payment) 97.50 |
| Taxis and ride apps | 300 | Assumption, tier C |
| Own car | 800 | [AAA](https://newsroom.aaa.com/wp-content/uploads/2026/09/8-YDC-Brochure_2026-1.pdf) 2026, a small sedan: 772 with depreciation, insurance, fuel and repairs |
| Everything else | 830 | What is left of the 2,500 USD reference. The BLS survey gives 620 for health, leisure and clothes alone |

## Model against real rents

Read on 2026-12-27 for ten countries, one mid-sized or large city each, USD a month. "Model" is the rent that the number in the ranking holds. Utilities are taken out of it (12%, our assumption) where the source leaves them out. Most found prices are small samples of advertised rents, tier C, so this shows the size of the error and is not a survey.

| City | Room in a shared flat, model and found | Ordinary flat, model and found | Modern flat, model and found |
| :--- | :--- | :--- | :--- |
| George Town area, Malaysia | 145, [174](https://www.ibilik.com/locations/malaysia/penang/bayan-lepas/room-rentals) | 217, [198](https://www.mudah.my/penang-teluk-kumbar/for-rent) | 463, [427](https://www.propertyguru.com.my/condo-for-rent/at-tropicana-bay-residences-6386/with-1-bedroom) |
| Alexandria, Egypt | 63, [65](https://www.findmyflatmates.app/rent-in/alexandria) | 94, [33](https://marsadomran.info/en/2026/11/4473/) | 213, not found |
| Leipzig, Germany | 486, [476](https://mlp-se.de/presse/pressemitteilungen/2026/mlp-studentenwohnreport-2026/index.html) | 723, [529](https://www.l-iz.de/wirtschaft/verbraucher/2026/07/pisa-bericht-leipziger-mietmarkt-steigende-mieten-665289) | 1,070, [747](https://www.l-iz.de/wirtschaft/verbraucher/2026/07/pisa-bericht-leipziger-mietmarkt-steigende-mieten-665289) |
| Braga, Portugal | 322, [386](https://www.idealista.pt/news/imobiliario/habitacao/2026/11/16/78939-viver-em-casas-partilhadas-renda-dos-quartos-esta-8-mais-cara) | 545, [857](https://www.idealista.pt/arrendar-casas/braga/gualtar/com-tamanho-max_140,apartamentos,t1/) | 881, [843](https://www.idealista.pt/arrendar-casas/braga/gualtar/com-tamanho-max_140,apartamentos,t1/) |
| Ankara, Turkey | 186, [262](https://odanet.com.tr/ankara-oda-arkadasi) | 277, [221](https://www.hepsiemlak.com/ankara-kiralik-sahibinden/daire-1-1) | 604, [707](https://www.hepsiemlak.com/ankara-kiralik-sahibinden/daire-1-1) |
| Batumi, Georgia | 172, [116](https://batumimarket.com/ru/c/arenda-komnat) | 256, [450](https://korter.ge/en/apartments-for-rent-batumi-aghmashenebeli) | 522, [700](https://korter.ge/en/apartments-for-rent-bagrationi-residence-batumi) |
| Sharjah, United Arab Emirates | 364, [531](https://sharjah.dubizzle.com/en/property-for-rent/rooms-for-rent-flatmates/n/private-rooms-for-rent-in-sharjah/?page=3) | 542, [840](https://www.bayut.com/mybayut/sharjah-market-report-2025/) | 947, [1,475](https://www.bayut.com/property-market-analysis/index/rent/1-bedroom-apartments/sharjah/aljada/) |
| Chiang Mai, Thailand | 125, [383](https://www.chiangmaidirect.com/places/hub53-coworking-and-coliving-space/) (coliving) | 186, [428](https://www.fazwaz.com/1-bedroom-apartment-for-rent/thailand/chiang-mai) | 453, [501](https://www.fazwaz.com/1-bedroom-apartment-for-rent/thailand/chiang-mai) |
| Lodz, Poland | 260, [218](https://lodz.studentnews.pl/s/2517/63137-Mieszkanie-w-Lodzi.htm) | 388, [513](https://www.otodom.pl/pl/wyniki/wynajem/mieszkanie,2-pokoje/lodzkie/lodz/lodz/lodz/widzew/widzew-wschod) | 754, [581](https://assets.cushmanwakefield.com/-/media/cw/marketbeat-pdfs/2026/q2/emea/poland-residential-marketbeat-q2-2026_en.pdf#page=6) |
| Tuen Mun, Hong Kong | 353, [498](https://www.28hse.com/en/rent/apartment/property-4143642) (one ad) | 598, [1,722](https://www.28hse.com/en/rent/apartment/a3/dg48/c6036) (one ad) | 953, [1,658](https://www.28hse.com/en/rent/apartment/a3/dg48/di48-110/c24253?roomRange=1) |

Against the found rent, the model is in the median 17% lower for a room, 30% lower for an ordinary flat and 10% lower for a modern flat. Single countries are off by much more: an ordinary flat is 57% too low in Chiang Mai, 65% too low in Hong Kong, and nearly three times the found price in Alexandria. No kind was off by more than 30% in the same direction in 7 of the 10, which was our limit for changing the model, so it stays as it is. This is why the skill reads real rents for the first five countries (`references/live-costs.md`).

## Limits

- `income_tax_pct` is worked out from the tax bands for a single employee without children, at one exchange rate in December 2026. It leaves out social contributions and special regimes, and it is not a tax bill.
- `import_tariff_pct` is an average over all goods. Duty on a car or one parcel can be many times higher.
- `tax_revenue_pct_gdp` mixes measures and is no longer in the score. OECD figures are total tax with social contributions. World Bank figures (33 countries) are central government tax without them, so those countries look lower taxed. OM also leaves out oil and gas taxes.
- `healthcare_index` measures how much of the population essential services cover, not whether care is free.
- `cost_single_usd` is a model from price levels, not a survey. Seven countries (BG BI IR LR SY TW ZW) use the GDP price level instead. SY and ZW describe 2021.
- Thirteen countries have no living cost (AF CU GN KP LI MC MM PS SO TM VA VE YE). A ranking uses the figure of a neighbour with a similar income, listed in `COST_LIKE` in `constants.py`, and marks it `cost-like`. It is a rough estimate and is not stored here as a fact.
- HK, SG and MO look cheaper than they are, because the price level behind `cost_single_usd` does not weigh rent the way a newcomer pays it.
- `homicide_rate` in very small countries is one year of noise. One case moves PW or LI by several points.
- Supplements (single gaps filled by hand) are not refreshed by an importer.
- `free-movement.json` lists only agreements a page confirmed. A right that is missing there may still exist.
- `currency_change_5y_pct` is corrected for changes of currency.
- `equal_law_index` also covers freedom of religion and movement, not only equal treatment in court.
- `housing_level` is a national average that includes long-standing tenants and owners, so a newcomer may pay more, most of all in large cities. It is left out where there is no price level after 2021 (AR CD NP SS SZ) and where the GDP figures show that the consumer price level of 2021 or of the latest year is wrong.
- `coldest_month_c` and `hottest_month_c` are national averages over land. Large countries and mountain countries differ a lot from place to place.
- Some statistics are years old. The ranking flags any that are more than 5 years old.
- Tier C legal facts rest on excerpts, single commercial pages or unknown amounts, and many property and business rules on general knowledge where no page settled them. Check them live before relying on them.
- `citizenship_by_birth`, `children_follow` and `spouse_follows` are for someone who naturalizes the ordinary way. Conditions (age, residence, a language test) are not stored. Citizenship of Hong Kong and Macao means Chinese citizenship, not the right of abode.
- `children_follow` is through the father only in BH IR JO KI KW LB OM SA SD SO TG YE, and through the father or, in some cases, the mother in CI (widowed or unmarried), TN (widowed), SR (unmarried) and DO (father unknown, or she is the legal guardian). The stored value is the father's.
- GLOBALCIT describes the law on 1 January 2024. 23 countries were read again because their law changed or was disputed since, or is missing there.
- Outside the 38 countries the skill proposes to leave out by itself, every `no` for children, and every `no` for both a wife and a husband, was checked on the law or an official page. Inside them some rest on GLOBALCIT alone. Other values may rest on GLOBALCIT alone and be out of date or wrong.
- "General knowledge" facts were not checked against a source.
- Researched facts were read by an AI from the pages their sources name. No person checked them all.
