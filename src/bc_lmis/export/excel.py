"""Write the processed hub tables to Excel workbooks.

Excel allows 1,048,576 rows on a sheet. Tables larger than that are written
as separate workbooks that keep the original grain. Census labour is exported
at the published total for age, gender, and education, because the gold fact
drops those dimensions and the full cross-tab does not fit on a sheet.
Commuting exports the published non-zero flows. A zero in that table is a
place pair with no commuters, and there are millions of those pairs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import duckdb
from openpyxl import Workbook

from bc_lmis.config import output_dir
from bc_lmis.transformations.gold import database_path

EXCEL_DATA_ROW_LIMIT = 1_048_575
FILE_SIZE_LIMIT = 90 * 1024 * 1024
FETCH_SIZE = 20_000

FACT_COLUMNS = """
    source_id,
    observation_class,
    ref_date,
    dguid,
    geo_name,
    geo_level,
    measure_name,
    value,
    unit,
    suppressed,
    observation_flag
"""


@dataclass
class Sheet:
    name: str
    sql: str


@dataclass
class WorkbookJob:
    filename: str
    description: str
    sheets: list[Sheet]
    max_rows: int = EXCEL_DATA_ROW_LIMIT


@dataclass
class WrittenSheet:
    workbook: str
    sheet: str
    rows: int
    description: str = ""


def export_excel() -> Path:
    """Write workbooks under outputs/excel and return that directory."""
    database = database_path()
    if not database.exists():
        raise FileNotFoundError(
            f"No database at {database}. Run `python -m bc_lmis build` before exporting Excel."
        )
    destination = output_dir("excel")
    connection = duckdb.connect(str(database), read_only=True)
    try:
        written: list[WrittenSheet] = []
        for job in _jobs():
            written.extend(_write_job(connection, destination, job))
        _write_index(connection, destination, written)
        _write_readme(destination, written)
    finally:
        connection.close()
    return destination


def _jobs() -> list[WorkbookJob]:
    jobs = [
        WorkbookJob(
            "geography.xlsx",
            "2021 Census geography for British Columbia, including the block rural classification.",
            [
                Sheet("block_lookup", "SELECT * FROM bridge_geography ORDER BY dbuid"),
                Sheet(
                    "places",
                    """
                    SELECT * FROM dim_geography
                    WHERE geo_level IS DISTINCT FROM 'db'
                    ORDER BY geo_level, geo_name
                    """,
                ),
                Sheet(
                    "dissemination_areas",
                    """
                    SELECT * FROM silver_geo_da_rural_profile
                    ORDER BY dauid
                    """,
                ),
            ],
        ),
        WorkbookJob(
            "population.xlsx",
            "Census population characteristics and BC population estimates.",
            [Sheet("population", f"SELECT {FACT_COLUMNS} FROM fact_population ORDER BY source_id, ref_date, geo_name, measure_name")],
        ),
        WorkbookJob(
            "population_projections_2026_2035.xlsx",
            "BC population projections for 2026 to 2035. Age and gender are in measure_name.",
            [
                Sheet(
                    "projections",
                    f"""
                    SELECT {FACT_COLUMNS}
                    FROM fact_population_projections
                    WHERE substr(ref_date, 1, 4) BETWEEN '2026' AND '2035'
                    ORDER BY ref_date, geo_name, measure_name
                    """,
                )
            ],
        ),
        WorkbookJob(
            "population_projections_2036_2046.xlsx",
            "BC population projections for 2036 to 2046. Age and gender are in measure_name.",
            [
                Sheet(
                    "projections",
                    f"""
                    SELECT {FACT_COLUMNS}
                    FROM fact_population_projections
                    WHERE substr(ref_date, 1, 4) BETWEEN '2036' AND '2046'
                    ORDER BY ref_date, geo_name, measure_name
                    """,
                )
            ],
        ),
        WorkbookJob(
            "labour_force_survey.xlsx",
            "Labour Force Survey estimates for British Columbia.",
            [
                Sheet(
                    "labour_force",
                    f"""
                    SELECT {FACT_COLUMNS}
                    FROM fact_labour_force
                    WHERE source_id = 'labour_force_survey'
                    ORDER BY ref_date, geo_name, measure_name
                    """,
                )
            ],
        ),
        WorkbookJob(
            "small_area_labour_force.xlsx",
            "Small area labour force estimates (table 14-10-0480).",
            [
                Sheet(
                    "labour_force",
                    f"""
                    SELECT {FACT_COLUMNS}
                    FROM fact_labour_force
                    WHERE source_id = 'small_area_labour_force'
                    ORDER BY ref_date, geo_name, measure_name
                    """,
                )
            ],
        ),
        WorkbookJob(
            "census_labour_totals.xlsx",
            "2021 Census labour for the total age group, total gender, and total education. "
            "The full cross-tab is in the DuckDB database.",
            [
                Sheet(
                    "totals",
                    """
                    SELECT
                        ref_date,
                        geo_name,
                        dguid,
                        labour_force_status_8 AS labour_force_status,
                        statistics_3 AS statistic,
                        age_15a AS age,
                        gender_3 AS gender,
                        highest_certificate_diploma_or_degree_16 AS education,
                        value,
                        observation_flag,
                        suppressed
                    FROM silver_census_labour
                    WHERE lower(age_15a) LIKE 'total%'
                      AND lower(gender_3) LIKE 'total%'
                      AND lower(highest_certificate_diploma_or_degree_16) LIKE 'total%'
                    ORDER BY geo_name, labour_force_status, statistic
                    """,
                )
            ],
        ),
        WorkbookJob(
            "census_labour_by_age_gender.xlsx",
            "2021 Census labour by age and gender, for the total education category.",
            [
                Sheet(
                    "by_age_and_gender",
                    """
                    SELECT
                        ref_date,
                        geo_name,
                        dguid,
                        labour_force_status_8 AS labour_force_status,
                        statistics_3 AS statistic,
                        age_15a AS age,
                        gender_3 AS gender,
                        highest_certificate_diploma_or_degree_16 AS education,
                        value,
                        observation_flag,
                        suppressed
                    FROM silver_census_labour
                    WHERE lower(highest_certificate_diploma_or_degree_16) LIKE 'total%'
                    ORDER BY geo_name, age, gender, labour_force_status, statistic
                    """,
                )
            ],
        ),
        WorkbookJob(
            "commuting.xlsx",
            "2021 Census commuting flows with a non-zero number of commuters. Zero flows are omitted.",
            [
                Sheet(
                    "observed_flows",
                    """
                    SELECT
                        ref_date,
                        geo_name AS residence,
                        dguid AS residence_dguid,
                        place_of_work,
                        measure_name AS gender,
                        value AS commuters,
                        observation_flag,
                        suppressed
                    FROM silver_commuting
                    WHERE value IS NOT NULL AND value <> 0
                    ORDER BY residence, place_of_work, gender
                    """,
                )
            ],
        ),
        WorkbookJob(
            "business_counts_bc.xlsx",
            "BC Stats business counts by region, NAICS, and employment size.",
            [
                Sheet(
                    "business_counts",
                    """
                    SELECT
                        ref_date,
                        source_file,
                        GEOCODE AS geocode,
                        CSDName AS csd_name,
                        CSDType AS csd_type,
                        CDName AS cd_name,
                        ERName AS er_name,
                        NAICS2 AS naics2,
                        EMPSIZE AS employment_size,
                        value AS businesses,
                        suppressed,
                        observation_flag
                    FROM silver_bc_business_counts
                    ORDER BY ref_date, csd_name, naics2, employment_size
                    """,
                )
            ],
        ),
        WorkbookJob(
            "job_vacancies_and_wages.xlsx",
            "Job Vacancy and Wage Survey for British Columbia, with occupation and industry.",
            [
                Sheet(
                    "vacancies_and_wages",
                    """
                    SELECT
                        ref_date,
                        geo_name,
                        dguid,
                        national_occupational_classification AS occupation,
                        north_american_industry_classification_system_naics AS industry,
                        statistic,
                        measure_name,
                        value,
                        unit,
                        suppressed,
                        observation_flag,
                        product_id
                    FROM silver_job_vacancy_wage_survey
                    ORDER BY ref_date, geo_name, occupation, industry, measure_name
                    """,
                )
            ],
        ),
        WorkbookJob(
            "employment_insurance.xlsx",
            "Employment Insurance beneficiaries.",
            [Sheet("beneficiaries", f"SELECT {FACT_COLUMNS} FROM fact_ei_beneficiaries ORDER BY ref_date, geo_name, measure_name")],
        ),
        WorkbookJob(
            "income.xlsx",
            "2021 Census household and individual income.",
            [Sheet("income", f"SELECT {FACT_COLUMNS} FROM fact_income ORDER BY geo_name, measure_name")],
            max_rows=350_000,
        ),
        WorkbookJob(
            "lmia.xlsx",
            "Positive and negative LMIA decisions matched to a census subdivision. "
            "The match is the municipality only. It is not a rural-block assignment.",
            [
                Sheet(
                    "lmia",
                    """
                    SELECT
                        source_id,
                        observation_class,
                        province,
                        program_stream,
                        employer,
                        address,
                        city,
                        occupation_text,
                        noc_code,
                        noc_title,
                        approved_positions,
                        match_quality,
                        matched_uid,
                        matched_geo_level,
                        match_candidate_count,
                        geographic_note,
                        suppressed,
                        observation_flag,
                        source_file
                    FROM (
                        SELECT * FROM silver_lmia_positive
                        UNION ALL BY NAME
                        SELECT * FROM silver_lmia_negative
                    )
                    ORDER BY source_id, city, employer
                    """,
                )
            ],
        ),
        WorkbookJob(
            "occupational_outlook.xlsx",
            "BC Labour Market Outlook occupations, industries, and wages.",
            [
                Sheet(
                    "outlook",
                    """
                    SELECT
                        year,
                        geographic_area,
                        noc,
                        description,
                        industry,
                        variable,
                        value,
                        "1st_5_year_cagr",
                        "2nd_5_year_cagr",
                        "10_year_cagr",
                        job_bank_median_wage_rate_2024,
                        suppressed,
                        observation_flag,
                        source_file
                    FROM silver_bc_labour_market_outlook
                    ORDER BY year, geographic_area, noc, variable
                    """,
                )
            ],
        ),
        WorkbookJob(
            "local_area_profiles.xlsx",
            "BC Stats local area economic profiles.",
            [Sheet("profiles", f"SELECT {FACT_COLUMNS} FROM fact_local_economic_profiles ORDER BY ref_date, geo_name, measure_name")],
        ),
        WorkbookJob(
            "employment_assistance.xlsx",
            "BC employment and assistance caseloads.",
            [
                Sheet(
                    "caseloads",
                    """
                    SELECT
                        yr AS year,
                        mo AS month,
                        prggroup AS program_group,
                        program,
                        famtype AS family_type,
                        cases,
                        recips AS recipients,
                        depchld AS dependent_children,
                        heading,
                        element,
                        source_file
                    FROM silver_bc_employment_assistance
                    ORDER BY year, month, program
                    """,
                )
            ],
        ),
        WorkbookJob(
            "remoteness.xlsx",
            "2016 Index of Remoteness for British Columbia. This index is not published on the 2021 geography.",
            [Sheet("remoteness", f"SELECT {FACT_COLUMNS} FROM fact_remoteness ORDER BY geo_name, measure_name")],
        ),
        WorkbookJob(
            "dimensions.xlsx",
            "Occupation, time, and source dimensions.",
            [
                Sheet("occupation", "SELECT * FROM dim_occupation ORDER BY noc_code"),
                Sheet("time", "SELECT * FROM dim_time ORDER BY time_key"),
                Sheet("source", "SELECT * FROM dim_source ORDER BY source_id"),
            ],
        ),
    ]
    for year in ("2021", "2022", "2023", "2024", "2025", "2026"):
        jobs.append(
            WorkbookJob(
                f"business_counts_federal_{year}.xlsx",
                f"Canadian business counts for British Columbia in {year}, by location, NAICS, and employment size.",
                [
                    Sheet(
                        "business_counts",
                        f"""
                        SELECT
                            ref_date,
                            geo_name,
                            dguid,
                            employment_size,
                            north_american_industry_classification_system_naics AS naics,
                            measure_name,
                            value AS businesses,
                            unit,
                            suppressed,
                            observation_flag,
                            product_id
                        FROM silver_business_counts
                        WHERE substr(ref_date, 1, 4) = '{year}'
                        ORDER BY ref_date, geo_name, naics, employment_size
                        """,
                    )
                ],
            )
        )
    return jobs


def _write_job(connection: duckdb.DuckDBPyConnection, destination: Path, job: WorkbookJob) -> list[WrittenSheet]:
    grouped: dict[str, list[tuple[str, str, int]]] = {}
    for sheet in job.sheets:
        count = int(connection.execute(f"SELECT count(*) FROM ({sheet.sql})").fetchone()[0])
        parts = max(1, math.ceil(count / job.max_rows)) if count else 1
        if parts == 1:
            grouped.setdefault(job.filename, []).append((sheet.name, sheet.sql, count))
            continue
        width = len(str(parts))
        stem = job.filename.removesuffix(".xlsx")
        for part in range(parts):
            start = part * job.max_rows + 1
            stop = min((part + 1) * job.max_rows, count)
            filename = f"{stem}_part{part + 1:0{width}d}.xlsx"
            grouped.setdefault(filename, []).append((sheet.name, _page(sheet.sql, start, stop), stop - start + 1))
    written: list[WrittenSheet] = []
    for filename, sheets in grouped.items():
        path = destination / filename
        _write_workbook(connection, path, [(name, sql) for name, sql, _count in sheets])
        pieces = _split_oversized(connection, path, sheets)
        for piece_path, piece_sheets in pieces:
            for name, _sql, rows in piece_sheets:
                written.append(WrittenSheet(piece_path.name, name, rows, job.description))
    return written


def _page(sql: str, start: int, stop: int) -> str:
    return f"""
        SELECT * EXCLUDE (_excel_row)
        FROM (
            SELECT *, row_number() OVER () AS _excel_row
            FROM ({sql})
        )
        WHERE _excel_row BETWEEN {start} AND {stop}
    """


def _split_oversized(
    connection: duckdb.DuckDBPyConnection,
    path: Path,
    sheets: list[tuple[str, str, int]],
) -> list[tuple[Path, list[tuple[str, str, int]]]]:
    if not path.exists() or path.stat().st_size <= FILE_SIZE_LIMIT or len(sheets) != 1:
        return [(path, sheets)]
    name, sql, total = sheets[0]
    parts = max(2, math.ceil(path.stat().st_size / (80 * 1024 * 1024)))
    path.unlink()
    stem = path.stem
    width = len(str(parts))
    rows_per_part = math.ceil(total / parts)
    pieces: list[tuple[Path, list[tuple[str, str, int]]]] = []
    for part in range(parts):
        start = part * rows_per_part + 1
        stop = min((part + 1) * rows_per_part, total)
        if start > total:
            break
        part_path = path.with_name(f"{stem}_part{part + 1:0{width}d}.xlsx")
        part_sql = _page(sql, start, stop)
        _write_workbook(connection, part_path, [(name, part_sql)])
        pieces.append((part_path, [(name, part_sql, stop - start + 1)]))
    return pieces


def _write_workbook(connection: duckdb.DuckDBPyConnection, path: Path, sheets: list[tuple[str, str]]) -> list[int]:
    workbook = Workbook(write_only=True)
    counts: list[int] = []
    for name, sql in sheets:
        worksheet = workbook.create_sheet(_sheet_title(name))
        worksheet.freeze_panes = "A2"
        cursor = connection.execute(sql)
        columns = [item[0] for item in cursor.description]
        worksheet.append(columns)
        rows = 0
        while True:
            batch = cursor.fetchmany(FETCH_SIZE)
            if not batch:
                break
            for record in batch:
                worksheet.append([_cell(value) for value in record])
                rows += 1
        counts.append(rows)
    if not workbook.worksheets:
        workbook.create_sheet("empty")
    workbook.save(path)
    return counts


def _write_index(connection: duckdb.DuckDBPyConnection, destination: Path, written: list[WrittenSheet]) -> None:
    categories = connection.execute(
        """
        SELECT analytical_geo_category AS category,
               count(*) AS blocks,
               sum(population_2021) AS population_2021
        FROM bridge_geography
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()
    areas = connection.execute(
        """
        SELECT area_class,
               count(*) AS dissemination_areas,
               sum(classified_population) AS population_2021
        FROM silver_geo_da_rural_profile
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()
    workbook = Workbook(write_only=True)
    files = workbook.create_sheet("files")
    files.freeze_panes = "A2"
    files.append(["workbook", "sheet", "rows", "description"])
    for item in written:
        files.append([item.workbook, item.sheet, item.rows, item.description])
    categories_sheet = workbook.create_sheet("geography_categories")
    categories_sheet.append(["analytical_geo_category", "blocks", "population_2021"])
    for row in categories:
        categories_sheet.append(list(row))
    areas_sheet = workbook.create_sheet("dissemination_area_classes")
    areas_sheet.append(["area_class", "dissemination_areas", "population_2021"])
    for row in areas:
        areas_sheet.append(list(row))
    notes = workbook.create_sheet("notes")
    notes.append(["note"])
    for line in (
        "Suppressed values are blank. They are not zero.",
        "A published zero stays zero.",
        "Excel allows 1,048,576 rows per sheet. Larger tables are split across workbooks.",
        "Census labour in this folder is the total-education extract. The full cross-tab remains in data/processed/bc_lmis.duckdb.",
        "Commuting includes only non-zero flows. The published table also contains a zero for every other place pair.",
        "LMIA rows are matched to a census subdivision from the municipality name. analytical rural category is left empty on purpose.",
        "The Index of Remoteness uses 2016 geography.",
        "The full analytical database is data/processed/bc_lmis.duckdb.",
    ):
        notes.append([line])
    workbook.save(destination / "00_index.xlsx")


def _write_readme(destination: Path, written: list[WrittenSheet]) -> None:
    lines = [
        "# Excel output",
        "",
        "These workbooks are produced by `python -m bc_lmis export-excel` after `python -m bc_lmis build`.",
        "",
        "Start with `00_index.xlsx`. It lists every workbook, the six analytical geography categories, and the dissemination-area rural classes.",
        "",
        "Suppressed values are blank. A published zero stays zero.",
        "",
        "| Workbook | Sheet | Rows | Contents |",
        "|---|---|---:|---|",
    ]
    for item in written:
        lines.append(f"| `{item.workbook}` | {item.sheet} | {item.rows:,} | {item.description} |")
    lines.extend(
        [
            "",
            "Tables with more than 1,048,576 rows are split so each sheet stays inside Excel's limit. "
            "Census labour is the total-education extract, because the full age, gender, and education cross-tab is larger than one sheet and the gold fact does not keep those dimensions. "
            "The full tables remain in `data/processed/bc_lmis.duckdb`.",
            "",
        ]
    )
    (destination / "README.md").write_text("\n".join(lines), encoding="utf-8")


def _sheet_title(name: str) -> str:
    cleaned = name.translate(str.maketrans({":": " ", "\\": " ", "/": " ", "?": " ", "*": " ", "[": " ", "]": " "}))
    return cleaned[:31] or "sheet"


def _cell(value):
    if isinstance(value, float) and math.isnan(value):
        return None
    return value
