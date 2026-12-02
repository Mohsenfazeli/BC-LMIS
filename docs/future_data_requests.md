# Future data requests

These files would change what the hub can say about rural communities and the Temporary Foreign Worker Program. None of them is replaced with a synthetic extract. Each item is also listed in `config/sources.yaml` where a public catalogue entry exists.

## Employment and Social Development Canada

1. **Workplace-level LMIA records.** The public employer list has a municipality and an occupation. It does not identify the workplace, so it cannot place an approval inside a rural dissemination block. A research file would need a workplace coordinate or a postal code that ESDC considers reliable, the NOC version, the program stream, the decision date, and the number of approved positions.
2. **Employer workforce size and cap utilization.** The public list does not show the size of the employer's workforce or how much of a cap has been used.
3. **Actual temporary foreign worker hires.** Approved positions are not hires. A hire or work-permit arrival file, linked to the same workplace, is a separate request.

## Province of British Columbia

4. **Temporary Foreign Worker employer registry extract.** The public registry is a search application at https://services.labour.gov.bc.ca/TFWRegistrationSearch/. A statistical extract would need the registered employer, the site location at the finest geography the ministry can share, the registration status, and the period covered. The hub does not scrape the search form.
5. **WorkBC job-seeker and employment-outcome data.** Public WorkBC pages and the Labour Market Outlook do not include case-level clients, services, or outcomes. A tabulation by WorkBC region and, where disclosure rules allow, by a rural flag would be the useful public form.

## Statistics Canada

6. **Rural vacancy and unemployment below the economic region.** JVWS vacancies and the monthly Labour Force Survey do not publish a rural subset of an economic region. A custom tabulation of unemployment, participation, and vacancies for the six analytical categories, or for dissemination areas outside population centres, would fill that gap. Suppression rules should travel with the table.
7. **Custom rural census tabulations.** The public census tables used here are the standard profile extracts. A custom tabulation of occupation and industry for rural blocks inside large CMAs, rural blocks inside small CMAs, and rural blocks outside CMAs would match the hub's analytical categories without forcing the hub to allocate CMA totals down to blocks.
8. **Self-contained labour area boundaries.** Table 14-10-0480-01 publishes estimates for these areas and does not publish polygons.
9. **2021 Index of Remoteness as a table.** Table 17-10-0143-01 is the 2016 index. A 2021 file with 2021 census subdivision codes would replace that contextual table.

## How to add a file when it arrives

Place a CSV or Excel file in `data/raw/manual/<dataset id>/` for COPS, BC PNP, or WorkBC service tables. For a new administrative extract, add a dataset entry to `config/sources.yaml` with the owner, URL, geographic resolution, and `observation_class`, then add a loader only for the file format the agency actually provides. Leave suppressed cells as the publisher marked them.
