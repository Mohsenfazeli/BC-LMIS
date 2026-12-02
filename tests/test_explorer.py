"""Explorer figures stay faithful to the data hub."""

from pathlib import Path

import pytest

from bc_lmis.explorer.cache import ensure_cache
from bc_lmis.explorer.data import Store
from bc_lmis.explorer.names import clean_name, clean_region
from bc_lmis.transformations.gold import database_path

HUB = database_path()
pytestmark = pytest.mark.skipif(not HUB.exists(), reason="The data hub database is not on disk.")


@pytest.fixture(scope="module")
def store():
    ensure_cache()
    return Store()


def test_clean_names_drop_footnote_digits_and_keep_reserve_numbers():
    assert clean_name("Vancouver1") == "Vancouver"
    assert clean_name("Lower Mainland--Southwest1") == "Lower Mainland-Southwest"
    assert clean_name("Kowtain 17") == "Kowtain 17"
    assert clean_region("Kootenay, British Columbia") == "Kootenay"


def test_category_population_matches_the_published_provincial_total(store):
    total = store.one("SELECT sum(population) FROM category_population")
    assert total == 5_000_879
    victoria = store.cma_category("Victoria")
    assert victoria["population"].sum() == 397_237


def test_lfs_headline_is_the_scaled_person_count(store):
    period, employment = store.latest_lfs("employment")
    period_rate, rate = store.latest_lfs("unemployment_rate")
    assert period == "2026-10"
    assert employment == 2_941_300
    assert period_rate == "2026-10"
    assert rate == 6.3


def test_vacancy_total_is_not_the_sum_of_industries(store):
    value = store.one(
        """
        SELECT value FROM vacancies
        WHERE geo_name = 'British Columbia' AND indicator = 'vacancies' AND ref_date = '2026-04'
        """
    )
    assert value == 89_810


def test_suppressed_census_cells_stay_null(store):
    row = store.connection.execute(
        """
        SELECT value FROM census_labour
        WHERE suppressed = TRUE
        LIMIT 1
        """
    ).fetchone()
    if row is None:
        pytest.skip("This extract has no suppressed census labour cell.")
    assert row[0] is None


def test_lmia_map_uses_only_exact_and_approximate_matches(store):
    placed = store.one("SELECT sum(positions) FROM lmia_area_year WHERE year = '2024'")
    matched = store.one(
        """
        SELECT sum(positions) FROM lmia_match_counts
        WHERE year = '2024' AND match_quality IN ('exact', 'approximate')
        """
    )
    assert placed == matched
    assert placed == 43_623


def test_location_quotient_uses_business_counts(store):
    frame = store.location_quotients()
    assert not frame.empty
    assert "Capital" in set(frame["geo_name"])
    assert frame["quotient"].notna().all()
    assert frame["quotient"].min() > 0


def test_municipal_map_population_adds_up(store):
    from bc_lmis.explorer.app import map_frame

    frame, _note, categorical = map_frame(store, "census_subdivision", "population", "2021")
    assert not categorical
    assert len(frame) == 751
    assert frame["value"].sum() == 5_000_879


def test_explorer_pages_render(store):
    from bc_lmis.explorer.app import create_app, page_labour, page_map, page_occupations, page_overview, page_tfwp

    for builder in (page_overview, page_map, page_labour, page_occupations, page_tfwp):
        assert builder() is not None
    client = create_app().server.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"BC-LMIS" in response.data


def test_layers_exist():
    from bc_lmis.explorer.cache import cache_dir

    layers = cache_dir() / "layers"
    for name in ("province", "economic_region", "census_division", "census_subdivision", "cma_ca", "regional_district"):
        assert (layers / f"{name}.geojson").exists()
        assert Path(layers / f"{name}.geojson").stat().st_size > 100
