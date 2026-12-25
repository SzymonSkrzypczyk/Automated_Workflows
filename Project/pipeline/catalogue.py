import json
import sqlite3

from .settings import DATA, INDICES, ROOT


def connect():
    folder = DATA / "catalogue"
    folder.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(folder / "urban.sqlite")
    db.row_factory = sqlite3.Row
    db.executescript((ROOT / "sql/schema.sql").read_text())
    return db


def record(db, run, inventory, measured, cases, observations, pairs, policy):
    for s in inventory:
        city, sid = s["city"], s["id"]
        db.execute(
            "INSERT OR REPLACE INTO inventory VALUES(?,?,?)", (city, sid, json.dumps(s))
        )
        stage = (
            "error" if s.get("error") else "screened" if s.get("full") else "excluded"
        )
        db.execute(
            "INSERT INTO acquisitions VALUES(?,?,?,?,?)",
            (run, city, sid, stage, json.dumps(s)),
        )
    for m, c in zip(measured, cases):
        db.execute(
            "INSERT OR IGNORE INTO measurements VALUES(?,?,?)",
            (m["attempt"], m["execution"], json.dumps(m)),
        )
        db.execute(
            "INSERT INTO assessments VALUES(?,?,?,?,?)",
            (run, m["attempt"], c["state"], c["reason"], json.dumps(policy)),
        )
    for r in observations:
        db.execute("INSERT OR IGNORE INTO expected VALUES(?,?)", (r["city"], r["year"]))
        values = [
            r["stats"][k]["mean"] if r["state"] == "accepted" else None for k in INDICES
        ]
        db.execute(
            "INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run,
                r["city"],
                r["year"],
                r.get("date"),
                r["state"],
                r["reason"],
                r.get("attempt"),
                r.get("clear"),
                r.get("total"),
                *values,
            ),
        )
    for p in pairs:
        db.execute(
            "INSERT INTO comparisons VALUES(?,?,?,?,?,?)",
            (run, p["city"], p["base"], p["target"], p["state"], json.dumps(p)),
        )
