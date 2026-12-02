"""Aggregation that keeps an all-missing group missing.

A suppressed source value is null. Summing a group of nulls must stay null
rather than become zero.
"""

from __future__ import annotations

import pandas as pd


def sum_preserving_missing(frame: pd.DataFrame, group_columns: list[str], value_column: str) -> pd.DataFrame:
    grouped = frame.groupby(group_columns, dropna=False)[value_column].sum(min_count=1)
    return grouped.reset_index()
