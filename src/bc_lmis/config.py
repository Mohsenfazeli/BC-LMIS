"""Load project configuration and resolve data directories."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def project_root() -> Path:
    return ROOT


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def geography_config() -> dict:
    return yaml.safe_load((ROOT / "config" / "geography.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def sources() -> dict:
    return yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8"))


def dataset_by_id(dataset_id: str) -> dict:
    for item in sources()["datasets"]:
        if item["id"] == dataset_id:
            return item
    raise KeyError(dataset_id)


def data_dir(*parts: str) -> Path:
    path = ROOT.joinpath("data", *parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def output_dir(*parts: str) -> Path:
    path = ROOT.joinpath("outputs", *parts)
    path.mkdir(parents=True, exist_ok=True)
    return path
