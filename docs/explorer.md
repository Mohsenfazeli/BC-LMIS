# Labour-market explorer

The explorer is a local Dash application on top of the Stage 1 data hub. It does not copy a provincial or regional figure onto a smaller area, and it does not replace a missing cell with zero or with a synthetic value.

Run it with `python -m bc_lmis explore` after `python -m bc_lmis build`. The pages are Overview (`/`), Geographic Explorer (`/map`), Labour Market (`/labour`), Occupations and Industries (`/occupations`), and Temporary Foreign Worker Program (`/tfwp`).

Each chart has an information control with the source, reference period, geographic resolution, unit, observation class, and limitation. Observation classes are `directly_observed`, `estimated`, `regional_context`, and `unavailable`.

## Available indicators

| Indicator | Where it is published | Class |
|---|---|---|
| Employment, unemployment, labour force, participation, and employment rate | Labour Force Survey, British Columbia, monthly, 2021-01 through 2026-10 | Directly observed |
| Population aged 15 and over | Labour Force Survey, British Columbia | Directly observed |
| Employment and unemployment and employment rates | Small-area estimates for CMAs, CAs, and self-contained labour areas, November 2021 through August 2026 | Estimated |
| Labour-force status, participation, employment, and unemployment rates | 2021 Census, province, census division, and census subdivision | Directly observed |
| Age groups 15–24, 25–54, 55–64, and 65 and over | 2021 Census, same geographies | Directly observed |
| Highest certificate, in three groups that add to the population aged 15 and over | 2021 Census, same geographies | Directly observed |
| Job vacancies, vacancy rate, offered hourly wage, and payroll employees | Job Vacancy and Wage Survey economic-region table, province and seven regions | Directly observed |
| Job vacancies and offered wages by NOC | Job Vacancy and Wage Survey occupation table, British Columbia | Directly observed |
| Job vacancies by 2-digit NAICS sector | Job Vacancy and Wage Survey industry table, British Columbia | Directly observed |
| 2021 population and rural population share | Dissemination blocks, summed to the selected geography | Directly observed |
| Population in the six analytical categories | Dissemination blocks | Directly observed |
| Population estimates, 2021–2025 | BC Stats, province, development region, regional district, and municipality | Estimated |
| Employment Insurance income-benefit beneficiaries | Province and census division | Directly observed |
| LMIA-approved positions by year, stream, occupation, employer, and matched municipality | ESDC positive list | Directly observed |
| Negative LMIA decisions | ESDC negative list | Directly observed |
| Projected employment and job openings, and the 2024 Job Bank median wage | WorkBC Labour Market Outlook, province and WorkBC regions | Estimated |
| Business counts and location quotients by NAICS sector | BC Stats, census divisions, December 2025 | Directly observed counts |

The six analytical categories are Large CMA urban and rural, Small CMA urban and rural, and Outside CMA urban and rural. A CMA is large at a 2021 population of 250,000. Vancouver and Victoria are large. Kelowna, Abbotsford–Mission, and the other CMAs under that threshold are small. Census agglomerations, including Prince George, are outside CMAs.

The category populations sum to the published 2021 provincial total of 5,000,879. The latest Labour Force Survey month in the hub, October 2026, has employment of 2,941,300 and an unemployment rate of 6.3 percent. The April 2026 vacancy total for British Columbia is 89,810, the vacancy rate is 3.5 percent, and the average offered wage is $29.55. Those vacancy figures are the economic-region total, not a sum of industries.

## Limited indicators

- Labour Force Survey rates are provincial. The explorer will not draw them on a map or treat them as a rural rate.
- Census and small-area rates describe the whole named geography. A municipality rate is not the rate of the rural blocks inside it. The side panel says so.
- The six categories have population counts. They do not have unemployment, participation, or vacancy rates. Comparisons such as rural Victoria and urban Victoria show population only.
- Job vacancies for economic regions come from the all-industry table. North Coast and Nechako are one combined region in that table and two regions in the census. The combined region is shown in the chart. The two census regions stay blank on the vacancy map.
- Industry vacancies are published for British Columbia. Regional specialization uses BC Stats business counts by census division. A location quotient is establishments relative to the provincial mix. It is not payroll employment and not a vacancy rate. BC Stats uses Metro Vancouver where the census division is Greater Vancouver, so those names are not forced together.
- Population estimates are a different series from the 2021 Census count. The provincial estimate is stored once per year. A regional district is shaded only when its name matches the BC Stats name after removing the words “Regional District of”.
- LMIA figures are approved positions, not people hired. The map includes exact and approximate municipality matches. Ambiguous and unmatched positions are counted beside the map and are not placed. The match is the employer’s municipality, not a workplace coordinate, so there are no employer markers. The public list has no NAICS code, so approvals by industry are unavailable. Low-wage activity is the Low Wage stream on that list.
- Small-area estimates can be charted and compared by name. Self-contained labour areas have no boundary file, so they are not a map layer.
- WorkBC outlook regions (Mainland South West, Vancouver Island Coast, North Coast & Nechako, and the others) are not census economic regions. Openings for one occupation use the all-industries outlook row. The Job Bank wage on that file is a 2024 median, not the JVWS offered wage.
- Age groups differ from the census total by a few people because of random rounding. Education uses the three groups that partition the population aged 15 and over. More detailed certificates overlap and are not summed.
- Display boundaries are simplified copies. The hub’s original polygons, including invalid coastal rings, are unchanged.

## Unavailable in this stage

- COPS national occupational shortage classifications. The page shows Unavailable. There is no composite shortage index and no numerical comparison with BC evidence.
- Workplace coordinates and postal-code geocoding for LMIA employers.
- Rural and urban labour rates inside a CMA, beyond the block population split.
- Provincial population projections used as if they were small-area observations.
- Forecasting models, causal estimates, and policy scenarios.

A filter is shown only when the selected dataset supports it. Choosing a geography that does not publish the selected indicator returns the limitation text rather than a borrowed regional number.
