"""British Columbia open-data files and the manual-import slot."""

from __future__ import annotations

import csv
import io
import logging
import re
from pathlib import Path

import pandas as pd
import requests

from bc_lmis.config import data_dir, settings
from bc_lmis.http_client import download
from bc_lmis.values import clean_text, parse_measure, snake

LOGGER = logging.getLogger("bc_lmis.provincial")


def _silver_is_fresh(dataset_id: str) -> bool:
    out = data_dir("processed", "silver") / f"{dataset_id}.parquet"
    raw = data_dir("raw", dataset_id)
    if not out.exists() or out.stat().st_size == 0 or not raw.exists():
        return False
    raw_times = [path.stat().st_mtime for path in raw.rglob("*") if path.is_file()]
    return bool(raw_times) and out.stat().st_mtime >= max(raw_times)


def load_ckan(dataset: dict, *, force: bool = False) -> Path:
    if not force and _silver_is_fresh(dataset["id"]):
        LOGGER.info("reusing silver extract %s", dataset["id"])
        return data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    frames = []
    for resource in dataset.get("resources", []):
        destination = data_dir("raw", dataset["id"]) / resource["filename"]
        download(
            resource["url"],
            destination,
            dataset_id=dataset["id"],
            reference_period=dataset.get("reference_periods"),
            file_version=resource["filename"],
            force=force,
        )
        frame = _read_resource(destination, resource.get("kind", "auto"))
        frame["source_file"] = resource["filename"]
        frame["source_id"] = dataset["id"]
        frame["observation_class"] = dataset.get("observation_class", "directly_observed")
        frames.append(frame)
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    combined.to_parquet(out, index=False)
    return out


def _read_resource(path: Path, kind: str) -> pd.DataFrame:
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return _read_excel(path)
    if kind == "population":
        return _read_population(path)
    if kind == "laep":
        return _read_laep(path)
    if kind == "business":
        return _read_business(path)
    return _read_laep(path) if _looks_like_laep(path) else _read_delimited(path)


def _looks_like_laep(path: Path) -> bool:
    head = path.read_text(encoding="utf-8-sig", errors="replace")[:400].lower()
    return "key,region name" in head or "table " in head[:80]


def _read_delimited(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str, low_memory=False)
    frame.columns = [snake(column) for column in frame.columns]
    return frame


def _read_population(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str, low_memory=False)
    id_columns = ["Region", "Region.Name", "Region.Type", "Year", "Type", "Gender", "Total"]
    age_columns = [column for column in frame.columns if column not in id_columns]
    long = frame.melt(id_vars=[column for column in id_columns if column in frame.columns], value_vars=age_columns, var_name="age", value_name="value_raw")
    totals = frame[id_columns].copy()
    totals["age"] = "total"
    totals["value_raw"] = frame["Total"]
    combined = pd.concat([totals, long], ignore_index=True)
    parsed = [parse_measure(value) for value in combined["value_raw"]]
    combined["value"] = [item[0] for item in parsed]
    combined["observation_flag"] = [item[1] for item in parsed]
    combined["year"] = pd.to_numeric(combined["Year"], errors="coerce")
    start = int(settings()["data_start"][:4])
    combined = combined[combined["year"] >= start].copy()
    combined["suppressed"] = combined["observation_flag"].eq("suppressed")
    combined.loc[combined["suppressed"], "value"] = None
    return combined


def _read_laep(path: Path) -> pd.DataFrame:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    header_index = next((index for index, line in enumerate(lines) if line.startswith("Key,Region Name")), None)
    if header_index is None:
        # Concordance file: keep the 2021 geography block as published.
        if "CSDuid2021" in text:
            return _read_laep_concordance(path)
        return _read_delimited(path)
    frame = pd.read_csv(io.StringIO("\n".join(lines[header_index:])), dtype=str)
    id_columns = [column for column in frame.columns if column in {"Key", "Region Name", "Ref_Year", "Statistic", "Geo_Type", "Parent_RD"}]
    measure_columns = [column for column in frame.columns if column not in id_columns]
    long = frame.melt(id_vars=id_columns, value_vars=measure_columns, var_name="measure_name", value_name="value_raw")
    parsed = [parse_measure(value) for value in long["value_raw"]]
    long["value"] = [item[0] for item in parsed]
    long["observation_flag"] = [item[1] for item in parsed]
    long["suppressed"] = long["observation_flag"].eq("suppressed")
    long.loc[long["suppressed"], "value"] = None
    long["ref_year"] = pd.to_numeric(long["Ref_Year"], errors="coerce")
    start = int(settings()["profile_reference_start_year"])
    return long[long["ref_year"] >= start].copy()


def _read_laep_concordance(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, header=None, dtype=str)
    header = frame.iloc[0].tolist()
    try:
        start = header.index("Table 9.3: 2020 Geographic Boundaries")
    except ValueError:
        start = 14
    block = frame.iloc[1:, start : start + 6].copy()
    block.columns = ["csduid", "csd_name", "csd_type", "population_2021_raw", "eda_num", "eda_name"]
    block = block[block["csduid"].notna() & block["csduid"].ne("CSDuid2021")]
    parsed = [parse_measure(value) for value in block["population_2021_raw"]]
    block["population_2021"] = [item[0] for item in parsed]
    block["observation_flag"] = [item[1] for item in parsed]
    return block.reset_index(drop=True)


def _read_business(path: Path) -> pd.DataFrame:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    header_index = next((index for index, line in enumerate(lines) if line.startswith("DATE,")), None)
    if header_index is None:
        return _read_delimited(path)
    header = next(csv.reader([lines[header_index]]))
    width = 0
    for index, name in enumerate(header):
        if index > 0 and name.strip() == "":
            break
        width = index + 1
    frame = pd.read_csv(io.StringIO("\n".join(lines[header_index:])), dtype=str, usecols=range(width))
    value_column = "CountOfOP_ID" if "CountOfOP_ID" in frame.columns else frame.columns[-1]
    parsed = [parse_measure(value) for value in frame[value_column]]
    frame["value"] = [item[0] for item in parsed]
    frame["observation_flag"] = [item[1] for item in parsed]
    frame["suppressed"] = frame["observation_flag"].eq("suppressed")
    frame.loc[frame["suppressed"], "value"] = None
    frame["ref_date"] = frame["DATE"].map(_business_date) if "DATE" in frame.columns else None
    start = settings()["data_start"]
    if frame["ref_date"].notna().any():
        frame = frame[frame["ref_date"].isna() | (frame["ref_date"] >= start)].copy()
    return frame


def _business_date(value) -> str | None:
    text = clean_text(value)
    if not text:
        return None
    months = {"jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06", "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12"}
    match = re.fullmatch(r"(\d{2})-([A-Za-z]{3})", text)
    if match and match.group(2).lower() in months:
        return f"{2000 + int(match.group(1))}-{months[match.group(2).lower()]}-01"
    match = re.fullmatch(r"([A-Za-z]{3})-(\d{2})", text)
    if match and match.group(1).lower() in months:
        return f"{2000 + int(match.group(2))}-{months[match.group(1).lower()]}-01"
    if text.isdigit():
        serial = int(text)
        if 20000 < serial < 80000:
            from datetime import datetime, timedelta

            # Spreadsheet serial dates in this file use the 1899-12-30 epoch.
            return (datetime(1899, 12, 30) + timedelta(days=serial)).strftime("%Y-%m-%d")
    return text


def _read_excel(path: Path) -> pd.DataFrame:
    book = pd.ExcelFile(path)
    sheet = "data" if "data" in [name.lower() for name in book.sheet_names] else book.sheet_names[0]
    actual = next(name for name in book.sheet_names if name.lower() == sheet.lower())
    preview = pd.read_excel(book, actual, header=None, nrows=15)
    header_row = 0
    for index, row in preview.iterrows():
        labels = [str(value).strip().lower() for value in row.tolist()]
        if "noc" in labels or "variable" in labels or "province/territory" in labels:
            header_row = int(index)
            break
    frame = pd.read_excel(book, actual, header=header_row, dtype=str)
    frame.columns = [snake(str(column)) for column in frame.columns]
    year_columns = [column for column in frame.columns if re.fullmatch(r"\d{4}(?:_\d+)?", column)]
    if year_columns:
        id_columns = [column for column in frame.columns if column not in year_columns]
        frame = frame.melt(id_vars=id_columns, value_vars=year_columns, var_name="year", value_name="value_raw")
        parsed = [parse_measure(value) for value in frame["value_raw"]]
        frame["value"] = [item[0] for item in parsed]
        frame["observation_flag"] = [item[1] for item in parsed]
        frame["suppressed"] = frame["observation_flag"].eq("suppressed")
        frame.loc[frame["suppressed"], "value"] = None
    return frame


def load_manual(dataset: dict) -> Path | None:
    folder = data_dir("raw", "manual", dataset["id"])
    folder.mkdir(parents=True, exist_ok=True)
    readme = folder / "README.md"
    if not readme.exists():
        readme.write_text(dataset.get("manual_instructions", "Place the source file in this folder.\n"), encoding="utf-8")
    files = [path for path in folder.iterdir() if path.is_file() and path.name != "README.md" and not path.name.startswith(".")]
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    if not files:
        if out.exists():
            return out
        return None
    frames = []
    for path in files:
        if path.suffix.lower() in {".xlsx", ".xls"}:
            frame = _read_excel(path)
        elif path.suffix.lower() == ".csv":
            frame = _read_delimited(path)
        else:
            continue
        frame["source_file"] = path.name
        frame["source_id"] = dataset["id"]
        frame["observation_class"] = dataset.get("observation_class", "directly_observed")
        frames.append(frame)
    if not frames:
        return None
    pd.concat(frames, ignore_index=True).to_parquet(out, index=False)
    return out


def load_road_inventory(dataset: dict, *, force: bool = False) -> Path:
    if not force and _silver_is_fresh(dataset["id"]):
        LOGGER.info("reusing silver extract %s", dataset["id"])
        return data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    url = dataset["resources"][0]["url"]
    destination = data_dir("raw", dataset["id"]) / "dgtl_road_atlas.gdb.zip"
    download(url, destination, dataset_id=dataset["id"], reference_period=dataset.get("reference_periods"), force=force)
    inventory = []
    try:
        import pyogrio

        layers = pyogrio.list_layers(destination)
        for name, geometry_type in layers:
            inventory.append({"layer": name, "geometry_type": geometry_type, "source_file": destination.name})
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Road atlas downloaded but its layers could not be listed: {exc}") from exc
    frame = pd.DataFrame(inventory)
    frame["source_id"] = dataset["id"]
    frame["observation_class"] = "directly_observed"
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    frame.to_parquet(out, index=False)
    return out


def load_regional_districts(dataset: dict, *, force: bool = False) -> Path:
    if not force and _silver_is_fresh(dataset["id"]):
        LOGGER.info("reusing silver extract %s", dataset["id"])
        return data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    url = (
        dataset["resources"][0]["url"]
        + "?service=WFS&version=2.0.0&request=GetFeature&typeNames=pub:WHSE_LEGAL_ADMIN_BOUNDARIES.ABMS_REGIONAL_DISTRICTS_SP&outputFormat=application/json"
    )
    destination = data_dir("raw", dataset["id"]) / "regional_districts.geojson"
    try:
        download(url, destination, dataset_id=dataset["id"], reference_period="current", force=force, timeout=180)
        import geopandas as gpd

        frame = gpd.read_file(destination)
        spatial = data_dir("spatial")
        if not frame.empty:
            frame = frame.copy()
            frame["geometry_valid"] = frame.geometry.is_valid
            frame["geometry_empty"] = frame.geometry.is_empty
            gpkg = spatial / "bc_regional_district.gpkg"
            if gpkg.exists():
                gpkg.unlink()
            frame.to_file(gpkg, driver="GPKG")
            frame.to_parquet(spatial / "bc_regional_district.parquet", index=False)
        attributes = pd.DataFrame(frame.drop(columns="geometry", errors="ignore"))
        attributes["source_id"] = dataset["id"]
        attributes["observation_class"] = dataset.get("observation_class", "directly_observed")
        out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
        attributes.to_parquet(out, index=False)
        return out
    except Exception as exc:  # noqa: BLE001
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"Regional district boundary download failed: {exc}") from exc


def probe_optional_url(url: str) -> bool:
    try:
        response = requests.head(url, timeout=30, allow_redirects=True, headers={"User-Agent": settings()["http"]["user_agent"]})
        return response.status_code == 200 and "text/html" not in response.headers.get("content-type", "")
    except requests.RequestException:
        return False
