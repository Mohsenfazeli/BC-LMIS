# Data directory

The pipeline creates these folders. Their contents are gitignored because they are large, regenerable, or may include a file you drop in by hand.

| Folder | Role |
|---|---|
| `raw/` | Original downloads. Do not edit these files. |
| `raw/_manifest/manifest.jsonl` | Checksum and download record for every attempt |
| `raw/manual/<dataset>/` | Optional files for sources that have no bulk URL |
| `staging/` | Reserved for intermediate files |
| `processed/silver/` | Standardized extracts |
| `processed/gold/` | Analysis-ready tables |
| `processed/bc_lmis.duckdb` | DuckDB database |
| `spatial/` | GeoPackage and GeoParquet boundaries |

Rebuild with `python -m bc_lmis build` from the repository root.
