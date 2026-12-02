"""Dash application for the BC labour-market explorer."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from dash import Dash, Input, Output, State, dcc, html, no_update

from bc_lmis.explorer.catalog import INDICATORS, indicator
from bc_lmis.explorer.data import PROVINCE, Store, category_sort
from bc_lmis.explorer.figures import CATEGORY_COLORS, GRAPH_CONFIG, bar_chart, choropleth, comparison_chart, empty_figure, format_value, line_chart
from bc_lmis.explorer.names import CATEGORY_LABELS

ASSETS = Path(__file__).resolve().parent / "assets"
_STORE: Store | None = None

LFS_CHOICES = [
    ("lfs_unemployment_rate", "unemployment_rate"),
    ("lfs_participation_rate", "participation_rate"),
    ("lfs_employment_rate", "employment_rate"),
    ("lfs_employment", "employment"),
    ("lfs_unemployment", "unemployment"),
    ("lfs_labour_force", "labour_force"),
    ("lfs_population", "population_15"),
]
VACANCY_CHOICES = [
    ("vacancies", "vacancies"),
    ("vacancy_rate", "vacancy_rate"),
    ("offered_wage", "offered_wage"),
    ("payroll_employees", "payroll_employees"),
]
MAP_INDICATORS = {
    "census_subdivision": [
        ("category", "Analytical category (dominant)"),
        ("population", "Population, 2021"),
        ("rural_share", "Rural population share, 2021"),
        ("census_unemployment_rate", "Census unemployment rate, 2021"),
        ("census_participation_rate", "Census participation rate, 2021"),
        ("census_employment_rate", "Census employment rate, 2021"),
        ("lmia", "LMIA-approved positions"),
        ("population_estimate", "Population estimate"),
    ],
    "economic_region": [
        ("population", "Population, 2021"),
        ("vacancies", "Job vacancies"),
        ("vacancy_rate", "Job vacancy rate"),
        ("offered_wage", "Average offered hourly wage"),
        ("payroll_employees", "Payroll employees"),
    ],
    "census_division": [
        ("population", "Population, 2021"),
        ("census_unemployment_rate", "Census unemployment rate, 2021"),
        ("ei", "EI income benefits"),
    ],
    "cma_ca": [
        ("population", "Population, 2021"),
        ("salfe_unemployment_rate", "Unemployment rate (small-area estimate)"),
        ("salfe_employment", "Employment (small-area estimate)"),
    ],
    "regional_district": [("population_estimate", "Population estimate")],
    "population_centre": [("population", "Population, 2021")],
    "province": [("population", "Population, 2021")],
}
LAYERS = [
    ("census_subdivision", "Municipalities"),
    ("economic_region", "Economic regions"),
    ("census_division", "Census divisions"),
    ("cma_ca", "CMAs and CAs"),
    ("regional_district", "Regional districts"),
    ("population_centre", "Population centres"),
    ("province", "Province"),
]


def get_store() -> Store:
    global _STORE
    if _STORE is None:
        _STORE = Store()
    return _STORE


def create_app() -> Dash:
    application = Dash(
        __name__,
        assets_folder=str(ASSETS),
        suppress_callback_exceptions=True,
        title="BC-LMIS Explorer",
        update_title=None,
    )
    application.layout = shell
    register_callbacks(application)
    return application


def shell() -> html.Div:
    return html.Div(
        [
            dcc.Location(id="url"),
            dcc.Store(id="shell-class", data=""),
            dcc.Download(id="download-data"),
            dcc.Download(id="download-map"),
            dcc.Download(id="download-profile"),
            html.Aside(
                [
                    html.Div(
                        [html.Div("BC", className="brand-mark"), html.Div(["BC-LMIS", html.Span("Labour market explorer")], className="brand-text")],
                        className="brand",
                    ),
                    dcc.Link([html.Span("01", className="nav-index"), html.Span("Overview", className="nav-label")], href="/", className="nav-link", id="nav-overview"),
                    dcc.Link([html.Span("02", className="nav-index"), html.Span("Geographic Explorer", className="nav-label")], href="/map", className="nav-link", id="nav-map"),
                    dcc.Link([html.Span("03", className="nav-index"), html.Span("Labour Market", className="nav-label")], href="/labour", className="nav-link", id="nav-labour"),
                    dcc.Link([html.Span("04", className="nav-index"), html.Span("Occupations and Industries", className="nav-label")], href="/occupations", className="nav-link", id="nav-occupations"),
                    dcc.Link([html.Span("05", className="nav-index"), html.Span("Temporary Foreign Worker Program", className="nav-label")], href="/tfwp", className="nav-link", id="nav-tfwp"),
                    html.Div("Stage 1 data hub · no modelled shortage index", className="sidebar-foot"),
                ],
                className="sidebar",
            ),
            html.Div(
                [
                    html.Header(
                        [
                            html.Button("☰", id="collapse-nav", className="icon-btn", title="Collapse navigation"),
                            html.H1(id="page-title", children="Overview"),
                        ],
                        className="topbar",
                    ),
                    html.Div(id="page-content"),
                ],
                className="main",
            ),
        ],
        id="app-shell",
    )


def about(indicator_id: str) -> html.Details:
    meta = indicator(indicator_id)
    body = [
        html.Div(meta["source"]),
        html.Div(f"Geography: {meta['resolution']}"),
        html.Div(f"Class: {meta['observation_class'].replace('_', ' ')}"),
        html.Div(meta["limitation"]),
    ]
    if meta.get("population"):
        body.insert(2, html.Div(meta["population"]))
    return html.Details([html.Summary("i"), html.Div(body, className="info-panel")], className="info")


def metric_card(title: str, value: str, meta: str, indicator_id: str) -> html.Article:
    return html.Article(
        [html.Div([title, about(indicator_id)], className="card-label"), html.Div(value, className="card-value"), html.Div(meta, className="card-meta")],
        className="card",
    )


def graph(figure, graph_id: str) -> dcc.Graph:
    if graph_id == "map-graph":
        style = {"height": "100%", "width": "100%"}
    else:
        height = int(getattr(figure.layout, "height", None) or 360)
        style = {"height": f"{height}px", "width": "100%"}
    return dcc.Graph(figure=figure, id=graph_id, config=GRAPH_CONFIG, style=style)


def page_overview() -> html.Div:
    data = get_store()
    cards = overview_cards(data)
    trend = line_chart(data.lfs("unemployment_rate"), "Unemployment rate, British Columbia", "percent")
    regions = data.vacancy_latest_regions("vacancy_rate")
    regional = bar_chart(regions, "geo_name", "value", f"Job vacancy rate by published region, {regions['ref_date'].iloc[0] if not regions.empty else ''}")
    categories = category_sort(data.categories())
    categories["label"] = categories["label"].fillna("Unclassified")
    label_colors = {CATEGORY_LABELS[key]: color for key, color in CATEGORY_COLORS.items()}
    mix = bar_chart(categories, "label", "population", "2021 population by analytical category", color="label", color_map=label_colors)
    return html.Div(
        [
            html.Section(cards, className="cards"),
            html.Section(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div(["Provincial trend", about("lfs_unemployment_rate")], className="section-title"),
                                    dcc.Dropdown(
                                        id="ov-trend",
                                        options=[{"label": indicator(key)["title"], "value": column} for key, column in LFS_CHOICES],
                                        value="unemployment_rate",
                                        clearable=False,
                                    ),
                                ],
                                className="stack",
                            ),
                            graph(trend, "ov-trend-graph"),
                        ],
                        className="panel",
                    ),
                    html.Div(
                        [
                            html.Div(["Regional vacancy rate", about("vacancy_rate")], className="section-title"),
                            html.Div("North Coast and Nechako is published as one JVWS region, not two census economic regions.", className="note"),
                            graph(regional, "ov-region-graph"),
                        ],
                        className="panel",
                    ),
                ],
                className="grid-2",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.Div(["Where people live", about("category_population")], className="section-title"),
                            graph(mix, "ov-category-graph"),
                        ],
                        className="panel",
                    ),
                    comparison_panel(data),
                ],
                className="grid-2",
            ),
        ],
        className="page",
    )


def overview_cards(data: Store) -> list:
    cards = []
    specs = [
        ("lfs_unemployment_rate", "unemployment_rate"),
        ("lfs_participation_rate", "participation_rate"),
        ("lfs_employment", "employment"),
    ]
    for key, column in specs:
        period, value = data.latest_lfs(column)
        prior = data.lfs_year_ago(column, period or "")
        meta = indicator(key)
        extra = f"{period} · province" if period else "Unavailable"
        if prior is not None and period:
            year, month = period.split("-")
            extra += f" · {int(year) - 1}-{month}: {format_value(prior, meta['unit'])}"
        cards.append(metric_card(meta["title"], format_value(value, meta["unit"]), extra, key))
    vacancies = data.vacancy_series(PROVINCE, "vacancies")
    vacancies = vacancies.dropna(subset=["value"])
    if vacancies.empty:
        cards.append(metric_card("Job vacancies", "Unavailable", "JVWS", "vacancies"))
    else:
        latest = vacancies.iloc[-1]
        cards.append(metric_card("Job vacancies", format_value(latest["value"], "vacancies"), f"{latest['period']} · province or economic region", "vacancies"))
    population = data.population_series(PROVINCE, "pr")
    if population.empty:
        cards.append(metric_card("Population estimate", "Unavailable", "BC Stats", "population_estimate"))
    else:
        latest = population.iloc[-1]
        census = data.one("SELECT sum(population) FROM category_population")
        cards.append(
            metric_card(
                "Population estimate",
                format_value(latest["value"], "persons"),
                f"{latest['period']} · BC Stats · 2021 Census {format_value(census, 'persons')}",
                "population_estimate",
            )
        )
    year = _full_lmia_year(data)
    positions = data.one(
        "SELECT sum(positions) FROM lmia_decisions WHERE decision = 'positive' AND year = ? AND positions IS NOT NULL",
        [year],
    )
    quarters = data.lmia_quarters(year) if year else 0
    label = f"{year} · {quarters} quarter(s) in the file" if year else "No positive LMIA file"
    cards.append(metric_card("LMIA-approved positions", format_value(positions, "approved positions"), label + " · not hires", "lmia_positions"))
    return cards


def _full_lmia_year(data: Store) -> str | None:
    years = data.lmia_years()
    full = [year for year in years if data.lmia_quarters(year) >= 4]
    if full:
        return full[-1]
    return years[-1] if years else None


def comparison_panel(data: Store) -> html.Div:
    options = comparison_indicators()
    first = "salfe_unemployment_rate"
    areas = area_options(data, first)
    return html.Div(
        [
            html.Div(["Compare geographies", about(first)], className="section-title"),
            html.Div(
                [
                    html.Button("Rural and urban Victoria", id="preset-victoria", className="preset", n_clicks=0),
                    html.Button("Vancouver and Victoria", id="preset-cities", className="preset", n_clicks=0),
                    html.Button("Small and large CMAs", id="preset-size", className="preset", n_clicks=0),
                    html.Button("Outside CMAs and large CMAs", id="preset-outside", className="preset", n_clicks=0),
                ],
                className="preset-row",
            ),
            html.Div(
                [
                    labeled("Indicator", dcc.Dropdown(id="cmp-indicator", options=options, value=first, clearable=False)),
                    labeled("Area A", dcc.Dropdown(id="cmp-left", options=areas, value="salfe|Vancouver", clearable=False)),
                    labeled("Area B", dcc.Dropdown(id="cmp-right", options=areas, value="salfe|Victoria", clearable=False)),
                    html.Button("Download comparison", id="cmp-download", className="text-btn"),
                ],
                className="controls",
            ),
            html.Div(id="cmp-note", className="note", children=indicator(first)["limitation"]),
            graph(
                comparison_chart(
                    "Vancouver",
                    resolve_comparison(data, first, "salfe|Vancouver")[0],
                    "Victoria",
                    resolve_comparison(data, first, "salfe|Victoria")[0],
                    "Unemployment rate · latest small-area estimate",
                    "percent",
                ),
                "cmp-graph",
            ),
        ],
        className="panel",
    )


def labeled(text: str, control) -> html.Label:
    return html.Label([text, control])


def comparison_indicators() -> list[dict]:
    keys = [
        "salfe_unemployment_rate",
        "salfe_employment",
        "census_unemployment_rate",
        "census_participation_rate",
        "vacancy_rate",
        "vacancies",
        "category_population",
        "population_2021",
        "lmia_positions",
        "population_estimate",
    ]
    return [{"label": indicator(key)["title"], "value": key} for key in keys]


def area_options(data: Store, indicator_id: str) -> list[dict]:
    if indicator_id in {"salfe_unemployment_rate", "salfe_employment"}:
        column = "unemployment_rate" if "unemployment" in indicator_id else "employment"
        names = data.frame("SELECT DISTINCT area_name, area_kind FROM salfe WHERE indicator = ? ORDER BY area_name", [column])
        return [{"label": f"{row.area_name} ({row.area_kind})", "value": f"salfe|{row.area_name}"} for row in names.itertuples()]
    if indicator_id.startswith("census_"):
        column = indicator_id.replace("census_", "")
        rows = data.frame(
            """
            SELECT geo_level, geo_name FROM census_labour
            WHERE indicator = ? AND geo_name IS NOT NULL
            GROUP BY 1, 2 ORDER BY geo_level, geo_name
            """,
            [column],
        )
        labels = {"pr": "province", "cd": "census division", "csd": "municipality"}
        return [{"label": f"{row.geo_name} — {labels.get(row.geo_level, row.geo_level)}", "value": f"census|{row.geo_level}|{row.geo_name}"} for row in rows.itertuples()]
    if indicator_id in {"vacancy_rate", "vacancies"}:
        names = data.frame("SELECT DISTINCT geo_name FROM vacancies WHERE indicator = 'vacancy_rate' ORDER BY 1")
        return [{"label": row.geo_name, "value": f"jv|{row.geo_name}"} for row in names.itertuples()]
    if indicator_id == "category_population":
        options = [{"label": label, "value": f"cat|{key}"} for key, label in CATEGORY_LABELS.items()]
        for name in data.frame("SELECT geo_name FROM geo_names WHERE geo_level = 'cma' ORDER BY geo_name")["geo_name"]:
            for key, label in CATEGORY_LABELS.items():
                if key.startswith("large_cma") or key.startswith("small_cma"):
                    options.append({"label": f"{name} · {label}", "value": f"cmacat|{name}|{key}"})
        return options
    if indicator_id == "population_2021":
        options = [{"label": "British Columbia", "value": "pop|British Columbia"}]
        options.extend({"label": f"{label} — category", "value": f"cat|{key}"} for key, label in CATEGORY_LABELS.items())
        groups = [("Large CMAs", "group|Large CMAs"), ("Small CMAs", "group|Small CMAs"), ("Outside CMAs", "group|Outside CMAs")]
        options.extend({"label": label, "value": value} for label, value in groups)
        return options
    if indicator_id == "lmia_positions":
        years = data.lmia_years()
        return [{"label": f"British Columbia · {year}", "value": f"lmia|{year}"} for year in years] + [
            {"label": f"{name} · latest full comparison uses the year in the other box", "value": f"lmiaclass|{name}"}
            for name in ("Large CMAs", "Small CMAs", "Outside CMAs")
        ]
    if indicator_id == "population_estimate":
        rows = data.frame(
            """
            SELECT geo_level, geo_name FROM population_estimate
            WHERE value IS NOT NULL
            GROUP BY 1, 2 ORDER BY 1, 2
            """
        )
        return [{"label": f"{row.geo_name} — {row.geo_level.replace('_', ' ')}", "value": f"estimate|{row.geo_level}|{row.geo_name}"} for row in rows.itertuples()]
    return []


def resolve_comparison(data: Store, indicator_id: str, token: str | None):
    """Return (value, period, limitation). Value is None when the figure is not published."""
    if not token:
        return None, None, "Choose an area."
    meta = indicator(indicator_id)
    if indicator_id in {"salfe_unemployment_rate", "salfe_employment"} and token.startswith("salfe|"):
        column = "unemployment_rate" if "unemployment" in indicator_id else "employment"
        series = data.salfe_series(token.split("|", 1)[1], column).dropna(subset=["value"])
        if series.empty:
            return None, None, meta["limitation"]
        last = series.iloc[-1]
        return float(last["value"]), str(last["period"]), meta["limitation"]
    if indicator_id.startswith("census_") and token.startswith("census|"):
        _, level, name = token.split("|", 2)
        found = data.census_value(level, name, indicator_id.replace("census_", ""))
        if found is None or found[0] is None:
            return None, "2021", "No published census value. A suppressed cell is blank, not zero. " + meta["limitation"]
        return float(found[0]), "2021", meta["limitation"]
    if indicator_id in {"vacancy_rate", "vacancies"} and token.startswith("jv|"):
        column = "vacancy_rate" if indicator_id == "vacancy_rate" else "vacancies"
        series = data.vacancy_series(token.split("|", 1)[1], column).dropna(subset=["value"])
        if series.empty:
            return None, None, meta["limitation"]
        last = series.iloc[-1]
        return float(last["value"]), str(last["period"]), meta["limitation"]
    if indicator_id in {"category_population", "population_2021"} and token.startswith("cat|"):
        key = token.split("|", 1)[1]
        value = data.one("SELECT population FROM category_population WHERE category = ?", [key])
        return (None if value is None else float(value)), "2021", meta["limitation"]
    if indicator_id == "category_population" and token.startswith("cmacat|"):
        _, name, key = token.split("|", 2)
        frame = data.cma_category(name)
        match = frame[frame["category"] == key]
        if match.empty or pd.isna(match.iloc[0]["population"]):
            return None, "2021", f"{name} has no population in {CATEGORY_LABELS.get(key, key)}. Labour-force rates are not published for this split."
        return float(match.iloc[0]["population"]), "2021", "Population inside this CMA and category. A census unemployment rate is not available for this split."
    if indicator_id == "population_2021" and token.startswith("group|"):
        frame = data.group_population()
        name = token.split("|", 1)[1]
        match = frame[frame["group_name"] == name]
        if match.empty:
            return None, "2021", meta["limitation"]
        return float(match.iloc[0]["population"]), "2021", meta["limitation"]
    if indicator_id == "population_2021" and token == "pop|British Columbia":
        value = data.one("SELECT sum(population) FROM category_population")
        return float(value), "2021", meta["limitation"]
    if indicator_id == "lmia_positions" and token.startswith("lmia|"):
        year = token.split("|", 1)[1]
        value = data.one("SELECT sum(positions) FROM lmia_decisions WHERE decision = 'positive' AND year = ?", [year])
        return (None if value is None else float(value)), year, meta["limitation"]
    if indicator_id == "lmia_positions" and token.startswith("lmiaclass|"):
        name = token.split("|", 1)[1]
        year = _full_lmia_year(data)
        frame = data.lmia_by_cma_class(year)
        match = frame[frame["group_name"] == name]
        if match.empty:
            return None, year, meta["limitation"]
        return float(match.iloc[0]["positions"]), year, "Matched employer municipalities only. This is not a rural or urban split inside a municipality. " + meta["limitation"]
    if indicator_id == "population_estimate" and token.startswith("estimate|"):
        _, level, name = token.split("|", 2)
        series = data.population_series(name, level).dropna(subset=["value"])
        if series.empty:
            return None, None, meta["limitation"]
        last = series.iloc[-1]
        return float(last["value"]), str(last["period"]), meta["limitation"]
    return None, None, "This indicator is not published for that geography. The regional value is not shown in its place."


def page_map() -> html.Div:
    data = get_store()
    layer = "census_subdivision"
    indicator_id = "category"
    figure, note = map_figure(data, layer, indicator_id, None, None)
    return html.Div(
        [
            html.Div(
                [
                    html.Div("Layer", className="note"),
                    dcc.RadioItems(id="map-layer", options=[{"label": label, "value": value} for value, label in LAYERS], value=layer),
                    html.Div("Indicator", className="note"),
                    dcc.Dropdown(id="map-indicator", options=_map_indicator_options(layer), value=indicator_id, clearable=False),
                    html.Div("Period", className="note"),
                    dcc.Dropdown(id="map-period", options=[], value=None, clearable=False),
                    html.Div("Search", className="note"),
                    dcc.Dropdown(id="map-search", options=_search_options(data, layer), placeholder="Find a community", value=None),
                    html.Div(
                        [
                            html.Button("Reset map", id="map-reset", className="text-btn", n_clicks=0),
                            html.Button("Full screen", id="map-full", className="text-btn", n_clicks=0),
                        ],
                        className="preset-row",
                    ),
                    html.Button("Download map image", id="map-image", className="text-btn"),
                    html.Button("Download layer data", id="map-csv", className="text-btn"),
                    html.Div(id="map-layer-note", className="callout", children=note),
                ],
                className="panel stack",
            ),
            html.Div(graph(figure, "map-graph"), id="explorer-stage", className="panel map-wrap"),
            html.Div(
                [
                    html.Div(["Selected area", about("population_2021")], className="section-title"),
                    html.Div(id="map-panel", children=html.Div("Click an area on the map.", className="note")),
                    html.Button("Download community profile", id="map-profile", className="text-btn"),
                    dcc.Store(id="map-selected"),
                    dcc.Store(id="map-reset-token", data=0),
                ],
                className="panel stack",
            ),
        ],
        className="page grid-3",
        id="explorer-page",
    )


def _map_indicator_options(layer: str) -> list[dict]:
    return [{"label": label, "value": value} for value, label in MAP_INDICATORS.get(layer, [])]


def _search_options(data: Store, layer: str) -> list[dict]:
    places = data.places(layer)
    counts = places["name"].value_counts()
    options = []
    for row in places.itertuples():
        label = row.name if counts.get(row.name, 1) == 1 else f"{row.name} ({row.id.split(':')[-1]})"
        options.append({"label": label, "value": row.id})
    return options


def map_figure(data: Store, layer: str, indicator_id: str, period: str | None, search_id: str | None, reset_token: int = 0):
    frame, note, categorical = map_frame(data, layer, indicator_id, period)
    center = None
    zoom = None
    if search_id:
        place = data.frame("SELECT * FROM places WHERE id = ?", [search_id])
        if not place.empty:
            row = place.iloc[0]
            center = {"lat": (row["miny"] + row["maxy"]) / 2, "lon": (row["minx"] + row["maxx"]) / 2}
            span = max(row["maxx"] - row["minx"], row["maxy"] - row["miny"])
            zoom = 11 if span < 0.15 else 9 if span < 0.4 else 8 if span < 1 else 6.5 if span < 3 else 5
    figure = choropleth(data.geojson(layer), frame, _map_title(layer, indicator_id, period), center, zoom, categorical)
    figure.update_layout(uirevision=f"{layer}|{search_id or ''}|{reset_token}")
    return figure, note


def _map_title(layer: str, indicator_id: str, period: str | None) -> str:
    labels = dict(MAP_INDICATORS.get(layer, []))
    title = labels.get(indicator_id, "Map")
    return f"{title}{' · ' + period if period else ''}"


def map_frame(data: Store, layer: str, indicator_id: str, period: str | None):
    places = data.places(layer)
    frame = pd.DataFrame({"id": places["id"], "name": places["name"]})
    note = "Areas without a published value are not shaded. A blank is not zero."
    categorical = indicator_id == "category"
    if layer == "census_subdivision":
        profile = data.frame("SELECT * FROM csd_profile")
        profile["id"] = profile["csduid"].map(lambda value: f"csd:{value}")
        frame = frame.merge(profile, on="id", how="left", suffixes=("", "_profile"))
        if indicator_id == "category":
            frame["value"] = frame["dominant_category"]
            frame["detail"] = frame.apply(lambda row: _category_detail(row), axis=1)
            note = "Colour is the category with the largest 2021 population. A municipality can contain more than one category."
        elif indicator_id == "population":
            frame["value"] = frame["population_2021"]
            frame["detail"] = "2021 Census population"
        elif indicator_id == "rural_share":
            frame["value"] = frame["rural_share"]
            frame["detail"] = "Percent outside population centres"
        elif indicator_id.startswith("census_"):
            values = data.census_table("csd", indicator_id.replace("census_", ""))
            values["id"] = values["geo_uid"].map(lambda value: f"csd:{value}")
            frame = frame.merge(values[["id", "value"]], on="id", how="left")
            frame["detail"] = "2021 Census, total age, gender, and education. Suppressed cells are blank."
            note = indicator("census_unemployment_rate")["limitation"]
        elif indicator_id == "lmia":
            placed = data.lmia_placed_by_csd(period or _full_lmia_year(data) or "")
            placed["id"] = placed["csduid"].map(lambda value: f"csd:{value}")
            frame = frame.merge(placed[["id", "positions"]], on="id", how="left")
            frame["value"] = frame["positions"]
            frame["detail"] = "Approved positions with an exact or approximate municipality match. Not hires."
            note = indicator("lmia_positions")["limitation"]
        elif indicator_id == "population_estimate":
            estimates = data.frame(
                "SELECT geo_name, value AS estimate FROM population_estimate WHERE geo_level = 'municipality' AND year = ?",
                [period or _latest_year(data)],
            )
            frame = frame.merge(estimates, left_on="name", right_on="geo_name", how="left")
            frame["value"] = frame["estimate"]
            frame["detail"] = "BC Stats total population. Unmatched municipality names are blank."
            note = indicator("population_estimate")["limitation"]
    elif layer == "economic_region":
        names = data.frame("SELECT geo_uid, geo_name, population_2021 FROM geo_names WHERE geo_level = 'er'")
        names["id"] = names["geo_uid"].map(lambda value: f"er:{value}")
        frame = frame.merge(names[["id", "geo_name", "population_2021"]], on="id", how="left")
        if indicator_id == "population":
            rolled = data.frame("SELECT eruid, sum(population_2021) AS value FROM csd_rollup GROUP BY 1")
            rolled["id"] = rolled["eruid"].map(lambda value: f"er:{value}")
            frame = frame.drop(columns=["population_2021"], errors="ignore").merge(rolled[["id", "value"]], on="id", how="left")
            frame["detail"] = "Sum of 2021 block population"
        else:
            column = indicator_id
            series = data.frame(
                "SELECT geo_name, value FROM vacancies WHERE indicator = ? AND ref_date = ?",
                [column, period or _latest_vacancy_period(data, column)],
            )
            frame = frame.merge(series, left_on="geo_name", right_on="geo_name", how="left")
            frame["detail"] = "JVWS economic-region table. North Coast and Nechako are not separate census regions in this table."
            note = "JVWS publishes North Coast and Nechako together, so those two census economic regions stay blank here."
    elif layer == "census_division":
        names = data.frame("SELECT geo_uid, geo_name FROM geo_names WHERE geo_level = 'cd'")
        names["id"] = names["geo_uid"].map(lambda value: f"cd:{value}")
        frame = frame.merge(names, on="id", how="left")
        if indicator_id == "population":
            rolled = data.frame("SELECT cduid, sum(population_2021) AS value FROM csd_rollup GROUP BY 1")
            rolled["id"] = rolled["cduid"].map(lambda value: f"cd:{value}")
            frame = frame.merge(rolled[["id", "value"]], on="id", how="left")
            frame["detail"] = "Sum of 2021 block population"
        elif indicator_id == "ei":
            series = data.frame("SELECT geo_name, value FROM ei_benefits WHERE ref_date = ?", [period or _latest_ei_period(data)])
            frame = frame.merge(series, on="geo_name", how="left")
            frame["detail"] = "EI income benefits, both sexes, aged 15 and over. Not unemployed persons."
            note = indicator("ei_benefits")["limitation"]
        else:
            values = data.census_table("cd", indicator_id.replace("census_", ""))
            values["id"] = values["geo_uid"].map(lambda value: f"cd:{value}")
            frame = frame.merge(values[["id", "value"]], on="id", how="left")
            frame["detail"] = "2021 Census for the whole census division."
    elif layer == "cma_ca":
        names = data.frame("SELECT geo_uid, geo_level, geo_name, population_2021 FROM geo_names WHERE geo_level IN ('cma', 'ca')")
        names["id"] = names.apply(lambda row: f"{row.geo_level}:{row.geo_uid}", axis=1)
        frame = frame.merge(names[["id", "geo_name", "population_2021"]], on="id", how="left")
        if indicator_id == "population":
            frame["value"] = frame["population_2021"]
            frame["detail"] = "2021 Census population of the CMA or CA"
        else:
            column = "unemployment_rate" if "unemployment" in indicator_id else "employment"
            series = data.frame("SELECT area_name, value FROM salfe WHERE indicator = ? AND ref_date = ?", [column, period or _latest_salfe_period(data)])
            frame = frame.merge(series, left_on="name", right_on="area_name", how="left")
            frame["detail"] = "Modelled small-area estimate for the whole CMA or CA."
            note = indicator("salfe_unemployment_rate")["limitation"]
    elif layer == "regional_district":
        estimates = data.frame(
            "SELECT geo_name, value FROM population_estimate WHERE geo_level = 'regional_district' AND year = ?",
            [period or _latest_year(data)],
        )
        frame["short_name"] = frame["name"].str.replace("Regional District of ", "", regex=False)
        frame = frame.merge(estimates, left_on="short_name", right_on="geo_name", how="left")
        frame["detail"] = "BC Stats regional-district estimate when the published name matches."
        note = "Only regional districts whose BC Stats name matches the boundary name are shaded."
    elif layer == "population_centre":
        names = data.frame("SELECT geo_uid, geo_name, population_2021 FROM geo_names WHERE geo_level = 'popctr'")
        names["id"] = names["geo_uid"].map(lambda value: f"popctr:{value}")
        frame = frame.merge(names[["id", "population_2021"]], on="id", how="left")
        frame["value"] = frame["population_2021"]
        frame["detail"] = "2021 population centre. These are the urban footprints, not municipalities."
    else:
        frame["value"] = data.one("SELECT sum(population) FROM category_population")
        frame["detail"] = "2021 Census population of British Columbia"
    if "value" not in frame.columns:
        frame["value"] = None
    if "detail" not in frame.columns:
        frame["detail"] = ""
    frame["detail"] = frame["detail"].fillna("").astype(str)
    return frame, note, categorical


def _category_detail(row) -> str:
    label = CATEGORY_LABELS.get(row.get("dominant_category"), "Unavailable")
    count = row.get("category_count")
    if count is not None and not pd.isna(count) and count > 1:
        return f"{label}. This municipality also contains other categories."
    return label


def _latest_year(data: Store) -> str | None:
    return data.one("SELECT max(year) FROM population_estimate WHERE geo_name = ?", [PROVINCE])


def _latest_vacancy_period(data: Store, column: str) -> str | None:
    return data.one("SELECT max(ref_date) FROM vacancies WHERE indicator = ? AND value IS NOT NULL", [column])


def _latest_salfe_period(data: Store) -> str | None:
    return data.one("SELECT max(ref_date) FROM salfe WHERE value IS NOT NULL")


def _latest_ei_period(data: Store) -> str | None:
    return data.one("SELECT max(ref_date) FROM ei_benefits WHERE value IS NOT NULL")


def map_periods(data: Store, layer: str, indicator_id: str) -> tuple[list[dict], str | None]:
    if layer == "census_subdivision" and indicator_id == "lmia":
        years = data.lmia_years()
        return [{"label": year, "value": year} for year in years], (_full_lmia_year(data) if years else None)
    if indicator_id == "population_estimate":
        years = data.frame("SELECT DISTINCT year FROM population_estimate ORDER BY year")["year"].tolist()
        return [{"label": year, "value": year} for year in years], (years[-1] if years else None)
    if layer == "economic_region" and indicator_id in {"vacancies", "vacancy_rate", "offered_wage", "payroll_employees"}:
        periods = data.frame("SELECT DISTINCT ref_date FROM vacancies WHERE indicator = ? ORDER BY ref_date", [indicator_id])["ref_date"].tolist()
        return [{"label": period, "value": period} for period in periods], (periods[-1] if periods else None)
    if layer == "cma_ca" and indicator_id.startswith("salfe"):
        periods = data.frame("SELECT DISTINCT ref_date FROM salfe ORDER BY ref_date")["ref_date"].tolist()
        return [{"label": period, "value": period} for period in periods], (periods[-1] if periods else None)
    if layer == "census_division" and indicator_id == "ei":
        periods = data.frame("SELECT DISTINCT ref_date FROM ei_benefits ORDER BY ref_date")["ref_date"].tolist()
        return [{"label": period, "value": period} for period in periods], (periods[-1] if periods else None)
    fixed = "2021" if indicator_id != "lmia" else None
    return ([{"label": "2021", "value": "2021"}] if fixed else []), fixed


def selection_panel(data: Store, feature_id: str | None, period: str | None) -> list:
    if not feature_id:
        return [html.Div("Click an area on the map.", className="note")]
    record = data.feature_record(feature_id)
    name = record.get("name") or feature_id
    children = [html.H2(name), html.Div(str(record.get("kind", "")).replace("_", " "), className="pill")]
    rows = []
    if record.get("population_2021") is not None and not pd.isna(record.get("population_2021")):
        rows.append(("Population, 2021", format_value(record["population_2021"], "persons"), "Directly observed block total"))
    if record.get("rural_share") is not None and not pd.isna(record.get("rural_share")):
        rows.append(("Rural population share", format_value(record["rural_share"], "percent"), "Outside population centres"))
    if record.get("dominant_category"):
        mixed = ""
        if record.get("category_count") and record["category_count"] > 1:
            mixed = " Dominant category only."
        rows.append(("Analytical category", CATEGORY_LABELS.get(record["dominant_category"], record["dominant_category"]), "By 2021 population." + mixed))
    if record.get("cma_name"):
        rows.append(("CMA", f"{record['cma_name']} ({record.get('cma_size') or 'census agglomeration area'})", "From the block lookup"))
    if name:
        census = data.frame(
            "SELECT indicator, value, suppressed FROM census_labour WHERE geo_name = ? AND geo_level = ?",
            [name, record.get("kind")],
        )
        labels = {
            "unemployment_rate": "Census unemployment rate",
            "participation_rate": "Census participation rate",
            "employment_rate": "Census employment rate",
            "employed": "Census employed",
        }
        for key, label in labels.items():
            match = census[census["indicator"] == key]
            if match.empty:
                continue
            value = match.iloc[0]["value"]
            unit = "percent" if "rate" in key else "persons"
            text = "Suppressed" if bool(match.iloc[0]["suppressed"]) or value is None or pd.isna(value) else format_value(value, unit)
            rows.append((label, text, "2021, whole geography"))
    if record.get("kind") == "csd" and period:
        positions = data.one("SELECT sum(positions) FROM lmia_area_year WHERE csduid = ? AND year = ?", [record.get("uid"), period])
        rows.append(("LMIA-approved positions", format_value(None if positions is None or pd.isna(positions) else positions, "approved positions"), f"{period}. Municipality match. Not hires."))
    children.append(_rows(rows))
    children.append(
        html.Div(
            "A rate for this boundary is not a rate for the rural blocks inside it. Self-contained labour areas have estimates but no boundary file.",
            className="callout",
        )
    )
    return children


def _rows(rows: list[tuple[str, str, str]]) -> html.Table:
    body = [html.Tr([html.Td(label), html.Td(value), html.Td(note, className="note")]) for label, value, note in rows]
    return html.Table(body, className="data-table")


def page_labour() -> html.Div:
    data = get_store()
    options = labour_area_options(data)
    supply_plot, supply_note = supply_figure(data, "pr|British Columbia", "unemployment_rate")
    demand_plot, demand_note = demand_figure(data, "pr|British Columbia", "vacancies")
    age_plot, education_plot = composition_figures(data, "pr|British Columbia")
    return html.Div(
        [
            html.Div(
                [
                    labeled("Geography", dcc.Dropdown(id="lab-area", options=options, value="pr|British Columbia", clearable=False)),
                    labeled("Supply indicator", dcc.Dropdown(id="lab-supply", options=[{"label": indicator(key)["title"], "value": column} for key, column in LFS_CHOICES], value="unemployment_rate", clearable=False)),
                    labeled("Demand indicator", dcc.Dropdown(id="lab-demand", options=[{"label": indicator(key)["title"], "value": column} for key, column in VACANCY_CHOICES], value="vacancies", clearable=False)),
                    html.Button("Download view", id="lab-download", className="text-btn"),
                ],
                className="controls",
            ),
            html.Div(id="lab-note", className="callout", children=f"{supply_note} {demand_note}"),
            html.Div(
                [
                    html.Div([html.Div(["Labour supply", about("lfs_unemployment_rate")], className="section-title"), graph(supply_plot, "lab-supply-graph")], className="panel"),
                    html.Div([html.Div(["Labour demand", about("vacancies")], className="section-title"), graph(demand_plot, "lab-demand-graph")], className="panel"),
                ],
                className="grid-2",
            ),
            html.Div(
                [
                    html.Div([html.Div("Age, 2021 Census", className="section-title"), graph(age_plot, "lab-age-graph")], className="panel"),
                    html.Div([html.Div("Education, 2021 Census", className="section-title"), graph(education_plot, "lab-edu-graph")], className="panel"),
                ],
                className="grid-2",
            ),
        ],
        className="page",
    )


def labour_area_options(data: Store) -> list[dict]:
    options = [{"label": "British Columbia — province", "value": "pr|British Columbia"}]
    regions = data.frame("SELECT geo_name FROM geo_names WHERE geo_level = 'er' ORDER BY geo_name")
    options.extend({"label": f"{name} — economic region", "value": f"er|{name}"} for name in regions["geo_name"])
    options.append({"label": "North Coast and Nechako — JVWS region", "value": "jv|North Coast and Nechako"})
    for row in data.salfe_areas().itertuples():
        options.append({"label": f"{row.area_name} — {row.area_kind}", "value": f"salfe|{row.area_name}"})
    divisions = data.frame("SELECT geo_name FROM geo_names WHERE geo_level = 'cd' ORDER BY geo_name")
    options.extend({"label": f"{name} — census division", "value": f"cd|{name}"} for name in divisions["geo_name"])
    municipalities = data.frame("SELECT geo_name FROM csd_profile WHERE geo_name IS NOT NULL ORDER BY geo_name")
    options.extend({"label": f"{name} — municipality", "value": f"csd|{name}"} for name in municipalities["geo_name"])
    return options


def supply_figure(data: Store, token: str, column: str):
    kind, name = token.split("|", 1)
    if kind == "pr":
        meta = next(indicator(key) for key, mapped in LFS_CHOICES if mapped == column)
        figure = line_chart(data.lfs(column), f"{meta['title']}, British Columbia", meta["unit"])
        return figure, meta["limitation"] + " Directly observed."
    if kind == "salfe":
        mapped = "unemployment_rate" if column == "unemployment_rate" else "employment_rate" if column == "employment_rate" else "employment"
        if column not in {"unemployment_rate", "employment_rate", "employment"}:
            return empty_figure("Small-area estimates publish employment, the employment rate, and the unemployment rate."), indicator("salfe_unemployment_rate")["limitation"]
        figure = line_chart(data.salfe_series(name, mapped), f"{mapped.replace('_', ' ').title()}, {name}", "percent" if "rate" in mapped else "persons")
        return figure, indicator("salfe_unemployment_rate")["limitation"]
    if kind in {"csd", "cd"}:
        level = kind
        frame = data.frame(
            """
            SELECT indicator, value FROM census_labour
            WHERE geo_level = ? AND geo_name = ? AND indicator IN ('population_15', 'labour_force', 'employed', 'unemployed', 'not_in_labour_force')
            """,
            [level, name],
        )
        labels = {
            "population_15": "Population 15+",
            "labour_force": "Labour force",
            "employed": "Employed",
            "unemployed": "Unemployed",
            "not_in_labour_force": "Not in labour force",
        }
        frame["label"] = frame["indicator"].map(labels)
        figure = bar_chart(frame.dropna(subset=["value"]), "label", "value", f"2021 Census labour status, {name}")
        return figure, "One census reference year. The monthly Labour Force Survey is not published for this geography. " + indicator("census_unemployment_rate")["limitation"]
    return empty_figure("No labour-supply series is published for this geography."), "Economic-region and JVWS-region figures are demand statistics. They are not shown here as rural labour supply."


def demand_figure(data: Store, token: str, column: str):
    kind, name = token.split("|", 1)
    meta = indicator(column if column in INDICATORS else "vacancies")
    if kind == "pr":
        figure = line_chart(data.vacancy_series(PROVINCE, column), f"{meta['title']}, British Columbia", meta["unit"])
        return figure, meta["limitation"]
    if kind in {"er", "jv"}:
        series = data.vacancy_series(name, column)
        if series.dropna(subset=["value"]).empty:
            return empty_figure(f"JVWS does not publish {name} on its own."), "North Coast and Nechako are combined in the vacancy survey. The separate census regions are not given that combined number."
        figure = line_chart(series, f"{meta['title']}, {name}", meta["unit"])
        return figure, meta["limitation"]
    if kind == "salfe":
        outlook_name = {
            "Vancouver": "Mainland South West",
            "Victoria": "Vancouver Island Coast",
        }.get(name)
        if outlook_name or name in set(data.frame("SELECT DISTINCT geo_name FROM outlook")["geo_name"]):
            target = outlook_name or name
            figure = line_chart(data.outlook_series(target, "Job Openings"), f"Projected job openings, {target}", "openings")
            return figure, indicator("outlook_openings")["limitation"]
    return empty_figure("Job vacancies are not published for this geography."), "A provincial or regional vacancy count is not assigned to a municipality or a rural block."


def composition_figures(data: Store, token: str):
    kind, name = token.split("|", 1)
    level = {"pr": "pr", "cd": "cd", "csd": "csd"}.get(kind)
    if level is None and kind == "pr":
        level = "pr"
    if level is None:
        message = empty_figure("Age and education are published for the province, census divisions, and municipalities.")
        return message, message
    census_name = PROVINCE if kind == "pr" else name
    age = data.age(level, census_name)
    education = data.education(level, census_name)
    short_education = {
        "No certificate, diploma or degree": "No certificate",
        "High (secondary) school diploma or equivalency certificate": "High school diploma",
        "Postsecondary certificate, diploma or degree": "Postsecondary",
    }
    if not education.empty:
        education = education.copy()
        education["label"] = education["education"].map(lambda value: short_education.get(value, value))
    age_figure = bar_chart(age, "age", "value", f"Population aged 15 and over, {census_name}")
    education_figure = bar_chart(education, "label" if not education.empty else "education", "value", f"Highest certificate, {census_name}")
    return age_figure, education_figure


def page_occupations() -> html.Div:
    data = get_store()
    occupations = data.occupations()
    options = [{"label": f"{row.occupation} ({row.noc})", "value": row.noc} for row in occupations.itertuples()]
    industries = [{"label": name, "value": name} for name in data.industries()]
    cards, left, right = occupation_view(data, options[0]["value"] if options else None)
    return html.Div(
        [
            html.Div(indicator("cops_shortage")["limitation"], className="callout"),
            dcc.Tabs(
                id="occ-tab",
                value="occupation",
                children=[
                    dcc.Tab(label="Occupation", value="occupation"),
                    dcc.Tab(label="Industry", value="industry"),
                ],
            ),
            html.Div(
                [
                    labeled("NOC occupation", dcc.Dropdown(id="occ-noc", options=options, value=options[0]["value"] if options else None, clearable=False)),
                    labeled("NAICS sector", dcc.Dropdown(id="occ-industry", options=industries, value=industries[0]["value"] if industries else None, clearable=False)),
                    html.Button("Download occupation view", id="occ-download", className="text-btn"),
                ],
                className="controls",
            ),
            html.Div(cards, id="occ-summary", className="cards"),
            html.Div(
                [
                    html.Div(graph(left, "occ-graph"), className="panel"),
                    html.Div(graph(right, "occ-graph-2"), className="panel"),
                ],
                className="grid-2",
            ),
        ],
        className="page",
    )


def page_tfwp() -> html.Div:
    data = get_store()
    years = data.lmia_years()
    year = _full_lmia_year(data)
    cards, stream_figure, class_figure, occupation_figure, employers = tfwp_view(data, year)
    return html.Div(
        [
            html.Div(indicator("lmia_positions")["limitation"], className="callout"),
            html.Div(
                [
                    labeled("Year", dcc.Dropdown(id="tfw-year", options=[{"label": item, "value": item} for item in years], value=year, clearable=False)),
                    html.Button("Download TFWP table", id="tfw-download", className="text-btn"),
                ],
                className="controls",
            ),
            html.Div(cards, id="tfw-cards", className="cards"),
            html.Div(
                [
                    html.Div([html.Div(["Approved positions by stream", about("lmia_low_wage")], className="section-title"), graph(stream_figure, "tfw-stream")], className="panel"),
                    html.Div([html.Div("Large CMAs, small CMAs, and outside CMAs", className="section-title"), html.Div("Employer municipality, not a rural block.", className="note"), graph(class_figure, "tfw-class")], className="panel"),
                ],
                className="grid-2",
            ),
            html.Div(
                [
                    html.Div([html.Div("Approvals by occupation", className="section-title"), graph(occupation_figure, "tfw-occ")], className="panel"),
                    html.Div(
                        [
                            html.Div("Employers with the most approved positions", className="section-title"),
                            html.Div(employers, id="tfw-employers"),
                            html.Div("Industry is not on the public positive LMIA list, so approvals are not shown by NAICS. Workplace coordinates are not published, so no employer markers are drawn.", className="callout"),
                        ],
                        className="panel stack",
                    ),
                ],
                className="grid-2",
            ),
        ],
        className="page",
    )


def register_callbacks(application: Dash) -> None:
    @application.callback(Output("page-content", "children"), Output("page-title", "children"), Output("app-shell", "className"), Input("url", "pathname"), Input("shell-class", "data"))
    def route(pathname: str | None, shell_class: str | None):
        path = pathname or "/"
        pages = {
            "/": ("Overview", page_overview),
            "/map": ("Geographic Explorer", page_map),
            "/labour": ("Labour Market", page_labour),
            "/occupations": ("Occupations and Industries", page_occupations),
            "/tfwp": ("Temporary Foreign Worker Program", page_tfwp),
        }
        title, builder = pages.get(path, pages["/"])
        return builder(), title, shell_class or ""

    @application.callback(Output("shell-class", "data"), Input("collapse-nav", "n_clicks"), State("shell-class", "data"))
    def collapse(clicks, current):
        if not clicks:
            return no_update
        return "" if current == "collapsed" else "collapsed"

    @application.callback(Output("ov-trend-graph", "figure"), Input("ov-trend", "value"))
    def overview_trend(column):
        meta = next((indicator(key) for key, mapped in LFS_CHOICES if mapped == column), indicator("lfs_unemployment_rate"))
        return line_chart(get_store().lfs(column), f"{meta['title']}, British Columbia", meta["unit"])

    @application.callback(Output("cmp-left", "options"), Output("cmp-right", "options"), Input("cmp-indicator", "value"))
    def comparison_choices(indicator_id):
        options = area_options(get_store(), indicator_id)
        return options, options

    @application.callback(
        Output("cmp-indicator", "value"),
        Output("cmp-left", "value"),
        Output("cmp-right", "value"),
        Input("preset-victoria", "n_clicks"),
        Input("preset-cities", "n_clicks"),
        Input("preset-size", "n_clicks"),
        Input("preset-outside", "n_clicks"),
        prevent_initial_call=True,
    )
    def presets(victoria, cities, size, outside):
        from dash import ctx

        triggered = ctx.triggered_id
        if triggered == "preset-victoria":
            return "category_population", "cmacat|Victoria|large_cma_rural", "cmacat|Victoria|large_cma_urban"
        if triggered == "preset-cities":
            return "salfe_unemployment_rate", "salfe|Vancouver", "salfe|Victoria"
        if triggered == "preset-size":
            return "population_2021", "group|Small CMAs", "group|Large CMAs"
        if triggered == "preset-outside":
            return "population_2021", "group|Outside CMAs", "group|Large CMAs"
        return no_update, no_update, no_update

    @application.callback(
        Output("cmp-graph", "figure"),
        Output("cmp-note", "children"),
        Input("cmp-indicator", "value"),
        Input("cmp-left", "value"),
        Input("cmp-right", "value"),
    )
    def draw_comparison(indicator_id, left, right):
        data = get_store()
        left_value, left_period, left_note = resolve_comparison(data, indicator_id, left)
        right_value, right_period, right_note = resolve_comparison(data, indicator_id, right)
        meta = indicator(indicator_id)
        period = left_period if left_period == right_period else " / ".join(str(item) for item in (left_period, right_period) if item)
        figure = comparison_chart(_token_label(left), left_value, _token_label(right), right_value, f"{meta['title']} · {period}", meta["unit"] or "value")
        note = left_note if left_note == right_note else f"{left_note} {right_note}"
        return figure, note

    @application.callback(Output("download-data", "data", allow_duplicate=True), Input("cmp-download", "n_clicks"), State("cmp-indicator", "value"), State("cmp-left", "value"), State("cmp-right", "value"), prevent_initial_call=True)
    def download_comparison(clicks, indicator_id, left, right):
        if not clicks:
            return no_update
        data = get_store()
        rows = []
        for token in (left, right):
            value, period, note = resolve_comparison(data, indicator_id, token)
            meta = indicator(indicator_id)
            rows.append({"area": _token_label(token), "indicator": meta["title"], "period": period, "value": value, "unit": meta["unit"], "source": meta["source"], "observation_class": meta["observation_class"], "limitation": note})
        return dcc.send_data_frame(pd.DataFrame(rows).to_csv, "bc-lmis-comparison.csv", index=False)

    @application.callback(
        Output("map-indicator", "options"),
        Output("map-indicator", "value"),
        Output("map-search", "options"),
        Output("map-search", "value", allow_duplicate=True),
        Input("map-layer", "value"),
        prevent_initial_call=True,
    )
    def map_controls(layer):
        options = _map_indicator_options(layer)
        return options, options[0]["value"], _search_options(get_store(), layer), None

    @application.callback(Output("map-period", "options"), Output("map-period", "value"), Input("map-layer", "value"), Input("map-indicator", "value"))
    def map_period_options(layer, indicator_id):
        options, value = map_periods(get_store(), layer, indicator_id)
        return options, value

    @application.callback(
        Output("map-graph", "figure"),
        Output("map-layer-note", "children"),
        Input("map-layer", "value"),
        Input("map-indicator", "value"),
        Input("map-period", "value"),
        Input("map-search", "value"),
        Input("map-reset-token", "data"),
    )
    def draw_map(layer, indicator_id, period, search_id, reset_token):
        if indicator_id not in {item[0] for item in MAP_INDICATORS.get(layer, [])}:
            return no_update, no_update
        figure, note = map_figure(get_store(), layer, indicator_id, period, None if reset_token and not search_id else search_id, reset_token or 0)
        return figure, note

    @application.callback(Output("map-search", "value", allow_duplicate=True), Output("map-reset-token", "data"), Input("map-reset", "n_clicks"), State("map-reset-token", "data"), prevent_initial_call=True)
    def reset_map(clicks, token):
        if not clicks:
            return no_update, no_update
        return None, (token or 0) + 1

    @application.callback(
        Output("map-panel", "children", allow_duplicate=True),
        Output("map-selected", "data", allow_duplicate=True),
        Input("map-graph", "clickData"),
        State("map-period", "value"),
        prevent_initial_call=True,
    )
    def show_feature(click, period):
        if not click or not click.get("points"):
            return no_update, no_update
        feature_id = click["points"][0].get("location")
        return selection_panel(get_store(), feature_id, period), feature_id

    @application.callback(
        Output("map-panel", "children", allow_duplicate=True),
        Output("map-selected", "data", allow_duplicate=True),
        Input("map-search", "value"),
        State("map-period", "value"),
        prevent_initial_call=True,
    )
    def search_feature(feature_id, period):
        if not feature_id:
            return no_update, no_update
        return selection_panel(get_store(), feature_id, period), feature_id

    application.clientside_callback(
        """
        function(n) {
            if (!n) { return window.dash_clientside.no_update; }
            const node = document.getElementById("explorer-stage");
            if (!node) { return window.dash_clientside.no_update; }
            if (!document.fullscreenElement) { node.requestFullscreen(); }
            else { document.exitFullscreen(); }
            return window.dash_clientside.no_update;
        }
        """,
        Output("map-selected", "data", allow_duplicate=True),
        Input("map-full", "n_clicks"),
        prevent_initial_call=True,
    )

    @application.callback(
        Output("download-map", "data"),
        Input("map-image", "n_clicks"),
        State("map-layer", "value"),
        State("map-indicator", "value"),
        State("map-period", "value"),
        State("map-search", "value"),
        prevent_initial_call=True,
    )
    def download_map(clicks, layer, indicator_id, period, search_id):
        if not clicks:
            return no_update
        figure, _note = map_figure(get_store(), layer, indicator_id, period, search_id)
        try:
            image = figure.to_image(format="png", scale=2, width=1200, height=800)
        except Exception:
            return dcc.send_string("Use the camera icon on the map to save a PNG in this browser.", "bc-lmis-map.txt")
        return dcc.send_bytes(lambda buffer: buffer.write(image), "bc-lmis-map.png")

    @application.callback(
        Output("download-data", "data", allow_duplicate=True),
        Input("map-csv", "n_clicks"),
        State("map-layer", "value"),
        State("map-indicator", "value"),
        State("map-period", "value"),
        prevent_initial_call=True,
    )
    def download_layer(clicks, layer, indicator_id, period):
        if not clicks:
            return no_update
        frame, note, _categorical = map_frame(get_store(), layer, indicator_id, period)
        export = frame[["id", "name", "value"]].copy()
        export["period"] = period
        export["note"] = note
        return dcc.send_data_frame(export.to_csv, "bc-lmis-map.csv", index=False)

    @application.callback(Output("download-profile", "data"), Input("map-profile", "n_clicks"), State("map-selected", "data"), State("map-period", "value"), prevent_initial_call=True)
    def download_profile(clicks, feature_id, period):
        if not clicks or not feature_id:
            return no_update
        rows = []
        for node in selection_panel(get_store(), feature_id, period):
            if isinstance(node, html.Table):
                for row in node.children:
                    cells = [cell.children for cell in row.children]
                    rows.append({"item": cells[0], "value": cells[1], "note": cells[2]})
        if not rows:
            rows = [{"item": "area", "value": feature_id, "note": "No published indicators"}]
        return dcc.send_data_frame(pd.DataFrame(rows).to_csv, "bc-lmis-profile.csv", index=False)

    @application.callback(
        Output("lab-supply-graph", "figure"),
        Output("lab-demand-graph", "figure"),
        Output("lab-age-graph", "figure"),
        Output("lab-edu-graph", "figure"),
        Output("lab-note", "children"),
        Input("lab-area", "value"),
        Input("lab-supply", "value"),
        Input("lab-demand", "value"),
    )
    def draw_labour(token, supply, demand):
        data = get_store()
        supply_plot, supply_note = supply_figure(data, token, supply)
        demand_plot, demand_note = demand_figure(data, token, demand)
        age_plot, education_plot = composition_figures(data, token)
        return supply_plot, demand_plot, age_plot, education_plot, f"{supply_note} {demand_note}"

    @application.callback(Output("download-data", "data", allow_duplicate=True), Input("lab-download", "n_clicks"), State("lab-area", "value"), State("lab-supply", "value"), prevent_initial_call=True)
    def download_labour(clicks, token, column):
        if not clicks:
            return no_update
        kind, name = token.split("|", 1)
        data = get_store()
        if kind == "pr":
            frame = data.lfs(column)
        elif kind == "salfe":
            frame = data.salfe_series(name, "unemployment_rate")
        else:
            frame = data.frame("SELECT indicator, value FROM census_labour WHERE geo_name = ?", [name])
        frame = frame.copy()
        frame["area"] = name
        frame["source_note"] = "Suppressed values are blank."
        return dcc.send_data_frame(frame.to_csv, "bc-lmis-labour.csv", index=False)

    @application.callback(
        Output("occ-summary", "children"),
        Output("occ-graph", "figure"),
        Output("occ-graph-2", "figure"),
        Input("occ-tab", "value"),
        Input("occ-noc", "value"),
        Input("occ-industry", "value"),
    )
    def draw_occupation(tab, noc, industry_name):
        data = get_store()
        if tab == "industry":
            return industry_view(data, industry_name)
        return occupation_view(data, noc)

    @application.callback(Output("download-data", "data", allow_duplicate=True), Input("occ-download", "n_clicks"), State("occ-noc", "value"), prevent_initial_call=True)
    def download_occupation(clicks, noc):
        if not clicks or not noc:
            return no_update
        data = get_store()
        openings = data.outlook_series(PROVINCE, "Job Openings", noc)
        openings["measure"] = "projected job openings"
        employment = data.outlook_series(PROVINCE, "Employment", noc)
        employment["measure"] = "projected employment"
        approvals = data.lmia_occupation_series(noc)
        approvals["measure"] = "LMIA-approved positions"
        frame = pd.concat([openings, employment, approvals], ignore_index=True)
        frame["noc"] = noc
        frame["source_note"] = indicator("cops_shortage")["limitation"]
        return dcc.send_data_frame(frame.to_csv, "bc-lmis-occupation.csv", index=False)

    @application.callback(Output("tfw-cards", "children"), Output("tfw-stream", "figure"), Output("tfw-class", "figure"), Output("tfw-occ", "figure"), Output("tfw-employers", "children"), Input("tfw-year", "value"))
    def draw_tfwp(year):
        return tfwp_view(get_store(), year)

    @application.callback(Output("download-data", "data", allow_duplicate=True), Input("tfw-download", "n_clicks"), State("tfw-year", "value"), prevent_initial_call=True)
    def download_tfwp(clicks, year):
        if not clicks:
            return no_update
        frame = get_store().lmia_by_stream()
        frame["source"] = indicator("lmia_positions")["source"]
        frame["limitation"] = indicator("lmia_positions")["limitation"]
        return dcc.send_data_frame(frame.to_csv, "bc-lmis-lmia.csv", index=False)


def _token_label(token: str | None) -> str:
    if not token:
        return "Area"
    return token.split("|")[-1].replace("_", " ")


def occupation_view(data: Store, noc: str | None):
    if not noc:
        return [], empty_figure("No occupations in the outlook file."), empty_figure("")
    title = data.one("SELECT max(occupation) FROM outlook WHERE noc = ?", [noc]) or noc
    openings = data.outlook_series(PROVINCE, "Job Openings", noc)
    employment = data.outlook_series(PROVINCE, "Employment", noc)
    wage = data.occupation_wage(noc)
    approvals = data.lmia_occupation_series(noc)
    vacancies = data.frame(
        """
        SELECT ref_date AS period, value FROM vacancy_occupation
        WHERE indicator = 'vacancies' AND occupation LIKE ? AND value IS NOT NULL
        ORDER BY ref_date
        """,
        [f"%[{noc}]%"],
    )
    cards = [
        metric_card("Projected openings", _latest_text(openings, "openings"), "WorkBC outlook · British Columbia", "outlook_openings"),
        metric_card("Projected employment", _latest_text(employment, "persons"), "WorkBC outlook · British Columbia", "outlook_employment"),
        metric_card("Job Bank median wage, 2024", format_value(wage, "dollars per hour"), "Outlook file · not a JVWS offered wage", "offered_wage"),
        metric_card("LMIA-approved positions", _sum_text(approvals), "All years in the hub · not hires", "lmia_positions"),
        metric_card("National shortage class", "Unavailable", "COPS is not in the data hub", "cops_shortage"),
    ]
    left = line_chart(openings, f"Projected job openings, {title}", "openings")
    if not vacancies.empty:
        right = line_chart(vacancies, f"Job vacancies, {title}", "vacancies")
    else:
        right = line_chart(approvals.rename(columns={"value": "value"}), f"LMIA-approved positions, {title}", "approved positions")
    return cards, left, right


def industry_view(data: Store, industry_name: str | None):
    if not industry_name:
        return [], empty_figure("No industry table."), empty_figure("")
    regions = data.industry_regions(industry_name, "vacancies")
    period = regions["ref_date"].iloc[0] if not regions.empty else ""
    quotients = data.location_quotients()
    if quotients.empty:
        selected = quotients
    else:
        selected = quotients[quotients["vacancy_industry"] == industry_name]
        if selected.empty:
            selected = quotients[quotients["industry"] == industry_name]
    lq_period = selected["period"].iloc[0] if not selected.empty else ""
    cards = [
        metric_card("Job vacancies", _named_total(regions), f"{period} · JVWS sector table is provincial", "vacancies"),
        metric_card("Location quotient", "See chart", f"Business counts, {lq_period}. Establishments, not employment or payroll.", "payroll_employees"),
        metric_card("LMIA by industry", "Unavailable", "The public LMIA list has no NAICS code.", "lmia_positions"),
        metric_card("National shortage class", "Unavailable", indicator("cops_shortage")["limitation"], "cops_shortage"),
    ]
    left = bar_chart(regions, "geo_name", "value", f"Job vacancies, {industry_name}")
    right = bar_chart(selected, "geo_name", "quotient", f"Business-count location quotient, {industry_name}", horizontal=True)
    return cards, left, right


def tfwp_view(data: Store, year: str | None):
    year = year or _full_lmia_year(data)
    streams = data.lmia_by_stream()
    stream_figure = empty_figure("No positive LMIA rows.")
    if not streams.empty:
        import plotly.express as px

        from bc_lmis.explorer.figures import style

        stream_figure = style(px.line(streams, x="year", y="positions", color="stream", markers=True), "LMIA-approved positions by stream", 340)
    classes = data.lmia_by_cma_class(year) if year else pd.DataFrame()
    class_figure = bar_chart(classes, "group_name", "positions", f"Approved positions by municipality class, {year}")
    occupations = data.lmia_occupations(12)
    occupations["label"] = occupations["noc_title"].fillna(occupations["noc_code"])
    occupation_figure = bar_chart(occupations, "label", "positions", "Occupations with the most approved positions, all years", horizontal=True)
    match = data.lmia_match(year) if year else pd.DataFrame()
    placed = data.one("SELECT sum(positions) FROM lmia_area_year WHERE year = ?", [year]) if year else None
    low = data.one("SELECT sum(positions) FROM lmia_area_year WHERE year = ? AND stream = 'Low Wage'", [year]) if year else None
    employers = data.lmia_employer_count(year)
    negative = data.one("SELECT count(*) FROM lmia_decisions WHERE decision = 'negative' AND year = ?", [year]) if year else None
    quarters = data.lmia_quarters(year) if year else 0
    cards = [
        metric_card("Approved positions", format_value(placed, "approved positions"), f"{year} · {quarters} quarter(s) · matched municipalities", "lmia_positions"),
        metric_card("Low-wage stream", format_value(low, "approved positions"), f"{year} · matched municipalities", "lmia_low_wage"),
        metric_card("Employers", format_value(employers, "employers"), f"{year} · distinct names on the positive list", "lmia_positions"),
        metric_card("Negative decisions", format_value(negative, "decisions"), f"{year} · decisions, not positions", "lmia_positions"),
    ]
    if not match.empty:
        unplaced = match.loc[match["match_quality"].isin(["ambiguous", "unmatched"]), "positions"].sum(min_count=1)
        cards.append(metric_card("Not mapped", format_value(None if pd.isna(unplaced) else unplaced, "approved positions"), "Ambiguous or unmatched municipality names", "lmia_positions"))
    employer_table = data.lmia_employers(12)
    header = html.Tr([html.Th(column) for column in ("Employer", "Municipality", "Match", "Approved positions")])
    body = [
        html.Tr(
            [
                html.Td(row.employer),
                html.Td(row.city or ""),
                html.Td(row.match_quality or ""),
                html.Td(format_value(row.positions, "approved positions")),
            ]
        )
        for row in employer_table.itertuples()
    ]
    table = html.Table([html.Thead(header), html.Tbody(body)], className="data-table")
    note = html.P(
        "Largest employers on the positive list, all years. The match column is the municipality name. Unmatched and ambiguous names stay in this table and are not placed on the map.",
        className="note",
    )
    return cards, stream_figure, class_figure, occupation_figure, html.Div([note, table])


def _latest_text(frame: pd.DataFrame, unit: str) -> str:
    plotted = frame.dropna(subset=["value"]) if frame is not None and "value" in frame.columns else pd.DataFrame()
    if plotted.empty:
        return "Unavailable"
    return format_value(plotted.iloc[-1]["value"], unit)


def _sum_text(frame: pd.DataFrame) -> str:
    if frame is None or frame.empty or frame["value"].dropna().empty:
        return "Unavailable"
    return format_value(frame["value"].sum(min_count=1), "approved positions")


def _named_total(frame: pd.DataFrame) -> str:
    if frame is None or frame.empty:
        return "Unavailable"
    match = frame[frame["geo_name"] == PROVINCE]
    row = match if not match.empty else frame
    value = row.iloc[0]["value"]
    return format_value(value, "vacancies")
