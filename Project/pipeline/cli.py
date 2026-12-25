"""Command interface shared by the web and processing containers."""

import argparse
import json
import os
import sys
from datetime import date

from .settings import CFG, CITIES, DATA, QC, ROOT, load, save


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["web", "test", "discover", "rebuild", "qc", "update", "replay"],
    )
    parser.add_argument("--year", type=int)
    parser.add_argument("--city", choices=CITIES, default="Kraków")
    parser.add_argument("--date", type=date.fromisoformat)
    args = parser.parse_args()
    if args.command == "web":
        os.execvp(
            "gunicorn",
            [
                "gunicorn",
                "--bind",
                "0.0.0.0:8050",
                "--threads",
                "4",
                "dashboard.app:server",
            ],
        )
    if args.command == "test":
        os.execv(
            sys.executable,
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        )
    from .acquisition import batch
    from .catalogue import connect
    from .processing import process
    from .publication import current, publish, verify_bundle
    from .selection import inventory

    years = CFG["years"].copy()
    old = []
    lock = ROOT / "config/scenes.lock.json"
    if args.command in ("qc", "replay", "update"):
        folder = current()
        verify_bundle(folder)
        data = load(folder / "report.json")
        years = data["years"]
        start = data["start"]
        if args.command == "update" and (
            not args.year or args.year <= max(CFG["years"])
        ):
            parser.error("Use --year with a summer later than the baseline")
        if folder == ROOT / "snapshot":
            if args.command != "update":
                # No local rasters yet. The shipped snapshot supports unchanged policy reports.
                from .catalogue import record
                from .publication import expected
                from .reporting import report, summary

                if data["policy"] != QC:
                    parser.error("Rebuild before changing the assessment policy")
                if args.command == "replay":
                    data["observations"] = expected(
                        data["cases"], years, (args.city, args.year or max(years))
                    )
                    data["pairs"] = [
                        p
                        for p in data["pairs"]
                        if not (
                            p["city"] == args.city
                            and (args.year or max(years)) in (p["base"], p["target"])
                        )
                    ]
                from sqlite3 import connect as memory

                with memory(":memory:") as db:
                    import sqlite3

                    db.row_factory = sqlite3.Row
                    db.executescript((ROOT / "sql/schema.sql").read_text())
                    record(
                        db,
                        data["run"],
                        [],
                        data["cases"],
                        data["cases"],
                        data["observations"],
                        data["pairs"],
                        QC,
                    )
                    data["reports"] = summary(
                        db, data["run"], args.date or date(max(years), 8, 31)
                    )
                dest = DATA / "reports" / ("snapshot-" + args.command)
                report(dest, data)
                print(dest)
                return
            # Rehydrate the pinned baseline before appending full-resolution comparisons.
            pinned = load(lock)["scenes"]
            batch(pinned, ["scl", *CFG["bands"]])
            old = [process(s) for s in pinned]
        else:
            db = connect()
            old = [
                json.loads(r[0])
                for r in db.execute(
                    "SELECT result FROM measurements JOIN assessments USING(attempt) WHERE run=?",
                    (data["run"],),
                )
            ]
            db.close()
        if args.command != "update":
            replay = (
                (args.city, args.year or max(years))
                if args.command == "replay"
                else None
            )
            publish(old, years, start, [], args.date, replay)
            return
        years = sorted(set(years + [args.year]))
        start, selected, items = inventory([args.year], True, [start])
        ids = {s["id"] for s in selected}
        old = [m for m in old if m["id"] not in ids]
    elif args.command == "discover":
        start, selected, items = inventory(years)
    else:
        pinned = load(lock)
        selected = pinned["scenes"]
        start = pinned["start"]
        items = selected
    batch([s for s in selected if not s.get("error")], ["scl", *CFG["bands"]])
    measured = [process(s) for s in selected]
    publish(old + measured, years, start, items, args.date)
    if args.command in ("discover", "update"):
        fields = (
            "city",
            "year",
            "id",
            "date",
            "cloud",
            "collection",
            "full",
            "reference",
            "priority",
            "hashes",
        )
        save(
            DATA / "published" / "scenes.lock.json",
            dict(
                start=start,
                scenes=[{k: m[k] for k in fields if k in m} for m in old + measured],
            ),
        )


if __name__ == "__main__":
    run()
