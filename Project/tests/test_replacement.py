"""Exercise the real selection and publication gates without contacting STAC."""

import pytest

from pipeline import selection
from pipeline.publication import blocking_errors, decision, expected


def scene(sid, fraction=0.9, date="2025-06-15", **extra):
    return {
        "city": "Kraków",
        "year": 2025,
        "date": date,
        "id": sid,
        "fraction": fraction,
        "full": True,
        **extra,
    }


@pytest.fixture
def downloads(monkeypatch):
    calls = []

    def batch(scenes, roles):
        calls.extend(s["id"] for s in scenes)

    def process(s):
        # Simulate the stricter six-band gate after successful SCL screening.
        fraction = s.get("aligned", s["fraction"])
        return dict(
            s,
            screened=True,
            clear=round(100 * fraction),
            fraction=fraction,
            stats={"NDVI": {"n": 100, "outside": s.get("outside", 0)}},
        )

    monkeypatch.setattr(selection, "batch", batch)
    monkeypatch.setattr(selection, "process", process)
    return calls


def test_retry_in_rank_order_until_first_pass(downloads):
    first = scene("first", 1, priority=True, aligned=0.79)
    items = [
        first,
        scene("too late", 1, "2025-07-25"),
        scene("too early", 1, "2025-06-08"),
        scene("partial", 1, full=False),
        scene("other", 1, city="Poznań"),
        scene("unused", 0.9, "2025-06-16"),
        scene("b", 0.9),
        scene("a", 0.9, outside=3),
    ]
    measured = selection.measure([first], 8, items)
    assert downloads == ["first", "a", "b"]
    cases = [decision(m, 8) for m in measured]
    assert [r["state"] for r in cases] == ["rejected", "review", "accepted"]
    assert all("stats" not in r for r in cases[:2])
    rows = expected(cases, [2025])
    assert next(r for r in rows if r["city"] == "Kraków")["id"] == "b"


def test_exhaustion_and_pinned_rebuild(downloads):
    first = scene("first", 1, priority=True, aligned=0.79)
    last = scene("last", 0.8, "2025-07-24", aligned=0.78)
    items = [first, last, scene("clouds", 0.799)]
    measured = selection.measure([first], 8, items)
    assert downloads == ["first", "last"]
    assert all(decision(m, 8)["state"] == "rejected" for m in measured)
    downloads.clear()
    selection.measure([first], 8)
    assert downloads == ["first"]


def test_reuse_reference_after_calibration_hold(downloads):
    held = scene("held", 1, priority=True, error="CalibrationError red")
    ref = scene("ref", reference=True)
    measured = selection.measure([held, ref], 8, [held, ref])
    assert downloads == ["ref"]
    assert len(measured) == 2 and measured[1]["priority"] and measured[1]["reference"]
    cases = [decision(m, 8) for m in measured]
    assert cases[0]["state"] == "review"
    assert blocking_errors(cases[:1]) == cases[:1]
    assert not blocking_errors(cases)
    cases[0]["hashes"] = {"red": "pinned"}
    assert blocking_errors(cases) == cases[:1]


def test_technical_failure_blocks_publication(downloads):
    failed = scene("failed", 1, priority=True, error="Network timeout")
    measured = selection.measure([failed], 8, [failed, scene("backup")])
    assert not downloads
    cases = [decision(m, 8) for m in measured]
    assert cases[0]["state"] == "missing"
    assert blocking_errors(cases) == cases
