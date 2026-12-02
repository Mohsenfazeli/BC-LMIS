import pandas as pd

from bc_lmis.geography.classify import analytical_category, da_rural_profile, statcan_settlement
from bc_lmis.geography.identifiers import csduid_from_parts, dauid_from_dbuid, eruid_from_parts
from bc_lmis.geography.match import build_name_index, match_name


def test_six_analytical_categories_and_statcan_flag_are_separate():
    rural = {"9959"}
    urban = {"0973", "0935"}
    assert statcan_settlement("9959", rural, urban) == "rural"
    assert statcan_settlement("0973", rural, urban) == "urban"
    assert statcan_settlement("...", rural, urban) is None
    assert analytical_category(in_cma=True, cma_population=397237, threshold=250000, settlement="urban") == "large_cma_urban"
    assert analytical_category(in_cma=True, cma_population=397237, threshold=250000, settlement="rural") == "large_cma_rural"
    assert analytical_category(in_cma=True, cma_population=222162, threshold=250000, settlement="urban") == "small_cma_urban"
    assert analytical_category(in_cma=True, cma_population=222162, threshold=250000, settlement="rural") == "small_cma_rural"
    assert analytical_category(in_cma=False, cma_population=None, threshold=250000, settlement="urban") == "outside_cma_urban"
    assert analytical_category(in_cma=False, cma_population=None, threshold=250000, settlement="rural") == "outside_cma_rural"
    assert analytical_category(in_cma=True, cma_population=None, threshold=250000, settlement="urban") is None


def test_dissemination_area_share_ignores_missing_population():
    profile = da_rural_profile([10, None, 4], ["rural", "rural", "urban"])
    assert profile["rural_population_share"] == 10 / 14
    assert profile["area_class"] == "mixed"
    zeros = da_rural_profile([10, None, 0], ["rural", "rural", "urban"])
    assert zeros["rural_population_share"] == 1.0
    assert zeros["area_class"] == "fully_rural"
    empty = da_rural_profile([None, None], ["rural", "rural"])
    assert empty["rural_population_share"] is None
    assert empty["area_class"] == "fully_rural"


def test_identifiers():
    assert dauid_from_dbuid("59010124005") == "59010124"
    assert csduid_from_parts("59", "01", "048") == "5901048"
    assert eruid_from_parts("59", "40") == "5940"


def test_municipality_match_does_not_invent_a_rural_block():
    index = build_name_index(
        pd.DataFrame({"geo_uid": ["5915022", "5915046"], "geo_name": ["Vancouver", "North Vancouver"]}),
        "geo_uid",
        "geo_name",
    )
    exact = match_name("Vancouver, British Columbia", index)
    assert exact["match_quality"] == "exact"
    assert exact["matched_uid"] == "5915022"
    ambiguous = match_name("North Vancouver", build_name_index(
        pd.DataFrame({"geo_uid": ["5915046", "5915051"], "geo_name": ["North Vancouver", "North Vancouver"]}),
        "geo_uid",
        "geo_name",
    ))
    assert ambiguous["match_quality"] == "ambiguous"
    assert ambiguous["matched_uid"] is None
    assert match_name("Not A Place", index)["match_quality"] == "unmatched"
