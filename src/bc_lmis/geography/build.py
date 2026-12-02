"""Build the British Columbia geographic database and rural lookup."""

from __future__ import annotations

import logging
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio

from bc_lmis.config import data_dir, geography_config, settings
from bc_lmis.geography.classify import analytical_category, da_rural_profile, statcan_settlement
from bc_lmis.geography.identifiers import (
    canonical_code,
    cduid_from_parts,
    csduid_from_parts,
    dauid_from_dbuid,
    eruid_from_parts,
    trailing_uid,
)
from bc_lmis.ingestion.geosuite import fetch_geojson, load_attribute_collections
from bc_lmis.values import clean_text, parse_measure

LOGGER = logging.getLogger("bc_lmis.geography")


def _num(frame: pd.DataFrame, column: str) -> pd.Series:
    numeric = f"{column}_num"
    if numeric in frame.columns:
        return frame[numeric]
    if column not in frame.columns:
        return pd.Series([None] * len(frame))
    return frame[column].map(lambda value: parse_measure(value)[0])


def assemble_blocks(attributes: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return block lookup, dissemination-area profile, and geography dimension rows."""
    cfg = settings()
    threshold = float(cfg["large_cma_population_threshold"])
    blocks = attributes["dissemination_block"].copy()
    if blocks.empty:
        raise RuntimeError("GeoSuite returned no British Columbia dissemination blocks")
    areas = attributes["cma_ca"].copy()
    population_centres = attributes["population_centre"].copy()
    rural_areas = attributes["rural_area"].copy()
    rural_codes = set()
    if not rural_areas.empty and "POPCTR_RA_CODE" in rural_areas.columns:
        rural_codes = {canonical_code(value) for value in rural_areas["POPCTR_RA_CODE"].dropna()}
    urban_codes = set()
    if not population_centres.empty and "POPCTR_RA_CODE" in population_centres.columns:
        urban_codes = {canonical_code(value) for value in population_centres["POPCTR_RA_CODE"].dropna()} - rural_codes

    cma = areas[areas.get("MTYPE", pd.Series(dtype=str)).astype(str) == "B"].copy() if not areas.empty else areas
    ca = areas[areas.get("MTYPE", pd.Series(dtype=str)).astype(str).isin(["D", "K"])].copy() if not areas.empty else areas
    cma_pop = {}
    if not cma.empty:
        cma_pop = {
            canonical_code(code): population
            for code, population in zip(cma["MET_NMET_CODE"], _num(cma, "CC_F_POP"), strict=False)
        }
    cma_codes = set(cma_pop)
    ca_codes = {canonical_code(code) for code in ca["MET_NMET_CODE"]} if not ca.empty else set()

    records = []
    for row in blocks.itertuples(index=False):
        raw = row._asdict()
        province = str(raw.get("PRCODE") or cfg["province_code"])
        dbuid = str(raw.get("DISB_UID") or "")
        pop_code = canonical_code(raw.get("POPCTR_RA_CODE"))
        met_code = canonical_code(raw.get("MET_NMET_CODE"))
        settlement = statcan_settlement(pop_code, rural_codes, urban_codes)
        in_cma = met_code in cma_codes
        population = parse_measure(raw.get("CC_F_POP_num") if "CC_F_POP_num" in raw else raw.get("CC_F_POP"))[0]
        # itertuples renames nothing; numeric columns exist on the frame, not necessarily the raw dict
        records.append(
            {
                "dbuid": dbuid,
                "dguid": raw.get("DGUID"),
                "pruid": province,
                "cduid": cduid_from_parts(province, raw.get("CDCODE")),
                "csduid": csduid_from_parts(province, raw.get("CDCODE"), raw.get("CSDCODE")),
                "dauid": dauid_from_dbuid(dbuid),
                "eruid": eruid_from_parts(province, raw.get("ERCODE")),
                "cma_code": met_code if in_cma else None,
                "ca_code": met_code if met_code in ca_codes else None,
                "met_code": met_code or None,
                "popctr_ra_code": pop_code or None,
                "settlement": settlement,
                "in_cma": in_cma,
                "cma_population_2021": cma_pop.get(met_code) if in_cma else None,
            }
        )
    lookup = pd.DataFrame(records)
    pop = _num(blocks, "CC_F_POP")
    dwellings = _num(blocks, "CC_F_PTDWELL")
    occupied = _num(blocks, "CC_F_PODWELL_UR")
    area = _num(blocks, "CC_LAND_AREA")
    lookup["population_2021"] = pop.to_numpy()
    lookup["total_private_dwellings_2021"] = dwellings.to_numpy()
    lookup["occupied_private_dwellings_2021"] = occupied.to_numpy()
    lookup["land_area_km2"] = area.to_numpy()
    lookup["population_density"] = [
        (None if population is None or land in (None, 0) else population / land)
        for population, land in zip(lookup["population_2021"], lookup["land_area_km2"], strict=True)
    ]
    lookup["statcan_rural"] = lookup["settlement"].map(lambda value: True if value == "rural" else False if value == "urban" else None)
    lookup["statcan_rural_definition"] = lookup["settlement"].map(
        lambda value: "outside_population_centre" if value == "rural" else "population_centre" if value == "urban" else None
    )
    lookup["analytical_geo_category"] = [
        analytical_category(
            in_cma=bool(in_cma),
            cma_population=population,
            threshold=threshold,
            settlement=settlement,
        )
        for in_cma, population, settlement in zip(
            lookup["in_cma"], lookup["cma_population_2021"], lookup["settlement"], strict=True
        )
    ]
    lookup["program_geo_class"] = None
    lookup["large_cma_threshold"] = threshold
    lookup["boundary_version"] = geography_config()["boundary_version"]
    lookup["census_vintage"] = cfg["census_vintage"]

    profiles = []
    for dauid, group in lookup.groupby("dauid", dropna=False):
        profile = da_rural_profile(group["population_2021"].tolist(), group["settlement"].tolist())
        profile["dauid"] = dauid
        profile["block_count"] = int(len(group))
        profiles.append(profile)
    da_profile = pd.DataFrame(profiles)

    dimension = _dimension_rows(attributes, lookup, cma_pop, threshold)
    return lookup, da_profile, dimension


def _dimension_rows(attributes: dict[str, pd.DataFrame], lookup: pd.DataFrame, cma_pop: dict, threshold: float) -> pd.DataFrame:
    rows = []
    province_pop = lookup["population_2021"].sum(min_count=1)
    rows.append(
        {
            "geo_uid": settings()["province_code"],
            "dguid": settings()["province_dguid"],
            "geo_level": "pr",
            "geo_name": settings()["province_name"],
            "population_2021": province_pop,
            "land_area_km2": None,
            "parent_uid": "01",
        }
    )
    named = {
        "economic_region": ("ER_UID", "OFFNAME", "er", "DGUID"),
        "census_division": ("CD_UID", "OFFNAME", "cd", "DGUID"),
        "cma_ca": ("MET_NMET_UID", "OFFNAME", "cma_ca", "DGUID"),
        "population_centre": ("POPCTR_RA_UID", "OFFNAME", "popctr", "DGUID"),
        "rural_area": ("POPCTR_RA_UID", "OFFNAME", "rural_area", "DGUID"),
        "dissemination_area": ("DA_UID", "DA_UID", "da", "DGUID"),
    }
    for key, (uid_col, name_col, level, dguid_col) in named.items():
        frame = attributes.get(key, pd.DataFrame())
        if frame.empty or uid_col not in frame.columns:
            continue
        population = _num(frame, "CC_F_POP")
        area = _num(frame, "CC_LAND_AREA")
        for index, record in frame.iterrows():
            uid = str(record.get(uid_col) or "")
            rows.append(
                {
                    "geo_uid": uid,
                    "dguid": record.get(dguid_col),
                    "geo_level": "cma" if level == "cma_ca" and str(record.get("MTYPE")) == "B" else (
                        "ca" if level == "cma_ca" else level
                    ),
                    "geo_name": clean_text(record.get(name_col)) or uid,
                    "population_2021": population.loc[index],
                    "land_area_km2": area.loc[index] if index in area.index else None,
                    "parent_uid": settings()["province_code"],
                    "cma_size": (
                        "large" if str(record.get("MET_NMET_CODE")) in cma_pop and cma_pop[str(record.get("MET_NMET_CODE"))] >= threshold
                        else "small" if str(record.get("MET_NMET_CODE")) in cma_pop
                        else None
                    ),
                }
            )
    # Census subdivisions are recovered from block codes plus dissemination-area names.
    csd_names = {}
    areas = attributes.get("dissemination_area", pd.DataFrame())
    if not areas.empty and "CSD_OFFNAME_CODE" in areas.columns:
        for text in areas["CSD_OFFNAME_CODE"].dropna():
            uid = trailing_uid(text)
            if uid:
                csd_names[uid] = clean_text(str(text).rsplit("(", 1)[0])
    csd = (
        lookup.groupby("csduid", dropna=False)
        .agg(population_2021=("population_2021", lambda s: s.sum(min_count=1)), land_area_km2=("land_area_km2", lambda s: s.sum(min_count=1)))
        .reset_index()
    )
    for record in csd.itertuples(index=False):
        uid = str(record.csduid or "")
        rows.append(
            {
                "geo_uid": uid,
                "dguid": f"2021A0005{uid}" if uid else None,
                "geo_level": "csd",
                "geo_name": csd_names.get(uid, uid),
                "population_2021": record.population_2021,
                "land_area_km2": record.land_area_km2,
                "parent_uid": uid[:4],
            }
        )
    for record in lookup.itertuples(index=False):
        rows.append(
            {
                "geo_uid": record.dbuid,
                "dguid": record.dguid,
                "geo_level": "db",
                "geo_name": record.dbuid,
                "population_2021": record.population_2021,
                "land_area_km2": record.land_area_km2,
                "parent_uid": record.dauid,
                "analytical_geo_category": record.analytical_geo_category,
                "statcan_rural": record.statcan_rural,
            }
        )
    return pd.DataFrame(rows)


def write_attributes(attributes: dict[str, pd.DataFrame]) -> None:
    folder = data_dir("processed", "silver", "geography")
    for name, frame in attributes.items():
        frame.to_parquet(folder / f"{name}.parquet", index=False)


def write_tables(lookup: pd.DataFrame, da_profile: pd.DataFrame, dimension: pd.DataFrame) -> None:
    folder = data_dir("processed", "silver", "geography")
    lookup.to_parquet(folder / "block_lookup.parquet", index=False)
    da_profile.to_parquet(folder / "da_rural_profile.parquet", index=False)
    dimension.to_parquet(folder / "dim_geography.parquet", index=False)


def _official_layer(layer_id: str) -> gpd.GeoDataFrame | None:
    """Use a Statistics Canada boundary zip when the host returns a real archive."""
    url = geography_config().get("official_boundary_zips", {}).get(layer_id)
    if not url or not _official_layer.host_open:
        return None
    from bc_lmis.http_client import download

    destination = data_dir("raw", "official_boundaries") / f"{layer_id}.zip"
    try:
        download(
            url,
            destination,
            dataset_id="geography",
            reference_period="2021",
            file_version=layer_id,
            timeout=25,
        )
        with destination.open("rb") as handle:
            if handle.read(2) != b"PK":
                destination.unlink(missing_ok=True)
                _official_layer.host_open = False
                return None
        frame = gpd.read_file(destination)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("official boundary file unavailable for %s: %s", layer_id, exc)
        destination.unlink(missing_ok=True)
        _official_layer.host_open = False
        return None
    for column in frame.columns:
        if str(column).upper() in {"PRUID", "PR_UID", "PRCODE"}:
            code = frame[column].astype(str).str.replace(r"\.0$", "", regex=True).str[-2:]
            frame = frame[code.eq(settings()["province_code"])].copy()
            break
    if frame.empty:
        return None
    frame["geometry_valid"] = frame.geometry.is_valid
    frame["geometry_empty"] = frame.geometry.is_empty
    LOGGER.info("using official boundary file for %s (%s features)", layer_id, len(frame))
    return frame


_official_layer.host_open = True


def write_geometries() -> dict[str, int]:
    spatial = data_dir("spatial")
    counts = {}
    for layer in geography_config()["layers"]:
        official = _official_layer(layer["id"])
        if official is not None:
            counts[layer["id"]] = int(len(official))
            gpkg = spatial / f"{layer['id']}.gpkg"
            if gpkg.exists():
                gpkg.unlink()
            pyogrio.write_dataframe(official, gpkg, layer=layer["id"])
            official.to_parquet(spatial / f"{layer['id']}.parquet", index=False)
            continue
        where = layer.get("where")
        if not where and layer.get("where_from"):
            source = pd.read_parquet(data_dir("processed", "silver", "geography") / f"{layer['where_from']}.parquet")
            if "DGUID" not in source.columns or source.empty:
                counts[layer["id"]] = 0
                continue
            dguids = [str(value) for value in source["DGUID"].dropna().unique()]
            parts = []
            for start in range(0, len(dguids), 40):
                quoted = ",".join(f"'{item}'" for item in dguids[start : start + 40])
                parts.append(fetch_geojson(int(layer["service_layer"]), f"DGuid IN ({quoted})"))
            frame = pd.concat(parts, ignore_index=True) if parts else gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
            if not isinstance(frame, gpd.GeoDataFrame):
                frame = gpd.GeoDataFrame(frame, geometry="geometry", crs="EPSG:4326")
        else:
            frame = fetch_geojson(int(layer["service_layer"]), where)
        counts[layer["id"]] = int(len(frame))
        if frame.empty:
            LOGGER.warning("no geometries for %s", layer["id"])
            continue
        gpkg = spatial / f"{layer['id']}.gpkg"
        if gpkg.exists():
            gpkg.unlink()
        pyogrio.write_dataframe(frame, gpkg, layer=layer["id"])
        frame.to_parquet(spatial / f"{layer['id']}.parquet", index=False)
        LOGGER.info("wrote %s geometries %s", layer["id"], len(frame))
    return counts


def _summary_from_disk() -> dict:
    import duckdb

    lookup = data_dir("processed", "silver", "geography") / "block_lookup.parquet"
    spatial = data_dir("spatial")
    connection = duckdb.connect()
    try:
        row = connection.execute(
            """
            SELECT COUNT(*) AS blocks,
                   COUNT(DISTINCT dauid) AS dissemination_areas,
                   SUM(CASE WHEN analytical_geo_category IS NOT NULL THEN 1 ELSE 0 END) AS classified_blocks,
                   SUM(population_2021) AS population,
                   SUM(CASE WHEN statcan_rural THEN population_2021 END) AS rural_population
            FROM read_parquet(?)
            """,
            [str(lookup)],
        ).fetchone()
    finally:
        connection.close()
    geometry_counts = {path.stem: None for path in spatial.glob("*.gpkg")}
    return {
        "blocks": int(row[0]),
        "dissemination_areas": int(row[1]),
        "classified_blocks": int(row[2]),
        "population": float(row[3] or 0),
        "rural_population": float(row[4] or 0),
        "geometry_counts": geometry_counts,
        "cached": True,
    }


def enrich_subdivision_names() -> int:
    """Fill census subdivision names from the census population extract.

    The GeoSuite dissemination-area feed publishes CSD_OFFNAME_CODE as an
    ellipsis, so subdivision labels are recovered from table 98-10-0002-01.
    """
    import duckdb

    dimension_path = data_dir("processed", "silver", "geography") / "dim_geography.parquet"
    population_path = data_dir("processed", "silver") / "census_population.parquet"
    if not dimension_path.exists() or not population_path.exists():
        return 0
    connection = duckdb.connect()
    try:
        pairs = connection.execute(
            """
            SELECT DISTINCT substr(dguid, 10) AS geo_uid, geo_name
            FROM read_parquet(?)
            WHERE dguid LIKE '2021A000559%'
              AND geo_name IS NOT NULL
              AND geo_name <> ''
            """,
            [str(population_path)],
        ).fetchall()
    finally:
        connection.close()
    if not pairs:
        return 0
    names = {uid: name for uid, name in pairs}
    dimension = pd.read_parquet(dimension_path)
    mask = dimension["geo_level"].eq("csd") & dimension["geo_uid"].isin(names)
    dimension.loc[mask, "geo_name"] = dimension.loc[mask, "geo_uid"].map(names)
    dimension.to_parquet(dimension_path, index=False)
    LOGGER.info("filled %s census subdivision names", int(mask.sum()))
    return int(mask.sum())


def build_geography(*, geometries: bool = True, force: bool = False) -> dict:
    lookup_path = data_dir("processed", "silver", "geography") / "block_lookup.parquet"
    block_geometry = data_dir("spatial") / "dissemination_block.gpkg"
    if not force and lookup_path.exists() and (not geometries or block_geometry.exists()):
        LOGGER.info("reusing geographic database")
        return _summary_from_disk()
    attributes = load_attribute_collections()
    write_attributes(attributes)
    lookup, da_profile, dimension = assemble_blocks(attributes)
    write_tables(lookup, da_profile, dimension)
    geometry_counts = write_geometries() if geometries else {}
    return {
        "blocks": int(len(lookup)),
        "dissemination_areas": int(lookup["dauid"].nunique()),
        "classified_blocks": int(lookup["analytical_geo_category"].notna().sum()),
        "population": float(lookup["population_2021"].sum(min_count=1) or 0),
        "rural_population": float(lookup.loc[lookup["statcan_rural"] == True, "population_2021"].sum(min_count=1) or 0),  # noqa: E712
        "geometry_counts": geometry_counts,
    }
