from urllib.parse import urlencode

import plotly.graph_objects as go
from dash import dcc, html

from dashboard.components.viewer import (
    exports,
    focus_scene,
    gallery,
    legend,
    swipe,
    url,
)
from dashboard.components.views import (
    COLORS,
    DATA,
    FAILED,
    MAP_NOTE,
    ROWS,
    YEARS,
    age,
    chart,
    country,
    details,
    grid,
    link,
    metric,
    note,
    panel,
    raster,
    stamp,
    table,
)
from pipeline.settings import CFG, CITIES, INDICES


def accepted(cities, year=None):
    return [
        r
        for r in ROWS
        if r["city"] in cities
        and r["state"] == "accepted"
        and (year is None or year == r["year"])
    ]


def overview(idx, selected):
    latest = []
    notices = [
        html.Li(
            f"{r['city']} · {r['year']} update failed. Showing the previous verified release. {r['reason']}"
        )
        for r in FAILED
    ]
    for city in CITIES:
        cases = accepted([city])
        newest = next(r for r in ROWS if r["city"] == city and r["year"] == max(YEARS))
        if newest["state"] != "accepted":
            notices.append(html.Li(f"{city} · {newest['year']} · {newest['reason']}"))
        if cases:
            latest.append(max(cases, key=lambda r: r["year"]))
    latest.sort(key=lambda r: r["stats"][idx]["mean"], reverse=True)
    total = sum(r["total"] for r in latest)
    clear = sum(r["clear"] for r in latest)
    good = len(accepted(CITIES))
    held = sum(r["state"] != "accepted" for r in DATA["cases"])
    if not latest:
        return [
            html.Ul(notices),
            note("No accepted observations. Check the QC centre."),
        ]
    chosen = next((r for r in latest if r["city"] == selected), latest[0])
    ranking = []
    scale = max(abs(r["stats"][idx]["mean"]) for r in latest) or 1
    for r in latest:
        mean = r["stats"][idx]["mean"]
        thumb = (
            html.Img(src=url(r, "rgb"), alt="", width=44, height=36)
            if gallery(r)
            else None
        )
        name = dcc.Link(
            [thumb, r["city"]],
            href="/?" + urlencode({"scene": r["city"]}),
            title="View " + r["city"],
            className="city-name" + (" selected" if r == chosen else ""),
        )
        # All rows share a symmetric scale with zero at the centre.
        offset = 50 * mean / scale
        marker = html.I(
            style={
                "left": f"{50 + min(0, offset)}%",
                "width": f"{abs(offset)}%",
                "background": COLORS[idx],
            }
        )
        score = html.Div(
            [
                html.Div(marker, className="bar", **{"aria-hidden": "true"}),
                html.B(f"{mean:+.3f}"),
            ],
            className="score",
        )
        ranking.append(
            [
                name,
                score,
                html.Time([stamp(r), html.Small(f"{age(r):,} days ago")]),
                f"{r['fraction']:.2%}",
                link(r),
            ]
        )
    return [
        html.Ul(notices) if notices else None,
        grid(
            focus_scene(chosen, idx),
            html.Section(
                [
                    html.H2("Latest accepted observations"),
                    table(["City", idx + " mean", "Acquired", "Clear", "QC"], ranking),
                    note(
                        "Bars extend from zero. Select a city and drag the divider to compare imagery with the index."
                    ),
                ],
                className="ledger",
            ),
            cls="overview",
        ),
        html.Div(
            [
                html.Span(f"{good} of {len(ROWS)} city-summers accepted"),
                html.Span(
                    f"{clear / total:.2%} clear across the latest scenes ({clear:,} of {total:,} pixels)"
                ),
                dcc.Link(
                    f"{held} held attempt" + ("s" if held != 1 else ""), href="/qc"
                ),
            ],
            className="audit-line",
        ),
        grid(
            panel(
                "Study areas",
                country(latest, idx),
                note(f"Marker size increases with mean {idx} · Natural Earth"),
                cls="map",
            ),
            panel(
                "Summer profiles",
                traces(list(CITIES), idx),
                note(
                    "Each point represents one accepted summer. Diamonds mark legacy imagery."
                ),
            ),
            cls="split",
        ),
    ]


def ranked(cities, year, idx, sort):
    rows = accepted(cities, year)
    rows.sort(
        key=lambda r: (
            r["city"]
            if sort == "City"
            else (-r["fraction"] if sort == "Coverage" else -r["stats"][idx]["mean"])
        )
    )
    return rows


def compare(cities, year, idx, sort):
    rows = ranked(cities, year, idx, sort)
    if not rows:
        return [note("No accepted observations for this selection.")]
    names = [r["city"] for r in rows]
    bars = go.Figure()
    for k in INDICES:
        bars.add_bar(
            name=k,
            y=names,
            orientation="h",
            x=[r["stats"][k]["mean"] for r in rows],
            marker_color=COLORS[k],
        )
    bars.update_yaxes(autorange="reversed", automargin=True)
    bars.update_xaxes(zerolinecolor="#879993")
    # Reserve room for MNDWI even when Plotly measures before the font loads.
    bars.update_layout(legend_entrywidth=56)
    heat = go.Figure(
        go.Heatmap(
            x=list(INDICES),
            y=names,
            z=[[r["stats"][k]["mean"] for k in INDICES] for r in rows],
            texttemplate="%{z:.3f}",
            colorscale=["#964829", "#f4f3e7", "#137453"],
            zmin=-0.65,
            zmax=0.65,
            showscale=False,
        )
    )
    heat.update_layout(yaxis=dict(autorange="reversed", automargin=True))
    return [
        grid(
            panel("Mean spectral indices", chart(bars, 440)),
            panel("City profiles", chart(heat, 440)),
        ),
        panel(
            idx + " ranking",
            table(
                [
                    "City",
                    "Acquired",
                    "Mean",
                    "Median",
                    "SD",
                    "Pixels",
                    "Clear",
                    "Tile cloud",
                    "QC",
                ],
                [
                    [
                        r["city"],
                        stamp(r),
                        *[
                            f"{r['stats'][idx][k]:+.4f}"
                            for k in ("mean", "median", "std")
                        ],
                        f"{r['stats'][idx]['n']:,}",
                        f"{r['fraction']:.2%}",
                        f"{r['cloud']:.2f}%",
                        link(r),
                    ]
                    for r in rows
                ],
            ),
            note(
                f"{len(rows)} of {len(cities)} selected cities usable. * Legacy collection. Tile cloud is separate from local coverage."
            ),
        ),
    ]


def spatial(cities, year, layer, overlay):
    rows = accepted(cities, year)
    if overlay == "swipe" and rows:
        return [
            html.Div(
                [
                    note(
                        "Move the divider or use the arrow keys. Select Infrared to highlight vegetation in red."
                    ),
                    legend(layer),
                ],
                className="guide",
            ),
            grid(
                *[
                    html.Section(
                        [
                            html.Div(
                                [html.H2(r["city"]), html.Span(stamp(r)), link(r)],
                                className="scene-head",
                            ),
                            swipe(r, layer),
                            details(r, layer),
                        ],
                        className="scene",
                    )
                    for r in rows
                ],
                cls="gallery",
            ),
            note(
                "10 m satellite composites and 20 m index colours. Select Index only for pixel coordinates and values."
            ),
        ]
    return [
        note(MAP_NOTE),
        grid(
            *[
                panel(
                    r["city"] + " · " + stamp(r),
                    raster(r, layer, overlay=overlay),
                    details(r, layer),
                    link(r),
                )
                for r in rows
            ]
        )
        if rows
        else note("No usable scenes."),
    ]


def traces(cities, key):
    fig = go.Figure()
    for city in cities:
        data = {r["year"]: r for r in accepted([city])}

        def value(y):
            if y not in data:
                return None
            return (
                data[y]["stats"][key]["mean"]
                if key in INDICES
                else data[y]["bands"][key]
            )

        fig.add_scatter(
            name=city,
            x=YEARS,
            y=[value(y) for y in YEARS],
            mode="lines+markers",
            connectgaps=False,
            marker=dict(
                size=8,
                symbol=[
                    "diamond" if y in data and "*" in stamp(data[y]) else "circle"
                    for y in YEARS
                ],
            ),
            text=[stamp(data[y]) if y in data else "" for y in YEARS],
            hovertemplate="%{text}<br>%{y:.4f}<extra>%{fullData.name}</extra>",
        )
    fig.update_xaxes(dtick=1)
    fig.update_layout(
        colorway=[
            "#127155",
            "#db7e42",
            "#4369a0",
            "#a03c64",
            "#997e26",
            "#893bba",
            "#159bad",
            "#48523e",
            "#a82e30",
        ]
    )
    return chart(fig, 330)


def trend(cities, idx):
    return [
        panel(
            idx + " · summer mean",
            traces(cities, idx),
            note(
                "Hover for acquisition dates. Diamonds and * mark fallback imagery. Gaps indicate withheld data."
            ),
        ),
        html.H2("Mean surface reflectance"),
        grid(*[panel(b.upper(), traces(cities, b)) for b in CFG["bands"]]),
    ]


def change(city, base, target, idx):
    pair = next(
        (
            p
            for p in DATA["pairs"]
            if (p["city"], p["base"], p["target"]) == (city, base, target)
        ),
        None,
    )
    if base >= target:
        return [note("Choose a baseline earlier than the target summer.")]
    if not pair or pair["state"] != "accepted":
        return [
            note(pair["reason"] if pair else "Both summers need accepted observations.")
        ]
    a, b = [accepted([city], year)[0] for year in (base, target)]
    m = pair["stats"][idx]
    fig = go.Figure(
        go.Bar(
            x=[-0.4875 + i * 0.025 for i in range(40)],
            y=m["hist"],
            marker_color=["#b0514b"] * 20 + ["#18805d"] * 20,
        )
    )
    fig.update_xaxes(title="Index difference")
    fig.update_yaxes(title="Pixels", automargin=True)
    return [
        grid(
            metric(
                "Mean change", f"{m['mean']:+.4f}", idx + " · target minus baseline"
            ),
            metric(
                "Common pixels",
                f"{m['n']:,}",
                f"{m['n'] / a['total']:.2%} of {a['total']:,}",
            ),
            metric("Seasonal gap", f"{pair['days']} days", "Calendar dates aligned"),
            metric("Median change", f"{m['median']:+.4f}", f"SD {m['std']:.4f}"),
            cls="metrics",
        ),
        grid(
            panel(stamp(a), raster(a, idx), link(a), exports(a, idx)),
            panel(stamp(b), raster(b, idx), link(b), exports(b, idx)),
            panel("Paired difference", raster(a, idx, diff=b)),
            cls="three",
        ),
        note(MAP_NOTE),
        grid(
            panel(
                city + " · satellite comparison",
                swipe(a, idx, other=b, compact=True),
                note(stamp(a) + " and " + stamp(b)),
            ),
            panel(
                "Distribution on common pixels",
                chart(fig),
                note(
                    "End bins include tails beyond ±0.5. Display saturation does not affect statistics."
                ),
            ),
        ),
    ]
