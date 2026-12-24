"""The dashboard's charts. Each function takes a small table and returns a Plotly figure.

Colours: pandan green for one series, chilli orange for a second, grey for the background. The green
and orange were checked to stay easy to tell apart for people who are colour-blind.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

from hargapulse.stats import to_sen

GREEN, CHILLI, GREY = "#008573", "#d9562b", "#bdbbb0"
INK, SOFT_INK, GRID, SURFACE = "#1c2624", "#5d6663", "#e8e4d8", "#fffdf8"
GREENS = [[0, "#d3ede4"], [0.5, "#4aa693"], [1, "#04443b"]]  # light = cheap, dark = expensive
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


def outline(feature: dict) -> tuple[list, list]:
    """A state's border as one line. None lifts the pen between islands."""
    x, y = [], []
    for polygon in feature["geometry"]["coordinates"]:
        x += [point[0] for point in polygon[0]] + [None]
        y += [point[1] for point in polygon[0]] + [None]
    return x, y


def map_look(state: str, cost: pd.Series, low: float, high: float, when: str = "") -> dict:
    """The colour and hover text of one state. States without enough data are grey, not cheap."""
    known = pd.notna(cost.get(state))
    label = f"RM{cost[state]:.2f}" if known else "Not enough data"
    share = (cost[state] - low) / (high - low) if known and high > low else 0.5
    return {"fillcolor": sample_colorscale(GREENS, share)[0] if known else GREY,
            "text": f"<b>{state}</b>{when}<br>{label}"}  # fmt: skip


def draw_map(borders: dict, cost: pd.Series, low: float, high: float, when: str = "") -> go.Figure:
    """Malaysia as plain shapes. Plotly's own map type first downloads a world map from another
    website, so the page would depend on that website being up."""
    figure = go.Figure()
    for feature in borders["features"]:
        x, y = outline(feature)
        figure.add_scatter(x=x, y=y, mode="lines", fill="toself", name="", hoveron="fills", hoverinfo="text",
                           line=dict(color=SURFACE, width=0.6), showlegend=False,
                           **map_look(feature["properties"]["state"], cost, low, high, when))  # fmt: skip
    # An invisible point carries the colour scale
    figure.add_scatter(x=[None], y=[None], mode="markers", showlegend=False, marker=dict(
        color=[low], cmin=low, cmax=high, colorscale=GREENS, showscale=True,
        colorbar=dict(orientation="h", thickness=10, len=0.7, y=-0.02, yanchor="top",
                      tickprefix="RM", outlinewidth=0)))  # fmt: skip
    return figure


def state_map(table: pd.DataFrame, borders: dict) -> go.Figure:
    """Malaysia coloured by basket cost."""
    cost = to_sen(table.set_index("state").cost)
    figure = tidy(draw_map(borders, cost, cost.min(), cost.max()), 260)
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False, scaleanchor="x")
    return figure


def map_through_time(table: pd.DataFrame, borders: dict) -> go.Figure:
    """The same map for every quarter, with a play button and a slider.

    One colour scale covers all quarters, so a darker state really did cost more. Only colours and
    labels change between quarters, so the borders are sent to the browser just once.
    """
    wide = to_sen(table.pivot(index="state", columns="quarter_name", values="cost"))
    low, high = wide.min(axis=None), wide.max(axis=None)
    states = [feature["properties"]["state"] for feature in borders["features"]]
    last = wide.columns[-1]
    figure = draw_map(borders, wide[last], low, high, f", {last}")
    figure.frames = [go.Frame(
        name=quarter, traces=list(range(len(states))),
        data=[go.Scatter(**map_look(state, wide[quarter], low, high, f", {quarter}")) for state in states],
    ) for quarter in wide.columns]  # fmt: skip

    def show(frames, speed: int) -> list:
        return [frames, dict(mode="immediate", fromcurrent=False, transition=dict(duration=0),
                             frame=dict(duration=speed, redraw=True))]  # fmt: skip

    button = dict(type="buttons", direction="left", showactive=False, x=0, xanchor="left", y=1.02, yanchor="bottom",
                  bgcolor=SURFACE, bordercolor=GREEN, font=dict(color=GREEN, size=14), pad=dict(l=0, b=6))  # fmt: skip
    tidy(figure, 400, margin=dict(l=8, r=8, t=56, b=8), updatemenus=[button | dict(buttons=[
        dict(label="▶ Play", method="animate", args=show(None, 700)),
        dict(label="❚❚ Pause", method="animate", args=show([None], 0))])],
        sliders=[dict(
            active=len(wide.columns) - 1, x=0, len=1, y=-0.2, pad=dict(t=10, b=0), ticklen=0, minorticklen=0,
            font=dict(color=SURFACE, size=1),  # nineteen labels would overlap, so only the current one shows
            currentvalue=dict(prefix="", font=dict(size=22, color=INK), xanchor="left"),
            bgcolor=GREEN, activebgcolor=GREEN, bordercolor=GREY, borderwidth=0,
            steps=[dict(label=quarter, method="animate", args=show([quarter], 0)) for quarter in wide.columns])])  # fmt: skip
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False, scaleanchor="x")
    return figure


def quarter_lines(table: pd.DataFrame, chosen: list[str]) -> go.Figure:
    """The basket cost over time. Chosen states are coloured, the rest are grey for comparison."""
    figure = go.Figure()
    wide = to_sen(table.pivot(index="quarter", columns="state", values="cost")).dropna(axis=1, how="all")
    names = table.drop_duplicates("quarter").set_index("quarter").quarter_name.reindex(wide.index)
    colours = dict(zip(chosen, [GREEN, CHILLI]))
    for state in sorted(wide.columns, key=lambda name: name in chosen):
        mine = state in colours
        figure.add_scatter(
            x=names, y=wide[state], name=state, showlegend=mine, connectgaps=False,
            mode="lines+markers" if mine else "lines",  # dots, so a quarter between two gaps still shows
            marker=dict(size=6),
            line=dict(color=colours.get(state, GRID), width=2.5 if mine else 1.2),
            hovertemplate=f"<b>{state}</b>, %{{x}}<br>RM%{{y:.2f}}<extra></extra>")  # fmt: skip
    return tidy(figure, 320, yaxis=dict(tickprefix="RM"), xaxis=dict(showgrid=False, nticks=8))


def rain_effects(table: pd.DataFrame) -> go.Figure:
    """The extra tomato price change after heavy rain, against what luck alone gives."""
    figure = go.Figure()
    for source, colour, shift in [("ERA5", GREEN, -0.13), ("MERRA-2", CHILLI, 0.13)]:
        rows = table[table.source == source].reset_index(drop=True)
        place = rows.index + shift
        for row, y in zip(rows.itertuples(), place):
            figure.add_scatter(x=[row.luck_low_percent, row.luck_high_percent], y=[y, y], mode="lines",
                               line=dict(color=GRID, width=14), hoverinfo="skip", showlegend=False)  # fmt: skip
        figure.add_scatter(
            x=rows.extra_change_percent, y=place, mode="markers", marker=dict(size=12, color=colour),
            name={"ERA5": "Main rain record", "MERRA-2": "Second record"}[source],
            customdata=rows[["luck_low_percent", "luck_high_percent", "lag"]],
            hovertemplate="<b>%{customdata[2]} after heavy rain</b><br>Extra change: %{x:+.1f}%<br>Luck alone: "
                          "%{customdata[0]:+.1f}% to %{customdata[1]:+.1f}%<extra></extra>")  # fmt: skip
    figure.add_vline(x=0, line=dict(color=SOFT_INK, width=1))
    lags = table[table.source == "ERA5"].lag
    return tidy(figure, 260, xaxis=dict(ticksuffix="%"), yaxis=dict(
        tickvals=list(range(len(lags))), ticktext=[f"{lag} later" for lag in lags], range=[len(lags) - 0.5, -0.5],
        showgrid=False))  # fmt: skip


def rain_and_price(prices: pd.DataFrame, rain: pd.DataFrame) -> go.Figure:
    """Tomato prices, with a tick along the bottom for every week of heavy rain."""
    figure = go.Figure()
    figure.add_scatter(x=prices.week, y=prices.median_price, name="Tomato price", line=dict(color=CHILLI, width=2),
                       hovertemplate="Week of %{x|%d %b %Y}<br><b>RM%{y:.2f}</b><extra></extra>")  # fmt: skip
    heavy = rain[rain.heavy_rain]
    figure.add_scatter(x=heavy.week, y=[0.25] * len(heavy), name="Week of heavy rain", mode="markers",
                       marker=dict(symbol="line-ns", size=14, line=dict(color=GREEN, width=2)), customdata=heavy[["rain_mm"]],
                       hovertemplate="Week of %{x|%d %b %Y}<br>%{customdata[0]:.0f} mm of rain<extra></extra>")  # fmt: skip
    return tidy(figure, 300, yaxis=dict(tickprefix="RM", rangemode="tozero"))


def simple_chart(table: pd.DataFrame, kind: str, x: str, y: str, title: str) -> go.Figure:
    """The chart under an answer in Ask HargaPulse. The unit comes from the column's name."""
    money, percent = y.endswith("_rm"), y.endswith("_percent")
    unit = dict(tickprefix="RM" if money else "", ticksuffix="%" if percent else "")
    write = (lambda v: f"RM{to_sen(v):.2f}") if money else (lambda v: f"{v:.1f}%") if percent else (lambda v: f"{v:,.4g}")
    if kind == "line":
        rows = table.sort_values(x)
        if x == "quarter_name":  # a quarter with too little data must show as a gap, not be joined up
            ends = [pd.Period(name.replace(" ", ""), "Q") for name in (rows[x].min(), rows[x].max())]
            every = [f"{q.year} Q{q.quarter}" for q in pd.period_range(*ends)]
            if rows[x].is_unique:
                rows = rows.set_index(x).reindex(every).rename_axis(x).reset_index()
        figure = go.Figure(go.Scatter(x=rows[x], y=rows[y], line=dict(color=GREEN, width=2), marker=dict(size=6),
                                      mode="lines+markers" if x == "quarter_name" else "lines",
                                      hovertemplate="%{x}<br><b>%{y:.2f}</b><extra></extra>"))  # fmt: skip
        return tidy(figure, 320, yaxis=dict(title=title, **unit), xaxis=dict(nticks=8))
    rows = table.head(20)[::-1]
    names = [str(int(v)) if isinstance(v, (int, float)) else str(v) for v in rows[x]]
    figure = go.Figure(go.Bar(
        x=rows[y], y=names, orientation="h", width=0.62, marker=dict(color=GREEN, cornerradius=4),
        text=[write(v) if pd.notna(v) else "" for v in rows[y]], textposition="outside", textfont=dict(color=INK),
        cliponaxis=False, hovertemplate="<b>%{y}</b><br>%{text}<extra></extra>"))  # fmt: skip
    edge = rows[y].abs().max() * 1.3
    span = [-edge if rows[y].min() < 0 else 0, edge if rows[y].max() > 0 else 0]
    return tidy(figure, 60 + 30 * len(rows), xaxis=dict(range=span, title=title, **unit),
                yaxis=dict(showgrid=False, type="category"))  # fmt: skip


def cost_ranking(table: pd.DataFrame, label: str) -> go.Figure:
    """One dot per area, with a line showing the 95% interval. Cheapest at the top."""
    rows = table.dropna(subset="cost").sort_values("cost", ascending=False)
    rows[["cost", "low", "high"]] = to_sen(rows[["cost", "low", "high"]])
    figure = go.Figure(go.Scatter(
        x=rows.cost, y=rows[label], mode="markers", marker=dict(size=10, color=GREEN),
        error_x=dict(type="data", symmetric=False, array=rows.high - rows.cost,
                     arrayminus=rows.cost - rows.low, color="#93cdbf", thickness=3, width=0),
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
        marker=dict(color=[GREEN if state == mine else GREY for state in rows.state], cornerradius=4),
        text=[f"RM{total:.2f}" for total in rows.total], textposition="outside",
        textfont=dict(color=INK), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>RM%{x:.2f}<extra></extra>",
    ))  # fmt: skip
    return tidy(figure, 50 + 30 * len(rows), xaxis=dict(range=[0, rows.total.max() * 1.25], tickprefix="RM"),
                yaxis=dict(showgrid=False))  # fmt: skip


def basket_differences(rows: pd.DataFrame, mine: str, other: str) -> go.Figure:
    """Which items make the visitor's state cost more (right, orange) or less (left, green)."""
    rows = rows[rows.difference.abs() >= 0.005][::-1]
    figure = go.Figure(go.Bar(
        x=rows.difference, y=rows.name, orientation="h", width=0.62,
        marker=dict(color=[CHILLI if gap > 0 else GREEN for gap in rows.difference], cornerradius=4),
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
                       fillcolor="rgba(0,133,115,0.16)", hoverinfo="skip",
                       name="Middle half of shops")  # fmt: skip
    figure.add_scatter(
        x=rows.week, y=rows.median_price, name="Typical price", line=dict(color=GREEN, width=2),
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
    """Rises to the right in orange, falls to the left in green."""
    rows = rows.sort_values("same_shop_change")
    figure = go.Figure(go.Bar(
        x=rows.same_shop_change, y=rows.name, orientation="h", width=0.62,
        marker=dict(color=[CHILLI if change > 0 else GREEN for change in rows.same_shop_change],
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
        marker=dict(size=10, color=GREEN, opacity=0.75, line=dict(color=SURFACE, width=2)),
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
        width=0.55, marker=dict(color=[GREEN if name == chosen else GREY for name in rows.index],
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
                       line=dict(color=GREEN, width=2),
                       hovertemplate="Real: RM%{y:.2f}<extra></extra>")  # fmt: skip
    figure.add_scatter(x=test.target_week, y=test[method], name="Forecast made 4 weeks before",
                       line=dict(color=CHILLI, width=2),
                       hovertemplate="Forecast: RM%{y:.2f}<extra></extra>")  # fmt: skip
    if ahead is not None:
        figure.add_scatter(
            x=[ahead.target_week], y=[ahead.forecast], name="Next forecast", mode="markers",
            marker=dict(size=11, color=CHILLI, symbol="diamond", line=dict(color=SURFACE, width=2)),
            error_y=dict(type="data", symmetric=False, array=[ahead.high - ahead.forecast],
                         arrayminus=[ahead.forecast - ahead.low], color=CHILLI, thickness=2, width=5),
            hovertemplate="Next: RM%{y:.2f}<extra></extra>",
        )  # fmt: skip
    return tidy(figure, 340, yaxis=dict(tickprefix="RM"), hovermode="x unified",
                legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))  # fmt: skip
