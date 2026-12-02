# BC-LMIS

Stage 1 of the British Columbia Labour Market Intelligence System is a local data hub. It collects public federal and provincial labour-market files, builds a 2021 Census geographic database for British Columbia, and stores analysis-ready tables in DuckDB.

The hub covers data collection, geographic integration, storage, documentation, and validation. Dashboards, forecasting models, a shortage index, and a policy simulator are later stages.

## What you need

Python 3.11 or newer. From the repository root:

```bash
python -m pip install -e ".[dev]"
```

No cloud account or paid data service is required. Large downloads, the DuckDB file, and spatial extracts stay on disk under `data/` and are not committed.

## Run the hub

```bash
python -m bc_lmis build
python -m bc_lmis refresh
python -m bc_lmis validate
python -m bc_lmis status
python -m bc_lmis export-excel
```

`build` reuses a file that was already downloaded. `refresh` downloads again. Either command accepts `--dataset` more than once:

```bash
python -m bc_lmis refresh --dataset labour_force_survey --dataset lmia_positive
python -m bc_lmis build --dataset geography --skip-geometries
```

A source that fails is recorded and the other sources continue. The previous silver file for the failed source is left in place. `build` and `refresh` exit with status 1 when any selected source failed.

## Where the data lands

| Path | Contents |
|---|---|
| `data/raw/` | Original downloads and `data/raw/_manifest/manifest.jsonl` (source, time, period, version, SHA-256) |
| `data/processed/silver/` | Standardized extracts |
| `data/processed/gold/` | Dimension and fact tables |
| `data/processed/bc_lmis.duckdb` | Analytical database, including `silver_*` tables |
| `data/spatial/` | GeoPackage and GeoParquet boundaries |
| `outputs/quality_reports/` | Latest quality report and pipeline status |
| `outputs/excel/` | Excel workbooks from `export-excel`. `00_index.xlsx` lists them |
| `data/raw/manual/<dataset>/` | Drop folder for sources that have no bulk download |

## Geographic classification

Every 2021 dissemination block in British Columbia is classified with Statistics Canada's population-centre definition and, separately, with six analytical categories:

1. Large CMA — Urban
2. Large CMA — Rural
3. Small CMA — Urban
4. Small CMA — Rural
5. Outside CMA — Urban
6. Outside CMA — Rural

A CMA is large when its 2021 population is at least 250,000. Change `large_cma_population_threshold` in `config/settings.yaml` to use another cut-off. The analytical category is a research field. It is not a Temporary Foreign Worker Program eligibility rule. `program_geo_class` is reserved for a later program-specific classification and is left empty.

An LMIA employer is matched only to a census subdivision, and only when the municipality name is exact or a single close match. The match quality is `exact`, `approximate`, `ambiguous`, or `unmatched`. A municipality name is not used to assign a rural block.

## Suppressed values

`x`, `F`, `..`, `...`, and `n/a` stay null. A published zero stays zero. The quality report flags any suppressed row that still has a number.

## Tests

```bash
pytest
```

## Documentation

- `docs/architecture.md` — layers, commands, and failure behaviour
- `docs/data_catalogue.md` — generated from `config/sources.yaml`
- `docs/data_dictionary.md` — columns in the gold tables
- `docs/data_limitations.md` — what each figure can and cannot support
- `docs/future_data_requests.md` — files that need a government data share
