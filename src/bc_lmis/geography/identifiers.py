"""Standard geographic identifiers derived from 2021 Census codes."""

from __future__ import annotations

import re


def canonical_code(value) -> str:
    """Compare census codes that sometimes arrive with leading zeros."""
    if value is None:
        return ""
    text = str(value).strip()
    if text.isdigit():
        return text.lstrip("0") or "0"
    return text


def digits(value) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return re.sub(r"\D", "", text)


def dbuid_from(value) -> str:
    return digits(value).zfill(11)[-11:] if digits(value) else ""


def dauid_from_dbuid(dbuid: str) -> str:
    """2021 DBUID is the 8-digit DAUID plus a 3-digit block code."""
    code = digits(dbuid)
    if len(code) < 8:
        return ""
    return code[:8]


def csduid_from_parts(province: str, census_division: str, census_subdivision: str) -> str:
    pr = digits(province).zfill(2)[-2:]
    cd = digits(census_division).zfill(2)[-2:]
    csd = digits(census_subdivision).zfill(3)[-3:]
    if not (pr and cd and csd):
        return ""
    return f"{pr}{cd}{csd}"


def cduid_from_parts(province: str, census_division: str) -> str:
    pr = digits(province).zfill(2)[-2:]
    cd = digits(census_division).zfill(2)[-2:]
    if not (pr and cd):
        return ""
    return f"{pr}{cd}"


def eruid_from_parts(province: str, economic_region: str) -> str:
    pr = digits(province).zfill(2)[-2:]
    er = digits(economic_region).zfill(2)[-2:]
    if not (pr and er):
        return ""
    return f"{pr}{er}"


def trailing_uid(text) -> str:
    if text is None:
        return ""
    match = re.search(r"\((\d{4,11})\)\s*$", str(text).strip())
    return match.group(1) if match else ""


def is_bc_dguid(dguid: str | None) -> bool:
    if not dguid:
        return False
    code = str(dguid)
    return any(
        token in code
        for token in (
            "A000259",
            "A000359",
            "A000559",
            "S050059",
            "S050259",
            "S051259",
            "S051359",
        )
    )
