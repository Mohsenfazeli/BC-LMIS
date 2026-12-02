"""NOC and NAICS helpers.

The hub keeps the classification version that arrived with each file. It does
not invent a crosswalk between NOC 2011 and later vintages.
"""

from __future__ import annotations

import re

import pandas as pd

from bc_lmis.values import clean_text


def split_noc(value) -> tuple[str | None, str | None]:
    text = clean_text(value)
    if not text:
        return None, None
    match = re.match(r"#?([0-9]{4,5})\s*[-–]\s*(.+)", text)
    if match:
        return match.group(1), match.group(2).strip()
    code = re.fullmatch(r"#?([0-9]{4,5})", text)
    if code:
        return code.group(1), None
    return None, text


def naics_digits(value, digits: int) -> str | None:
    text = re.sub(r"\D", "", "" if value is None else str(value))
    if len(text) < digits:
        return None
    return text[:digits]


def rollup_naics(frame: pd.DataFrame, code_column: str, value_column: str, digits: int) -> pd.DataFrame:
    work = frame.copy()
    work["naics_rollup"] = work[code_column].map(lambda value: naics_digits(value, digits))
    grouped = work.groupby("naics_rollup", dropna=False)[value_column].sum(min_count=1)
    return grouped.reset_index()
