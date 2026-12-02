"""Federal source loaders."""

from bc_lmis.ingestion.lmia import load_lmia
from bc_lmis.ingestion.statcan import load_products

__all__ = ["load_lmia", "load_products"]
