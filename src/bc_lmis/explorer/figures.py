"""Plotly charts and maps for the explorer."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go

from bc_lmis.explorer.names import CATEGORY_LABELS

BLUE = "#1d6fbf"
NAVY = "#16324f"
MUTED = "#5c6b7a"
GRID = "#e6edf3"
CATEGORY_COLORS = {
    "large_cma_urban": "#0b3a82",
    "large_cma_rural": "#7eb6e0",
    "small_cma_urban": "#1f7a4d",
    "small_cma_rural": "#8fd0a8",
    "outside_cma_urban": "#c47b17",
    "outside_cma_rural": "#e6c98a",
}


def format_value(value, unit: str) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return "Unavailable"
    if unit == "percent":
        return f"{value:.1f}%"
    if unit == "dollars per hour":
        return f"${value:,.2f}"
    if isinstance(value, float) and value == int(value):
        return f"{int(value):,}"
    if isinstance(value, float):
        return f"{value:,.1f}"
    return f"{value:,}"


def empty_figure(message: str) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[{"text": message, "showarrow": False, "font": {"size": 14, "color": MUTED}}],
        paper_bgcolor="white",
        plot_bgcolor="white",
        margin={"l": 24, "r": 24, "t": 24, "b": 24},
        height=320,
    )
    return figure


def style(figure: go.Figure, title: str, height: int = 360) -> go.Figure:
    figure.update_layout(
        title={"text": title, "font": {"size": 15, "color": NAVY}, "x": 0},
        paper_bgcolor="white",
        plot_bgcolor="white",
        margin={"l": 56, "r": 20, "t": 52, "b": 48},
        font={"family": "Segoe UI, Helvetica, Arial, sans-serif", "color": "#1c2b36", "size": 12},
        height=height,
        hoverlabel={"bgcolor": "white", "font_size": 12},
        legend={"orientation": "h", "y": -0.2},
        coloraxis_colorbar={"thickness": 12, "len": 0.75, "outlinewidth": 0},
    )
    figure.update_xaxes(showgrid=False, linecolor="#d5dde6", title=None)
    figure.update_yaxes(gridcolor=GRID, linecolor="#d5dde6", zeroline=False)
    return figure


def line_chart(frame, title: str, y_title: str) -> go.Figure:
    plotted = frame.dropna(subset=["value"]) if frame is not None else frame
    if plotted is None or plotted.empty:
        return empty_figure("No published values for this selection.")
    figure = px.line(plotted, x="period", y="value", markers=True)
    figure.update_traces(line_color=BLUE, marker_color=BLUE, connectgaps=False)
    figure.update_yaxes(title=y_title)
    return style(figure, title)


def bar_chart(frame, x: str, y: str, title: str, color: str | None = None, color_map: dict | None = None, horizontal: bool = False) -> go.Figure:
    plotted = frame.dropna(subset=[y]) if frame is not None else frame
    if plotted is None or plotted.empty:
        return empty_figure("No published values for this selection.")
    if horizontal:
        figure = px.bar(plotted, x=y, y=x, color=color, color_discrete_map=color_map, orientation="h")
        figure.update_yaxes(autorange="reversed", title=None, automargin=True)
        height = max(320, 26 * len(plotted) + 90)
    else:
        figure = px.bar(plotted, x=x, y=y, color=color, color_discrete_map=color_map)
        height = 360
    figure.update_traces(marker_line_width=0)
    if color is None:
        figure.update_traces(marker_color=BLUE)
    figure = style(figure, title, height=height)
    if horizontal:
        figure.update_layout(margin={"l": 16, "r": 16, "t": 52, "b": 36})
    return figure


def comparison_chart(left_label: str, left_value, right_label: str, right_value, title: str, unit: str) -> go.Figure:
    rows = []
    if left_value is not None:
        rows.append({"area": left_label, "value": left_value})
    if right_value is not None:
        rows.append({"area": right_label, "value": right_value})
    if not rows:
        return empty_figure("Neither area has a published value for this indicator.")
    figure = px.bar(rows, x="area", y="value")
    figure.update_traces(marker_color=["#1d6fbf", "#7eb6e0"][: len(rows)], marker_line_width=0)
    figure.update_yaxes(title=unit)
    return style(figure, title, height=320)


def _category_label(value) -> str:
    if value is None or (isinstance(value, float) and value != value) or str(value) in {"", "nan", "None"}:
        return "Unavailable"
    return CATEGORY_LABELS.get(value, "Unavailable")


def choropleth(geojson: dict, frame, title: str, center: dict | None = None, zoom: float | None = None, categorical: bool = False) -> go.Figure:
    if frame is None or frame.empty:
        return empty_figure("This layer has no features.")
    plotted = frame.copy()
    if "detail" not in plotted.columns:
        plotted["detail"] = ""
    plotted["detail"] = plotted["detail"].fillna("").astype(str)
    plotted["hover"] = [
        f"{_category_label(value) if isinstance(value, str) else format_value(value, 'persons')}<br>{detail}"
        for value, detail in zip(plotted["value"], plotted["detail"], strict=False)
    ]
    default_center = {"lat": 54.6, "lon": -125.5}
    if categorical:
        plotted["label"] = plotted["value"].map(_category_label)
        figure = px.choropleth_map(
            plotted,
            geojson=geojson,
            locations="id",
            featureidkey="properties.id",
            color="label",
            hover_name="name",
            custom_data=["hover"],
            hover_data={"id": False, "value": False, "label": False, "detail": False, "hover": False},
            color_discrete_map={CATEGORY_LABELS[key]: color for key, color in CATEGORY_COLORS.items()} | {"Unavailable": "#d9dee5"},
            map_style="carto-positron",
            zoom=zoom or 6,
            center=center or default_center,
            opacity=0.86,
        )
    else:
        figure = px.choropleth_map(
            plotted,
            geojson=geojson,
            locations="id",
            featureidkey="properties.id",
            color="value",
            hover_name="name",
            custom_data=["hover"],
            hover_data={"id": False, "detail": False, "hover": False},
            color_continuous_scale=["#e7f0fa", "#7eb0df", "#1d6fbf", "#0d2c4a"],
            map_style="carto-positron",
            zoom=zoom or 6,
            center=center or default_center,
            opacity=0.86,
        )
    figure.update_traces(
        marker_line_width=0.4,
        marker_line_color="#4c5d6e",
        hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]}<extra></extra>",
    )
    figure.update_layout(
        margin={"l": 4, "r": 8, "t": 40, "b": 108},
        paper_bgcolor="#f3f5f8",
        height=720,
        autosize=True,
        title={"text": title, "font": {"size": 15, "color": NAVY}, "x": 0.01, "y": 0.98},
        font={"family": "Segoe UI, Helvetica, Arial, sans-serif", "size": 12},
        legend={"orientation": "h", "yanchor": "top", "y": -0.04, "x": 0, "bgcolor": "rgba(255,255,255,0.96)"},
        coloraxis_colorbar={
            "thickness": 10,
            "len": 0.35,
            "x": 0,
            "xref": "paper",
            "y": -0.06,
            "yanchor": "top",
            "orientation": "h",
            "outlinewidth": 0,
            "bgcolor": "rgba(255,255,255,0.9)",
        },
        uirevision="map",
    )
    if center is None:
        figure.update_layout(map={"fitbounds": False, "center": {"lat": 54.4, "lon": -126.8}, "zoom": 3.15})
    else:
        figure.update_layout(map={"fitbounds": False, "center": center, "zoom": zoom or 6})
    return figure


GRAPH_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["select2d", "lasso2d"],
    "toImageButtonOptions": {"format": "png", "filename": "bc-lmis", "scale": 2},
    "responsive": True,
}
