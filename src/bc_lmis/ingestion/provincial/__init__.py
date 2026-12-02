"""Provincial source loaders."""

from bc_lmis.ingestion.provincial.loaders import (
    load_ckan,
    load_manual,
    load_regional_districts,
    load_road_inventory,
)

__all__ = ["load_ckan", "load_manual", "load_regional_districts", "load_road_inventory"]
