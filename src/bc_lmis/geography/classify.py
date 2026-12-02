"""Rural and urban analytical categories.

Statistics Canada's rural definition (outside population centres) is stored
separately from the six analytical categories. Those categories are a research
classification. They are not Temporary Foreign Worker Program eligibility rules.
"""

from __future__ import annotations

CATEGORIES = (
    "large_cma_urban",
    "large_cma_rural",
    "small_cma_urban",
    "small_cma_rural",
    "outside_cma_urban",
    "outside_cma_rural",
)


def statcan_settlement(popctr_code: str | None, rural_codes: set[str], urban_codes: set[str]) -> str | None:
    code = (popctr_code or "").strip()
    if not code or code in {"...", ".."}:
        return None
    if code in rural_codes:
        return "rural"
    if code in urban_codes:
        return "urban"
    return None


def cma_size(population: float | None, threshold: float) -> str | None:
    if population is None:
        return None
    return "large" if population >= threshold else "small"


def analytical_category(
    *,
    in_cma: bool,
    cma_population: float | None,
    threshold: float,
    settlement: str | None,
) -> str | None:
    if settlement not in {"rural", "urban"}:
        return None
    if in_cma:
        size = cma_size(cma_population, threshold)
        if size is None:
            return None
        prefix = "large_cma" if size == "large" else "small_cma"
    else:
        prefix = "outside_cma"
    return f"{prefix}_{settlement}"


def da_rural_profile(populations: list[float | None], settlements: list[str | None]) -> dict:
    """Population share and area class for one dissemination area.

    Suppressed or missing block populations are excluded from the share.
    A true zero remains in the share. The area class uses classified blocks.
    """
    rural_pop = 0.0
    urban_pop = 0.0
    known_pop = 0.0
    missing_pop_blocks = 0
    rural_blocks = 0
    urban_blocks = 0
    unclassified_blocks = 0
    for population, settlement in zip(populations, settlements, strict=True):
        if settlement == "rural":
            rural_blocks += 1
        elif settlement == "urban":
            urban_blocks += 1
        else:
            unclassified_blocks += 1
            continue
        if population is None:
            missing_pop_blocks += 1
            continue
        known_pop += population
        if settlement == "rural":
            rural_pop += population
        else:
            urban_pop += population
    if known_pop > 0:
        share = rural_pop / known_pop
        if rural_pop == known_pop:
            population_class = "fully_rural"
        elif urban_pop == known_pop:
            population_class = "fully_urban"
        else:
            population_class = "mixed"
    else:
        share = None
        if rural_blocks and not urban_blocks:
            population_class = "fully_rural"
        elif urban_blocks and not rural_blocks:
            population_class = "fully_urban"
        elif rural_blocks and urban_blocks:
            population_class = "mixed"
        else:
            population_class = "unclassified"
    return {
        "rural_population": rural_pop if known_pop or rural_blocks or urban_blocks else None,
        "urban_population": urban_pop if known_pop or rural_blocks or urban_blocks else None,
        "classified_population": known_pop if known_pop or rural_blocks or urban_blocks else None,
        "rural_population_share": share,
        "area_class": population_class,
        "rural_blocks": rural_blocks,
        "urban_blocks": urban_blocks,
        "unclassified_blocks": unclassified_blocks,
        "blocks_with_missing_population": missing_pop_blocks,
    }
