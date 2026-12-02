"""Analysis-ready DuckDB tables.

Each fact keeps the geography and time grain of its source. Regional figures
are not copied onto dissemination blocks.
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pandas as pd

from bc_lmis.config import data_dir, project_root, sources

LOGGER = logging.getLogger("bc_lmis.gold")

CANONICAL = [
    "source_id",
    "observation_class",
    "ref_date",
    "dguid",
    "geo_name",
    "geo_level",
    "measure_name",
    "value",
    "unit",
    "suppressed",
    "observation_flag",
    "noc_code",
    "noc_title",
    "noc_version",
    "naics_code",
    "naics_title",
    "match_quality",
    "matched_uid",
    "matched_geo_level",
    "analytical_geo_category",
    "statcan_rural",
]


def _silver(name: str) -> Path | None:
    path = data_dir("processed", "silver") / f"{name}.parquet"
    return path if path.exists() else None


def _align(frame: pd.DataFrame, source_id: str | None = None) -> pd.DataFrame:
    work = frame.copy()
    if "naics_code" not in work.columns:
        for candidate in ("naics", "naics2", "naics_6", "industry_code"):
            if candidate in work.columns:
                work["naics_code"] = work[candidate]
                break
    if "naics_title" not in work.columns:
        for candidate in ("industry", "naics_description", "industry_name"):
            if candidate in work.columns:
                work["naics_title"] = work[candidate]
                break
    if "value_scaled" in work.columns:
        work["value"] = work["value_scaled"].where(work["value_scaled"].notna(), work.get("value"))
        if "suppressed" in work.columns:
            work.loc[work["suppressed"] == True, "value"] = None  # noqa: E712
    if source_id and "source_id" not in work.columns:
        work["source_id"] = source_id
    for column in CANONICAL:
        if column not in work.columns:
            work[column] = None
    return work[CANONICAL]


def _split_jvws(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    text = frame["measure_name"].astype(str).str.lower() if "measure_name" in frame.columns else pd.Series([""] * len(frame))
    wage = text.str.contains("wage")
    return frame.loc[~wage].copy(), frame.loc[wage].copy()


def _parquet_names(paths: list[Path]) -> set[str]:
    import pyarrow.parquet as pq

    names: set[str] = set()
    for path in paths:
        names.update(pq.read_schema(path).names)
    return names


def _write_union(paths: list[Path], destination: Path, *, where: str = "TRUE") -> int:
    """Project source files onto the shared fact columns without loading them into pandas."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not paths:
        pd.DataFrame(columns=CANONICAL).to_parquet(destination, index=False)
        return 0
    names = _parquet_names(paths)

    def ref(name: str) -> str:
        return f'"{name}"' if name in names else "NULL"

    if "value_scaled" in names and "suppressed" in names:
        value_sql = "CASE WHEN suppressed THEN NULL ELSE COALESCE(value_scaled, value) END" if "value" in names else "CASE WHEN suppressed THEN NULL ELSE value_scaled END"
    elif "value" in names and "suppressed" in names:
        value_sql = "CASE WHEN suppressed THEN NULL ELSE value END"
    elif "approved_positions" in names:
        value_sql = "approved_positions"
    else:
        value_sql = ref("value")
    select = ", ".join(f"{value_sql if column == 'value' else ref(column)} AS \"{column}\"" for column in CANONICAL)
    connection = duckdb.connect()
    try:
        connection.execute(
            f"""
            COPY (
                SELECT {select}
                FROM read_parquet(?, union_by_name => true)
                WHERE {where}
            ) TO ? (FORMAT PARQUET)
            """,
            [[str(path) for path in paths], str(destination)],
        )
        count = connection.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(destination)]).fetchone()[0]
    finally:
        connection.close()
    return int(count)


def _store_frame(frame: pd.DataFrame, path: Path) -> Path | None:
    if frame is None or frame.empty:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
    return path


def build_gold() -> Path:
    database = data_dir("processed") / "bc_lmis.duckdb"
    silver = data_dir("processed", "silver")
    gold = data_dir("processed", "gold")
    parts = gold / "_parts"
    buckets: dict[str, list[Path]] = {
        "fact_population": [],
        "fact_population_projections": [],
        "fact_labour_force": [],
        "fact_employment": [],
        "fact_job_vacancies": [],
        "fact_wages": [],
        "fact_business_counts": [],
        "fact_lmia": [],
        "fact_ei_beneficiaries": [],
        "fact_occupational_outlook": [],
        "fact_local_economic_profiles": [],
        "fact_commuting": [],
        "fact_remoteness": [],
        "fact_income": [],
    }
    assignments = {
        "census_population": "fact_population",
        "labour_force_survey": "fact_labour_force",
        "small_area_labour_force": "fact_labour_force",
        "census_labour": "fact_labour_force",
        "census_income": "fact_income",
        "employment_insurance": "fact_ei_beneficiaries",
        "business_counts": "fact_business_counts",
        "commuting": "fact_commuting",
        "remoteness": "fact_remoteness",
        "bc_business_counts": "fact_business_counts",
    }
    for dataset_id, table in assignments.items():
        path = _silver(dataset_id)
        if path is not None and path.stat().st_size > 0:
            buckets[table].append(path)
    jvws = _silver("job_vacancy_wage_survey")
    if jvws is not None and "measure_name" in _parquet_names([jvws]):
        vacancies = _write_union([jvws], parts / "jvws_vacancies.parquet", where="lower(COALESCE(CAST(measure_name AS VARCHAR), '')) NOT LIKE '%wage%'")
        wages = _write_union([jvws], parts / "jvws_wages.parquet", where="lower(COALESCE(CAST(measure_name AS VARCHAR), '')) LIKE '%wage%'")
        if vacancies:
            buckets["fact_job_vacancies"].append(parts / "jvws_vacancies.parquet")
        if wages:
            buckets["fact_wages"].append(parts / "jvws_wages.parquet")
    for dataset_id, decision in (("lmia_positive", "positive"), ("lmia_negative", "negative")):
        path = _silver(dataset_id)
        if path is None:
            continue
        frame = pd.read_parquet(path)
        if frame.empty:
            continue
        aligned = _align(frame, dataset_id)
        aligned["measure_name"] = decision
        if "approved_positions" in frame.columns:
            aligned["value"] = frame["approved_positions"].to_numpy()
        stored = _store_frame(aligned, parts / f"{dataset_id}.parquet")
        if stored:
            buckets["fact_lmia"].append(stored)
    population = _silver("bc_population")
    if population is not None:
        frame = pd.read_parquet(population)
        if not frame.empty and "Type" in frame.columns:
            estimates = frame[frame["Type"].astype(str).str.lower().eq("estimate")]
            projections = frame[frame["Type"].astype(str).str.lower().eq("projection")]
            stored = _store_frame(_prepare_population(estimates), parts / "bc_population_estimates.parquet")
            if stored:
                buckets["fact_population"].append(stored)
            stored = _store_frame(_prepare_population(projections), parts / "bc_population_projections.parquet")
            if stored:
                buckets["fact_population_projections"].append(stored)
    outlook = _silver("bc_labour_market_outlook")
    if outlook is not None:
        frame = pd.read_parquet(outlook)
        if not frame.empty:
            routed: dict[str, list[pd.DataFrame]] = {"fact_occupational_outlook": [], "fact_employment": [], "fact_wages": []}
            _route_outlook(frame, routed)
            for name, group in routed.items():
                if not group:
                    continue
                stored = _store_frame(pd.concat(group, ignore_index=True), parts / f"{name}_outlook.parquet")
                if stored:
                    buckets[name].append(stored)
    profiles = _silver("local_area_profiles")
    if profiles is not None and profiles.stat().st_size > 0:
        buckets["fact_local_economic_profiles"].append(profiles)
    written = {}
    for name, sources in buckets.items():
        written[name] = _write_union(sources, gold / f"{name}.parquet")
    _write_dimensions(silver)
    _load_duckdb(database, gold, silver)
    LOGGER.info("gold rows %s", written)
    return database


def _prepare_population(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.copy()
    work["ref_date"] = work["year"].astype("Int64").astype(str) + "-01-01" if "year" in work.columns else None
    work["geo_name"] = work["Region.Name"] if "Region.Name" in work.columns else None
    work["geo_level"] = work["Region.Type"] if "Region.Type" in work.columns else None
    work["measure_name"] = work.apply(
        lambda row: f"population age {row['age']} gender {row['Gender']}" if "age" in work.columns else "population",
        axis=1,
    )
    work["dguid"] = None
    return _align(work, "bc_population")


def _route_outlook(frame: pd.DataFrame, frames: dict[str, list[pd.DataFrame]]) -> None:
    work = frame.copy()
    variable = work["variable"].astype(str).str.lower() if "variable" in work.columns else pd.Series([""] * len(work))
    work["measure_name"] = work["variable"] if "variable" in work.columns else "outlook"
    work["geo_name"] = work["geographic_area"] if "geographic_area" in work.columns else None
    work["noc_code"] = work["noc"].astype(str).str.replace(r"^#", "", regex=True) if "noc" in work.columns else None
    work["noc_title"] = work["description"] if "description" in work.columns else None
    work["ref_date"] = work["year"].astype(str) + "-01-01" if "year" in work.columns else None
    work["observation_class"] = "estimated"
    aligned = _align(work, "bc_labour_market_outlook")
    frames["fact_occupational_outlook"].append(aligned)
    if variable.str.contains("employment").any():
        frames["fact_employment"].append(aligned.loc[variable.str.contains("employment").to_numpy()].copy())
    if variable.str.contains("wage").any():
        frames["fact_wages"].append(aligned.loc[variable.str.contains("wage").to_numpy()].copy())


def _write_dimensions(silver: Path) -> None:
    folder = silver / "geography"
    dimension_path = folder / "dim_geography.parquet"
    bridge_path = folder / "block_lookup.parquet"
    gold = data_dir("processed", "gold")
    if dimension_path.exists():
        pd.read_parquet(dimension_path).to_parquet(gold / "dim_geography.parquet", index=False)
    elif not (gold / "dim_geography.parquet").exists():
        pd.DataFrame(columns=["geo_uid", "geo_level", "geo_name", "dguid", "population_2021"]).to_parquet(gold / "dim_geography.parquet", index=False)
    if bridge_path.exists():
        pd.read_parquet(bridge_path).to_parquet(gold / "bridge_geography.parquet", index=False)
    elif not (gold / "bridge_geography.parquet").exists():
        pd.DataFrame(columns=["dbuid", "dauid", "csduid", "analytical_geo_category"]).to_parquet(gold / "bridge_geography.parquet", index=False)
    catalogue = pd.DataFrame(sources()["datasets"])
    keep = [column for column in ("id", "title", "owner", "source_url", "observation_class", "public_availability") if column in catalogue.columns]
    catalogue[keep].rename(columns={"id": "source_id"}).to_parquet(data_dir("processed", "gold") / "dim_source.parquet", index=False)
    occupations = []
    for name in ("lmia_positive", "lmia_negative", "bc_labour_market_outlook"):
        path = _silver(name)
        if path is None:
            continue
        frame = pd.read_parquet(path)
        if "noc_code" in frame.columns:
            occupations.append(frame[["noc_code"] + [column for column in ("noc_title", "noc_version") if column in frame.columns]])
        elif "noc" in frame.columns:
            occupations.append(pd.DataFrame({"noc_code": frame["noc"].astype(str).str.replace(r"^#", "", regex=True), "noc_title": frame.get("description")}))
    if occupations:
        pd.concat(occupations, ignore_index=True).drop_duplicates().to_parquet(data_dir("processed", "gold") / "dim_occupation.parquet", index=False)
    else:
        pd.DataFrame(columns=["noc_code", "noc_title", "noc_version"]).to_parquet(data_dir("processed", "gold") / "dim_occupation.parquet", index=False)
    import pyarrow.parquet as pq

    industries = []
    for path in silver.glob("*.parquet"):
        schema_names = set(pq.read_schema(path).names)
        code_col = next((name for name in ("naics_code", "naics", "naics2") if name in schema_names), None)
        if code_col is None:
            continue
        title_col = next((name for name in ("naics_title", "industry", "naics_description") if name in schema_names), None)
        columns = [code_col] + ([title_col] if title_col else [])
        industry = pq.read_table(path, columns=columns).to_pandas()
        industry = industry.rename(columns={code_col: "naics_code", title_col: "naics_title"} if title_col else {code_col: "naics_code"})
        if "naics_title" not in industry.columns:
            industry["naics_title"] = None
        industries.append(industry[["naics_code", "naics_title"]])
    if industries:
        pd.concat(industries, ignore_index=True).dropna(subset=["naics_code"]).drop_duplicates().to_parquet(
            data_dir("processed", "gold") / "dim_industry.parquet", index=False
        )
    else:
        pd.DataFrame(columns=["naics_code", "naics_title"]).to_parquet(data_dir("processed", "gold") / "dim_industry.parquet", index=False)
    dates = []
    for path in silver.glob("*.parquet"):
        schema = pq.read_schema(path)
        for column in ("ref_date", "year"):
            if column in schema.names:
                values = pq.read_table(path, columns=[column]).column(column).to_pylist()
                dates.extend(str(value) for value in values if value is not None)
    unique = sorted({value[:10] for value in dates if value and value != "None"})
    pd.DataFrame({"time_key": unique}).to_parquet(data_dir("processed", "gold") / "dim_time.parquet", index=False)


def _load_duckdb(database: Path, gold: Path, silver: Path) -> None:
    temporary = database.with_suffix(".duckdb.next")
    temporary.unlink(missing_ok=True)
    connection = duckdb.connect(str(temporary))
    try:
        for path in sorted(gold.glob("*.parquet")):
            connection.execute(f'CREATE TABLE "{path.stem}" AS SELECT * FROM read_parquet(?)', [str(path)])
        for path in sorted(silver.glob("*.parquet")):
            connection.execute(f'CREATE TABLE "silver_{path.stem}" AS SELECT * FROM read_parquet(?)', [str(path)])
        geography = silver / "geography"
        if geography.exists():
            for path in sorted(geography.glob("*.parquet")):
                connection.execute(f'CREATE TABLE "silver_geo_{path.stem}" AS SELECT * FROM read_parquet(?)', [str(path)])
        connection.execute(
            """
            CREATE OR REPLACE VIEW vw_source_counts AS
            SELECT 'dim_geography' AS table_name, COUNT(*) AS records FROM dim_geography
            UNION ALL SELECT 'bridge_geography', COUNT(*) FROM bridge_geography
            UNION ALL SELECT 'fact_population', COUNT(*) FROM fact_population
            UNION ALL SELECT 'fact_labour_force', COUNT(*) FROM fact_labour_force
            UNION ALL SELECT 'fact_lmia', COUNT(*) FROM fact_lmia
            """
        )
    finally:
        connection.close()
    if database.exists():
        database.unlink()
    temporary.replace(database)
    # Remove the sidecar DuckDB creates beside the temporary file, if present.
    wal = Path(str(temporary) + ".wal")
    wal.unlink(missing_ok=True)
    LOGGER.info("duckdb %s", database)


def database_path() -> Path:
    return project_root() / "data" / "processed" / "bc_lmis.duckdb"
