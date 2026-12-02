# Data limitations

This note separates figures the hub stores from questions those figures cannot answer. Suppressed and unavailable values are empty. They are not zeros, and they are not filled with a model.

## Directly observed

These files report a published count or rate:

- 2021 Census population, dwelling, labour, education, income, and commuting tables.
- The dissemination-block population used for the rural classification.
- Labour Force Survey table 14-10-0287-01, at province level.
- Job Vacancy and Wage Survey tables 14-10-0441-01, 14-10-0442-01, and 14-10-0444-01.
- Canadian Business Counts location and establishment releases.
- Employment Insurance beneficiary tables.
- Positive and negative LMIA employer lists. The number is approved positions or a negative decision, not a confirmed hire.
- BC Stats business location counts. BC Stats states that these differ slightly from the Statistics Canada business counts.
- BC Employment and Assistance caseloads.

Census counts are subject to random rounding and area suppression. A suppressed census cell is null.

## Regional context

A figure for a province, economic region, CMA, or WorkBC region describes that whole geography. It does not describe each rural block inside it.

- Monthly Labour Force Survey characteristics in this hub are provincial.
- JVWS vacancy counts by economic region are not split into rural and urban blocks.
- Employment Insurance beneficiaries are not unemployed persons and are not rural vacancies.
- LMIA municipality names locate an employer at census-subdivision level when the name matches. They do not locate a workplace inside a rural dissemination block. Postal codes on the public list are not geocoded.

## Estimated

- Small-area labour force estimates, table 14-10-0480-01, are model-based. The published series starts in November 2021.
- The Index of Remoteness in table 17-10-0143-01 is the 2016 index. A 2021 research update is not a Web Data Service table, so it is not relabelled as 2021. Subdivision codes changed between 2016 and 2021. This one dataset is allowed to start in 2016.
- BC Stats local-area profiles mix census inputs and modelled indicators. The letter F is suppression. The hub keeps the 2020 vintage, which is the current profile aligned to 2021 geography, and drops 2010 and 2015.
- BC Stats population estimates and projections are not census counts. The `Type` column separates them into `fact_population` and `fact_population_projections`.
- The WorkBC Labour Market Outlook is a projection. Employment and wage rows from that outlook are also copied into `fact_employment` and `fact_wages` and remain marked `estimated`.

## Unavailable

No rows are created for:

- Workplace-level LMIA microdata, employer workforce size, cap utilization, and actual temporary foreign worker hires.
- A bulk extract of the BC Temporary Foreign Worker employer registry. The public site is a search form and is not scraped.
- WorkBC job-seeker and employment-outcome microdata.
- Self-contained labour area polygons. Names travel with the small-area estimates.
- A machine-readable 2021 Index of Remoteness file.
- COPS bulk extracts and BC PNP statistical tables, until a file is placed in the manual folder.

## Geographic limits

The official boundary zip files on www12.statcan.gc.ca return HTTP 403 from this environment. The hub records that failure and uses the GeoSuite 2021 services, which carry the 2021 identifiers and a generalized boundary. `boundary_version` on the block lookup names the service that was used. A small number of coastal rings fail a strict geometry-validity test. They are kept and listed in the quality report.

The Index of Remoteness extract uses 2016 as its start date because table 17-10-0143-01 has no 2021 rows. Other datasets keep the hub start date of 2021-01-01.

The six analytical categories use a 250,000 CMA population threshold. Victoria and Vancouver are large CMAs on the 2021 counts. Kelowna is a small CMA. Prince George is a tracted census agglomeration and is outside a CMA. Changing the threshold changes the analytical category only. It does not change `statcan_rural`.

Rural population from the blocks is checked against Table 98-10-0008-01: British Columbia 5,000,879 people, of whom 634,976 are outside population centres. A gap larger than one person is written into the quality report.

## Manual files

COPS, BC PNP statistical tables, and any public WorkBC service table that is issued as a spreadsheet can be dropped in `data/raw/manual/<dataset id>/`. The next build reads CSV and Excel files in that folder. Instructions are written to `README.md` in the folder on the first run.
