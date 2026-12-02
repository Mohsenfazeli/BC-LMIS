"""Build the small tables and map layers the explorer serves.

The hub database stays untouched. Suppressed values are written as null.
Display geometries are simplified copies. The hub's original rings are not edited.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import duckdb
import geopandas as gpd
import pandas as pd
from shapely import set_precision

from bc_lmis.config import data_dir
from bc_lmis.explorer.names import CATEGORY_LABELS, clean_name, clean_region, parse_salfe
from bc_lmis.transformations.gold import database_path

log = logging.getLogger("bc_lmis.explorer")

CACHE_VERSION = "4"
EDUCATION_PARTITION = (
    "No certificate, diploma or degree",
    "High (secondary) school diploma or equivalency certificate",
    "Postsecondary certificate, diploma or degree",
)
AGE_GROUPS = ("15 to 24 years", "25 to 54 years", "55 to 64 years", "65 years and over")
CENSUS_MEASURES = {
    "Total - Labour force status[1]": "population_15",
    "In the labour force[2]": "labour_force",
    "Employed[3]": "employed",
    "Unemployed[4]": "unemployed",
    "Not in the labour force[5]": "not_in_labour_force",
    "Participation rate[6]": "participation_rate",
    "Employment rate[7]": "employment_rate",
    "Unemployment rate[8]": "unemployment_rate",
}
LFS_MEASURES = {
    "Population | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "population_15",
    "Labour force | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "labour_force",
    "Employment | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "employment",
    "Unemployment | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "unemployment",
    "Unemployment rate | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "unemployment_rate",
    "Participation rate | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "participation_rate",
    "Employment rate | Total - Gender | 15 years and over | Estimate | Seasonally adjusted": "employment_rate",
}


def cache_dir() -> Path:
    path = data_dir("processed", "explorer")
    path.mkdir(parents=True, exist_ok=True)
    return path


def cache_database() -> Path:
    return cache_dir() / "explorer.duckdb"


def ensure_cache(force: bool = False) -> Path:
    database = cache_database()
    stamp = cache_dir() / "cache_version.txt"
    hub = database_path()
    current = f"{CACHE_VERSION}|{hub.stat().st_mtime_ns if hub.exists() else 0}"
    ready = database.exists() and stamp.exists() and stamp.read_text(encoding="utf-8") == current
    layers = cache_dir() / "layers"
    if ready and not force and (layers / "census_subdivision.geojson").exists():
        return database
    if not hub.exists():
        raise FileNotFoundError(f"No data hub database at {hub}. Run `python -m bc_lmis build` first.")
    build_cache()
    stamp.write_text(current, encoding="utf-8")
    return database


def build_cache() -> Path:
    hub = database_path()
    destination = cache_database()
    if destination.exists():
        destination.unlink()
    wal = Path(str(destination) + ".wal")
    if wal.exists():
        wal.unlink()
    connection = duckdb.connect(str(destination))
    connection.create_function("clean_name", clean_name)
    connection.create_function("clean_region", clean_region)
    connection.execute(f"ATTACH '{hub}' AS hub (READ_ONLY)")
    log.info("building explorer cache from %s", hub)
    _labour_force(connection)
    _small_area(connection)
    _census(connection)
    _vacancies(connection)
    _population(connection)
    _categories(connection)
    _lmia(connection)
    _outlook(connection)
    _ei(connection)
    _places_and_layers(connection)
    connection.close()
    log.info("explorer cache written to %s", destination)
    return destination


def _null_if_suppressed(value_sql: str = "value", flag_sql: str = "suppressed") -> str:
    return f"CASE WHEN {flag_sql} THEN NULL ELSE {value_sql} END"


def _labour_force(connection: duckdb.DuckDBPyConnection) -> None:
    pairs = ", ".join(f"('{label}', '{name}')" for label, name in LFS_MEASURES.items())
    connection.execute(
        f"""
        CREATE TABLE lfs_monthly AS
        SELECT ref_date, indicator, {_null_if_suppressed()} AS value, suppressed
        FROM (
            SELECT ref_date, map.indicator, value, suppressed
            FROM hub.fact_labour_force AS fact
            JOIN (SELECT * FROM (VALUES {pairs}) AS map(measure_name, indicator)) AS map
              ON fact.measure_name = map.measure_name
            WHERE fact.source_id = 'labour_force_survey'
        )
        """
    )


def _small_area(connection: duckdb.DuckDBPyConnection) -> None:
    frame = connection.execute(
        """
        SELECT ref_date, geo_name, measure_name, value, suppressed
        FROM hub.fact_labour_force
        WHERE source_id = 'small_area_labour_force'
          AND measure_name IN (
            'Employment | Estimate',
            'Employment rate | Estimate',
            'Unemployment rate | Estimate'
          )
        """
    ).fetchdf()
    parsed = frame["geo_name"].map(parse_salfe)
    frame["area_name"] = [item[0] for item in parsed]
    frame["area_kind"] = [item[1] for item in parsed]
    frame["indicator"] = frame["measure_name"].map(
        {
            "Employment | Estimate": "employment",
            "Employment rate | Estimate": "employment_rate",
            "Unemployment rate | Estimate": "unemployment_rate",
        }
    )
    frame["value"] = frame.apply(lambda row: None if row["suppressed"] else row["value"], axis=1)
    connection.register("salfe_frame", frame[["ref_date", "area_name", "area_kind", "indicator", "value", "suppressed"]])
    connection.execute("CREATE TABLE salfe AS SELECT * FROM salfe_frame")
    connection.unregister("salfe_frame")


def _census(connection: duckdb.DuckDBPyConnection) -> None:
    cases = " ".join(f"WHEN measure_name LIKE '%{token}' THEN '{name}'" for token, name in CENSUS_MEASURES.items())
    connection.execute(
        f"""
        CREATE TABLE census_labour AS
        SELECT
            substr(dguid, 10) AS geo_uid,
            clean_name(geo_name) AS geo_name,
            CASE
                WHEN dguid LIKE '2021A000559%' THEN 'csd'
                WHEN dguid LIKE '2021A000359%' THEN 'cd'
                WHEN dguid LIKE '2021A000259%' THEN 'pr'
            END AS geo_level,
            CASE {cases} END AS indicator,
            {_null_if_suppressed()} AS value,
            suppressed,
            dguid
        FROM hub.silver_census_labour
        WHERE statistics_3 = 'Count'
          AND lower(age_15a) LIKE 'total%'
          AND lower(gender_3) LIKE 'total%'
          AND lower(highest_certificate_diploma_or_degree_16) LIKE 'total%'
          AND (
                measure_name LIKE '%Total - Labour force status[1]'
             OR measure_name LIKE '%In the labour force[2]'
             OR measure_name LIKE '%Employed[3]'
             OR measure_name LIKE '%Unemployed[4]'
             OR measure_name LIKE '%Not in the labour force[5]'
             OR measure_name LIKE '%Participation rate[6]'
             OR measure_name LIKE '%Employment rate[7]'
             OR measure_name LIKE '%Unemployment rate[8]'
          )
        """
    )
    education = ", ".join("'" + item.replace("'", "''") + "'" for item in EDUCATION_PARTITION)
    connection.execute(
        f"""
        CREATE TABLE census_education AS
        SELECT
            substr(dguid, 10) AS geo_uid,
            clean_name(geo_name) AS geo_name,
            CASE
                WHEN dguid LIKE '2021A000559%' THEN 'csd'
                WHEN dguid LIKE '2021A000359%' THEN 'cd'
                WHEN dguid LIKE '2021A000259%' THEN 'pr'
            END AS geo_level,
            highest_certificate_diploma_or_degree_16 AS education,
            {_null_if_suppressed()} AS value,
            suppressed
        FROM hub.silver_census_labour
        WHERE statistics_3 = 'Count'
          AND lower(age_15a) LIKE 'total%'
          AND lower(gender_3) LIKE 'total%'
          AND measure_name LIKE '%Total - Labour force status[1]'
          AND highest_certificate_diploma_or_degree_16 IN ({education})
        """
    )
    ages = ", ".join(f"'{item}'" for item in AGE_GROUPS)
    connection.execute(
        f"""
        CREATE TABLE census_age AS
        SELECT
            substr(dguid, 10) AS geo_uid,
            clean_name(geo_name) AS geo_name,
            CASE
                WHEN dguid LIKE '2021A000559%' THEN 'csd'
                WHEN dguid LIKE '2021A000359%' THEN 'cd'
                WHEN dguid LIKE '2021A000259%' THEN 'pr'
            END AS geo_level,
            age_15a AS age,
            {_null_if_suppressed()} AS value,
            suppressed
        FROM hub.silver_census_labour
        WHERE statistics_3 = 'Count'
          AND lower(gender_3) LIKE 'total%'
          AND lower(highest_certificate_diploma_or_degree_16) LIKE 'total%'
          AND measure_name LIKE '%Total - Labour force status[1]'
          AND age_15a IN ({ages})
        """
    )


def _vacancies(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        f"""
        CREATE TABLE vacancies AS
        SELECT
            ref_date,
            clean_region(geo_name) AS geo_name,
            CASE statistic
                WHEN 'Job vacancies' THEN 'vacancies'
                WHEN 'Job vacancy rate' THEN 'vacancy_rate'
                WHEN 'Average offered hourly wage' THEN 'offered_wage'
                WHEN 'Payroll employees' THEN 'payroll_employees'
            END AS indicator,
            {_null_if_suppressed()} AS value,
            suppressed
        FROM hub.silver_job_vacancy_wage_survey
        WHERE product_id = '14100441'
        """
    )
    connection.execute(
        f"""
        CREATE TABLE vacancy_industry AS
        SELECT
            ref_date,
            clean_region(geo_name) AS geo_name,
            north_american_industry_classification_system_naics AS industry,
            CASE statistic
                WHEN 'Job vacancies' THEN 'vacancies'
                WHEN 'Job vacancy rate' THEN 'vacancy_rate'
                WHEN 'Average offered hourly wage' THEN 'offered_wage'
                WHEN 'Payroll employees' THEN 'payroll_employees'
            END AS indicator,
            {_null_if_suppressed()} AS value,
            suppressed
        FROM hub.silver_job_vacancy_wage_survey
        WHERE product_id = '14100442'
          AND regexp_matches(
                north_american_industry_classification_system_naics,
                '\\[([0-9]{{2}}|[0-9]{{2}}-[0-9]{{2}})\\]$'
          )
        """
    )
    connection.execute(
        """
        CREATE TABLE business_counts AS
        WITH latest AS (
            SELECT max(ref_date) AS ref_date FROM hub.silver_bc_business_counts
        ),
        sized AS (
            SELECT
                CDName AS geo_name,
                NAICS2 AS industry,
                regexp_extract(NAICS2, '^([0-9]{2}(?:-[0-9]{2})?)', 1) AS naics_code,
                CASE
                    WHEN bool_or(suppressed) THEN NULL
                    ELSE sum(value)
                END AS businesses,
                (SELECT ref_date FROM latest) AS ref_date
            FROM hub.silver_bc_business_counts
            WHERE ref_date = (SELECT ref_date FROM latest)
              AND (CSDName IS NULL OR CSDName = '')
              AND CDName IS NOT NULL
              AND CDName <> 'Unknown Location'
              AND EMPSIZE IS NOT NULL
            GROUP BY CDName, NAICS2
        )
        SELECT geo_name, industry, naics_code, businesses, ref_date FROM sized
        UNION ALL
        SELECT
            'British Columbia',
            industry,
            naics_code,
            CASE WHEN bool_or(businesses IS NULL) THEN NULL ELSE sum(businesses) END,
            max(ref_date)
        FROM sized
        GROUP BY industry, naics_code
        """
    )
    connection.execute(
        f"""
        CREATE TABLE vacancy_occupation AS
        SELECT
            ref_date,
            clean_region(geo_name) AS geo_name,
            national_occupational_classification AS occupation,
            CASE statistic
                WHEN 'Job vacancies' THEN 'vacancies'
                WHEN 'Average offered hourly wage' THEN 'offered_wage'
            END AS indicator,
            {_null_if_suppressed()} AS value,
            suppressed,
            product_id
        FROM hub.silver_job_vacancy_wage_survey
        WHERE national_occupational_classification IS NOT NULL
          AND statistic IN ('Job vacancies', 'Average offered hourly wage')
          AND geo_name = 'British Columbia'
        """
    )


def _population(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        f"""
        CREATE TABLE population_estimate AS
        SELECT geo_name, geo_level, year, max(value) AS value, bool_or(suppressed) AS suppressed
        FROM (
            SELECT
                clean_name(geo_name) AS geo_name,
                CASE
                    WHEN clean_name(geo_name) = 'British Columbia' THEN 'pr'
                    WHEN geo_level = 'Development Region' THEN 'development_region'
                    WHEN geo_level = 'Regional District' THEN 'regional_district'
                    WHEN geo_level = 'Municipality' THEN 'municipality'
                    ELSE lower(geo_level)
                END AS geo_level,
                substr(ref_date, 1, 4) AS year,
                {_null_if_suppressed()} AS value,
                suppressed
            FROM hub.fact_population
            WHERE source_id = 'bc_population'
              AND measure_name = 'population age total gender T'
        )
        GROUP BY 1, 2, 3
        """
    )


def _categories(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        """
        CREATE TABLE category_population AS
        SELECT
            analytical_geo_category AS category,
            count(*) AS blocks,
            sum(population_2021) AS population
        FROM hub.bridge_geography
        GROUP BY 1
        """
    )
    connection.execute(
        """
        CREATE TABLE category_by_cma AS
        SELECT
            CASE WHEN cma_code IS NULL OR cma_code = '' THEN NULL ELSE '59' || cma_code END AS cma_uid,
            analytical_geo_category AS category,
            sum(population_2021) AS population,
            count(*) AS blocks
        FROM hub.bridge_geography
        GROUP BY 1, 2
        """
    )
    connection.execute(
        """
        CREATE TABLE csd_rollup AS
        SELECT
            csduid,
            sum(population_2021) AS population_2021,
            sum(population_2021) FILTER (WHERE statcan_rural AND population_2021 IS NOT NULL) AS rural_population,
            sum(population_2021) FILTER (WHERE statcan_rural = FALSE AND population_2021 IS NOT NULL) AS urban_population,
            count(DISTINCT analytical_geo_category) FILTER (WHERE population_2021 > 0) AS category_count,
            arg_max(analytical_geo_category, population_2021) AS dominant_category,
            '59' || nullif(arg_max(cma_code, population_2021), '') AS cma_uid,
            arg_max(eruid, population_2021) AS eruid,
            arg_max(cduid, population_2021) AS cduid
        FROM hub.bridge_geography
        GROUP BY csduid
        """
    )


def _lmia(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        """
        CREATE TABLE lmia_decisions AS
        SELECT
            'positive' AS decision,
            regexp_extract(source_file, '(20[0-9]{2})', 1) AS year,
            NULLIF(regexp_extract(lower(source_file), 'q([1-4])', 1), '') AS quarter,
            trim(program_stream) AS stream,
            trim(employer) AS employer,
            clean_name(city) AS city,
            matched_uid,
            match_quality,
            noc_code,
            clean_name(noc_title) AS noc_title,
            CASE WHEN suppressed THEN NULL ELSE approved_positions END AS positions,
            suppressed,
            source_file
        FROM hub.silver_lmia_positive
        UNION ALL
        SELECT
            'negative' AS decision,
            regexp_extract(source_file, '(20[0-9]{2})', 1) AS year,
            NULLIF(regexp_extract(lower(source_file), 'q([1-4])', 1), '') AS quarter,
            trim(program_stream) AS stream,
            trim(employer) AS employer,
            clean_name(city) AS city,
            matched_uid,
            match_quality,
            noc_code,
            clean_name(noc_title) AS noc_title,
            NULL AS positions,
            suppressed,
            source_file
        FROM hub.silver_lmia_negative
        """
    )
    connection.execute(
        """
        CREATE TABLE lmia_area_year AS
        SELECT
            year,
            matched_uid AS csduid,
            stream,
            sum(positions) AS positions,
            count(DISTINCT employer) AS employers
        FROM lmia_decisions
        WHERE decision = 'positive'
          AND match_quality IN ('exact', 'approximate')
          AND positions IS NOT NULL
        GROUP BY 1, 2, 3
        """
    )
    connection.execute(
        """
        CREATE TABLE lmia_match_counts AS
        SELECT year, match_quality, count(*) AS decisions, sum(positions) AS positions
        FROM lmia_decisions
        WHERE decision = 'positive'
        GROUP BY 1, 2
        """
    )


def _outlook(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        """
        CREATE TABLE outlook AS
        SELECT
            CASE WHEN clean_name(geographic_area) = 'British Columbia' THEN 'British Columbia'
                 ELSE clean_name(geographic_area) END AS geo_name,
            NULLIF(noc, '#T') AS noc,
            clean_name(description) AS occupation,
            industry,
            variable,
            year,
            CASE WHEN suppressed THEN NULL ELSE value END AS value,
            suppressed,
            job_bank_median_wage_rate_2024 AS median_wage_2024
        FROM hub.silver_bc_labour_market_outlook
        WHERE variable IN ('Employment', 'Job Openings')
          AND geographic_area IS NOT NULL
        """
    )


def _ei(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        f"""
        CREATE TABLE ei_benefits AS
        SELECT
            ref_date,
            clean_region(geo_name) AS geo_name,
            {_null_if_suppressed()} AS value,
            suppressed
        FROM hub.fact_ei_beneficiaries
        WHERE measure_name = 'All types of income benefits | Both sexes | 15 years and over'
        """
    )


def _places_and_layers(connection: duckdb.DuckDBPyConnection) -> None:
    names = connection.execute(
        """
        SELECT geo_uid, dguid, geo_level, clean_name(geo_name) AS geo_name, population_2021, cma_size
        FROM hub.dim_geography
        WHERE geo_level IN ('pr', 'er', 'cd', 'csd', 'cma', 'ca', 'popctr')
        """
    ).fetchdf()
    connection.register("geo_names", names)
    connection.execute("CREATE TABLE geo_names AS SELECT * FROM geo_names")
    connection.unregister("geo_names")
    profile = connection.execute(
        """
        SELECT
            roll.csduid,
            names.geo_name,
            names.dguid,
            roll.population_2021,
            roll.rural_population,
            roll.urban_population,
            CASE
                WHEN roll.rural_population IS NULL AND roll.urban_population IS NULL THEN NULL
                ELSE 100.0 * roll.rural_population / NULLIF(coalesce(roll.rural_population, 0) + coalesce(roll.urban_population, 0), 0)
            END AS rural_share,
            roll.dominant_category,
            roll.category_count,
            roll.cma_uid,
            cma.geo_name AS cma_name,
            cma.cma_size,
            roll.eruid,
            er.geo_name AS er_name,
            roll.cduid,
            cd.geo_name AS cd_name
        FROM csd_rollup AS roll
        LEFT JOIN geo_names AS names ON names.geo_uid = roll.csduid AND names.geo_level = 'csd'
        LEFT JOIN geo_names AS cma ON cma.geo_uid = roll.cma_uid AND cma.geo_level = 'cma'
        LEFT JOIN geo_names AS er ON er.geo_uid = roll.eruid AND er.geo_level = 'er'
        LEFT JOIN geo_names AS cd ON cd.geo_uid = roll.cduid AND cd.geo_level = 'cd'
        """
    ).fetchdf()
    connection.register("csd_profile_frame", profile)
    connection.execute("CREATE TABLE csd_profile AS SELECT * FROM csd_profile_frame")
    connection.unregister("csd_profile_frame")
    _write_layers(connection, profile, names)


def _write_layers(connection: duckdb.DuckDBPyConnection, profile: pd.DataFrame, names: pd.DataFrame) -> None:
    spatial = data_dir("spatial")
    layers = cache_dir() / "layers"
    layers.mkdir(parents=True, exist_ok=True)
    specs = [
        ("province", spatial / "province.gpkg", 0.01, "pr"),
        ("economic_region", spatial / "economic_region.gpkg", 0.004, "er"),
        ("census_division", spatial / "census_division.gpkg", 0.003, "cd"),
        ("cma_ca", spatial / "cma_ca.gpkg", 0.003, None),
        ("census_subdivision", spatial / "census_subdivision.gpkg", 0.0015, "csd"),
        ("population_centre", spatial / "population_centre.gpkg", 0.002, "popctr"),
        ("regional_district", spatial / "bc_regional_district.gpkg", 0.004, None),
    ]
    place_frames = []
    for layer, path, tolerance, level in specs:
        frame = gpd.read_file(path)
        frame = frame.to_crs(4326)
        frame["geometry"] = frame.geometry.make_valid()
        frame["geometry"] = frame.geometry.simplify(tolerance, preserve_topology=True)
        frame["geometry"] = frame.geometry.apply(lambda shape: set_precision(shape, 0.0001) if shape is not None else None)
        frame = frame[(~frame.geometry.is_empty) & frame.geometry.notna()].copy()
        attributes = _layer_attributes(layer, frame, profile, names, level)
        merged = frame[["geometry"]].join(attributes)
        merged = merged[merged["id"].notna() & merged["name"].notna()]
        geojson_path = layers / f"{layer}.geojson"
        _write_geojson(merged, geojson_path)
        bounds = merged.bounds
        places = pd.DataFrame(
            {
                "layer": layer,
                "id": merged["id"].astype(str),
                "name": merged["name"].astype(str),
                "kind": merged.get("kind", pd.Series(layer, index=merged.index)).astype(str),
                "minx": bounds.minx,
                "miny": bounds.miny,
                "maxx": bounds.maxx,
                "maxy": bounds.maxy,
            }
        )
        place_frames.append(places)
        log.info("layer %s features %s", layer, len(merged))
    places = pd.concat(place_frames, ignore_index=True)
    connection.register("places_frame", places)
    connection.execute("CREATE TABLE places AS SELECT * FROM places_frame")
    connection.unregister("places_frame")
    (layers / "manifest.json").write_text(
        json.dumps({"layers": [item[0] for item in specs], "category_labels": CATEGORY_LABELS}, indent=2),
        encoding="utf-8",
    )


def _layer_attributes(layer: str, frame: gpd.GeoDataFrame, profile: pd.DataFrame, names: pd.DataFrame, level: str | None) -> pd.DataFrame:
    if layer == "regional_district":
        codes = frame["ADMIN_AREA_ABBREVIATION"].fillna(frame["OBJECTID"].astype(str))
        return pd.DataFrame(
            {
                "id": codes.map(lambda value: f"rd:{value}"),
                "name": frame["ADMIN_AREA_NAME"].map(clean_name),
                "kind": "regional_district",
            },
            index=frame.index,
        )
    lookup = names[names["geo_level"] == level] if level else names[names["geo_level"].isin(["cma", "ca"])]
    lookup = lookup.drop_duplicates("dguid").set_index("dguid")
    matched = lookup.reindex(frame["dguid"].tolist())
    matched.index = frame.index
    if layer == "cma_ca":
        influenced = matched["geo_name"].fillna("").str.contains("influenced zone", case=False)
        matched.loc[influenced, ["geo_uid", "geo_level", "geo_name"]] = None
    ids = []
    kinds = []
    labels = []
    for uid, geo_level, label in zip(matched["geo_uid"], matched["geo_level"], matched["geo_name"], strict=True):
        if pd.isna(uid) or pd.isna(label):
            ids.append(None)
            kinds.append(None)
            labels.append(None)
        else:
            ids.append(f"{geo_level}:{uid}")
            kinds.append(str(geo_level))
            labels.append(str(label))
    attributes = pd.DataFrame({"id": ids, "name": labels, "kind": kinds}, index=frame.index)
    if layer != "census_subdivision":
        return attributes
    profile_lookup = profile.copy()
    profile_lookup["csduid"] = profile_lookup["csduid"].astype(str)
    profile_lookup = profile_lookup.drop_duplicates("csduid").set_index("csduid")
    keys = [None if item is None else str(item).split(":", 1)[1] for item in attributes["id"]]
    extra = profile_lookup.reindex(keys)
    extra.index = attributes.index
    for column in (
        "population_2021",
        "rural_population",
        "urban_population",
        "rural_share",
        "dominant_category",
        "category_count",
        "cma_name",
        "cma_size",
        "er_name",
        "cd_name",
    ):
        attributes[column] = extra[column].to_numpy()
    attributes["category_label"] = attributes["dominant_category"].map(lambda value: CATEGORY_LABELS.get(value) if isinstance(value, str) else None)
    return attributes


def _write_geojson(frame: gpd.GeoDataFrame, path: Path) -> None:
    export = frame.copy()
    for column in export.columns:
        if column == "geometry":
            continue
        export[column] = export[column].map(_json_value)
    payload = json.loads(export.to_json())
    path.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")


def _json_value(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        value = value.item()
    return value
