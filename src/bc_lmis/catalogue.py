"""Render the data catalogue from the source register."""

from __future__ import annotations

from bc_lmis.config import project_root, sources


def render_catalogue() -> str:
    lines = [
        "# BC-LMIS data catalogue",
        "",
        "This register is generated from `config/sources.yaml`. It covers datasets that are integrated automatically, datasets that need a manual file drop, and datasets that are not publicly available.",
        "",
        "Observation classes used in the hub:",
        "",
        "- Directly observed: a published count or rate from the source file.",
        "- Estimated: a modelled, small-area, or projected figure.",
        "- Regional context: a figure published for a larger geography than the community of interest.",
        "- Unavailable: no public file, and no synthetic substitute is created.",
        "",
        "Suppressed cells remain null. They are not stored as zero.",
        "",
    ]
    for dataset in sources()["datasets"]:
        lines.extend(
            [
                f"## {dataset['title']}",
                "",
                f"- Identifier: `{dataset['id']}`",
                f"- Owner: {dataset.get('owner')}",
                f"- Source: {dataset.get('source_url')}",
                f"- Public availability: {dataset.get('public_availability')}",
                f"- Internal government access required: {dataset.get('internal_access_required')}",
                f"- Geographic resolution: {dataset.get('geographic_resolution')}",
                f"- Occupational resolution: {dataset.get('occupational_resolution')}",
                f"- Industrial resolution: {dataset.get('industrial_resolution')}",
                f"- Reference periods: {dataset.get('reference_periods')}",
                f"- Update frequency: {dataset.get('frequency')}",
                f"- Download method: {dataset.get('download_method')}",
                f"- Observation class: {dataset.get('observation_class')}",
                f"- Policy applications: {dataset.get('policy_applications')}",
                f"- Limitations: {dataset.get('quality_limitations')}",
                "",
            ]
        )
    return "\n".join(lines)


def write_catalogue() -> None:
    path = project_root() / "docs" / "data_catalogue.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_catalogue(), encoding="utf-8")
