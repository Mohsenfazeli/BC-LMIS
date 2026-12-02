"""Statistics Canada GeoSuite attribute and boundary service.

The 2021 Geographic Attribute File is exposed, one parent geography at a time,
by the public GeoSuite application. Boundary geometry is read from the
Geosuite2021 map service. Both are official Statistics Canada services.
"""

from __future__ import annotations

import logging
import time
from urllib.parse import urlencode

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import shape

from bc_lmis.config import geography_config, settings
from bc_lmis.values import clean_text, parse_measure

LOGGER = logging.getLogger("bc_lmis.geosuite")


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": settings()["http"]["user_agent"],
            "X-Requested-With": "XMLHttpRequest",
        }
    )
    return session


def fetch_attributes(parent_level: str, child_level: str, parent_dguid: str) -> pd.DataFrame:
    cfg = settings()
    url = cfg["geosuite"]["attribute_url"].format(
        year=cfg["census_vintage"],
        parent_level=parent_level,
        child_level=child_level,
        parent_dguid=parent_dguid,
    )
    page_size = int(cfg["geosuite"]["attribute_page_size"])
    session = _session()
    rows: list[dict] = []
    skip = 0
    total = None
    while True:
        payload = {"$top": str(page_size), "$skip": str(skip), "$inlinecount": "allpages"}
        data = _post_json(session, url, payload)
        batch = data.get("value") or []
        if total is None:
            total = int(data.get("odata.count") or len(batch))
        rows.extend(batch)
        skip += len(batch)
        LOGGER.info("%s/%s %s/%s", child_level, total, skip, parent_dguid)
        if not batch or skip >= total:
            break
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return _parse_attribute_frame(frame)


def _post_json(session: requests.Session, url: str, payload: dict) -> dict:
    retries = int(settings()["http"]["retries"])
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = session.post(url, data=payload, timeout=180)
            response.raise_for_status()
            text = response.content.decode("utf-8-sig")
            if not text.strip().startswith("{"):
                raise RuntimeError(text[:180])
            import json

            return json.loads(text)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(float(settings()["http"]["backoff_seconds"]) * attempt)
    raise RuntimeError(f"GeoSuite attribute request failed: {url} {last_error}") from last_error


def _parse_attribute_frame(frame: pd.DataFrame) -> pd.DataFrame:
    cleaned = frame.copy()
    for column in cleaned.columns:
        if pd.api.types.is_string_dtype(cleaned[column]) or cleaned[column].dtype == object:
            cleaned[column] = cleaned[column].map(clean_text)
    numeric_hints = ("POP", "DWELL", "LAND", "AREA")
    for column in list(cleaned.columns):
        upper = column.upper()
        if any(hint in upper for hint in numeric_hints):
            parsed = [parse_measure(value) for value in frame[column]]
            cleaned[f"{column}_num"] = [item[0] for item in parsed]
            cleaned[f"{column}_flag"] = [item[1] for item in parsed]
    return cleaned


def fetch_geojson(layer: int, where: str) -> gpd.GeoDataFrame:
    service = settings()["geosuite"]["map_service"]
    page_size = int(settings()["geosuite"]["geometry_page_size"])
    session = _session()
    frames = []
    offset = 0
    seen_ids: set[str] = set()
    while True:
        query = {
            "where": where,
            "outFields": "*",
            "returnGeometry": "true",
            "resultRecordCount": str(page_size),
            "resultOffset": str(offset),
            "outSR": "4326",
            "f": "geojson",
        }
        url = f"{service}/{layer}/query?{urlencode(query)}"
        response = session.get(url, timeout=180)
        response.raise_for_status()
        payload = response.json()
        if payload.get("error"):
            raise RuntimeError(f"GeoSuite layer {layer} query failed: {payload['error']}")
        features = payload.get("features") or []
        if features:
            first_id = (features[0].get("properties") or {}).get("DGuid")
            if first_id and first_id in seen_ids and offset > 0:
                LOGGER.warning("layer %s repeated a page at offset %s; stopping", layer, offset)
                break
            if first_id:
                seen_ids.add(first_id)
            frames.append(_features_to_frame(features))
        offset += len(features)
        LOGGER.info("layer %s geometries %s", layer, offset)
        if len(features) < page_size or offset > 200_000:
            break
    if not frames:
        return gpd.GeoDataFrame(columns=["dguid", "geometry"], geometry="geometry", crs="EPSG:4326")
    combined = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(combined, geometry="geometry", crs="EPSG:4326")


def _features_to_frame(features: list[dict]) -> pd.DataFrame:
    rows = []
    for feature in features:
        props = feature.get("properties") or {}
        dguid = props.get("DGuid") or props.get("DGUID") or props.get("Dguid")
        geom = feature.get("geometry")
        shape_geom = shape(geom) if geom else None
        rows.append(
            {
                "dguid": dguid,
                "geometry": shape_geom,
                "geometry_empty": shape_geom is None or shape_geom.is_empty,
                "geometry_valid": bool(shape_geom is not None and not shape_geom.is_empty and shape_geom.is_valid),
            }
        )
    return pd.DataFrame(rows)


def load_attribute_collections() -> dict[str, pd.DataFrame]:
    cfg = geography_config()
    settings_cfg = settings()
    parents = {
        "province": settings_cfg["province_dguid"],
        "canada": settings_cfg["canada_dguid"],
    }
    frames = {}
    for collection in cfg["collections"]:
        parent = parents[collection["parent"]]
        frame = fetch_attributes(collection["parent_level"], collection["child_level"], parent)
        if collection.get("filter_province") and not frame.empty and "PRCODE" in frame.columns:
            frame = frame[frame["PRCODE"].astype(str) == settings_cfg["province_code"]].copy()
        frames[collection["id"]] = frame
        LOGGER.info("collection %s rows %s", collection["id"], len(frame))
    return frames
