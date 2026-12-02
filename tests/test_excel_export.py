"""Excel export stays inside the spreadsheet row limit and keeps every source row."""

from openpyxl import load_workbook

from bc_lmis.export import excel as excel_export
from bc_lmis.export.excel import Sheet, WorkbookJob, _write_job


def _read(path, sheet):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(workbook[sheet].iter_rows(values_only=True))
    finally:
        workbook.close()
    return rows


def test_workbook_splits_when_a_sheet_exceeds_the_row_budget(tmp_path):
    connection = excel_export.duckdb.connect()
    connection.execute("CREATE TABLE items AS SELECT i AS n, 'row-' || i AS label FROM range(7) t(i)")
    job = WorkbookJob(
        "items.xlsx",
        "Seven items",
        [Sheet("items", "SELECT n, label FROM items ORDER BY n")],
        max_rows=3,
    )
    written = _write_job(connection, tmp_path, job)
    names = sorted(item.workbook for item in written)
    assert names == ["items_part1.xlsx", "items_part2.xlsx", "items_part3.xlsx"]
    recovered = []
    for item in written:
        rows = _read(tmp_path / item.workbook, "items")
        assert rows[0] == ("n", "label")
        recovered.extend(row[0] for row in rows[1:])
        assert item.rows == len(rows) - 1
    assert sorted(recovered) == list(range(7))


def test_oversized_file_is_split_without_dropping_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(excel_export, "FILE_SIZE_LIMIT", 200)
    connection = excel_export.duckdb.connect()
    connection.execute(
        "CREATE TABLE items AS SELECT i AS n, repeat('value', 20) AS label FROM range(30) t(i)"
    )
    job = WorkbookJob("wide.xlsx", "Wide rows", [Sheet("wide", "SELECT n, label FROM items ORDER BY n")])
    written = _write_job(connection, tmp_path, job)
    assert len(written) >= 2
    assert not (tmp_path / "wide.xlsx").exists()
    recovered = []
    for item in written:
        rows = _read(tmp_path / item.workbook, "wide")
        recovered.extend(row[0] for row in rows[1:])
    assert sorted(recovered) == list(range(30))


def test_blank_cells_stay_blank_for_missing_and_non_numeric_values(tmp_path):
    connection = excel_export.duckdb.connect()
    connection.execute("CREATE TABLE items (n DOUBLE, label VARCHAR)")
    connection.execute("INSERT INTO items VALUES (NULL, 'kept'), (?, 'missing')", [float("nan")])
    job = WorkbookJob("sparse.xlsx", "Sparse", [Sheet("sparse", "SELECT n, label FROM items ORDER BY label")])
    written = _write_job(connection, tmp_path, job)
    rows = _read(tmp_path / written[0].workbook, "sparse")
    assert rows[1] == (None, "kept")
    assert rows[2] == (None, "missing")
