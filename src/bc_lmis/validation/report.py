"""Validate processed geography and facts, then write a quality report.

Suppressed values are counted. They are not treated as zero.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from bc_lmis.config import data_dir, output_dir, settings


def _read(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_parquet(path)


def validate() -> dict:
    issues: list[str] = []
    silver = data_dir("processed", "silver")
    gold = data_dir("processed", "gold")
    lookup = _read(silver / "geography" / "block_lookup.parquet")
    profile = _read(silver / "geography" / "da_rural_profile.parquet")
    benchmarks = settings()["published_census_2021"]
    geography = {
        "blocks": int(len(lookup)),
        "missing_dguid": int(lookup["dguid"].isna().sum()) if "dguid" in lookup.columns else None,
        "duplicate_dbuid": int(lookup["dbuid"].duplicated().sum()) if "dbuid" in lookup.columns else None,
        "unclassified_blocks": int(lookup["analytical_geo_category"].isna().sum()) if "analytical_geo_category" in lookup.columns else None,
        "population": None,
        "rural_population": None,
        "population_gap": None,
        "rural_population_gap": None,
    }
    if not lookup.empty and "population_2021" in lookup.columns:
        population = lookup["population_2021"].sum(min_count=1)
        rural = lookup.loc[lookup["statcan_rural"] == True, "population_2021"].sum(min_count=1)  # noqa: E712
        geography["population"] = None if pd.isna(population) else float(population)
        geography["rural_population"] = None if pd.isna(rural) else float(rural)
        if geography["population"] is not None:
            geography["population_gap"] = geography["population"] - benchmarks["bc_population"]
            if abs(geography["population_gap"]) > 1:
                issues.append(
                    f"Block population {geography['population']:.0f} differs from published {benchmarks['bc_population']} "
                    f"by {geography['population_gap']:.0f}."
                )
        if geography["rural_population"] is not None:
            geography["rural_population_gap"] = geography["rural_population"] - benchmarks["bc_rural_population"]
            if abs(geography["rural_population_gap"]) > 1:
                issues.append(
                    f"Rural block population {geography['rural_population']:.0f} differs from published "
                    f"{benchmarks['bc_rural_population']} by {geography['rural_population_gap']:.0f}."
                )
        if geography["duplicate_dbuid"]:
            issues.append(f"{geography['duplicate_dbuid']} duplicate dissemination block identifiers.")
        if geography["missing_dguid"]:
            issues.append(f"{geography['missing_dguid']} blocks are missing a DGUID.")
        missing_parents = int((lookup["dauid"].eq("") | lookup["csduid"].eq("") | lookup["cduid"].eq("")).sum()) if not lookup.empty else 0
        geography["blocks_missing_parent_id"] = missing_parents
        if missing_parents:
            issues.append(f"{missing_parents} blocks are missing a DA, CSD, or CD identifier.")
    if not profile.empty:
        geography["da_fully_rural"] = int((profile["area_class"] == "fully_rural").sum())
        geography["da_fully_urban"] = int((profile["area_class"] == "fully_urban").sum())
        geography["da_mixed"] = int((profile["area_class"] == "mixed").sum())
        geography["da_unclassified"] = int((profile["area_class"] == "unclassified").sum())

    spatial_issues = _geometry_issues()
    issues.extend(spatial_issues["issues"])

    datasets = []
    for path in sorted(silver.glob("*.parquet")):
        frame = _read(path)
        suppressed = int(frame["suppressed"].sum()) if "suppressed" in frame.columns else 0
        coerced = 0
        if "suppressed" in frame.columns and "value" in frame.columns:
            coerced = int(((frame["suppressed"] == True) & frame["value"].notna()).sum())  # noqa: E712
            if coerced:
                issues.append(f"{path.stem} has {coerced} suppressed rows with a non-null value.")
        latest = None
        for column in ("ref_date", "year", "reference_period"):
            if column in frame.columns and frame[column].notna().any():
                latest = str(frame[column].dropna().astype(str).max())
                break
        missing_share = None
        if "value" in frame.columns and len(frame):
            missing_share = float(frame["value"].isna().mean())
        datasets.append(
            {
                "dataset": path.stem,
                "records": int(len(frame)),
                "suppressed": suppressed,
                "missing_value_share": missing_share,
                "latest_reference": latest,
                "suppressed_stored_as_zero": coerced,
            }
        )

    lmia = _read(silver / "lmia_positive.parquet")
    join_rate = None
    if not lmia.empty and "match_quality" in lmia.columns:
        matched = lmia["match_quality"].isin(["exact", "approximate"]).mean()
        join_rate = float(matched)
        if (lmia.get("analytical_geo_category") is not None) and lmia["analytical_geo_category"].notna().any():
            issues.append("LMIA rows were assigned an analytical rural category from a municipality match.")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "published_benchmark": benchmarks,
        "geography": geography,
        "spatial": spatial_issues["counts"],
        "datasets": datasets,
        "lmia_positive_csd_match_rate": join_rate,
        "issues": issues,
    }
    output = output_dir("quality_reports")
    (output / "latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output / "latest.md").write_text(_markdown(report), encoding="utf-8")
    return report


def _geometry_issues() -> dict:
    spatial = data_dir("spatial")
    counts = {}
    issues = []
    for path in sorted(spatial.glob("*.parquet")):
        try:
            frame = pd.read_parquet(path, columns=["geometry_valid", "geometry_empty"])
        except Exception:
            counts[path.stem] = {"records": None}
            continue
        invalid = int((~frame["geometry_valid"]).sum()) if "geometry_valid" in frame.columns else 0
        empty = int(frame["geometry_empty"].sum()) if "geometry_empty" in frame.columns else 0
        counts[path.stem] = {"records": int(len(frame)), "invalid": invalid, "empty": empty}
        if invalid:
            issues.append(f"{path.stem} has {invalid} invalid geometries.")
        if empty:
            issues.append(f"{path.stem} has {empty} empty geometries.")
    return {"counts": counts, "issues": issues}


def _markdown(report: dict) -> str:
    lines = [
        "# BC-LMIS data quality report",
        "",
        f"Generated {report['generated_at']}.",
        "",
        "## Geography",
        "",
    ]
    for key, value in report["geography"].items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Published 2021 Census benchmark", ""])
    for key, value in report["published_benchmark"].items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Spatial layers", ""])
    if not report["spatial"]:
        lines.append("- No spatial layers were available.")
    for name, counts in report["spatial"].items():
        lines.append(f"- {name}: {counts}")
    lines.extend(["", "## Dataset extracts", "", "| Dataset | Records | Suppressed | Missing value share | Latest reference |", "|---|---:|---:|---:|---|"])
    for row in report["datasets"]:
        share = "" if row["missing_value_share"] is None else f"{row['missing_value_share']:.1%}"
        lines.append(f"| {row['dataset']} | {row['records']} | {row['suppressed']} | {share} | {row['latest_reference'] or ''} |")
    rate = report["lmia_positive_csd_match_rate"]
    shown = "not available" if rate is None else f"{rate:.1%}"
    lines.extend(["", "## LMIA subdivision match rate", "", shown, "", "## Unresolved issues", ""])
    if report["issues"]:
        lines.extend(f"- {issue}" for issue in report["issues"])
    else:
        lines.append("- None recorded.")
    lines.append("")
    return "\n".join(lines)
