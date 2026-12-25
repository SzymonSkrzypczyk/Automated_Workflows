from datetime import date

import numpy as np
import pytest

from extensions.urban_profile import PRODUCT
from pipeline.acquisition import CalibrationError, calibration
from pipeline.comparison import paired
from pipeline.preparation import grid
from pipeline.publication import decision, expected, verify_bundle
from pipeline.quality import assess, compatible, select
from pipeline.reporting import periods
from pipeline.settings import (
    CFG,
    CITIES,
    FALLBACK,
    INDICES,
    PRIMARY,
    ROOT,
    bounds,
    load,
)


def test_independent_indices():
    b = {
        k: np.full((1, 4), v)
        for k, v in zip(CFG["bands"], [0.01, 0.3, 0.2, 0.6, 0.1, 0.4])
    }
    b["red"][0, 2:] = [-0.6, -0.5999999]
    valid = np.array([[True, False, True, True]])
    r = PRODUCT.calculate(b, valid, {"epsilon": 1e-6}, 400)
    assert r.layers["NDVI"][0, 0] == pytest.approx(0.5)
    assert r.layers["NDBI"][0, 0] == pytest.approx(-5 / 7)
    assert r.layers["MNDWI"][0, 0] == pytest.approx(0.5)
    assert np.isnan(r.layers["NDVI"][0, 1:]).all()
    assert all(np.isnan(layer[0, 1]) for layer in r.layers.values())
    assert r.metrics["stats"]["MNDWI"]["n"] == 3


def test_calibration_once():
    item = {
        "collection": PRIMARY,
        "assets": {"red": {"raster:bands": [{"scale": 0.0001, "offset": -0.1}]}},
        "properties": {},
    }
    assert calibration(item, "red") == (0.0001, -0.1)
    item["collection"] = FALLBACK
    with pytest.raises(CalibrationError):
        calibration(item, "red")
    item["properties"]["earthsearch:boa_offset_applied"] = True
    assert calibration(item, "red") == (0.0001, 0)


def test_quality_boundaries():
    row = dict(
        date="2025-08-31",
        screened=True,
        clear=80,
        total=100,
        fraction=0.8,
        full=True,
        stats={"NDVI": {"n": 50, "outside": 1}},
    )
    assert assess(row)[0] == "accepted"
    for patch in (
        {"screened": False},
        {"full": False},
        {"date": "2025-09-01"},
        {"fraction": 0.799999},
    ):
        assert assess({**row, **patch})[0] == "rejected"
    row["stats"]["NDVI"]["outside"] = 2
    held = decision(row, 46)
    assert held["state"] == "review" and "stats" not in held
    assert compatible("2020-06-01", "2025-07-16")
    assert not compatible("2020-06-01", "2025-07-17")
    assert not compatible("2020-07-01", "2020-08-22")
    assert assess({"error": "network"})[0] == "missing"


def test_selection_prioritizes_count():
    rows = [
        dict(city=c, year=2020, date=d, id=i, fraction=p)
        for c, d, i, p in [
            ("A", "2020-06-01", "early", 1.0),
            ("A", "2020-08-01", "b", 0.85),
            ("A", "2020-08-01", "a", 0.85),
            ("B", "2020-08-30", "late", 0.95),
        ]
    ]
    _, picks = select(rows)
    assert len(picks) == 2 and picks["A", 2020]["id"] == "a"


def test_fixed_grid_west_and_east():
    assert bounds("Kraków") == [19.90, 50.03, 19.98, 50.09]
    assert bounds("Rzeszów") == [21.96, 50.01, 22.04, 50.07]
    for city in CITIES:
        target, inside = grid(city)
        assert target["crs"] == "EPSG:32634"
        assert target["transform"][0] == 20 and target["transform"][4] == -20
        assert 80000 < inside.sum() < 110000


def test_intersection_and_empty():
    a = np.array([0.3, 0.8, np.nan, 0.5])
    b = np.array([0.5, np.nan, 1.0, 0.4])
    m = paired(a, b)
    assert m["n"] == sum(m["hist"]) == 2 and m["mean"] == pytest.approx(0.05)
    assert paired(a, b * np.nan)["mean"] is None


def test_periods():
    assert list(periods(date(2025, 12, 31)))[-1] == (
        "yearly",
        date(2025, 1, 1),
        date(2026, 1, 1),
    )


def test_snapshot():
    folder = ROOT / "snapshot"
    verify_bundle(folder)
    data = load(folder / "report.json")
    rows = data["observations"]
    assert len({(r["city"], r["year"]) for r in rows}) == len(rows) == 54
    assert len(data["pairs"]) == 135
    assert len([r for r in rows if r["collection"] == FALLBACK]) == 9
    for r in rows:
        assert r["state"] == "accepted"
        assert sum(r["scl_counts"]) == r["total"]
        assert sum(r["scl_counts"][i] for i in [4, 5, 6]) >= r["clear"]
        assert all(m["n"] <= r["clear"] for m in r["stats"].values())
    assert any(r["state"] == "rejected" and "stats" not in r for r in data["cases"])
    missing = expected(data["cases"], data["years"], ("Kraków", 2025))
    assert len(missing) == 54 and sum(r["state"] == "missing" for r in missing) == 1
    assert not any("stats" in r for r in missing if r["state"] == "missing")
    assert (
        max(
            r["year"]
            for r in missing
            if r["city"] == "Kraków" and r["state"] == "accepted"
        )
        == 2024
    )


@pytest.mark.parametrize(
    "day,coverage,means",
    [
        ("2020-07-01", 99.07, [0.462, -0.124, -0.367]),
        ("2025-07-02", 99.49, [0.452, -0.104, -0.381]),
        ("2020-08-22", 99.51, [0.480, -0.081, -0.422]),
        ("2025-08-13", 99.61, [0.521, -0.152, -0.394]),
    ],
)
def test_original_lab10(day, coverage, means):
    row = next(
        r
        for r in load(ROOT / "snapshot/report.json")["cases"]
        if r.get("reference") and r["date"] == day
    )
    assert row["fraction"] * 100 == pytest.approx(coverage, abs=0.005)
    assert [row["stats"][k]["mean"] for k in INDICES] == pytest.approx(
        means, abs=0.0005
    )


def test_evidence_tamper(tmp_path):
    (tmp_path / "a").write_bytes(b"corrupted")
    (tmp_path / "checksums.json").write_text('{"a":"expected"}')
    with pytest.raises(ValueError):
        verify_bundle(tmp_path)


def test_retry_interruption(monkeypatch):
    from pipeline import acquisition

    steps = iter([False, True])

    def transfer(*args):
        if not next(steps):
            raise OSError("interrupted")
        return "verified"

    monkeypatch.setattr(acquisition, "subset", transfer)
    monkeypatch.setattr(acquisition.time, "sleep", lambda s: None)
    assert acquisition.acquire({}, "red") == "verified"
