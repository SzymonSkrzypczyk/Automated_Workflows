"""Read a single verified release for the lifetime of the worker."""

import csv
import io
from urllib.parse import parse_qs, urlencode

from dash import Dash, Input, Output, dcc, html
from flask import abort, request, send_file

from dashboard.components.viewer import scene_file
from dashboard.components.views import DATA, FOLDER, YEARS, note
from dashboard.pages.qc import CASES, name, qc
from dashboard.pages.science import change, compare, overview, ranked, spatial, trend
from pipeline.settings import CFG, CITIES, INDICES

app = Dash(__name__, title="Urban Atlas · Poland", update_title=None)
server = app.server
server.add_url_rule("/scene/<attempt>/<layer>", view_func=scene_file)
PAGES = {
    "/": ("Overview", "Urban surface profiles"),
    "/compare": ("Compare", "Compare cities"),
    "/spatial": ("Maps", "Spatial explorer"),
    "/trends": ("Trends", "Summer trends"),
    "/change": ("Change", "Paired change"),
    "/qc": ("QC centre", "Quality control"),
}


@server.get("/export/<filename>")
def export(filename):
    if filename not in ["report.html", "report.json", "observations.csv"]:
        abort(404)
    return send_file(FOLDER / filename, as_attachment=filename != "report.html")


def field(key, title, options, value, multi=False):
    return html.Div(
        [
            html.Label(title, htmlFor=key),
            dcc.Dropdown(
                options,
                value,
                id=key,
                clearable=multi,
                multi=multi,
                searchable=multi or key == "attempt",
            ),
        ],
        id=key + "-box",
        className="field",
    )


app.layout = html.Div(
    [
        dcc.Location(id="url", refresh=False),
        html.A("Skip to content", href="#main", className="skip"),
        html.Header(
            html.Div(
                [
                    dcc.Link(
                        [
                            html.Img(
                                src="/assets/atlas.svg", alt="", width=32, height=32
                            ),
                            "Urban Atlas",
                        ],
                        href="/",
                        className="brand",
                    ),
                    html.Nav(id="nav"),
                    html.Span("Sentinel-2 L2A", className="sensor"),
                ],
                className="wrap header",
            )
        ),
        html.Main(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.H1(id="title"),
                                html.P(
                                    f"Poland · {len(CITIES)} urban cores · Summers {min(YEARS)}–{max(YEARS)}"
                                ),
                            ]
                        ),
                        dcc.RadioItems(
                            [
                                {
                                    "label": html.Span([html.B(k), html.Small(t)]),
                                    "value": k,
                                }
                                for k, t in zip(
                                    INDICES, ("Vegetation", "Built-up", "Water")
                                )
                            ],
                            "NDVI",
                            id="index",
                            className="switch",
                        ),
                    ],
                    className="headline",
                ),
                html.Div(
                    [
                        field("cities", "Cities", list(CITIES), list(CITIES), True),
                        field("city", "City", list(CITIES), "Kraków"),
                        field("base", "Baseline", YEARS, min(YEARS)),
                        field("year", "Summer", YEARS, max(YEARS)),
                        field(
                            "sort", "Rank by", ["Index", "Coverage", "City"], "Index"
                        ),
                        field(
                            "overlay",
                            "Overlay",
                            [
                                {"label": v, "value": k}
                                for k, v in [
                                    ("swipe", "Satellite swipe"),
                                    ("None", "Index only"),
                                    ("scl", "Scene classes"),
                                    ("valid", "Valid pixels"),
                                ]
                            ],
                            "swipe",
                        ),
                        field(
                            "attempt",
                            "Acquisition or attempt",
                            [{"label": name(r), "value": r["attempt"]} for r in CASES],
                            CASES[0]["attempt"],
                        ),
                        html.A("Download CSV", id="download", download=""),
                    ],
                    className="filters",
                ),
                dcc.Loading(html.Div(id="content"), color="#26765f", delay_show=300),
                html.Footer(
                    [
                        html.B("Urban Atlas"),
                        note(
                            "Sentinel-2 L2A · 0.08° × 0.06° urban cores · 20 m grid · * Legacy source"
                        ),
                        html.Code(DATA["run"]),
                    ]
                ),
            ],
            className="wrap",
            id="main",
            tabIndex=-1,
        ),
    ]
)

fields = ["cities", "city", "base", "year", "sort", "overlay", "attempt"]


@app.callback(
    Output("title", "children"),
    Output("nav", "children"),
    Output("attempt", "value"),
    Output("index", "style"),
    Output("download", "style"),
    *[Output(k + "-box", "style") for k in fields],
    Input("url", "pathname"),
    Input("url", "search"),
)
def route(path, query):
    show = {
        "/compare": ["cities", "year", "sort"],
        "/change": ["city", "base", "year"],
        "/spatial": ["cities", "year", "overlay"],
        "/trends": ["cities"],
        "/qc": ["attempt"],
    }.get(path, [])
    nav = [
        dcc.Link(v[0], href=k, className="active" if k == path else "")
        for k, v in PAGES.items()
    ]
    attempt = parse_qs((query or "").lstrip("?")).get("attempt", [CASES[0]["attempt"]])[
        0
    ]
    hide = {"display": "none"}
    return [
        PAGES.get(path, PAGES["/"])[1],
        nav,
        attempt,
        hide if path == "/qc" else {},
        {} if path == "/compare" else hide,
        *[{} if k in show else hide for k in fields],
    ]


@app.callback(
    Output("content", "children"),
    Input("url", "pathname"),
    Input("index", "value"),
    *[Input(k, "value") for k in fields],
    Input("url", "search"),
)
def view(path, index, cities, city, base, year, sort, overlay, attempt, query=""):
    if path in ("/compare", "/trends", "/spatial") and not cities:
        return note("Select at least one city.")
    pages = {
        "/compare": lambda: compare(cities, year, index, sort),
        "/spatial": lambda: spatial(cities, year, index, overlay),
        "/trends": lambda: trend(cities, index),
        "/change": lambda: change(city, base, year, index),
        "/qc": lambda: qc(attempt),
    }
    scene = parse_qs((query or "").lstrip("?")).get("scene", ["Warszawa"])[0]
    return pages.get(path, lambda: overview(index, scene))()


@app.callback(
    Output("download", "href"),
    Input("cities", "value"),
    Input("year", "value"),
    Input("index", "value"),
    Input("sort", "value"),
)
def download_url(cities, year, index, sort):
    return "/comparison.csv?" + urlencode(
        {"city": cities or [], "year": year, "index": index, "sort": sort}, doseq=True
    )


@server.get("/comparison.csv")
def download():
    cities = request.args.getlist("city")
    year = request.args.get("year", type=int)
    index = request.args.get("index", "NDVI")
    sort = request.args.get("sort", "Index")
    if (
        year not in YEARS
        or index not in INDICES
        or sort not in ("Index", "City", "Coverage")
    ):
        abort(400)
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(
        [
            "city",
            "date",
            "collection",
            "clear",
            "total",
            "tile_cloud_pct",
            "attempt",
            *INDICES,
            "scene_id",
            "valid_fraction",
            *CFG["bands"],
            *[f"{k}_{m}" for k in INDICES for m in ("median", "std", "n")],
        ]
    )
    for r in ranked(cities, year, index, sort):
        out.writerow(
            [
                r[k]
                for k in (
                    "city",
                    "date",
                    "collection",
                    "clear",
                    "total",
                    "cloud",
                    "attempt",
                )
            ]
            + [r["stats"][k]["mean"] for k in INDICES]
            + [r["id"], r["fraction"], *[r["bands"][b] for b in CFG["bands"]]]
            + [r["stats"][k][m] for k in INDICES for m in ("median", "std", "n")]
        )
    return send_file(
        io.BytesIO(buf.getvalue().encode("utf-8-sig")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"urban-cores-{year}.csv",
    )
