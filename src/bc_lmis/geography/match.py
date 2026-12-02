"""Geographic name matching with an explicit quality flag.

A municipality name or postal code is never promoted to a dissemination block
or to a rural analytical category.
"""

from __future__ import annotations

import difflib
from collections import defaultdict

import pandas as pd

from bc_lmis.values import normalize_geo_name

QUALITY = ("exact", "approximate", "ambiguous", "unmatched")


def build_name_index(frame: pd.DataFrame, uid_col: str, name_col: str) -> dict[str, list[str]]:
    index: dict[str, list[str]] = defaultdict(list)
    for uid, name in zip(frame[uid_col].astype(str), frame[name_col], strict=False):
        key = normalize_geo_name(name)
        if key and uid not in index[key]:
            index[key].append(uid)
    return dict(index)


def match_name(name: str | None, index: dict[str, list[str]], *, fuzzy_cutoff: float = 0.92) -> dict:
    key = normalize_geo_name(name)
    if not key:
        return {"match_quality": "unmatched", "matched_uid": None, "candidate_count": 0}
    hits = index.get(key, [])
    if len(hits) == 1:
        return {"match_quality": "exact", "matched_uid": hits[0], "candidate_count": 1}
    if len(hits) > 1:
        return {"match_quality": "ambiguous", "matched_uid": None, "candidate_count": len(hits)}
    close = difflib.get_close_matches(key, index.keys(), n=3, cutoff=fuzzy_cutoff)
    candidates: list[str] = []
    for item in close:
        candidates.extend(index[item])
    unique = list(dict.fromkeys(candidates))
    if len(unique) == 1:
        return {"match_quality": "approximate", "matched_uid": unique[0], "candidate_count": 1}
    if len(unique) > 1:
        return {"match_quality": "ambiguous", "matched_uid": None, "candidate_count": len(unique)}
    return {"match_quality": "unmatched", "matched_uid": None, "candidate_count": 0}


def match_frame(frame: pd.DataFrame, name_col: str, index: dict[str, list[str]]) -> pd.DataFrame:
    matches = [match_name(value, index) for value in frame[name_col]]
    out = frame.copy()
    out["match_quality"] = [item["match_quality"] for item in matches]
    out["matched_uid"] = [item["matched_uid"] for item in matches]
    out["match_candidate_count"] = [item["candidate_count"] for item in matches]
    out["matched_geo_level"] = [
        "csd" if item["match_quality"] in {"exact", "approximate"} else None for item in matches
    ]
    # Municipality matching stops at the census subdivision.
    out["analytical_geo_category"] = None
    out["statcan_rural"] = None
    return out
