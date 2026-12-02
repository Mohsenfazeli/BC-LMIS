# Architecture

BC-LMIS Stage 1 is a local Python pipeline. Pandas and GeoPandas standardize tables and boundaries. DuckDB holds the analytical database. Parquet holds tabular extracts. GeoPackage and GeoParquet hold boundaries. Shapely and Pyogrio handle geometry. Requests downloads public files. YAML holds configuration.

## Layers

**Bronze.** `data/raw/<dataset>/` stores the file that the publisher issued. `data/raw/_manifest/manifest.jsonl` records the source URL, download time, reference period, file version, size, and SHA-256 checksum. A later build reuses that file unless `refresh` is used. A download that returns HTML, or an empty body, is discarded and retried.

**Silver.** `data/processed/silver/<dataset>.parquet` uses consistent flags for observed, suppressed, missing, revised, and caution values. Geographic identifiers, NOC codes, and NAICS codes are parsed where the source provides them. Each row keeps `source_id` and `observation_class`.

**Gold.** `data/processed/gold/` and `data/processed/bc_lmis.duckdb` expose dimensions and facts. A fact keeps the geography and the time period of its source. A provincial or economic-region figure is not copied onto dissemination blocks.

The database is written to `bc_lmis.duckdb.next` and replaces the previous file only after the load finishes. A failed gold build leaves the previous database in place.

Silver extracts are also loaded as `silver_<dataset>` tables, and geographic extracts as `silver_geo_<name>`, so a later application can query the standardized grain without downloading the sources again.

## Geographic foundation

Attributes come from the Statistics Canada GeoSuite service for the 2021 Census. That service exposes the same identifiers, population, dwellings, land area, and population-centre or rural-area code as the Geographic Attribute File.

Boundary polygons are requested first from the 2021 Census boundary zip files. When that host does not return a zip archive, polygons are read from the GeoSuite 2021 map service (`Geosuite2021_Jan2022`) in EPSG:4326. The boundary version is stored on the block lookup.

The block lookup connects each dissemination block to its dissemination area, census subdivision, census division, economic region, CMA or CA, and population centre or rural area. Dissemination-area profiles record the rural population share and the class `fully_rural`, `fully_urban`, `mixed`, or `unclassified`.

Census subdivision names are taken from the dissemination-area attribute `CSD_OFFNAME_CODE`. The GeoSuite child query for census subdivisions returns an error, so subdivision population and land area are summed from blocks. A sum of missing populations stays missing.

British Columbia regional districts are read from the BC Geographic Warehouse WFS. Census divisions in British Columbia correspond to regional districts, and both layers are kept because the legal boundary and the statistical boundary are maintained separately.

Self-contained labour areas appear as names on the small-area labour force table. A public polygon for those areas was not found, so none is created.

## Federal and provincial loaders

| Loader | Role |
|---|---|
| `geography` | GeoSuite attributes, rural classification, boundaries |
| `statcan_wds` | Statistics Canada Web Data Service full-table CSV |
| `lmia` | Open Government positive and negative LMIA workbooks |
| `ckan` | BC Data Catalogue CSV and Excel resources |
| `regional_districts` | BC Geographic Warehouse WFS |
| `road_inventory` | Digital Road Atlas geodatabase, stored as a layer inventory |
| `manual` | Reads files placed in `data/raw/manual/<id>/` |
| `unavailable` | Recorded in the catalogue and left empty |

Statistics Canada long tables use `VALUE` and `STATUS`. Wide census tables pair a measure with a `Symbols` column. Nested rows under a British Columbia CMA or CA heading are kept with that parent, including when the parent sits in the previous file chunk. The configured start date is `data_start` in `config/settings.yaml`. Local-area profiles use `profile_reference_start_year` because the current vintage is 2020.

## Commands

`python -m bc_lmis build` and `python -m bc_lmis refresh` run every dataset in `config/sources.yaml`, or the datasets named with `--dataset`. Sources are ordered by priority. Each source runs in its own error boundary. Status is written to `outputs/quality_reports/pipeline_status.json` after every source, then the gold database and the quality report are rebuilt.

`python -m bc_lmis validate` rewrites the quality report from the files already on disk. `python -m bc_lmis status` prints the last recorded status. `python -m bc_lmis export-excel` writes the processed tables to `outputs/excel/`. Sheets stay within Excel's row limit. Census labour is exported for the total education category, and commuting keeps the non-zero flows. The full tables stay in the DuckDB file.

## Explorer

`python -m bc_lmis explore` serves the Stage 2 application with Dash and Plotly. It opens the hub database read-only and builds `data/processed/explorer/explorer.duckdb` plus simplified GeoJSON under `data/processed/explorer/layers/`. The browser receives one geographic layer at a time. Dissemination blocks stay in the hub and are not drawn. The cache is rebuilt when its version or the hub file changes.

## What this stage does not do

It does not estimate a cell that the publisher suppressed. It does not scrape the Temporary Foreign Worker employer search site, the COPS interactive site, or any site that does not offer a bulk file. It does not build a forecasting model, a composite shortage index, or a policy simulator.
