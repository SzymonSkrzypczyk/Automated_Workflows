"""Check the real release without requiring the raw archive or network."""

import csv
import io
import sqlite3
from datetime import date

import numpy as np
from rasterio.transform import from_bounds
from rasterio.warp import transform_bounds

from pipeline import preparation
from pipeline.catalogue import record
from pipeline.publication import expected
from pipeline.reporting import summary
from pipeline.settings import CFG, INDICES, ROOT, load


def test_mask_reprojection(monkeypatch):
    target, inside = preparation.grid("Szczecin")
    w, s, e, n = transform_bounds(
        "EPSG:4326", "EPSG:32633", *preparation.bounds("Szczecin")
    )
    source = dict(
        crs="EPSG:32633",
        shape=(400, 400),
        transform=list(from_bounds(w - 200, s - 200, e + 200, n + 200, 400, 400))[:6],
    )

    def native(scene, band):
        if band == "scl":
            data = np.full((400, 400), 4, dtype=np.uint8)
            data[:, :200] = 9
        else:
            data = np.full((400, 400), 3200, dtype=np.uint16)
        return data, np.ones(data.shape, bool), source, 0.0001, -0.1

    monkeypatch.setattr(preparation, "native", native)
    bands, valid, scl, actual = preparation.prepare({"city": "Szczecin"})
    assert actual == target and 0.45 < valid.sum() / inside.sum() < 0.55
    assert set(np.unique(scl)) == {4, 9, 255}
    assert not valid[scl == 9].any()
    assert np.allclose(bands["red"][valid], 0.22)
    assert np.isnan(bands["red"][~valid]).all()


def test_reports_disclose_gaps():
    release = load(ROOT / "snapshot/report.json")
    cases = release["cases"]
    missing = expected(cases, release["years"], ("Kraków", 2025))
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.executescript((ROOT / "sql/schema.sql").read_text())
        record(db, "test", [], cases, cases, missing, [], release["policy"])
        assert tuple(
            db.execute("SELECT COUNT(*),COUNT(ndvi) FROM observations").fetchone()
        ) == (54, 53)
        q = summary(db, "test", date(2025, 8, 31))
        assert next(
            r["day"] for r in q["weekly"]["rows"] if r["city"] == "Kraków"
        ).startswith("2024")
        assert any(
            r["state"] == "missing" and r["expected"] == 9 for r in q["yearly"]["rows"]
        )


def test_lock_and_release():
    release = load(ROOT / "snapshot/report.json")
    lock = load(ROOT / "config/scenes.lock.json")
    assert len(lock["scenes"]) == len(release["cases"]) == 59
    for scene, case in zip(lock["scenes"], release["cases"]):
        assert scene["hashes"] == case["hashes"] and scene["id"] == case["id"]
        assert set(scene["hashes"]) == set(CFG["bands"] + ["scl"])
        with np.load(ROOT / "snapshot" / (case["attempt"] + ".npz")) as preview:
            assert all((k in preview) == (case["state"] == "accepted") for k in INDICES)


def test_flask_exports_and_all_views():
    from dashboard.app import PAGES, server, view
    from dashboard.components.views import YEARS
    from dashboard.pages.qc import CASES

    client = server.test_client()
    assert client.get("/_dash-layout").status_code == 200
    assert client.get("/export/invalid").status_code == 404
    assert client.get("/comparison.csv?year=1900").status_code == 400
    url = "/comparison.csv?year=2022&city=Warszawa&city=Lublin"
    rows = list(csv.DictReader(io.StringIO(client.get(url).data.decode("utf-8-sig"))))
    assert {r["city"] for r in rows} == {"Warszawa", "Lublin"}
    for path in PAGES:
        assert view(
            path,
            "MNDWI",
            ["Lublin"],
            "Kraków",
            min(YEARS),
            max(YEARS),
            "City",
            "scl",
            CASES[0]["attempt"],
        )
    assert "Choose a baseline" in str(
        view("/change", "NDVI", [], "Łódź", 2025, 2020, "City", "None", None)
    )
