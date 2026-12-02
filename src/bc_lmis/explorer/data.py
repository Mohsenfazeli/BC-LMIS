"""Read the explorer cache. Queries stay small and do not scan the hub fact tables."""

from __future__ import annotations

import json
import threading
from functools import lru_cache

import duckdb
import pandas as pd

from bc_lmis.explorer.cache import cache_dir, ensure_cache
from bc_lmis.explorer.names import CATEGORY_LABELS, CATEGORY_ORDER

PROVINCE = "British Columbia"


class Store:
    def __init__(self) -> None:
        ensure_cache()
        self._lock = threading.Lock()
        self.connection = duckdb.connect(str(cache_dir() / "explorer.duckdb"), read_only=True)

    def frame(self, sql: str, params: list | None = None) -> pd.DataFrame:
        with self._lock:
            result = self.connection.execute(sql, params or []).df()
        return result if isinstance(result, pd.DataFrame) else pd.DataFrame()

    def one(self, sql: str, params: list | None = None):
        with self._lock:
            row = self.connection.execute(sql, params or []).fetchone()
        return None if row is None else row[0]

    @lru_cache(maxsize=16)
    def geojson(self, layer: str) -> dict:
        path = cache_dir() / "layers" / f"{layer}.geojson"
        return json.loads(path.read_text(encoding="utf-8"))

    def lfs(self, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT ref_date AS period, value
            FROM lfs_monthly
            WHERE indicator = ?
            ORDER BY ref_date
            """,
            [indicator],
        )

    def latest_lfs(self, indicator: str) -> tuple[str | None, float | None]:
        frame = self.frame(
            """
            SELECT ref_date, value FROM lfs_monthly
            WHERE indicator = ? AND value IS NOT NULL
            ORDER BY ref_date DESC LIMIT 1
            """,
            [indicator],
        )
        if frame.empty:
            return None, None
        return frame.iloc[0]["ref_date"], frame.iloc[0]["value"]

    def lfs_year_ago(self, indicator: str, period: str) -> float | None:
        if not period:
            return None
        year, month = period.split("-")
        previous = f"{int(year) - 1}-{month}"
        return self.one(
            "SELECT value FROM lfs_monthly WHERE indicator = ? AND ref_date = ?",
            [indicator, previous],
        )

    def vacancy_series(self, geo_name: str, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT ref_date AS period, value
            FROM vacancies
            WHERE geo_name = ? AND indicator = ?
            ORDER BY ref_date
            """,
            [geo_name, indicator],
        )

    def vacancy_latest_regions(self, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT geo_name, value, ref_date
            FROM vacancies
            WHERE indicator = ?
              AND ref_date = (SELECT max(ref_date) FROM vacancies WHERE indicator = ? AND value IS NOT NULL)
            ORDER BY geo_name
            """,
            [indicator, indicator],
        )

    def categories(self) -> pd.DataFrame:
        frame = self.frame("SELECT category, population, blocks FROM category_population")
        frame["label"] = frame["category"].map(CATEGORY_LABELS)
        return frame

    def cma_category(self, cma_name: str) -> pd.DataFrame:
        frame = self.frame(
            """
            SELECT category.category, category.population
            FROM category_by_cma AS category
            JOIN geo_names AS names ON names.geo_uid = category.cma_uid AND names.geo_level = 'cma'
            WHERE names.geo_name = ?
            """,
            [cma_name],
        )
        frame["label"] = frame["category"].map(CATEGORY_LABELS)
        return frame

    def group_population(self) -> pd.DataFrame:
        frame = self.categories()
        mapping = {
            "large_cma_urban": "Large CMAs",
            "large_cma_rural": "Large CMAs",
            "small_cma_urban": "Small CMAs",
            "small_cma_rural": "Small CMAs",
            "outside_cma_urban": "Outside CMAs",
            "outside_cma_rural": "Outside CMAs",
        }
        frame["group_name"] = frame["category"].map(mapping)
        return frame.groupby("group_name", as_index=False)["population"].sum()

    def salfe_series(self, area_name: str, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT ref_date AS period, value
            FROM salfe
            WHERE area_name = ? AND indicator = ?
            ORDER BY ref_date
            """,
            [area_name, indicator],
        )

    def salfe_areas(self, kind: str | None = None) -> pd.DataFrame:
        sql = "SELECT DISTINCT area_name, area_kind FROM salfe"
        params: list = []
        if kind:
            sql += " WHERE area_kind = ?"
            params.append(kind)
        sql += " ORDER BY area_name"
        return self.frame(sql, params)

    def census_areas(self, level: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT DISTINCT geo_uid, geo_name
            FROM census_labour
            WHERE geo_level = ?
            ORDER BY geo_name
            """,
            [level],
        )

    def census_value(self, level: str, geo_name: str, indicator: str):
        frame = self.frame(
            """
            SELECT value, suppressed FROM census_labour
            WHERE geo_level = ? AND geo_name = ? AND indicator = ?
            """,
            [level, geo_name, indicator],
        )
        if frame.empty:
            return None
        return frame.iloc[0]["value"], bool(frame.iloc[0]["suppressed"])

    def census_table(self, level: str, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT geo_uid, geo_name, value, suppressed
            FROM census_labour
            WHERE geo_level = ? AND indicator = ?
            """,
            [level, indicator],
        )

    def education(self, level: str, geo_name: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT education, value, suppressed
            FROM census_education
            WHERE geo_level = ? AND geo_name = ?
            """,
            [level, geo_name],
        )

    def age(self, level: str, geo_name: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT age, value, suppressed
            FROM census_age
            WHERE geo_level = ? AND geo_name = ?
            """,
            [level, geo_name],
        )

    def population_series(self, geo_name: str, level: str | None = None) -> pd.DataFrame:
        if level:
            return self.frame(
                """
                SELECT year AS period, value FROM population_estimate
                WHERE geo_name = ? AND geo_level = ? AND value IS NOT NULL
                ORDER BY year
                """,
                [geo_name, level],
            )
        return self.frame(
            """
            SELECT year AS period, max(value) AS value
            FROM population_estimate
            WHERE geo_name = ? AND value IS NOT NULL
            GROUP BY year
            ORDER BY year
            """,
            [geo_name],
        )

    def csd_profile(self, geo_uid: str) -> dict | None:
        frame = self.frame("SELECT * FROM csd_profile WHERE csduid = ?", [geo_uid])
        if frame.empty:
            return None
        return frame.iloc[0].to_dict()

    def csd_by_name(self, name: str) -> dict | None:
        frame = self.frame("SELECT * FROM csd_profile WHERE geo_name = ? ORDER BY population_2021 DESC NULLS LAST", [name])
        if frame.empty:
            return None
        return frame.iloc[0].to_dict()

    def places(self, layer: str | None = None) -> pd.DataFrame:
        if layer:
            return self.frame("SELECT * FROM places WHERE layer = ? ORDER BY name", [layer])
        return self.frame("SELECT * FROM places ORDER BY name")

    def lmia_by_stream(self) -> pd.DataFrame:
        return self.frame(
            """
            SELECT year, stream, sum(positions) AS positions
            FROM lmia_decisions
            WHERE decision = 'positive' AND positions IS NOT NULL
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        )

    def lmia_quarters(self, year: str) -> int:
        value = self.one(
            """
            SELECT count(DISTINCT quarter) FROM lmia_decisions
            WHERE decision = 'positive' AND year = ? AND quarter IS NOT NULL
            """,
            [year],
        )
        return int(value or 0)

    def lmia_placed_by_csd(self, year: str, stream: str | None = None) -> pd.DataFrame:
        sql = """
            SELECT csduid, sum(positions) AS positions
            FROM lmia_area_year
            WHERE year = ?
        """
        params: list = [year]
        if stream:
            sql += " AND stream = ?"
            params.append(stream)
        sql += " GROUP BY 1"
        return self.frame(sql, params)

    def lmia_by_cma_class(self, year: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT
                CASE
                    WHEN profile.cma_size = 'large' THEN 'Large CMAs'
                    WHEN profile.cma_size = 'small' THEN 'Small CMAs'
                    ELSE 'Outside CMAs'
                END AS group_name,
                sum(area.positions) AS positions
            FROM lmia_area_year AS area
            JOIN csd_profile AS profile ON profile.csduid = area.csduid
            WHERE area.year = ?
            GROUP BY 1
            ORDER BY 1
            """,
            [year],
        )

    def lmia_occupations(self, limit: int = 15) -> pd.DataFrame:
        return self.frame(
            """
            SELECT noc_code, noc_title, sum(positions) AS positions
            FROM lmia_decisions
            WHERE decision = 'positive' AND positions IS NOT NULL AND noc_code IS NOT NULL
            GROUP BY 1, 2
            ORDER BY positions DESC NULLS LAST
            LIMIT ?
            """,
            [limit],
        )

    def lmia_occupation_series(self, noc_code: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT year AS period, sum(positions) AS value
            FROM lmia_decisions
            WHERE decision = 'positive' AND noc_code = ? AND positions IS NOT NULL
            GROUP BY year
            ORDER BY year
            """,
            [noc_code],
        )

    def lmia_employers(self, limit: int = 15) -> pd.DataFrame:
        return self.frame(
            """
            SELECT employer, city, match_quality, sum(positions) AS positions, count(*) AS decisions
            FROM lmia_decisions
            WHERE decision = 'positive' AND positions IS NOT NULL AND employer IS NOT NULL
            GROUP BY 1, 2, 3
            ORDER BY positions DESC NULLS LAST
            LIMIT ?
            """,
            [limit],
        )

    def lmia_employer_count(self, year: str | None = None) -> int:
        if year:
            value = self.one(
                """
                SELECT count(DISTINCT employer) FROM lmia_decisions
                WHERE decision = 'positive' AND year = ? AND employer IS NOT NULL
                """,
                [year],
            )
        else:
            value = self.one(
                "SELECT count(DISTINCT employer) FROM lmia_decisions WHERE decision = 'positive' AND employer IS NOT NULL"
            )
        return int(value or 0)

    def lmia_match(self, year: str) -> pd.DataFrame:
        return self.frame(
            "SELECT match_quality, decisions, positions FROM lmia_match_counts WHERE year = ?",
            [year],
        )

    def lmia_years(self) -> list[str]:
        frame = self.frame(
            "SELECT DISTINCT year FROM lmia_decisions WHERE decision = 'positive' AND year IS NOT NULL ORDER BY year"
        )
        return frame["year"].tolist()

    def outlook_series(self, geo_name: str, variable: str, noc: str | None = None) -> pd.DataFrame:
        if noc:
            return self.frame(
                """
                SELECT year AS period, sum(value) AS value
                FROM outlook
                WHERE geo_name = ? AND variable = ? AND noc = ? AND industry = 'All industries'
                GROUP BY year
                ORDER BY year
                """,
                [geo_name, variable, noc],
            )
        return self.frame(
            """
            SELECT year AS period, sum(value) AS value
            FROM outlook
            WHERE geo_name = ? AND variable = ? AND noc IS NULL AND industry = 'All industries'
            GROUP BY year
            ORDER BY year
            """,
            [geo_name, variable],
        )

    def occupations(self) -> pd.DataFrame:
        return self.frame(
            """
            SELECT noc, max(occupation) AS occupation
            FROM outlook
            WHERE noc IS NOT NULL AND occupation IS NOT NULL AND geo_name = ?
            GROUP BY noc
            ORDER BY occupation
            """,
            [PROVINCE],
        )

    def occupation_wage(self, noc: str) -> float | None:
        return self.one(
            """
            SELECT max(median_wage_2024) FROM outlook
            WHERE noc = ? AND median_wage_2024 IS NOT NULL
            """,
            [noc],
        )

    def industries(self) -> list[str]:
        frame = self.frame(
            """
            SELECT DISTINCT industry FROM vacancy_industry
            WHERE geo_name = ? AND industry IS NOT NULL
            ORDER BY industry
            """,
            [PROVINCE],
        )
        return frame["industry"].tolist()

    def industry_regions(self, industry: str, indicator: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT geo_name, value, ref_date
            FROM vacancy_industry
            WHERE industry = ? AND indicator = ?
              AND ref_date = (
                    SELECT max(ref_date) FROM vacancy_industry
                    WHERE industry = ? AND indicator = ? AND value IS NOT NULL
              )
            ORDER BY geo_name
            """,
            [industry, indicator, industry, indicator],
        )

    def location_quotients(self) -> pd.DataFrame:
        """Location quotients from BC Stats business counts.

        The JVWS industry table in the hub is provincial, so regional
        specialization uses establishment counts by census division. A sector
        with any suppressed size class is left blank. Counts are not employment.
        """
        counts = self.frame(
            """
            SELECT geo_name, industry, naics_code, businesses, ref_date
            FROM business_counts
            WHERE businesses IS NOT NULL AND naics_code IS NOT NULL AND naics_code <> ''
            """
        )
        if counts.empty:
            return pd.DataFrame(columns=["geo_name", "industry", "vacancy_industry", "quotient", "value", "period"])
        labels = self.frame(
            """
            SELECT DISTINCT industry AS vacancy_industry,
                   regexp_extract(industry, '\\[([0-9]{2}(?:-[0-9]{2})?)\\]$', 1) AS naics_code
            FROM vacancy_industry
            """
        )
        counts = counts.merge(labels, on="naics_code", how="left")
        province = counts[counts["geo_name"] == PROVINCE].drop_duplicates("naics_code").set_index("naics_code")
        province_total = float(province["businesses"].sum())
        period = str(counts["ref_date"].iloc[0])[:7]
        rows = []
        regions = counts[counts["geo_name"] != PROVINCE]
        for geo_name, part in regions.groupby("geo_name"):
            region_total = float(part.drop_duplicates("naics_code")["businesses"].sum())
            for row in part.drop_duplicates("naics_code").itertuples():
                base = province["businesses"].get(row.naics_code)
                if base is None or pd.isna(base) or region_total == 0 or province_total == 0:
                    quotient = None
                else:
                    quotient = (float(row.businesses) / region_total) / (float(base) / province_total)
                rows.append(
                    {
                        "geo_name": geo_name,
                        "industry": row.industry,
                        "vacancy_industry": row.vacancy_industry if pd.notna(row.vacancy_industry) else None,
                        "quotient": quotient,
                        "value": row.businesses,
                        "period": period,
                    }
                )
        return pd.DataFrame(rows)

    def ei_series(self, geo_name: str) -> pd.DataFrame:
        return self.frame(
            """
            SELECT ref_date AS period, value FROM ei_benefits
            WHERE geo_name = ?
            ORDER BY ref_date
            """,
            [geo_name],
        )

    def feature_record(self, feature_id: str) -> dict:
        kind, _, uid = feature_id.partition(":")
        record: dict = {"id": feature_id, "kind": kind, "uid": uid}
        names = self.frame("SELECT geo_name, population_2021, cma_size FROM geo_names WHERE geo_level = ? AND geo_uid = ?", [kind, uid])
        if not names.empty:
            record["name"] = names.iloc[0]["geo_name"]
            record["population_2021"] = names.iloc[0]["population_2021"]
            record["cma_size"] = names.iloc[0]["cma_size"]
        if kind == "csd":
            profile = self.csd_profile(uid)
            if profile:
                record.update(profile)
                record["name"] = profile.get("geo_name") or record.get("name")
        if kind == "rd":
            place = self.frame("SELECT name FROM places WHERE id = ?", [feature_id])
            if not place.empty:
                record["name"] = place.iloc[0]["name"]
        return record


def category_sort(frame: pd.DataFrame, column: str = "category") -> pd.DataFrame:
    order = {name: index for index, name in enumerate(CATEGORY_ORDER)}
    copy = frame.copy()
    copy["_order"] = copy[column].map(lambda value: order.get(value, 99))
    return copy.sort_values("_order").drop(columns="_order")
