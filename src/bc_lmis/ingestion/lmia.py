"""Positive and negative Labour Market Impact Assessment employer lists.

Location is matched only to a census subdivision. A city name is not treated
as evidence that the employer is in a particular rural dissemination block.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd
import requests

from bc_lmis.config import data_dir, settings
from bc_lmis.geography.match import build_name_index, match_frame
from bc_lmis.http_client import download
from bc_lmis.values import clean_text, parse_measure, snake

LOGGER = logging.getLogger("bc_lmis.lmia")
PACKAGE_API = "https://open.canada.ca/data/api/3/action/package_show?id={package_id}"


def list_resources(package_id: str) -> list[dict]:
    response = requests.get(
        PACKAGE_API.format(package_id=package_id),
        timeout=60,
        headers={"User-Agent": settings()["http"]["user_agent"]},
    )
    response.raise_for_status()
    payload = response.json()
    resources = payload["result"]["resources"]
    kept = []
    start_year = int(settings()["data_start"][:4])
    for resource in resources:
        url = resource.get("url") or ""
        if url.startswith("/"):
            url = "https://open.canada.ca" + url
        name = resource.get("name") or ""
        language_value = resource.get("language") or ""
        if isinstance(language_value, list):
            language_value = " ".join(str(item) for item in language_value)
        language = str(language_value).lower()
        if language.startswith("fr") or re.search(r"(_fr\.|_f\.xlsx|french)", url + name, re.I):
            continue
        if not language.startswith("en") and not re.search(r"(_en\.|_e\.xlsx)", url, re.I):
            if language and not language.startswith("en"):
                continue
        year_match = re.search(r"(20\d{2})", name + " " + url)
        if not year_match or int(year_match.group(1)) < start_year:
            continue
        if Path(url).suffix.lower() not in {".xlsx", ".xls", ".csv"}:
            continue
        kept.append({**resource, "url": url})
    return kept


def _read_csv(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(path, dtype=str, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise RuntimeError(f"Could not decode {path.name}") from last_error


def _header_and_title(path: Path) -> tuple[pd.DataFrame, str]:
    if path.suffix.lower() == ".csv":
        return _read_csv(path), ""
    book = pd.ExcelFile(path)
    sheet = book.sheet_names[0]
    preview = pd.read_excel(book, sheet, header=None, nrows=8)
    title = clean_text(preview.iat[0, 0]) or ""
    header_row = 0
    for index, row in preview.iterrows():
        labels = [str(value).strip().lower() for value in row.tolist()]
        if any("province" in label for label in labels):
            header_row = int(index)
            break
    frame = pd.read_excel(book, sheet, header=header_row, dtype=str)
    return frame, title


def _noc_version(title: str, filename: str) -> str | None:
    blob = f"{title} {filename}"
    match = re.search(r"NOC\s*(20\d{2}|2011)", blob, re.I)
    return match.group(1) if match else None


def _split_occupation(value) -> tuple[str | None, str | None]:
    text = clean_text(value)
    if not text:
        return None, None
    match = re.match(r"([0-9]{4,5})\s*[-–]\s*(.+)", text)
    if match:
        return match.group(1), match.group(2).strip()
    return None, text


def _city_from_address(address) -> str | None:
    text = clean_text(address)
    if not text or "," not in text:
        return None
    city = text.split(",")[0]
    return clean_text(city)


def standardize(frame: pd.DataFrame, *, decision: str, source_name: str, title: str, quarter: str | None) -> pd.DataFrame:
    renamed = frame.rename(columns={column: snake(str(column)) for column in frame.columns})
    province_col = _first(renamed, ("province_territory", "province"))
    stream_col = _first(renamed, ("program_stream", "stream"))
    employer_col = _first(renamed, ("employer", "employer_name"))
    address_col = _first(renamed, ("address", "business_address"))
    occupation_col = _first(renamed, ("occupation", "occupations"))
    positions_col = _first(renamed, ("approved_positions", "positions", "number_of_positions"))
    city_col = _first(renamed, ("city", "municipality"))
    out = pd.DataFrame()
    out["decision"] = decision
    out["reference_period"] = quarter
    out["province"] = renamed[province_col] if province_col else None
    out["program_stream"] = renamed[stream_col] if stream_col else None
    out["employer"] = renamed[employer_col] if employer_col else None
    out["address"] = renamed[address_col] if address_col else None
    out["occupation_text"] = renamed[occupation_col] if occupation_col else None
    parsed_occ = [_split_occupation(value) for value in out["occupation_text"]]
    out["noc_code"] = [item[0] for item in parsed_occ]
    out["noc_title"] = [item[1] for item in parsed_occ]
    out["noc_version"] = _noc_version(title, source_name)
    positions = [parse_measure(value) for value in (renamed[positions_col] if positions_col else [])]
    out["approved_positions"] = [item[0] for item in positions] if positions else None
    out["observation_flag"] = [item[1] for item in positions] if positions else "missing"
    out["suppressed"] = out["observation_flag"].eq("suppressed") if positions else False
    out.loc[out["suppressed"] == True, "approved_positions"] = None  # noqa: E712
    if city_col:
        out["city"] = renamed[city_col].map(clean_text)
    else:
        out["city"] = out["address"].map(_city_from_address)
    out["source_file"] = source_name
    out["source_title"] = title
    province = out["province"].astype(str).str.lower()
    out = out[province.str.contains("british columbia", na=False)].copy()
    out["source_id"] = f"lmia_{decision}"
    out["observation_class"] = "directly_observed"
    out["geographic_note"] = "Employer municipality only. Not a rural-block assignment."
    return out.reset_index(drop=True)


def _first(frame: pd.DataFrame, names: tuple[str, ...]) -> str | None:
    for name in names:
        if name in frame.columns:
            return name
    return None


def _quarter(name: str) -> str | None:
    match = re.search(r"(20\d{2})\s*Q([1-4])", name, re.I)
    if not match:
        return None
    return f"{match.group(1)}-Q{match.group(2)}"


def attach_geography(frame: pd.DataFrame) -> pd.DataFrame:
    lookup_path = data_dir("processed", "silver", "geography") / "dim_geography.parquet"
    if frame.empty or not lookup_path.exists():
        frame["match_quality"] = "unmatched"
        frame["matched_uid"] = None
        frame["matched_geo_level"] = None
        frame["analytical_geo_category"] = None
        frame["statcan_rural"] = None
        return frame
    from bc_lmis.geography.build import enrich_subdivision_names

    enrich_subdivision_names()
    dimension = pd.read_parquet(lookup_path)
    subdivisions = dimension[dimension["geo_level"] == "csd"][["geo_uid", "geo_name"]].drop_duplicates()
    index = build_name_index(subdivisions, "geo_uid", "geo_name")
    matched = match_frame(frame, "city", index)
    return matched


def load_lmia(dataset: dict, *, force: bool = False) -> Path:
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    raw = data_dir("raw", dataset["id"])
    if not force and out.exists() and out.stat().st_size > 0 and raw.exists():
        raw_times = [path.stat().st_mtime for path in raw.glob("*") if path.is_file()]
        if raw_times and out.stat().st_mtime >= max(raw_times):
            LOGGER.info("reusing silver extract %s", dataset["id"])
            return out
    frames = []
    for resource in list_resources(dataset["package_id"]):
        filename = Path(resource["url"]).name
        destination = data_dir("raw", dataset["id"]) / filename
        try:
            download(
                resource["url"],
                destination,
                dataset_id=dataset["id"],
                reference_period=_quarter(resource.get("name") or filename),
                file_version=filename,
                force=force,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("LMIA file skipped %s: %s", filename, exc)
            continue
        try:
            table, title = _header_and_title(destination)
            standard = standardize(
                table,
                decision=dataset["decision"],
                source_name=filename,
                title=title,
                quarter=_quarter(resource.get("name") or filename),
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("LMIA file skipped %s: %s", filename, exc)
            continue
        frames.append(standard)
        LOGGER.info("LMIA %s BC rows %s", filename, len(standard))
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not combined.empty:
        combined = combined.drop_duplicates()
    combined = attach_geography(combined)
    out = data_dir("processed", "silver") / f"{dataset['id']}.parquet"
    combined.to_parquet(out, index=False)
    return out
