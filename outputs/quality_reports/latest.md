# BC-LMIS data quality report

Generated 2026-12-02T19:20:39.498452+00:00.

## Geography

- blocks: 52423
- missing_dguid: 0
- duplicate_dbuid: 0
- unclassified_blocks: 0
- population: 5000879.0
- rural_population: 634976.0
- population_gap: 0.0
- rural_population_gap: 0.0
- blocks_missing_parent_id: 0
- da_fully_rural: 1366
- da_fully_urban: 5928
- da_mixed: 554
- da_unclassified: 0

## Published 2021 Census benchmark

- source: Statistics Canada, Table 98-10-0008-01
- bc_population: 5000879
- bc_population_centre_population: 4365903
- bc_rural_population: 634976

## Spatial layers

- bc_regional_district: {'records': 28, 'invalid': 0, 'empty': 0}
- census_division: {'records': 29, 'invalid': 0, 'empty': 0}
- census_subdivision: {'records': 751, 'invalid': 5, 'empty': 0}
- cma_ca: {'records': 28, 'invalid': 0, 'empty': 0}
- dissemination_area: {'records': 7848, 'invalid': 6, 'empty': 0}
- dissemination_block: {'records': 52423, 'invalid': 102, 'empty': 0}
- economic_region: {'records': 8, 'invalid': 0, 'empty': 0}
- population_centre: {'records': 108, 'invalid': 0, 'empty': 0}
- province: {'records': 1, 'invalid': 0, 'empty': 0}
- rural_area: {'records': 1, 'invalid': 0, 'empty': 0}

## Dataset extracts

| Dataset | Records | Suppressed | Missing value share | Latest reference |
|---|---:|---:|---:|---|
| bc_business_counts | 38198 | 0 | 0.0% | 2025-12-01 |
| bc_employment_assistance | 6776 | 0 |  |  |
| bc_labour_market_outlook | 153947 | 0 | 0.4% | 2035 |
| bc_population | 1657656 | 0 | 0.0% | 2046 |
| bc_regional_districts | 28 | 0 |  |  |
| business_counts | 1307089 | 0 | 0.0% | 2026-01 |
| census_income | 660726 | 241240 | 36.5% | 2021 |
| census_labour | 13776840 | 3792600 | 27.5% | 2021 |
| census_population | 53777 | 0 | 1.1% | 2021 |
| commuting | 11627733 | 0 | 0.0% | 2021 |
| digital_road_atlas | 3 | 0 |  |  |
| employment_insurance | 175467 | 0 | 0.0% | 2026-09 |
| job_vacancy_wage_survey | 300960 | 103314 | 68.3% | 2026-04 |
| labour_force_survey | 55650 | 0 | 0.0% | 2026-10 |
| lmia_negative | 5700 | 0 |  |  |
| lmia_positive | 71466 | 0 |  |  |
| local_area_profiles | 129125 | 1303 | 57.3% |  |
| remoteness | 1474 | 0 | 0.2% | 2016 |
| small_area_labour_force | 58464 | 12 | 2.4% | 2026-08 |

## LMIA subdivision match rate

91.0%

## Unresolved issues

- census_subdivision has 5 invalid geometries.
- dissemination_area has 6 invalid geometries.
- dissemination_block has 102 invalid geometries.
