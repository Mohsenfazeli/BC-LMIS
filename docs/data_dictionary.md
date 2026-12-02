# Data dictionary

Gold tables live in `data/processed/gold/` and in `data/processed/bc_lmis.duckdb`. Silver tables in the same database use the prefix `silver_`. Geographic attribute tables use the prefix `silver_geo_`.

## Observation class

| Class | Meaning |
|---|---|
| `directly_observed` | A count or rate published in the source file |
| `estimated` | A modelled, small-area, or projected figure |
| `regional_context` | A figure for a geography larger than the community being described |
| `unavailable` | No public file. No row is created |

`observation_flag` is `observed`, `suppressed`, `missing`, `revised`, or `caution`. `suppressed` is true when the publisher withheld the cell. `value` is null in that case.

## Shared fact columns

| Column | Meaning |
|---|---|
| `source_id` | Dataset identifier in `config/sources.yaml` |
| `observation_class` | One of the classes above |
| `ref_date` | Reference date or period, as published |
| `dguid` | Statistics Canada dissemination geography unique identifier, when the source has one |
| `geo_name` | Geography label from the source |
| `geo_level` | Geography type when the hub assigned one |
| `measure_name` | Statistic name |
| `value` | Number in published units, after the scalar factor is applied for Statistics Canada tables |
| `unit` | Unit of measure |
| `suppressed` | True when the source suppressed the cell |
| `observation_flag` | Quality flag |
| `noc_code`, `noc_title`, `noc_version` | Occupation, when the source provides one |
| `naics_code`, `naics_title` | Industry, when the source provides one |
| `match_quality` | `exact`, `approximate`, `ambiguous`, or `unmatched` |
| `matched_uid` | Census subdivision identifier for a successful name match |
| `matched_geo_level` | `csd` for a successful municipality match |
| `analytical_geo_category` | Six-way research category. Empty on LMIA rows |
| `statcan_rural` | Statistics Canada rural flag. Empty on LMIA rows |

## Dimension tables

`dim_geography` has one row per province, economic region, census division, CMA, CA, population centre, rural area, dissemination area, census subdivision, and dissemination block. Population and land area for a census subdivision are the sum of its blocks. `cma_size` is `large` or `small` using the configured population threshold.

`bridge_geography` is the dissemination-block lookup. Important columns:

| Column | Meaning |
|---|---|
| `dbuid` | Dissemination block identifier |
| `dauid`, `csduid`, `cduid`, `eruid` | Parent identifiers |
| `cma_code`, `ca_code` | CMA or CA code when the block is inside one |
| `popctr_ra_code` | Population centre or rural area code |
| `settlement` | `urban`, `rural`, or empty when the code is unknown |
| `statcan_rural` | True outside a population centre, false inside one |
| `statcan_rural_definition` | `outside_population_centre` or `population_centre` |
| `analytical_geo_category` | One of the six research categories, or empty |
| `program_geo_class` | Reserved. Always empty in Stage 1 |
| `population_2021`, `total_private_dwellings_2021`, `occupied_private_dwellings_2021` | 2021 Census counts |
| `land_area_km2`, `population_density` | Land area and persons per square kilometre. Density is empty when land area is missing or zero |
| `boundary_version`, `census_vintage` | Boundary source and census year |

`silver_geo_da_rural_profile` adds, for each dissemination area, `rural_population`, `urban_population`, `rural_population_share`, `area_class`, and block counts. The share excludes blocks whose population is missing. A block population of zero stays in the share.

`dim_occupation` lists NOC codes found on LMIA files and the Labour Market Outlook. Versions are not crosswalked.

`dim_industry` lists NAICS codes found on the standardized extracts.

`dim_time` lists distinct reference dates and years present in silver extracts.

`dim_source` is the catalogue of dataset owners, URLs, observation classes, and public availability.

## Fact tables

| Table | Sources | Grain |
|---|---|---|
| `fact_population` | 2021 Census population tables, and BC Stats population estimates | The geography of each source |
| `fact_population_projections` | BC Stats rows whose type is Projection | BC Stats region and year |
| `fact_labour_force` | Labour Force Survey 14-10-0287-01, small-area estimates 14-10-0480-01, and 2021 Census labour and education tables | As published. Small-area rows are estimates |
| `fact_employment` | Labour Market Outlook rows whose variable mentions employment | WorkBC region and year. These rows are projections |
| `fact_job_vacancies` | Job Vacancy and Wage Survey rows that are not wage measures | Economic region, or province for occupation and industry tables |
| `fact_wages` | JVWS wage measures and Labour Market Outlook wage rows | As published |
| `fact_business_counts` | Canadian Business Counts releases and BC Stats business location counts | As published |
| `fact_lmia` | Positive and negative LMIA employer lists | Employer, quarter, occupation, and municipality |
| `fact_ei_beneficiaries` | Employment Insurance tables 14-10-0011-01, 14-10-0323-01, and 14-10-0344-01 | Province, economic region, or census division |
| `fact_occupational_outlook` | WorkBC Labour Market Outlook | Region, occupation or industry, and year |
| `fact_local_economic_profiles` | BC Stats local area profiles | Economic development area and reference year |
| `fact_income` | 2021 Census income tables | Census geography. The income reference year is 2020 |
| `fact_commuting` | Census commuting flows 98-10-0459-01 | Census subdivision of residence and of work |
| `fact_remoteness` | Index of Remoteness 17-10-0143-01 | 2016 census subdivision |

`fact_lmia.value` is the published approved-position count for a positive decision, or the position count on the negative file. It is not a count of confirmed hires.

BC Employment and Assistance caseloads stay in `silver_bc_employment_assistance`. They are administrative counts, not a labour-force fact.

The Digital Road Atlas stays in `data/raw/digital_road_atlas/` with a layer inventory in `silver_digital_road_atlas`. Road segments are not facts.

## Spatial files

`data/spatial/<layer>.gpkg` and `.parquet` hold province, census division, census subdivision, economic region, CMA and CA, population centre, rural area, dissemination area, and dissemination block boundaries. `bc_regional_district.gpkg` is the legal regional-district layer.

`geometry_valid` and `geometry_empty` are recorded for the quality report.
