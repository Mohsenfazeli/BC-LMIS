# BC-LMIS data catalogue

This register is generated from `config/sources.yaml`. It covers datasets that are integrated automatically, datasets that need a manual file drop, and datasets that are not publicly available.

Observation classes used in the hub:

- Directly observed: a published count or rate from the source file.
- Estimated: a modelled, small-area, or projected figure.
- Regional context: a figure published for a larger geography than the community of interest.
- Unavailable: no public file, and no synthetic substitute is created.

Suppressed cells remain null. They are not stored as zero.

## British Columbia census geography and rural classification

- Identifier: `geography`
- Owner: Statistics Canada
- Source: https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/index2021-eng.cfm
- Public availability: public
- Internal government access required: False
- Geographic resolution: Dissemination block, with DA, CSD, CD, CMA/CA, population centre, economic region, and province
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: 2021 Census
- Update frequency: Five years
- Download method: Statistics Canada GeoSuite attribute service and GeoSuite 2021 boundary service. Official boundary zip files are attempted first.
- Observation class: directly_observed
- Policy applications: Rural and urban classification, geographic lookup, and joins for every other dataset.
- Limitations: The bulk Geographic Attribute File and boundary zip files on www12.statcan.gc.ca are behind a bot challenge on many networks. The hub uses the public GeoSuite services, which carry the same 2021 census identifiers, population, dwellings, land area, and population-centre or rural-area code. Analytical categories use a configurable 250,000 CMA population threshold and are not TFWP eligibility rules. Self-contained labour area polygons are not published.


## 2021 Census population and dwelling counts

- Identifier: `census_population`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810000801
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, census division, census subdivision, dissemination area, CMA/CA, and population centre
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: 2021
- Update frequency: Five years
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Population base, rural benchmark, and geographic denominators.
- Limitations: These are the machine-readable census data tables that make up the population content of the Census Profile. The comprehensive Census Profile characteristic file is a separate multi-gigabyte download and is not mirrored here. Table 98-10-0008-01 is the published provincial rural benchmark (634,976 people in British Columbia).


## 2021 Census labour force and education

- Identifier: `census_labour`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810048501
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, census division, and census subdivision
- Occupational resolution: Not in the core labour-force-status table
- Industrial resolution: Not in the core labour-force-status table
- Reference periods: 2021 reference week
- Update frequency: Five years
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Local labour supply, education, and employment structure.
- Limitations: Counts are subject to census random rounding and area suppression. Suppressed symbols are retained as null. The education table is large and is filtered to British Columbia after download.


## 2021 Census income statistics

- Identifier: `census_income`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810005701
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, census division, and census subdivision
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: 2020 income year, published with the 2021 Census
- Update frequency: Five years
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Local income context alongside labour supply.
- Limitations: Income reference year is 2020, not 2021. Low-income flags follow the published census definitions.

## Labour Force Survey

- Identifier: `labour_force_survey`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701
- Public availability: public
- Internal government access required: False
- Geographic resolution: Canada and provinces
- Occupational resolution: none in table 14-10-0287-01
- Industrial resolution: none in table 14-10-0287-01
- Reference periods: Monthly from the configured start date (series begins 1976)
- Update frequency: Monthly
- Download method: Web Data Service full-table CSV for table 14-10-0287-01
- Observation class: directly_observed
- Policy applications: Provincial employment, unemployment, and participation monitoring.
- Limitations: Public monthly characteristics are provincial. Sub-provincial estimates are in the small-area table, not in this extract. Values carry the published scalar and status flags.


## Small area labour force estimates

- Identifier: `small_area_labour_force`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410048001
- Public availability: public
- Internal government access required: False
- Geographic resolution: Census metropolitan areas, census agglomerations, and self-contained labour areas
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: Monthly from November 2021
- Update frequency: Monthly
- Download method: Web Data Service full-table CSV for table 14-10-0480-01
- Observation class: estimated
- Policy applications: Smaller labour-market monitoring, including areas outside the monthly LFS geography.
- Limitations: These are model-based small-area estimates, not direct LFS tabulations. The published series starts in November 2021, so earlier 2021 months do not exist. Self-contained labour areas have no public boundary file.


## Job Vacancy and Wage Survey

- Identifier: `job_vacancy_wage_survey`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410044101
- Public availability: public
- Internal government access required: False
- Geographic resolution: Economic region for table 14-10-0441-01; province or Canada for occupation and industry tables
- Occupational resolution: NOC unit group in table 14-10-0444-01
- Industrial resolution: NAICS subsector in table 14-10-0442-01
- Reference periods: Quarterly from 2015; hub keeps the configured start date forward
- Update frequency: Quarterly
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Vacancy pressure, offered wages, and occupational demand at the economic-region or provincial scale.
- Limitations: Vacancy counts are not available for dissemination areas or for a rural subset of an economic region. Suppressed cells stay null. The occupation table is not an economic-region table. Table 14-10-0442-01 is included because industry vacancies are part of the same survey family as the two requested tables.


## Canadian Business Counts

- Identifier: `business_counts`
- Owner: Statistics Canada
- Source: https://www.statcan.gc.ca/en/survey/business/1105
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, and census subdivision or CMA where a location table exists
- Occupational resolution: none
- Industrial resolution: NAICS
- Reference periods: Semiannual June and December snapshots from 2021
- Update frequency: Semiannual
- Download method: Web Data Service full-table CSV. Each release is a separate product id.
- Observation class: directly_observed
- Policy applications: Local business structure and employer-size context.
- Limitations: Each release is a static table rather than one time series. Location counts and establishment counts are different concepts. Small cells are suppressed.


## Employment Insurance beneficiaries

- Identifier: `employment_insurance`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410032301
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, economic region, and census division
- Occupational resolution: none in the geographic beneficiary tables
- Industrial resolution: none
- Reference periods: Monthly
- Update frequency: Monthly
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Income-support pressure by region.
- Limitations: Beneficiaries are not unemployed persons and are not a rural vacancy measure. Seasonal adjustment differs by table.

## Positive LMIA employer list

- Identifier: `lmia_positive`
- Owner: Employment and Social Development Canada
- Source: https://open.canada.ca/data/en/dataset/90fed587-1364-4f33-a9ee-208181dc0b97
- Public availability: public
- Internal government access required: False
- Geographic resolution: Employer municipality and province, as published
- Occupational resolution: NOC code embedded in the occupation field. The vintage changes across quarters.
- Industrial resolution: none
- Reference periods: Quarterly from 2021
- Update frequency: Quarterly
- Download method: Open Government CKAN resource download of the English workbook
- Observation class: directly_observed
- Policy applications: Approved TFWP positions by occupation, stream, and municipality.
- Limitations: The public list is an employer-quarter extract, not a workplace census. A municipality name is matched only to a census subdivision, and only when the name is unique or a close unique match. It is not used to assign a dissemination block or a rural analytical category. Postal codes in the address are not geocoded. NOC vintage is 2011 in early 2021 files and changes in later files. Positions are approved positions, not confirmed hires.


## Negative LMIA employer list

- Identifier: `lmia_negative`
- Owner: Employment and Social Development Canada
- Source: https://open.canada.ca/data/en/dataset/f82f66f2-a22b-4511-bccf-e1d74db39ae5
- Public availability: public
- Internal government access required: False
- Geographic resolution: Employer municipality and province, as published
- Occupational resolution: NOC code embedded in the occupation field
- Industrial resolution: none
- Reference periods: Quarterly from 2021
- Update frequency: Quarterly
- Download method: Open Government CKAN resource download of the English workbook
- Observation class: directly_observed
- Policy applications: Negative LMIA activity by occupation and municipality.
- Limitations: Same geographic limits as the positive list. A negative decision is not a count of unfilled local vacancies.

## Census commuting flows

- Identifier: `commuting`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810045901
- Public availability: public
- Internal government access required: False
- Geographic resolution: Census subdivision of residence and census subdivision of work
- Occupational resolution: none in table 98-10-0459-01
- Industrial resolution: none
- Reference periods: 2021 Census
- Update frequency: Five years
- Download method: Web Data Service full-table CSV
- Observation class: directly_observed
- Policy applications: Residence-to-workplace linkage for later accessibility analysis.
- Limitations: Flows below the census publication threshold are suppressed and stay null. The national file is filtered to British Columbia endpoints after download.

## Index of Remoteness

- Identifier: `remoteness`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710014301
- Public availability: public
- Internal government access required: False
- Geographic resolution: Census subdivision for the 2016 index
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: 2016
- Update frequency: Periodic
- Download method: Web Data Service full-table CSV for table 17-10-0143-01
- Observation class: estimated
- Policy applications: Community accessibility context.
- Limitations: The automated public table is the 2016 index. A 2021 update has been published as a research article, but it is not a WDS time series. The 2016 index is retained as context and is not relabelled as 2021. Census subdivision boundaries changed between 2016 and 2021, so joins are approximate where codes were retired.


## BC Stats local area economic profiles

- Identifier: `local_area_profiles`
- Owner: BC Stats
- Source: https://catalogue.data.gov.bc.ca/dataset/local-area-economic-profiles-dataset
- Public availability: public
- Internal government access required: False
- Geographic resolution: BC Stats economic development areas, with a CSD concordance
- Occupational resolution: none
- Industrial resolution: BC Stats sector aggregations and industry concordances
- Reference periods: Profile vintages 2010, 2015, and 2020. The hub keeps 2020 and later.
- Update frequency: Periodic
- Download method: BC Data Catalogue CSV resources
- Observation class: estimated
- Policy applications: Local industrial structure and economic dependency for rural communities.
- Limitations: Several indicators are modelled from census and business-register inputs. The letter F is a suppression flag and is stored as null, not zero. The latest catalogue vintage uses a 2020 reference year. Older 2010 and 2015 rows are left in the raw file and excluded from the silver extract.


## BC sub-provincial population estimates and projections

- Identifier: `bc_population`
- Owner: BC Stats
- Source: https://catalogue.data.gov.bc.ca/dataset/bc-sub-provincial-population-estimates-and-projections
- Public availability: public
- Internal government access required: False
- Geographic resolution: Province, regional district, municipality, and several service geographies
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: Annual estimates and projections. The hub keeps 2021 and later.
- Update frequency: Annual
- Download method: BC Data Catalogue CSV resources
- Observation class: estimated
- Policy applications: Population change and the demographic base for labour supply.
- Limitations: Estimates and projections are produced by BC Stats. They are not census counts. The Type column separates Estimate from Projection. Age rows and the total row are both retained. A total is not the sum of a suppressed age.


## WorkBC Labour Market Outlook

- Identifier: `bc_labour_market_outlook`
- Owner: WorkBC / BC Stats
- Source: https://catalogue.data.gov.bc.ca/dataset/labour-market-outlook
- Public availability: public
- Internal government access required: False
- Geographic resolution: British Columbia and WorkBC regions
- Occupational resolution: NOC
- Industrial resolution: WorkBC industry groups, with a NAICS mapping file
- Reference periods: 10-year outlook, 2025 edition in the current catalogue files
- Update frequency: Periodic
- Download method: BC Data Catalogue Excel resources. The tidy data sheet is used when present.
- Observation class: estimated
- Policy applications: Regional and occupational employment projections.
- Limitations: Figures are projections, not observed employment. Region names follow the WorkBC geography, which is coarser than a census subdivision.

## BC business location counts

- Identifier: `bc_business_counts`
- Owner: BC Stats
- Source: https://catalogue.data.gov.bc.ca/dataset/number-of-businesses
- Public availability: public
- Internal government access required: False
- Geographic resolution: Regional district, development region, CMA/CA, and census subdivision
- Occupational resolution: none
- Industrial resolution: NAICS
- Reference periods: Annual location counts. The hub keeps dates from 2021.
- Update frequency: Annual
- Download method: BC Data Catalogue CSV. The machine-readable DATE table embedded in each file is used.
- Observation class: directly_observed
- Policy applications: Local business counts by industry and employment size.
- Limitations: BC Stats notes that these counts differ slightly from the Statistics Canada Canadian Business Counts release. A dash is a missing value, not zero. The presentation grids earlier in the workbook are not the analytical table.


## BC Employment and Assistance caseload

- Identifier: `bc_employment_assistance`
- Owner: Province of British Columbia
- Source: https://catalogue.data.gov.bc.ca/dataset/bc-employment-and-assistance-program
- Public availability: public
- Internal government access required: False
- Geographic resolution: As published in the caseload file, generally provincial and service regions
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: Monthly caseload history in the current file
- Update frequency: Monthly
- Download method: BC Data Catalogue CSV
- Observation class: directly_observed
- Policy applications: Supplementary socioeconomic context. Not a labour-force estimate.
- Limitations: Caseloads are administrative counts of assistance, not unemployment.

## BC regional district boundaries

- Identifier: `bc_regional_districts`
- Owner: Province of British Columbia
- Source: https://catalogue.data.gov.bc.ca/dataset/d1aff64e-dbfe-45a6-af97-582b7f6418b9
- Public availability: public
- Internal government access required: False
- Geographic resolution: Regional district
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: Current legal administrative boundaries
- Update frequency: As updated by the province
- Download method: BC Geographic Warehouse WFS GeoJSON
- Observation class: directly_observed
- Policy applications: Provincial administrative geography. Census divisions are the statistical counterparts.
- Limitations: In British Columbia, 2021 census divisions correspond to regional districts, but the legal boundary and the census boundary are maintained separately. Both are stored. The census division is the join key for statistical tables.


## Digital Road Atlas

- Identifier: `digital_road_atlas`
- Owner: Province of British Columbia
- Source: https://catalogue.data.gov.bc.ca/dataset/digital-road-atlas-dra-master-partially-attributed-roads
- Public availability: public
- Internal government access required: False
- Geographic resolution: Road segment
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: Current public geodatabase
- Update frequency: Periodic
- Download method: Direct geodatabase download from the BC object store
- Observation class: directly_observed
- Policy applications: Future commuting and accessibility analysis.
- Limitations: The hub stores the original geodatabase and a layer inventory. Road segments are not loaded into the analytical fact tables in Stage 1 because the atlas is a network input for a later accessibility model, not a labour statistic.


## Canadian Occupational Projection System

- Identifier: `cops`
- Owner: Employment and Social Development Canada
- Source: https://occupations.esdc.gc.ca/
- Public availability: partial
- Internal government access required: False
- Geographic resolution: National, with limited provincial products
- Occupational resolution: NOC
- Industrial resolution: Limited
- Reference periods: Periodic projection rounds
- Update frequency: Periodic
- Download method: Manual. The COPS site is an interactive application without a stable bulk file.
- Observation class: estimated
- Policy applications: National occupational shortage context for later comparison with BC projections.
- Limitations: No automated file is available. The hub does not create substitute projections.

## BC Provincial Nominee Program statistical reports

- Identifier: `bc_pnp`
- Owner: Province of British Columbia
- Source: https://www.welcomebc.ca/immigrate-to-b-c/about-the-bc-provincial-nominee-program
- Public availability: partial
- Internal government access required: False
- Geographic resolution: Province and, in some reports, region
- Occupational resolution: Varies by report
- Industrial resolution: Varies by report
- Reference periods: Annual statistical reports
- Update frequency: Annual
- Download method: Manual. Reports are published as PDF or HTML rather than a catalogue CSV.
- Observation class: directly_observed
- Policy applications: Regional and occupational immigration context.
- Limitations: Public reports are not a microdata file. Nominee counts are not TFWP counts.

## BC Temporary Foreign Worker employer registry

- Identifier: `bc_tfw_registry`
- Owner: Province of British Columbia
- Source: https://services.labour.gov.bc.ca/TFWRegistrationSearch/
- Public availability: not_bulk
- Internal government access required: True
- Geographic resolution: Employer search result, not a published extract
- Occupational resolution: Unknown until a data share is in place
- Industrial resolution: Unknown until a data share is in place
- Reference periods: Current registry
- Update frequency: Continuous
- Download method: Not automated. The registry is a search application, and the hub does not scrape it.
- Observation class: unavailable
- Policy applications: Employer registration coverage for TFWP analysis.
- Limitations: No public bulk file was found. Searching the website one employer at a time is not a statistical extract and is not implemented. Internal access would be required for a complete registry.


## WorkBC employment-service outcome reports

- Identifier: `workbc_service_reports`
- Owner: WorkBC
- Source: https://www.workbc.ca/
- Public availability: partial
- Internal government access required: True
- Geographic resolution: Program region where a public report exists
- Occupational resolution: Usually none
- Industrial resolution: Usually none
- Reference periods: Program year
- Update frequency: Annual
- Download method: Manual. Public narrative reports are not a case-level file.
- Observation class: unavailable
- Policy applications: Employment-service performance. Not a substitute for unemployment.
- Limitations: Case-level job-seeker and outcome data require an internal data share.

## Self-contained labour area boundaries

- Identifier: `sla_boundaries`
- Owner: Statistics Canada
- Source: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410048001
- Public availability: names_only
- Internal government access required: True
- Geographic resolution: Self-contained labour area names in table 14-10-0480-01
- Occupational resolution: none
- Industrial resolution: none
- Reference periods: 2021 geography used by the small-area estimates
- Update frequency: Occasional
- Download method: Not available. Labour-area statistics are ingested. Polygons are not published.
- Observation class: unavailable
- Policy applications: Mapping small-area estimates.
- Limitations: Names and estimates are stored. No polygon is invented for an area that has no boundary file.

## Workplace-level LMIA microdata

- Identifier: `esdc_workplace_lmia`
- Owner: Employment and Social Development Canada
- Source: https://www.canada.ca/en/employment-social-development/services/foreign-workers.html
- Public availability: not_public
- Internal government access required: True
- Geographic resolution: Workplace
- Occupational resolution: NOC
- Industrial resolution: NAICS, if collected on the application
- Reference periods: Application and decision dates
- Update frequency: Continuous
- Download method: Not public
- Observation class: unavailable
- Policy applications: Exact rural TFWP demand, cap utilization, and hires.
- Limitations: The public employer list cannot answer workplace-level rural questions. No synthetic workplace file is created.
