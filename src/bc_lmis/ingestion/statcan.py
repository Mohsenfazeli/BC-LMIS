"""Statistics Canada Web Data Service tables.

Long tables (VALUE / STATUS) and wide census tables are both supported.
Suppressed symbols stay null. They are never replaced with zero.
"""

from __future__ import annotations

import logging
import re
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import requests

from bc_lmis.config import data_dir, settings
from bc_lmis.geography.identifiers import is_bc_dguid
from bc_lmis.http_client import download
from bc_lmis.values import apply_status, clean_text, parse_measure, scale_value, snake

LOGGER = logging.getLogger("bc_lmis.statcan")
PROVINCES = (
    "Newfoundland and Labrador",
    "Prince Edward Island",
    "Nova Scotia",
    "New Brunswick",
    "Quebec",
    "Ontario",
    "Manitoba",
    "Saskatchewan",
    "Alberta",
    "British Columbia",
    "Yukon",
    "Northwest Territories",
    "Nunavut",
)


def product_url(product_id: int | str) -> str:
    return f"https://www150.statcan.gc.ca/n1/tbl/csv/{product_id}-eng.zip"


def resolve_download_url(product_id: int | str) -> str:
    endpoint = f"https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{product_id}/en"
    response = requests.get(endpoint, timeout=60, headers={"User-Agent": settings()["http"]["user_agent"]})
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "SUCCESS":
        raise RuntimeError(f"WDS did not return a file for {product_id}: {payload}")
    return payload["object"]


def _csv_in_zip(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        members = [
            name
            for name in archive.namelist()
            if name.lower().endswith(".csv") and "metadata" not in name.lower()
        ]
        if not members:
            raise RuntimeError(f"No data CSV in {path}")
        return members[0]


def _header(path: Path) -> list[str]:
    member = _csv_in_zip(path)
    with zipfile.ZipFile(path) as archive:
        frame = pd.read_csv(archive.open(member), nrows=0)
    return list(frame.columns)


def _is_symbol_column(name: str) -> bool:
    text = str(name)
    return text in {"Symbol", "Symbols"} or text.startswith("Symbol.") or text.startswith("Symbols.")


def _measure_pairs(columns: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
    id_columns: list[str] = []
    measures: list[tuple[str, str]] = []
    index = 0
    while index < len(columns):
        name = columns[index]
        nxt = columns[index + 1] if index + 1 < len(columns) else ""
        if _is_symbol_column(name):
            index += 1
            continue
        if _is_symbol_column(nxt):
            measures.append((name, nxt))
            index += 2
        else:
            id_columns.append(name)
            index += 1
    return id_columns, measures


def _dimension_columns(frame: pd.DataFrame) -> list[str]:
    skip = {"REF_DATE", "GEO", "DGUID", "Coordinate", "COORDINATE"}
    return [column for column in frame.columns if column not in skip and not str(column).startswith("Symbols")]


def _is_geo_heading(label: str) -> bool:
    return any(province in label for province in PROVINCES) and re.search(r"\((CMA|CA|PR)\)", label) is not None


def mark_british_columbia(frame: pd.DataFrame, state: dict | None = None) -> pd.DataFrame:
    """Keep British Columbia rows, including children nested under a BC heading.

    ``state`` carries the current parent across file chunks so a child row at
    the start of a chunk stays with the parent from the previous chunk.
    """
    work = frame.copy()
    geo = work["GEO"].astype(str) if "GEO" in work.columns else pd.Series([""] * len(work))
    dguid = work["DGUID"].astype(str) if "DGUID" in work.columns else pd.Series([""] * len(work))
    text_cols = [column for column in work.columns if pd.api.types.is_string_dtype(work[column]) or work[column].dtype == object]
    direct = geo.str.contains("British Columbia", na=False) | dguid.map(is_bc_dguid)
    for column in text_cols:
        if column in {"GEO", "DGUID"}:
            continue
        text = work[column].map(lambda value: "" if pd.isna(value) else str(value))
        direct = direct | text.str.contains("British Columbia", na=False)
    parent = None if state is None else state.get("parent")
    parent_is_bc = False if state is None else bool(state.get("parent_is_bc"))
    labels = None
    for column in work.columns:
        if column not in {"REF_DATE", "GEO", "DGUID", "Coordinate", "COORDINATE", "bc_keep", "parent_geo_name"} and not str(
            column
        ).startswith("Population"):
            if pd.api.types.is_string_dtype(work[column]) or work[column].dtype == object:
                text = work[column].map(lambda value: "" if pd.isna(value) else str(value))
                if text.str.contains(r"\(CMA\)|\(CA\)", na=False).any():
                    labels = text
                    break
    if labels is None:
        if parent_is_bc:
            work["bc_keep"] = True
            work["parent_geo_name"] = parent
        else:
            work["bc_keep"] = direct
            work["parent_geo_name"] = None
        return work
    inherited = []
    parents = []
    for label, is_direct in zip(labels, direct, strict=True):
        if _is_geo_heading(label):
            parent = label
            parent_is_bc = "British Columbia" in label
        inherited.append(bool(parent_is_bc or is_direct))
        parents.append(parent)
    if state is not None:
        state["parent"] = parent
        state["parent_is_bc"] = parent_is_bc
    work["bc_keep"] = inherited
    work["parent_geo_name"] = parents
    return work


def _melt_wide(frame: pd.DataFrame) -> pd.DataFrame:
    id_columns, measures = _measure_pairs(list(frame.columns))
    if not measures:
        raise RuntimeError("Census table has neither VALUE nor paired Symbols columns")
    pieces = []
    for measure, symbol in measures:
        piece = frame[id_columns].copy()
        piece["measure_name"] = measure
        piece["value_raw"] = frame[measure]
        piece["status_raw"] = frame[symbol]
        pieces.append(piece)
    return pd.concat(pieces, ignore_index=True)


def _apply_start(frame: pd.DataFrame, start: str) -> pd.DataFrame:
    if frame.empty or not start:
        return frame
    annual = frame["ref_date"].str.fullmatch(r"\d{4}").all()
    cutoff = start[:4] if annual else start[:7]
    return frame[frame["ref_date"] >= cutoff].copy()


def _finalize(frame: pd.DataFrame, product_id: str, start: str) -> pd.DataFrame:
    frame = frame.copy()
    frame["product_id"] = str(product_id)
    frame["ref_date"] = frame["REF_DATE"].astype(str)
    frame = _apply_start(frame, start)
    parsed = [parse_measure(value) for value in frame["value_raw"]]
    numbers = []
    flags = []
    statuses = frame["status_raw"] if "status_raw" in frame.columns else pd.Series([None] * len(frame))
    for (number, flag), status in zip(parsed, statuses, strict=True):
        number, flag = apply_status(number, flag, status)
        numbers.append(number)
        flags.append(flag)
    frame["value"] = numbers
    frame["observation_flag"] = flags
    if "SCALAR_FACTOR" in frame.columns:
        frame["value_scaled"] = [
            scale_value(number, scalar) if flag != "suppressed" else None
            for number, scalar, flag in zip(frame["value"], frame["SCALAR_FACTOR"], frame["observation_flag"], strict=True)
        ]
    else:
        frame["value_scaled"] = frame["value"]
    frame["suppressed"] = frame["observation_flag"].eq("suppressed")
    # Guard against any later fill.
    frame.loc[frame["suppressed"], "value"] = None
    frame.loc[frame["suppressed"], "value_scaled"] = None
    keep = ["product_id", "ref_date", "value", "value_scaled", "observation_flag", "suppressed"]
    for column in (
        "GEO",
        "DGUID",
        "measure_name",
        "status_raw",
        "UOM",
        "SCALAR_FACTOR",
        "Statistics",
        "parent_geo_name",
    ):
        if column in frame.columns:
            keep.append(column)
    drop_raw = {
        "value_raw",
        "REF_DATE",
        "VALUE",
        "STATUS",
        "SYMBOL",
        "TERMINATED",
        "DECIMALS",
        "UOM_ID",
        "SCALAR_ID",
        "VECTOR",
        "COORDINATE",
        "bc_keep",
        "Scalar Id",
    }
    extra = [column for column in frame.columns if column not in keep and column not in drop_raw and not _is_symbol_column(str(column))]
    # Retain dimension columns, renamed.
    renamed = frame[keep + extra].rename(
        columns={
            "GEO": "geo_name",
            "DGUID": "dguid",
            "UOM": "unit",
            "SCALAR_FACTOR": "scalar_factor",
            "Statistics": "statistic",
            "status_raw": "status",
        }
    )
    renamed.columns = [snake(column) if column not in {
        "product_id",
        "ref_date",
        "value",
        "value_scaled",
        "observation_flag",
        "suppressed",
        "geo_name",
        "dguid",
        "measure_name",
        "unit",
        "scalar_factor",
        "statistic",
        "status",
        "parent_geo_name",
    } else column for column in renamed.columns]
    renamed["value"] = pd.to_numeric(renamed["value"], errors="coerce")
    renamed["value_scaled"] = pd.to_numeric(renamed["value_scaled"], errors="coerce")
    renamed["suppressed"] = renamed["suppressed"].fillna(False).astype(bool)
    for column in renamed.columns:
        if column not in {"value", "value_scaled", "suppressed"}:
            renamed[column] = renamed[column].map(lambda value: None if pd.isna(value) else str(value))
    return renamed.reset_index(drop=True)


def _csv_chunks(path: Path, member: str, chunksize: int):
    with zipfile.ZipFile(path) as archive:
        reader = pd.read_csv(archive.open(member), dtype=str, chunksize=chunksize, low_memory=False)
        yield from reader


def transform_zip(path: Path, product_id: str, start: str, destination: Path) -> int:
    """Filter one product to British Columbia and write Parquet without holding the national file."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    member = _csv_in_zip(path)
    header = _header(path)
    long_format = "VALUE" in header and "STATUS" in header
    chunksize = 100_000 if long_format else 8_000
    parent_state: dict = {"parent": None, "parent_is_bc": False}
    destination.unlink(missing_ok=True)
    writer = None
    kept_rows = 0
    scanned = 0
    try:
        for chunk in _csv_chunks(path, member, chunksize):
            scanned += len(chunk)
            if long_format:
                chunk = chunk.copy()
                chunk["value_raw"] = chunk["VALUE"]
                chunk["status_raw"] = chunk["STATUS"]
                chunk["measure_name"] = _long_measure(chunk)
            marked = mark_british_columbia(chunk, parent_state)
            kept = marked[marked["bc_keep"]].copy()
            if kept.empty:
                continue
            if not long_format:
                kept = _melt_wide(kept)
            finalized = _finalize(kept, product_id, start)
            if finalized.empty:
                continue
            table = pa.Table.from_pandas(finalized, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(destination, table.schema)
            elif table.schema != writer.schema:
                table = table.cast(writer.schema, safe=False)
            writer.write_table(table)
            kept_rows += len(finalized)
            if scanned % 500_000 < chunksize:
                LOGGER.info("StatCan %s scanned %s rows, kept %s", product_id, scanned, kept_rows)
    finally:
        if writer is not None:
            writer.close()
    if kept_rows == 0:
        destination.unlink(missing_ok=True)
    LOGGER.info("StatCan %s scanned %s rows, kept %s", product_id, scanned, kept_rows)
    return kept_rows


def _long_measure(frame: pd.DataFrame) -> pd.Series:
    skip = {
        "REF_DATE",
        "GEO",
        "DGUID",
        "UOM",
        "UOM_ID",
        "SCALAR_FACTOR",
        "SCALAR_ID",
        "VECTOR",
        "COORDINATE",
        "VALUE",
        "STATUS",
        "SYMBOL",
        "TERMINATED",
        "DECIMALS",
        "value_raw",
        "status_raw",
    }
    dimensions = [column for column in frame.columns if column not in skip]
    if not dimensions:
        return pd.Series(["value"] * len(frame))
    parts = [frame[column].map(lambda value: "" if pd.isna(value) else str(value)) for column in dimensions]
    if len(parts) == 1:
        return parts[0]
    combined = parts[0]
    for part in parts[1:]:
        combined = combined + " | " + part
    return combined


def load_products(dataset: dict, *, force: bool = False) -> Path:
    start = str(dataset.get("data_start") or settings()["data_start"])
    raw_root = data_dir("raw", dataset["id"])
    staging = data_dir("staging", dataset["id"])
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    if not force and out.exists() and out.stat().st_size > 0:
        raw_times = [path.stat().st_mtime for path in raw_root.glob("*.zip")]
        if raw_times and out.stat().st_mtime >= max(raw_times):
            LOGGER.info("reusing silver extract %s", dataset["id"])
            return out
    parts: list[Path] = []
    for product_id in dataset["products"]:
        url = resolve_download_url(product_id)
        destination = raw_root / f"{product_id}-eng.zip"
        download(
            url,
            destination,
            dataset_id=dataset["id"],
            reference_period=dataset.get("reference_periods"),
            file_version=str(product_id),
            force=force,
        )
        LOGGER.info("transforming StatCan %s", product_id)
        part = staging / f"{product_id}.parquet"
        kept = transform_zip(destination, str(product_id), start, part)
        LOGGER.info("StatCan %s kept %s BC rows", product_id, kept)
        if kept:
            parts.append(part)
    if not parts:
        pd.DataFrame({"source_id": pd.Series(dtype="string"), "value": pd.Series(dtype="float64")}).to_parquet(out, index=False)
        return out
    connection = duckdb.connect()
    try:
        connection.execute(
            """
            COPY (
                SELECT *, ? AS source_id, ? AS observation_class
                FROM read_parquet(?, union_by_name => true)
            ) TO ? (FORMAT PARQUET)
            """,
            [
                dataset["id"],
                dataset.get("observation_class", "directly_observed"),
                [str(path) for path in parts],
                str(out),
            ],
        )
    finally:
        connection.close()
    return out


def duckdb_filter_check(path: Path) -> int:
    """Used by validation to recount a silver extract without loading it all."""
    con = duckdb.connect()
    try:
        return int(con.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(path)]).fetchone()[0])
    finally:
        con.close()
