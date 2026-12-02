"""Display names for geographies stored with footnote digits and double hyphens."""

from __future__ import annotations

import re

_FOOTNOTE = re.compile(r"([A-Za-z\)])\d+$")
_SPACE = re.compile(r"\s+")
_SALFE = re.compile(r"^(.*), British Columbia \[(CMA|CA|SLA)\]$")


def clean_name(value) -> str | None:
    if value is None:
        return None
    text = _SPACE.sub(" ", str(value).strip())
    if not text or text.lower() in {"nan", "none", "..."}:
        return None
    text = _FOOTNOTE.sub(r"\1", text)
    text = text.replace("--", "-").replace("—", "-")
    return text.strip() or None


def clean_region(value) -> str | None:
    text = clean_name(value)
    if text is None:
        return None
    for suffix in (", British Columbia", " British Columbia"):
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip(" ,")
    return text or None


def parse_salfe(value) -> tuple[str | None, str | None]:
    text = clean_name(value)
    if text is None:
        return None, None
    match = _SALFE.match(text)
    if not match:
        return text, None
    return match.group(1).strip(), match.group(2)


CATEGORY_LABELS = {
    "large_cma_urban": "Large CMA — Urban",
    "large_cma_rural": "Large CMA — Rural",
    "small_cma_urban": "Small CMA — Urban",
    "small_cma_rural": "Small CMA — Rural",
    "outside_cma_urban": "Outside CMA — Urban",
    "outside_cma_rural": "Outside CMA — Rural",
}

CATEGORY_ORDER = list(CATEGORY_LABELS)
