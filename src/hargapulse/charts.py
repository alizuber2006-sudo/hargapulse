"""The dashboard's charts. Each function takes a small table and returns a Plotly figure.

Colours: blue for one series, orange for a second, grey for anything in the background. Blue and
orange stay easy to tell apart for people who are colour-blind.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

from hargapulse.stats import to_sen

BLUE, ORANGE, RED, GREY = "#257de0", "#f47230", "#ec4647", "#b8bdc4"
INK, SOFT_INK, GRID, SURFACE = "#191919", "#666666", "#e6e8eb", "#ffffff"
BLUES = [[0, "#cce3fd"], [0.5, "#519ced"], [1, "#0e3d7e"]]  # light = cheap, dark = expensive
# The camera, zoom and drag buttons get in the way on a phone
CONFIG = {"displayModeBar": False, "scrollZoom": False}


def tidy(figure: go.Figure, height: int, **layout) -> go.Figure:
    """The look every chart shares."""
    figure.update_layout(
        height=height, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE, font=dict(color=SOFT_INK, size=13), dragmode=False,
        hoverlabel=dict(bgcolor=SURFACE, font=dict(color=INK, size=13), bordercolor=GRID),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None),
    )  # fmt: skip
    figure.update_layout(**layout)
    figure.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True, fixedrange=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True, fixedrange=True)
    return figure


def state_map(table: pd.DataFrame, borders: dict) -> go.Figure:
    """Malaysia coloured by basket cost. States without enough data are grey, not cheap.

    The states are drawn as plain shapes. Plotly's own map type first downloads a world map
    from another website, so the page would depend on that website being up.
    """
    cost = to_sen(table.set_index("state").cost)
    low, high = cost.min(), cost.max()
    figure = go.Figure()
    for feature in borders["features"]:
        state = feature["properties"]["state"]
        x, y = [], []
        for polygon in feature["geometry"]["coordinates"]:
            x += [point[0] for point in polygon[0]] + [None]  # None lifts the pen between islands
            y += [point[1] for point in polygon[0]] + [None]
        known = pd.notna(cost.get(state))
        colour = sample_colorscale(BLUES, (cost[state] - low) / (high - low))[0] if known else GREY
        label = f"RM{cost[state]:.2f}" if known else "Not enough data"
        figure.add_scatter(x=x, y=y, mode="lines", fill="toself", fillcolor=colour, name="",
                           line=dict(color=SURFACE, width=0.6), hoveron="fills",
                           text=f"<b>{state}</b><br>{label}", hoverinfo="text",
                           showlegend=False)  # fmt: skip
    # An invisible point carries the colour scale
    figure.add_scatter(x=[None], y=[None], mode="markers", showlegend=False, marker=dict(
        color=[low], cmin=low, cmax=high, colorscale=BLUES, showscale=True,
        colorbar=dict(orientation="h", thickness=10, len=0.7, y=-0.02, yanchor="top",
                      tickprefix="RM", outlinewidth=0)))  # fmt: skip
    tidy(figure, 260)
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False, scaleanchor="x")
    return figure


def cost_ranking(table: pd.DataFrame, label: str) -> go.Figure:
    """One dot per area, with a line showing the 95% interval. Cheapest at the top."""
    rows = table.dropna(subset="cost").sort_values("cost", ascending=False)
    rows[["cost", "low", "high"]] = to_sen(rows[["cost", "low", "high"]])
    figure = go.Figure(go.Scatter(
        x=rows.cost, y=rows[label], mode="markers", marker=dict(size=10, color=BLUE),
        error_x=dict(type="data", symmetric=False, array=rows.high - rows.cost,
                     arrayminus=rows.cost - rows.low, color="#9dc8f7", thickness=3, width=0),
        customdata=rows[["low", "high", "shops"]],
        hovertemplate="<b>%{y}</b><br>RM%{x:.2f}<br>Likely range RM%{customdata[0]:.2f} to "
                      "RM%{customdata[1]:.2f}<br>%{customdata[2]} shops<extra></extra>",
    ))  # fmt: skip
    for row in rows.itertuples():
        figure.add_annotation(x=1, xref="paper", y=getattr(row, label), text=f"RM{row.cost:.0f}",
                              showarrow=False, xanchor="left", font=dict(color=INK))  # fmt: skip
    return tidy(figure, 60 + 30 * len(rows), margin=dict(l=8, r=52, t=8, b=8),
                xaxis=dict(tickprefix="RM"), yaxis=dict(showgrid=False))  # fmt: skip


def basket_ranking(table: pd.DataFrame, mine: str) -> go.Figure:
    """The total of a visitor's own basket in each state, with their state picked out."""
    rows = table.dropna(subset="total")[::-1]
    rows = rows.assign(total=to_sen(rows.total))
    figure = go.Figure(go.Bar(
        x=rows.total, y=rows.state, orientation="h", width=0.62,
        marker=dict(color=[BLUE if state == mine else GREY for state in rows.state], cornerradius=4),
        text=[f"RM{total:.2f}" for total in rows.total], textposition="outside",
        textfont=dict(color=INK), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>RM%{x:.2f}<extra></extra>",
    ))  # fmt: skip
    return tidy(figure, 50 + 30 * len(rows), xaxis=dict(range=[0, rows.total.max() * 1.25], tickprefix="RM"),
                yaxis=dict(showgrid=False))  # fmt: skip


def basket_differences(rows: pd.DataFrame, mine: str, other: str) -> go.Figure:
    """Which items make the visitor's state cost more (right, red) or less (left, blue)."""
    rows = rows[rows.difference.abs() >= 0.005][::-1]
    figure = go.Figure(go.Bar(
        x=rows.difference, y=rows.name, orientation="h", width=0.62,
        marker=dict(color=[RED if gap > 0 else BLUE for gap in rows.difference], cornerradius=4),
        text=[f"{'+' if gap > 0 else '−'}RM{abs(gap):.2f}" for gap in rows.difference],
        textposition="outside", textfont=dict(color=INK), cliponaxis=False,
        customdata=rows[["quantity", "mine", "other"]],
        hovertemplate=f"<b>%{{y}}</b> × %{{customdata[0]}}<br>{mine}: RM%{{customdata[1]:.2f}} each<br>"
                      f"{other}: RM%{{customdata[2]:.2f}} each<extra></extra>",
    ))  # fmt: skip
    edge = rows.difference.abs().max() * 1.6
    low = -edge if rows.difference.min() < 0 else 0
    high = edge if rows.difference.max() > 0 else 0
    figure.add_vline(x=0, line=dict(color=SOFT_INK, width=1))
    return tidy(figure, 50 + 32 * len(rows), xaxis=dict(range=[low, high], tickprefix="RM"),
                yaxis=dict(showgrid=False))  # fmt: skip


def price_history(rows: pd.DataFrame, festivals: pd.DataFrame | None = None) -> go.Figure:
    """Weekly typical price, with a band holding the middle half of shops."""
    figure = go.Figure()
    figure.add_scatter(x=rows.week, y=rows.high_price, line=dict(width=0), hoverinfo="skip",
                       showlegend=False)  # fmt: skip
    figure.add_scatter(x=rows.week, y=rows.low_price, line=dict(width=0), fill="tonexty",
                       fillcolor="rgba(37,125,224,0.16)", hoverinfo="skip",
                       name="Middle half of shops")  # fmt: skip
    figure.add_scatter(
        x=rows.week, y=rows.median_price, name="Typical price", line=dict(color=BLUE, width=2),
        customdata=rows[["low_price", "high_price", "shops"]],
        hovertemplate="Week of %{x|%d %b %Y}<br><b>RM%{y:.2f}</b><br>Middle half RM"
                      "%{customdata[0]:.2f} to RM%{customdata[1]:.2f}<br>%{customdata[2]} shops"
                      "<extra></extra>",
    )  # fmt: skip
    if festivals is not None:
        for day in festivals.date:
            figure.add_vline(x=day, line=dict(color=SOFT_INK, width=1), opacity=0.45)
    return tidy(figure, 340, yaxis=dict(tickprefix="RM", rangemode="tozero"), hovermode="x")


def changes(rows: pd.DataFrame) -> go.Figure:
    """Rises to the right in red, falls to the left in blue."""
    rows = rows.sort_values("same_shop_change")
    figure = go.Figure(go.Bar(
        x=rows.same_shop_change, y=rows.name, orientation="h", width=0.62,
        marker=dict(color=[RED if change > 0 else BLUE for change in rows.same_shop_change],
                    cornerradius=4),
        text=[f"{change:+.0f}%" for change in rows.same_shop_change], textposition="outside",
        textfont=dict(color=INK), cliponaxis=False,
        customdata=rows[["price_before", "price_after", "low", "high", "matched_shops", "unit"]],
        hovertemplate="<b>%{y}</b> (%{customdata[5]})<br>Typical shop: %{x:+.1f}%<br>Likely range "
                      "%{customdata[2]:+.1f}% to %{customdata[3]:+.1f}%<br>"
                      "%{customdata[4]} shops compared<extra></extra>",
    ))  # fmt: skip
    edge = rows.same_shop_change.abs().max() * 1.45
    low = -edge if rows.same_shop_change.min() < 0 else 0
    high = edge if rows.same_shop_change.max() > 0 else 0
    return tidy(figure, 50 + 32 * len(rows), xaxis=dict(range=[low, high], ticksuffix="%"),
                yaxis=dict(showgrid=False))  # fmt: skip


def festival_years(rows: pd.DataFrame) -> go.Figure:
    """One dot per year for each item, so readers can see how steady the pattern is."""
    figure = go.Figure()
    figure.add_vline(x=0, line=dict(color=SOFT_INK, width=1.5))
    figure.add_scatter(
        x=rows.change, y=rows.name, mode="markers",
        marker=dict(size=10, color=BLUE, opacity=0.75, line=dict(color=SURFACE, width=2)),
        customdata=rows[["year", "shops"]],
        hovertemplate="<b>%{y}</b>, %{customdata[0]}<br>%{x:+.1f}% against nearby normal weeks"
                      "<br>%{customdata[1]} shops<extra></extra>",
    )  # fmt: skip
    return tidy(figure, 70 + 34 * rows.name.nunique(), xaxis=dict(ticksuffix="%"),
                yaxis=dict(autorange="reversed"))  # fmt: skip


def method_errors(scores: dict, chosen: str) -> go.Figure:
    """Average error of each forecasting method. Shorter is better."""
    rows = pd.DataFrame(scores).T.sort_values("error_percent", ascending=False)
    figure = go.Figure(go.Bar(
        x=rows.error_percent, y=[name.capitalize() for name in rows.index], orientation="h",
        width=0.55, marker=dict(color=[BLUE if name == chosen else GREY for name in rows.index],
                                cornerradius=4),
        text=[f"{error:.1f}%" for error in rows.error_percent], textposition="outside",
        textfont=dict(color=INK), cliponaxis=False, customdata=rows[["mae_rm"]],
        hovertemplate="<b>%{y}</b><br>Average error %{x:.2f}%, or RM%{customdata[0]:.2f}"
                      "<extra></extra>",
    ))  # fmt: skip
    return tidy(figure, 200, xaxis=dict(range=[0, rows.error_percent.max() * 1.2],
                                        ticksuffix="%"), yaxis=dict(showgrid=False))  # fmt: skip


def forecast_history(real: pd.DataFrame, test: pd.DataFrame, method: str,
                     ahead: pd.Series | None) -> go.Figure:
    """Real prices, the forecasts from the final test, and the next forecast if there is one."""
    figure = go.Figure()
    figure.add_scatter(x=real.week, y=real.median_price, name="Real price",
                       line=dict(color=BLUE, width=2),
                       hovertemplate="Real: RM%{y:.2f}<extra></extra>")  # fmt: skip
    figure.add_scatter(x=test.target_week, y=test[method], name="Forecast made 4 weeks before",
                       line=dict(color=ORANGE, width=2),
                       hovertemplate="Forecast: RM%{y:.2f}<extra></extra>")  # fmt: skip
    if ahead is not None:
        figure.add_scatter(
            x=[ahead.target_week], y=[ahead.forecast], name="Next forecast", mode="markers",
            marker=dict(size=11, color=ORANGE, symbol="diamond", line=dict(color=SURFACE, width=2)),
            error_y=dict(type="data", symmetric=False, array=[ahead.high - ahead.forecast],
                         arrayminus=[ahead.forecast - ahead.low], color=ORANGE, thickness=2, width=5),
            hovertemplate="Next: RM%{y:.2f}<extra></extra>",
        )  # fmt: skip
    return tidy(figure, 340, yaxis=dict(tickprefix="RM"), hovermode="x unified",
                legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))  # fmt: skip
