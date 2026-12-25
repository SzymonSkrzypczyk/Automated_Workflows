"""Derive the public dataset from measured evidence. Publish only verified revisions."""

import json
import shutil
from datetime import UTC, date, datetime
from uuid import uuid4

import numpy as np

from .catalogue import connect, record
from .comparison import comparisons
from .imagery import gallery_name, render
from .processing import layers
from .quality import assess
from .reporting import report, summary
from .settings import CITIES, DATA, QC, ROOT, checksum, load, save, summer_day


def decision(row, start):
    state, reason, action = assess(row)
    result = {**row, "state": state, "reason": reason, "action": action}
    if (
        row.get("priority")
        and state == "accepted"
        and not start <= summer_day(row["date"]) <= start + QC["max_days"]
    ):
        result.update(
            state="review",
            reason="Outside shared seasonal window",
            action="Find a closer date.",
        )
    if result["state"] != "accepted":
        result["ranges"] = {
            k: {f: v[f] for f in ("n", "outside")}
            for k, v in result.pop("stats", {}).items()
        }
        result.pop("bands", None)
    return result


def expected(cases, years, withhold=None):
    rows = []
    for city in CITIES:
        for year in years:
            key = (city, year)
            found = [
                r for r in cases if (r["city"], r["year"]) == key and r.get("priority")
            ]
            if found and key != withhold:
                # A failed refresh must not replace a usable earlier attempt.
                rows.append(
                    next(
                        (r for r in reversed(found) if r["state"] == "accepted"),
                        found[-1],
                    )
                )
            else:
                rows.append(
                    dict(
                        city=city,
                        year=year,
                        state="missing",
                        reason="Missing observation replay"
                        if key == withhold
                        else "No covering scene",
                        action="Check the catalogue and retry. Keep the last accepted summer visible.",
                    )
                )
    return rows


def blocking_errors(cases):
    """Keep calibration holds as evidence when a different scene passed QC."""
    accepted = {
        (r["city"], r["year"])
        for r in cases
        if r.get("priority") and r["state"] == "accepted"
    }
    return [
        c
        for c in cases
        if c.get("error")
        and not (
            c["state"] == "review"
            and c.get("priority")
            and not c.get("hashes")
            and (c["city"], c["year"]) in accepted
        )
    ]


def preview(folder, row, previous=None):
    arrays = layers(row)
    # Exact pixel samples every third row/column. All statistics use original pixels.
    if row["state"] != "accepted":
        arrays = {k: arrays[k] for k in ("scl", "valid")}
    elif row.get("priority"):
        name = gallery_name(row)
        # A report-only assessment can reuse verified imagery even after raw
        # subsets have been archived. A rebuild always renders fresh imagery.
        if previous and name in previous[1]:
            source = previous[0] / name
            if checksum(source) != previous[1][name]:
                raise ValueError(f"Unverified preview {name}")
            shutil.copyfile(source, folder / name)
        else:
            render(folder / name, row, arrays)
    np.savez_compressed(
        folder / (row["attempt"] + ".npz"),
        **{k: v[::3, ::3] for k, v in arrays.items()},
    )


def verify_bundle(folder):
    for name, value in load(folder / "checksums.json").items():
        if checksum(folder / name) != value:
            raise ValueError(f"Corrupted publication {name}")


def current():
    pointer = DATA / "published" / "current.json"
    return (
        pointer.parent / load(pointer)["run"] if pointer.exists() else ROOT / "snapshot"
    )


def publish(measured, years, start, inventory, day=None, replay=None):
    now = datetime.now(UTC)
    run = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    cases = [decision(m, start) for m in measured]
    rows = expected(cases, years, replay)
    pairs = comparisons(rows)
    folder = DATA / "published" / run
    folder.mkdir(parents=True)
    previous = None
    if not inventory:
        source = current()
        previous = source, load(source / "checksums.json")
    for r in cases:
        if r["execution"] == "succeeded":
            preview(folder, r, previous)
    with connect() as db:
        record(db, run, inventory, measured, cases, rows, pairs, QC)
        data = dict(
            run=run,
            created=now.isoformat(),
            years=years,
            start=start,
            policy=QC,
            observations=rows,
            cases=cases,
            pairs=pairs,
            reports=summary(db, run, day or date(max(years), 8, 31)),
        )
        report(folder, data)
        checks = {p.name: checksum(p) for p in sorted(folder.iterdir())}
        save(folder / "checksums.json", checks)
        verify_bundle(folder)
        db.execute(
            "INSERT INTO publications VALUES(?,?,?)",
            (run, json.dumps(checks), now.isoformat()),
        )
    db.close()
    save(DATA / "reports" / run / "summary.json", data["reports"])
    failed = blocking_errors(cases)
    if not replay:
        save(DATA / "reports" / "failures.json", {"run": run, "cases": failed})
    if not replay and not failed:
        save(DATA / "published" / "current.json", {"run": run})
    print(
        folder,
        sum(r["state"] == "accepted" for r in rows),
        "accepted of",
        len(rows),
        len(pairs),
        "pairs",
    )
    if failed:
        for c in failed:
            print(c["city"], c["year"], c["reason"])
        raise SystemExit(
            "Failed attempts recorded. Previous verified release retained."
        )
    return data
