"""Run independent sources without letting one failure erase the others."""

from __future__ import annotations

import json
import logging
import traceback
from datetime import datetime, timezone

from bc_lmis.catalogue import write_catalogue
from bc_lmis.config import output_dir, sources
from bc_lmis.geography.build import build_geography, enrich_subdivision_names
from bc_lmis.ingestion.lmia import load_lmia
from bc_lmis.ingestion.provincial import load_ckan, load_manual, load_regional_districts, load_road_inventory
from bc_lmis.ingestion.statcan import load_products
from bc_lmis.transformations.gold import build_gold
from bc_lmis.validation.report import validate

LOGGER = logging.getLogger("bc_lmis")
STATUS_PATH = output_dir("quality_reports") / "pipeline_status.json"


def _load_status() -> dict:
    if STATUS_PATH.exists():
        return json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    return {"datasets": {}}


def _save_status(status: dict) -> None:
    STATUS_PATH.write_text(json.dumps(status, indent=2), encoding="utf-8")


def _run_one(dataset: dict, *, force: bool, geometries: bool) -> dict:
    loader = dataset.get("loader")
    started = datetime.now(timezone.utc).isoformat()
    if loader == "unavailable":
        return {"status": "unavailable", "started_at": started, "detail": dataset.get("quality_limitations")}
    if loader == "manual":
        path = load_manual(dataset)
        if path is None:
            return {"status": "manual_required", "started_at": started, "detail": dataset.get("manual_instructions")}
        return {"status": "success", "started_at": started, "output": str(path)}
    if loader == "geography":
        summary = build_geography(geometries=geometries, force=force)
        return {"status": "success", "started_at": started, "summary": summary}
    if loader == "statcan_wds":
        path = load_products(dataset, force=force)
        return {"status": "success", "started_at": started, "output": str(path)}
    if loader == "lmia":
        path = load_lmia(dataset, force=force)
        return {"status": "success", "started_at": started, "output": str(path)}
    if loader == "ckan":
        path = load_ckan(dataset, force=force)
        return {"status": "success", "started_at": started, "output": str(path)}
    if loader == "regional_districts":
        path = load_regional_districts(dataset, force=force)
        return {"status": "success", "started_at": started, "output": str(path)}
    if loader == "road_inventory":
        path = load_road_inventory(dataset, force=force)
        return {"status": "success", "started_at": started, "output": str(path)}
    raise KeyError(f"Unknown loader {loader}")


def run_pipeline(dataset_ids: list[str] | None = None, *, force: bool = False, geometries: bool = True, rebuild_gold: bool = True) -> dict:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    write_catalogue()
    selected = {item["id"] for item in sources()["datasets"]} if not dataset_ids else set(dataset_ids)
    unknown = selected - {item["id"] for item in sources()["datasets"]}
    if unknown:
        raise KeyError(f"Unknown datasets: {', '.join(sorted(unknown))}")
    status = _load_status()
    ordered = sorted(sources()["datasets"], key=lambda item: (item.get("priority", 9), item["id"]))
    for dataset in ordered:
        if dataset["id"] not in selected:
            continue
        LOGGER.info("starting %s", dataset["id"])
        try:
            result = _run_one(dataset, force=force, geometries=geometries)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("dataset failed: %s", dataset["id"])
            result = {
                "status": "failed",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "error": str(exc),
                "traceback": traceback.format_exc(limit=8),
            }
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
        result["title"] = dataset.get("title")
        status["datasets"][dataset["id"]] = result
        status["updated_at"] = result["finished_at"]
        _save_status(status)
    if rebuild_gold:
        try:
            enrich_subdivision_names()
            database = build_gold()
            status["gold"] = {"status": "success", "database": str(database), "finished_at": datetime.now(timezone.utc).isoformat()}
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("gold build failed")
            status["gold"] = {"status": "failed", "error": str(exc)}
        try:
            report = validate()
            status["validation"] = {"status": "success", "issues": len(report["issues"])}
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("validation failed")
            status["validation"] = {"status": "failed", "error": str(exc)}
        _save_status(status)
    return status
