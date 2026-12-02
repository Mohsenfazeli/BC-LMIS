import pandas as pd

from bc_lmis.transformations.aggregate import sum_preserving_missing
from bc_lmis.transformations.concordance import naics_digits, rollup_naics, split_noc


def test_all_missing_group_stays_missing():
    frame = pd.DataFrame({"area": ["A", "A", "B"], "value": [None, None, 0.0]})
    result = sum_preserving_missing(frame, ["area"], "value")
    assert result.loc[result["area"].eq("A"), "value"].isna().all()
    assert result.loc[result["area"].eq("B"), "value"].iloc[0] == 0.0


def test_noc_and_naics_parsing():
    assert split_noc("3111-Specialist physicians")[0] == "3111"
    assert split_noc("#00010")[0] == "00010"
    assert naics_digits("311410", 3) == "311"
    rolled = rollup_naics(pd.DataFrame({"naics": ["311410", "311420"], "value": [1.0, None]}), "naics", "value", 3)
    assert rolled.loc[rolled["naics_rollup"].eq("311"), "value"].iloc[0] == 1.0
