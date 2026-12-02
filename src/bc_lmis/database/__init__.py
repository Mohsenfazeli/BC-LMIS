"""Analytical database helpers.

The DuckDB file is built by the gold step. This package is the import path
for later applications that only need the database location.
"""

from bc_lmis.transformations.gold import build_gold, database_path

__all__ = ["build_gold", "database_path"]
