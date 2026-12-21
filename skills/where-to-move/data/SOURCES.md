# Sources

Every source behind the cached data, with its license and date. Facts in `countries.json` name their own source, tier and date.

| Data | Source | License | Date |
| :--- | :--- | :--- | :--- |
| Visa levels by passport (`visa-matrix.csv`) | [imorte/passport-index-data](https://github.com/imorte/passport-index-data), the maintained successor of [ilyankou/passport-index-dataset](https://github.com/ilyankou/passport-index-dataset), file `passport-index-tidy-iso2.csv`, commit `842d43c` | MIT (`LICENSE-passport-index.txt`) | 2026-02 |
| Country names, capitals and coordinates | [Wikidata](https://www.wikidata.org) (ISO 3166-1 alpha-2, capital, coordinates) | CC0 | 2026-12 |
| Corruption Perceptions Index 2025 (`cpi`) | [Transparency International](https://www.transparency.org/en/cpi/2025) | CC BY-ND 4.0 (scores cited as facts) | 2026-02 |
| Inflation, unemployment (`inflation_pct`, `unemployment_pct`) | World Bank WDI (FP.CPI.TOTL.ZG, SL.UEM.TOTL.ZS) | CC BY 4.0 | 2026-12 |
| Political stability (`political_stability_pct`) | World Bank Worldwide Governance Indicators 2025, score 0 to 100 (GOV_WGI_PV_SC) | CC BY 4.0 | 2026-12 |
| Homicide rate (`homicide_rate`) | UNODC, via [Our World in Data](https://ourworldindata.org/grapher/homicide-rate-unodc) | CC BY 4.0 | 2026-12 |
| Exchange rates (`currency_change_5y_pct`) | IMF representative rates; National Bank of Georgia official rates; UK consular rates (Morocco cross rate) | public statistics | 2026-12 |
| Tax revenue (`tax_revenue_pct_gdp`) | OECD Revenue Statistics 2026 country notes (Portugal, Netherlands); Heritage Foundation 2026 Index of Economic Freedom (others) | cited as facts | 2026-01 to 2026-12 |
| Cost of living (`cost_single_usd`) | Numbeo city pages (single person without rent plus 1 bedroom outside centre), tier C | cited as facts | 2026-12 |
| Religion shares | CIA World Factbook (public domain) and Pew Research estimates, rounded | public domain / cited | 2026-12 |
| Residence, citizenship and route rules | Official immigration pages where read, otherwise law firm notes and guides (tier B or C, named per fact) | cited as facts | 2026-02 to 2026-12 |
| Judgment facts (service indices, worship access, culture regions, job openness) | Estimates for the seed dataset, tier C, to be verified in deep dives | this repo (MIT) | 2026-12 |
| Language families, branches and scripts (`languages.json`) | General linguistic classification, compiled for this repo | this repo (MIT) | 2026-12 |
