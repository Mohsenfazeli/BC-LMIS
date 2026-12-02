# Excel output

These workbooks are produced by `python -m bc_lmis export-excel` after `python -m bc_lmis build`.

Start with `00_index.xlsx`. It lists every workbook, the six analytical geography categories, and the dissemination-area rural classes.

Suppressed values are blank. A published zero stays zero.

| Workbook | Sheet | Rows | Contents |
|---|---|---:|---|
| `geography.xlsx` | block_lookup | 52,423 | 2021 Census geography for British Columbia, including the block rural classification. |
| `geography.xlsx` | places | 8,778 | 2021 Census geography for British Columbia, including the block rural classification. |
| `geography.xlsx` | dissemination_areas | 7,848 | 2021 Census geography for British Columbia, including the block rural classification. |
| `population.xlsx` | population | 372,557 | Census population characteristics and BC population estimates. |
| `population_projections_2026_2035.xlsx` | projections | 637,560 | BC population projections for 2026 to 2035. Age and gender are in measure_name. |
| `population_projections_2036_2046.xlsx` | projections | 701,316 | BC population projections for 2036 to 2046. Age and gender are in measure_name. |
| `labour_force_survey.xlsx` | labour_force | 55,650 | Labour Force Survey estimates for British Columbia. |
| `small_area_labour_force.xlsx` | labour_force | 58,464 | Small area labour force estimates (table 14-10-0480). |
| `census_labour_totals.xlsx` | totals | 18,744 | 2021 Census labour for the total age group, total gender, and total education. The full cross-tab is in the DuckDB database. |
| `census_labour_by_age_gender.xlsx` | by_age_and_gender | 843,480 | 2021 Census labour by age and gender, for the total education category. |
| `commuting.xlsx` | observed_flows | 9,913 | 2021 Census commuting flows with a non-zero number of commuters. Zero flows are omitted. |
| `business_counts_bc.xlsx` | business_counts | 38,198 | BC Stats business counts by region, NAICS, and employment size. |
| `job_vacancies_and_wages.xlsx` | vacancies_and_wages | 300,960 | Job Vacancy and Wage Survey for British Columbia, with occupation and industry. |
| `employment_insurance.xlsx` | beneficiaries | 175,467 | Employment Insurance beneficiaries. |
| `income_part1.xlsx` | income | 350,000 | 2021 Census household and individual income. |
| `income_part2.xlsx` | income | 310,726 | 2021 Census household and individual income. |
| `lmia.xlsx` | lmia | 77,166 | Positive and negative LMIA decisions matched to a census subdivision. The match is the municipality only. It is not a rural-block assignment. |
| `occupational_outlook.xlsx` | outlook | 153,947 | BC Labour Market Outlook occupations, industries, and wages. |
| `local_area_profiles.xlsx` | profiles | 129,125 | BC Stats local area economic profiles. |
| `employment_assistance.xlsx` | caseloads | 6,776 | BC employment and assistance caseloads. |
| `remoteness.xlsx` | remoteness | 1,474 | 2016 Index of Remoteness for British Columbia. This index is not published on the 2021 geography. |
| `dimensions.xlsx` | occupation | 922 | Occupation, time, and source dimensions. |
| `dimensions.xlsx` | time | 102 | Occupation, time, and source dimensions. |
| `dimensions.xlsx` | source | 26 | Occupation, time, and source dimensions. |
| `business_counts_federal_2021.xlsx` | business_counts | 102,343 | Canadian business counts for British Columbia in 2021, by location, NAICS, and employment size. |
| `business_counts_federal_2022.xlsx` | business_counts | 204,312 | Canadian business counts for British Columbia in 2022, by location, NAICS, and employment size. |
| `business_counts_federal_2023.xlsx` | business_counts | 285,031 | Canadian business counts for British Columbia in 2023, by location, NAICS, and employment size. |
| `business_counts_federal_2024.xlsx` | business_counts | 286,237 | Canadian business counts for British Columbia in 2024, by location, NAICS, and employment size. |
| `business_counts_federal_2025.xlsx` | business_counts | 286,344 | Canadian business counts for British Columbia in 2025, by location, NAICS, and employment size. |
| `business_counts_federal_2026.xlsx` | business_counts | 142,822 | Canadian business counts for British Columbia in 2026, by location, NAICS, and employment size. |

Tables with more than 1,048,576 rows are split so each sheet stays inside Excel's limit. Census labour is the total-education extract, because the full age, gender, and education cross-tab is larger than one sheet and the gold fact does not keep those dimensions. The full tables remain in `data/processed/bc_lmis.duckdb`.
