"""Serve only imagery belonging to this verified release's accepted observations."""

from io import BytesIO
from zipfile import ZipFile

from dash import html
from flask import abort, request, send_file
from PIL import Image

from pipeline.imagery import COMPOSITES, gallery_name
from pipeline.processing import paths, verify
from pipeline.settings import INDICES, ROOT, checksum, load

from .views import FOLDER, ROWS, SCALES, age, link, note, stamp

PUBLISHED = {r["attempt"]: r for r in ROWS if r["state"] == "accepted"}
BUNDLED = ROOT / "snapshot"
# Earlier local publications predate the viewer. Use an exact matching attempt only.
MANIFEST = {p: load(p / "checksums.json") for p in {FOLDER, BUNDLED}}


def gallery(row):
    name = gallery_name(row)
    for folder in (FOLDER, BUNDLED):
        if name in MANIFEST[folder] and (folder / name).is_file():
            return folder / name
    return None


def scene_file(attempt, layer):
    row = PUBLISHED.get(attempt)
    if row is None:
        abort(404)
    name = f"{row['city']}-{row['date']}-{layer}"
    if layer == "measurements":
        if not paths(row)[0].is_file():
            abort(404)
        try:
            file = verify(row)
        except (ValueError, OSError):
            abort(409, description="Raster verification failed. Rebuild the release.")
        return send_file(
            file, mimetype="image/tiff", as_attachment=True, download_name=name + ".tif"
        )
    if layer not in (*COMPOSITES, *INDICES):
        abort(404)
    path = gallery(row)
    if path is None:
        abort(404)
    if checksum(path) != MANIFEST[path.parent][path.name]:
        abort(409, description="Preview verification failed. Rebuild the release.")
    ext = "webp" if layer in COMPOSITES else "png"
    with ZipFile(path) as archive:
        content = archive.read(f"{layer}.{ext}")
    download = "download" in request.args
    stream = BytesIO(content)
    if download and ext == "webp":
        out = BytesIO()
        with Image.open(stream) as photo:
            photo.save(out, format="PNG")
        out.seek(0)
        stream, ext = out, "png"
    return send_file(
        stream,
        mimetype="image/" + ext,
        as_attachment=download,
        download_name=f"{name}.{ext}",
        etag=MANIFEST[path.parent][path.name] + layer + ext,
        max_age=3600,
    )


def url(r, k):
    return f"/scene/{r['attempt']}/{k}"


def exports(r, idx):
    links = (
        [
            html.A(label, href=url(r, key) + "?download=1", download="")
            for key, label in (
                ("rgb", "Natural PNG"),
                ("cir", "Infrared PNG"),
                (idx, idx + " PNG"),
            )
        ]
        if gallery(r)
        else []
    )
    if paths(r)[0].is_file():
        links.append(
            html.A(
                "GeoTIFF · 20 m",
                href=url(r, "measurements"),
                download="",
                title="NDVI, NDBI, MNDWI, SCL and validity",
            )
        )
    else:
        links.append(
            html.Span(
                "Run pipeline rebuild to enable the 20 m GeoTIFF.", className="note"
            )
        )
    return html.Details(
        [html.Summary("Download scene"), html.Div(links, className="downloads")],
        className="scene-files",
    )


def swipe(r, idx, other=None, compact=False):
    if not gallery(r) or (other and not gallery(other)):
        return note(
            "No satellite preview for this release. Run pipeline rebuild to add it."
        )
    before, after = (str(r["year"]), str(other["year"])) if other else ("Natural", idx)

    def photo(row, key):
        label = {"rgb": "natural colour", "cir": "near-infrared false colour"}.get(
            key, key
        )
        return html.Img(
            src=url(row, key),
            alt=f"{row['city']}, {row['date']}, {label}",
            draggable="false",
            className="scene-photo",
            **(
                {"data-natural": url(row, "rgb"), "data-infrared": url(row, "cir")}
                if key == "rgb"
                else {}
            ),
        )

    def control(text, action, **kw):
        return html.Button(text, type="button", **{"data-tool": action, **kw})

    stage = html.Div(
        [
            photo(other, "rgb") if other else photo(r, idx),
            html.Div(photo(r, "rgb"), className="curtain"),
            html.Div(html.Span(className="grip"), className="divider"),
            html.Div(
                className="swipe-hit",
                role="slider",
                tabIndex=0,
                **{
                    "aria-label": f"{r['city']} comparison divider. Arrow keys move, Home and End isolate a layer.",
                    "aria-valuemin": 0,
                    "aria-valuemax": 100,
                    "aria-valuenow": 52,
                },
            ),
            control(before, "left", title="Show left layer only"),
            control(after, "right", title="Show right layer only"),
            html.Span(
                "Image unavailable. Check the release files.",
                className="image-error",
                role="alert",
            ),
        ],
        className="stage",
        style={"aspectRatio": f"{r['grid']['shape'][1]}/{r['grid']['shape'][0]}"},
    )
    return html.Div(
        [
            stage,
            html.Div(
                [
                    control(
                        "Infrared",
                        "infrared",
                        **{
                            "aria-pressed": "false",
                            "title": "False colour using NIR, red and green",
                        },
                    ),
                    control("Split", "reset", title="Reset comparison divider"),
                    control("Expand", "expand", **{"aria-pressed": "false"}),
                    exports(r, idx) if not other else None,
                ],
                className="tools",
            ),
        ],
        className="viewer"
        + (" compact" if compact else "")
        + (" paired" if other else ""),
        key=r["attempt"] + idx + (other["attempt"] if other else ""),
    )


def legend(idx):
    return html.Div(
        [
            html.Strong(idx),
            html.Span("−1"),
            html.Div(
                style={
                    "background": "linear-gradient(to right,"
                    + ",".join(SCALES[idx])
                    + ")"
                }
            ),
            html.Span("+1"),
            html.Span("Masked", className="masked"),
        ],
        className="scale",
    )


def focus_scene(row, idx):
    return html.Section(
        [
            html.Div(
                [
                    html.H2(row["city"]),
                    html.Span(
                        [
                            stamp(row),
                            html.Span(
                                f" · {age(row):,} days ago", className="scene-age"
                            ),
                        ]
                    ),
                    link(row),
                ],
                className="scene-head",
            ),
            swipe(row, idx, compact=True),
            legend(idx),
        ],
        className="focus-scene",
    )
