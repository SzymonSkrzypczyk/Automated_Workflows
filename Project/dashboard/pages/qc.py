from dash import dcc, html

from dashboard.components.views import (
    DATA,
    MAP_NOTE,
    ROWS,
    YEARS,
    badge,
    grid,
    link,
    note,
    panel,
    raster,
    table,
)
from pipeline.settings import CITIES, summer_day

CASES = sorted(
    DATA["cases"], key=lambda r: (r["state"] == "accepted", r["city"], r["year"])
)
POLICY = DATA["policy"]
CLASSES = [
    "No data",
    "Defective",
    "Dark",
    "Cloud shadow",
    "Vegetation",
    "Bare / built",
    "Water",
    "Unclassified",
    "Cloud (medium)",
    "Cloud (high)",
    "Cirrus",
    "Snow / ice",
]


def name(r):
    return f"{r['city']} · {r.get('date', r['year'])} · {r['state']}" + (
        " · reference" if r.get("reference") else ""
    )


def evidence(row):
    title = html.Div(
        [
            badge(row["state"]),
            html.H2(row["reason"]),
            note(row["action"]),
            html.Code(row.get("id", "No acquisition")),
        ]
    )
    if not row.get("output_hash"):
        return [panel("Case evidence", title)]
    ranges = row.get("ranges", row.get("stats"))
    scl_clear = sum(row["scl_counts"][4:7])
    checks = [
        [
            "Clear SCL",
            f"{scl_clear:,} / {row['total']:,} ({scl_clear / row['total']:.2%})",
            "Before alignment checks",
        ],
        [
            "Valid AOI · six bands",
            f"{row['clear']:,} / {row['total']:,} ({row['fraction']:.2%})",
            f"≥ {POLICY['minimum_valid_fraction']:.0%}",
        ],
        ["SCL screening", "Enabled" if row["screened"] else "Disabled", "Keep 4, 5, 6"],
    ]
    for k, m in ranges.items():
        checks.append(
            [
                k + " outside ±1",
                f"{m['outside']:,} / {m['n']:,}",
                f"≤ {POLICY['max_outside']:.0%}",
            ]
        )
    labels = [
        [i, s, f"{row['scl_counts'][i]:,}", "Keep" if i in (4, 5, 6) else "Mask"]
        for i, s in enumerate(CLASSES)
    ]
    return [
        grid(
            panel("Decision", title, table(["Metric", "Observed", "Rule"], checks)),
            panel(
                "Provenance",
                table(
                    ["Parameter", "Value"],
                    [
                        ["Scene date", row["date"]],
                        ["Attempt", row["attempt"]],
                        ["Processing", row["execution"]],
                        ["Source", row["collection"]],
                        ["Tile cloud", f"{row['cloud']:.2f}%"],
                        ["BOA offset applied", str(row["boa_applied"])],
                        ["Grid", "EPSG:32634 · 20 m"],
                    ],
                ),
                html.Details(
                    [
                        html.Summary("Band calibration & hashes"),
                        table(
                            ["Band", "STAC", "Effective"],
                            [
                                [b, str(v[0]), str(v[1])]
                                for b, v in row["calibration"].items()
                            ],
                        ),
                        *[
                            html.P([k, html.Code(h)])
                            for k, h in {
                                **row["hashes"],
                                "output": row["output_hash"],
                            }.items()
                        ],
                    ]
                ),
            ),
        ),
        grid(
            panel("Scene classification", raster(row, "scl")),
            panel(
                "Validity mask",
                raster(row, "valid"),
                note(
                    "Green pixels pass the input mask. Blue-grey pixels are excluded."
                ),
            ),
        ),
        note(MAP_NOTE),
        panel("SCL counts", table(["Code", "Class", "Pixels", "Rule"], labels)),
    ]


def replay():
    from dashboard.components.views import age

    before = [
        r
        for r in ROWS
        if r["city"] == "Kraków" and r["year"] < max(YEARS) and r["state"] == "accepted"
    ]
    return panel(
        "Missing observation replay",
        html.Details(
            [
                html.Summary("Simulate a missing summer in Kraków"),
                badge("missing"),
                note(
                    f"Withhold {max(YEARS)} for this demonstration only. The previous accepted scene remains visible. The missing value is excluded from means and paired changes."
                ),
                table(
                    ["Last accepted date", "Age in days today", "Evidence"],
                    [
                        [r["date"], age(r), link(r)]
                        for r in sorted(before, key=lambda r: r["date"], reverse=True)[
                            :1
                        ]
                    ],
                ),
            ]
        ),
    )


def qc(attempt):
    row = next((r for r in CASES if r["attempt"] == attempt), CASES[0])
    refs = sorted(
        [r for r in CASES if r.get("reference") and r["year"] == 2020],
        key=lambda r: r["date"],
    )
    matrix = []
    for city in CITIES:
        cells = [html.B(city)]
        for year in YEARS:
            r = next(r for r in ROWS if r["year"] == year and r["city"] == city)
            cells.append(
                dcc.Link(badge(r["state"]), href="/qc?attempt=" + r["attempt"])
                if r.get("attempt")
                else html.Span(badge(r["state"]), title=r["reason"])
            )
        matrix.append(cells)
    reports = []
    for title, info in DATA["reports"].items():
        rows = info["rows"]
        reports.append(
            html.Details(
                [
                    html.Summary(
                        title.title()
                        + " · "
                        + info["start"]
                        + " to "
                        + info["stop"]
                        + " (exclusive)"
                    ),
                    table(list(rows[0]), [list(r.values()) for r in rows])
                    if rows
                    else note("No attempts in this period."),
                ]
            )
        )
    extra = []
    if len(refs) == 2:
        days = summer_day(refs[1]["date"]) - summer_day(refs[0]["date"])
        extra = [
            panel(
                "Seasonal check · original 2020 pair",
                badge("review" if days > POLICY["max_days"] else "accepted"),
                note(
                    f"The dates are {days} days apart. The limit is {POLICY['max_days']} days. The ranking uses replacement scenes within the shared window."
                ),
                table(
                    ["City", "Original", "Evidence"],
                    [[r["city"], r["date"], link(r)] for r in refs],
                ),
            )
        ]
    return [
        *evidence(row),
        *extra,
        replay(),
        panel("Publication status by summer", table(["City", *YEARS], matrix)),
        panel(
            "Routine reports",
            *reports,
            html.Div(
                [
                    html.A("HTML report", href="/export/report.html", target="_blank"),
                    html.A("JSON evidence", href="/export/report.json"),
                    html.A("All observations", href="/export/observations.csv"),
                ],
                className="downloads",
            ),
        ),
    ]
