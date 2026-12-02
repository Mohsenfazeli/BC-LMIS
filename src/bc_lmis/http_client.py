"""Downloads with retries, checksums, and a bronze manifest."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from bc_lmis.config import data_dir, settings

LOGGER = logging.getLogger("bc_lmis.http")
MANIFEST = data_dir("raw", "_manifest") / "manifest.jsonl"


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": settings()["http"]["user_agent"]})
    return session


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def append_manifest(record: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_manifest() -> list[dict]:
    if not MANIFEST.exists():
        return []
    rows = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def latest_success(dataset_id: str, url: str) -> dict | None:
    found = None
    for row in read_manifest():
        if row.get("dataset_id") == dataset_id and row.get("source_url") == url and row.get("status") == "downloaded":
            found = row
    return found


def download(
    url: str,
    destination: Path,
    *,
    dataset_id: str,
    reference_period: str | None = None,
    file_version: str | None = None,
    force: bool = False,
    timeout: int | None = None,
) -> dict:
    """Save an unmodified source file and record its checksum.

    A cached file is reused unless force is set. Partial files are not promoted.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    cached = latest_success(dataset_id, url)
    if cached and not force and Path(cached["path"]).exists():
        LOGGER.info("cache hit %s", url)
        return cached

    cfg = settings()["http"]
    retries = int(cfg["retries"])
    backoff = float(cfg["backoff_seconds"])
    timeout = timeout or int(cfg["timeout_seconds"])
    temporary = destination.with_suffix(destination.suffix + ".partial")
    last_error = None
    session = _session()
    for attempt in range(1, retries + 1):
        try:
            with session.get(url, stream=True, timeout=timeout) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "text/html" in content_type and not url.endswith(".html"):
                    raise RuntimeError(f"HTML response instead of a data file from {url}")
                with temporary.open("wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            handle.write(chunk)
            if temporary.stat().st_size < 32:
                raise RuntimeError(f"Downloaded file is empty: {url}")
            temporary.replace(destination)
            record = {
                "dataset_id": dataset_id,
                "source_url": url,
                "path": str(destination),
                "downloaded_at": datetime.now(timezone.utc).isoformat(),
                "reference_period": reference_period,
                "file_version": file_version,
                "sha256": sha256(destination),
                "bytes": destination.stat().st_size,
                "status": "downloaded",
            }
            append_manifest(record)
            return record
        except Exception as exc:  # noqa: BLE001 - retry then record the failure
            last_error = exc
            temporary.unlink(missing_ok=True)
            LOGGER.warning("download attempt %s failed for %s: %s", attempt, url, exc)
            if attempt < retries:
                time.sleep(backoff * attempt)
    record = {
        "dataset_id": dataset_id,
        "source_url": url,
        "path": str(destination),
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "reference_period": reference_period,
        "file_version": file_version,
        "sha256": None,
        "bytes": 0,
        "status": "failed",
        "error": str(last_error),
    }
    append_manifest(record)
    raise RuntimeError(f"Download failed for {url}: {last_error}") from last_error
