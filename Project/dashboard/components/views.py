from datetime import date

import numpy as np
import plotly.graph_objects as go
from dash import dcc, html

from pipeline.publication import current, verify_bundle
from pipeline.settings import CITIES, FALLBACK, ROOT, load
from pipeline.settings import DATA as WORK

FOLDER = current()
verify_bundle(FOLDER)
DATA = load(FOLDER / "report.json")
failure_file = WORK / "reports" / "failures.json"
FAILED = load(failure_file)["cases"] if failure_file.exists() else []
DATA["cases"].extend(FAILED)
ROWS = DATA["observations"]
YEARS = DATA["years"]
COLORS = {"NDVI": "#18805d", "NDBI": "#ba6130", "MNDWI": "#2871ba"}
LABELS = {"NDVI": "Vegetation", "NDBI": "Built-up signal", "MNDWI": "Water signal"}
SCALES = {
    "NDVI": ["#824d31", "#e3c690", "#f7f3dd", "#82c981", "#005437"],
    "NDBI": ["#205844", "#90bd90", "#faf2d8", "#e9884a", "#953919"],
    "MNDWI": ["#784a34", "#ddb676", "#faf5e8", "#80cee7", "#125691"],
    "change": ["#912f53", "#ef9877", "#faf7ec", "#6ac1ac", "#075655"],
    "scl": [
        "#111",
        "#933",
        "#535353",
        "#764f41",
        "#15803d",
        "#ddb66b",
        "#2582ce",
        "#7e91a4",
        "#bfc6d7",
        "#fff",
        "#85eeec",
        "#bce2ef",
    ],
    "valid": ["#77898a", "#28a477"],
}


def badge(state):
    return html.Span(state.capitalize(), className="badge " + state)


def note(text):
    return html.P(text, className="note")


def panel(title, *children, cls=""):
    return html.Section([html.H2(title), *children], className="panel " + cls)


def grid(*children, cls=""):
    return html.Div(list(children), className="grid " + cls)


def metric(label, value, detail=""):
    return html.Div(
        [html.Small(label), html.Strong(value), html.Span(detail)], className="metric"
    )


def link(row):
    return (
        dcc.Link("Inspect ↗", href="/qc?attempt=" + row["attempt"])
        if row.get("attempt")
        else "—"
    )


def table(head, body):
    return html.Div(
        html.Table(
            [
                html.Thead(html.Tr([html.Th(s) for s in head])),
                html.Tbody([html.Tr([html.Td(x) for x in row]) for row in body]),
            ]
        ),
        className="scroll",
    )


def age(r):
    return (date.today() - date.fromisoformat(r["date"])).days


def stamp(r):
    return r["date"] + (" *" if r["collection"] == FALLBACK else "")


def chart(fig, h=340, custom=False):
    if not custom:
        fig.update_layout(
            template="plotly_white",
            margin=dict(t=15, l=42, r=16, b=42),
            legend=dict(orientation="h", y=-0.18),
            font=dict(family="Arial", color="#405b59"),
            hovermode="closest",
        )
        fig.update_yaxes(gridcolor="#e8eeed")
    fig.update_layout(height=h, autosize=True)
    return dcc.Graph(
        figure=fig,
        config={"displaylogo": False, "responsive": True, "displayModeBar": "hover"},
        style={"width": "100%", "height": f"{h}px"},
    )


def country(rows, idx):
    x, y = zip(*load(ROOT / "dashboard/assets/poland.json"))
    fig = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            mode="lines",
            fill="toself",
            line=dict(color="#73a89d", width=1.3),
            fillcolor="#24534d",
            hoverinfo="skip",
        )
    )
    color = {"NDVI": "#adf0ac", "MNDWI": "#91d5ff", "NDBI": "#ffc18d"}[idx]
    values = [r["stats"][idx]["mean"] for r in rows]
    if values:
        lo, hi = min(values), max(values)
        fig.add_scatter(
            x=[CITIES[r["city"]][0] for r in rows],
            y=[CITIES[r["city"]][1] for r in rows],
            mode="markers+text",
            text=[r["city"] for r in rows],
            textposition=[
                "top center"
                if r["city"] in ("Gdańsk", "Poznań", "Łódź")
                else "bottom center"
                if r["city"] in ("Kraków", "Wrocław", "Rzeszów")
                else "middle left"
                if r["city"] == "Lublin"
                else "middle right"
                for r in rows
            ],
            marker=dict(
                size=[10 + 13 * (v - lo) / max(hi - lo, 0.00001) for v in values],
                color=color,
                opacity=1,
                line=dict(color="#123931", width=2),
            ),
            textfont=dict(color="white", size=12),
            customdata=values,
            hovertemplate="%{text}<br>" + idx + " %{customdata:.3f}<extra></extra>",
        )
    fig.update_layout(
        showlegend=False,
        margin=dict(l=0, t=0, b=0, r=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    axis = dict(
        showticklabels=False,
        zeroline=False,
        gridcolor="rgba(255,255,255,0.05)",
        fixedrange=True,
        dtick=1,
    )
    fig.update_xaxes(**axis, range=[13.5, 24.8])
    fig.update_yaxes(**axis, range=[48.4, 55.55], scaleanchor="x", scaleratio=1.55)
    return chart(fig, 408, True)


def samples(r, layer):
    with np.load(FOLDER / (r["attempt"] + ".npz")) as f:
        return f[layer]


def raster(r, layer, diff=None, overlay="None"):
    vals = samples(r, layer)
    if diff is not None:
        vals = samples(diff, layer) - vals
        layer = "change"
    tr = r["grid"]["transform"]
    geo = dict(x0=(tr[2] + 10) / 1000, y0=(tr[5] - 10) / 1000, dx=0.06, dy=-0.06)
    limits = {"scl": (-0.5, 11.5), "valid": (0, 1), "change": (-0.4, 0.4)}
    low, high = limits.get(layer, (-1, 1))
    fig = go.Figure()
    for key, v, alpha in [(layer, vals, 1)] + (
        [] if overlay == "None" else [(overlay, samples(r, overlay), 0.52)]
    ):
        a, b = limits.get(key, (low, high))
        scale = SCALES[key]
        if key == "scl":
            scale = [(t / 12, c) for i, c in enumerate(scale) for t in (i, i + 1)]
        fig.add_heatmap(
            z=v,
            zmin=a,
            zmax=b,
            colorscale=scale,
            opacity=alpha,
            **geo,
            showscale=alpha == 1,
            colorbar=dict(
                thickness=10,
                len=0.88,
                dtick=1 if key in limits and key != "change" else None,
            ),
            hoverongaps=False,
            hovertemplate=key
            + " %{z:.4f}<br>%{x:.2f} E · %{y:.2f} N km<extra></extra>",
        )
    fig.update_layout(
        plot_bgcolor="#d8dfdf",
        margin=dict(l=52, t=5, b=35, r=5),
        paper_bgcolor="white",
        font=dict(size=10),
    )
    fig.update_xaxes(constrain="domain", showgrid=False)
    fig.update_yaxes(scaleanchor="x", showgrid=False)
    return chart(fig, 360, True)


def details(row, index):
    st = row["stats"][index]
    return note(
        f"Mean {st['mean']:+.3f} · Median {st['median']:+.3f} · SD {st['std']:.3f} · {st['n']:,} pixels"
    )


MAP_NOTE = "EPSG:32634 · km · Grey indicates missing pixels. Hover for a 20 m pixel sampled every 60 m. Statistics use the full grid."
