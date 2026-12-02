from bc_lmis.values import apply_status, normalize_geo_name, parse_measure, scale_value


def test_zero_is_observed_and_suppression_is_not_zero():
    assert parse_measure("0") == (0.0, "observed")
    assert parse_measure(0) == (0.0, "observed")
    assert parse_measure("F")[0] is None
    assert parse_measure("...")[1] == "suppressed"
    assert parse_measure("1,530")[0] == 1530
    assert parse_measure("-")[1] == "missing"
    number, flag = apply_status(0.0, "observed", "x")
    assert number is None
    assert flag == "suppressed"


def test_scale_does_not_turn_suppression_into_zero():
    assert scale_value(None, "thousands") is None
    assert scale_value(3, "thousands") == 3000


def test_name_normalization_drops_province_suffix():
    assert normalize_geo_name("Vancouver, British Columbia") == "vancouver"
    assert normalize_geo_name("North Vancouver (DM)") == "north vancouver"
