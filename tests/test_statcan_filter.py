import pandas as pd

from bc_lmis.ingestion.statcan import _apply_start, _measure_pairs, mark_british_columbia


def test_nested_population_centre_rows_stay_with_their_bc_parent():
    frame = pd.DataFrame(
        {
            "REF_DATE": ["2021", "2021", "2021", "2021"],
            "GEO": ["Canada", "Canada", "Canada", "Canada"],
            "DGUID": ["2021A000011124"] * 4,
            "area": [
                "Victoria, British Columbia (CMA)",
                "Rural area",
                "Alma, Quebec (CA)",
                "Rural area",
            ],
            "note": pd.Series(["keep", None, 2.0, "x"], dtype=object),
        }
    )
    marked = mark_british_columbia(frame)
    assert marked["bc_keep"].tolist() == [True, True, False, False]


def test_symbol_columns_pair_with_the_measure_before_them():
    ids, measures = _measure_pairs(
        ["REF_DATE", "GEO", "Gender (3):Total - Gender[1]", "Symbol", "Gender (3):Men+[2]", "Symbol.1"]
    )
    assert ids == ["REF_DATE", "GEO"]
    assert measures == [("Gender (3):Total - Gender[1]", "Symbol"), ("Gender (3):Men+[2]", "Symbol.1")]


def test_parent_carries_across_chunks():
    state = {"parent": None, "parent_is_bc": False}
    first = pd.DataFrame(
        {
            "REF_DATE": ["2021"],
            "GEO": ["Canada"],
            "DGUID": ["2021A000011124"],
            "area": ["Victoria, British Columbia (CMA)"],
        }
    )
    second = pd.DataFrame(
        {
            "REF_DATE": ["2021"],
            "GEO": ["Canada"],
            "DGUID": ["2021A000011124"],
            "area": ["Rural area"],
        }
    )
    assert bool(mark_british_columbia(first, state)["bc_keep"].iloc[0]) is True
    assert bool(mark_british_columbia(second, state)["bc_keep"].iloc[0]) is True


def test_start_date_keeps_2021_census_and_drops_earlier_months():
    annual = _apply_start(pd.DataFrame({"ref_date": ["2016", "2021"]}), "2021-01-01")
    monthly = _apply_start(pd.DataFrame({"ref_date": ["2020-12", "2021-01", "2021-11"]}), "2021-01-01")
    assert annual["ref_date"].tolist() == ["2021"]
    assert monthly["ref_date"].tolist() == ["2021-01", "2021-11"]
