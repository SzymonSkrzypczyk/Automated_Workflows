import csv
from datetime import date, timedelta
from html import escape

from .settings import INDICES, ROOT, save


def periods(d):
    week = d - timedelta(days=d.weekday())
    yield "weekly", week, week + timedelta(days=7)
    for name, length in [("monthly", 1), ("quarterly", 3), ("yearly", 12)]:
        m = (d.month - 1) // length * length
        yield (
            name,
            date(d.year, m + 1, 1),
            date(d.year + (m + length) // 12, (m + length) % 12 + 1, 1),
        )


def summary(db, run, day):
    result = {}
    for name, start, stop in periods(day):
        query = (ROOT / "sql" / (name + ".sql")).read_text()
        rows = db.execute(
            query, dict(run=run, start=start.isoformat(), stop=stop.isoformat())
        )
        result[name] = dict(
            start=str(start), stop=str(stop), rows=[dict(r) for r in rows]
        )
    return result


def report(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / "report.json", data)
    fields = [
        "city",
        "year",
        "date",
        "state",
        "clear",
        "total",
        "attempt",
        "collection",
        "reason",
        "action",
        *INDICES,
    ]
    with (folder / "observations.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in data["observations"]:
            writer.writerow(
                {**row, **{k: m["mean"] for k, m in row.get("stats", {}).items()}}
            )

    def table(rows, keys):
        return (
            "<table><tr>"
            + "".join(f"<th>{escape(k)}</th>" for k in keys)
            + "</tr>"
            + "".join(
                "<tr>"
                + "".join(f"<td>{escape(str(r.get(k, '')))}</td>" for k in keys)
                + "</tr>"
                for r in rows
            )
            + "</table>"
        )

    html = """<!doctype html><meta charset=utf-8><title>Urban profile QC</title>
    <style>body{font:15px system-ui;margin:3%;color:#163d34}th,td{text-align:left;padding:7px;border-bottom:1px solid #ddd}th{background:#e2f1e8}</style>
    <h1>Urban surface profile · QC</h1>"""
    html += f"<p>Run {escape(data['run'])} · {escape(str(data['policy']))}</p>"
    html += "<h2>Expected summers</h2>" + table(data["observations"], fields[:-3])
    html += "<h2>Held attempts</h2>" + table(
        [r for r in data["cases"] if r["state"] != "accepted"], fields[:-3]
    )
    for name, period in data["reports"].items():
        rows = period["rows"]
        html += f"<h2>{name.title()} · {period['start']} to {period['stop']} (exclusive)</h2>"
        html += (
            table(rows, list(rows[0])) if rows else "<p>No attempts in this period.</p>"
        )
    (folder / "report.html").write_bytes(html.encode())
