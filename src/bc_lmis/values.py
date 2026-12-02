"""Parsing helpers that keep suppressed and missing values distinct from zero."""

from __future__ import annotations

import math
import re
from typing import Any

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_FOOTNOTE = re.compile(r"(?<=\d)\s*[A-Za-z]+$")

SUPPRESSED = {"x", "f", "..", "...", "n/a", "na"}
MISSING = {"", "-", "–", "—", "null", "none", "nan"}


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = _TAG.sub("", str(value))
    text = text.replace("\xa0", " ").replace("&amp;", "&")
    text = _WS.sub(" ", text).strip()
    if text.lower() in MISSING or text in {"...", ".."}:
        return None
    return text or None


def parse_measure(value: Any) -> tuple[float | None, str]:
    """Return (number, flag).

    flag is one of: observed, suppressed, missing, revised.
    A literal zero is observed. Suppressed and missing stay null.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None, "missing"
    if isinstance(value, bool):
        return None, "missing"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, float) and math.isnan(value):
            return None, "missing"
        return float(value), "observed"
    text = clean_text(value)
    if text is None:
        raw = str(value).strip().lower()
        if raw in SUPPRESSED or raw in {"...", ".."}:
            return None, "suppressed"
        return None, "missing"
    token = text.lower().replace(" ", "")
    if token in SUPPRESSED:
        return None, "suppressed"
    revised = False
    if re.search(r"\d[rR]$", text) or text.endswith("<r>"):
        revised = True
    numeric = text.replace(",", "").replace(" ", "")
    numeric = re.sub(r"[rR]$", "", numeric)
    numeric = _FOOTNOTE.sub("", numeric)
    try:
        number = float(numeric)
    except ValueError:
        return None, "suppressed" if token[:1] in {"x", "f"} else "missing"
    return number, "revised" if revised else "observed"


def apply_status(number: float | None, flag: str, status: Any) -> tuple[float | None, str]:
    """A suppressed status overrides a published number, including zero."""
    token = (clean_text(status) or "").lower()
    if token in SUPPRESSED or token in {"x", "f"}:
        return None, "suppressed"
    # E and D are "use with caution" grades. A–C are acceptable grades and stay observed.
    # p is preliminary. The original status text is kept on the row.
    if token in {"e", "d", "p"} and number is not None and flag == "observed":
        return number, "caution"
    return number, flag


SCALAR_FACTORS = {
    "units": 1.0,
    "unit": 1.0,
    "tens": 10.0,
    "hundreds": 100.0,
    "thousands": 1_000.0,
    "millions": 1_000_000.0,
    "billions": 1_000_000_000.0,
}


def scale_value(number: float | None, scalar_label: Any) -> float | None:
    if number is None:
        return None
    label = (clean_text(scalar_label) or "units").lower()
    factor = SCALAR_FACTORS.get(label, 1.0)
    return number * factor


def snake(name: str) -> str:
    text = clean_text(name) or ""
    text = text.replace("%", " percent ")
    text = re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_").lower()
    return text or "column"


def normalize_geo_name(value: Any) -> str:
    text = (clean_text(value) or "").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"\([^)]*\)", " ", text)
    for suffix in (
        "british columbia",
        "b.c.",
        "bc",
        "canada",
    ):
        text = re.sub(rf",?\s*{re.escape(suffix)}\s*$", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return _WS.sub(" ", text).strip()
