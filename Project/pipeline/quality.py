"""Pure publication rules, independent of calibration and processing."""

from .settings import QC, summer_day


def assess(row, policy=QC):
    if row.get("error"):
        if "CalibrationError" in row["error"]:
            return "review", row["error"], "Check provider metadata and offset history."
        return "missing", row["error"], "Retry the failed stage and verify checksums."
    if not row.get("full") or not 0 <= summer_day(row["date"]) <= 91:
        return "rejected", "Outside coverage or season", "Select a full summer scene."
    if not row.get("screened"):
        return (
            "rejected",
            "SCL disabled or incomplete",
            "Enable the conservative class mask.",
        )
    if not row["clear"] or row["fraction"] < policy["minimum_valid_fraction"]:
        return (
            "rejected",
            "Insufficient clear coverage",
            "Inspect cloud and shadow classes. Try another date.",
        )
    for name, m in row.get("stats", {}).items():
        if not m["n"] or m["outside"] / m["n"] > policy["max_outside"]:
            return (
                "review",
                name + " range or denominator failure",
                "Inspect calibration and mask. Try another scene.",
            )
    if "stats" not in row:
        return (
            "missing",
            "Only SCL assessed",
            "Acquire all reflectance bands before publishing.",
        )
    return (
        "accepted",
        "Coverage and index checks passed",
        "Inspect seasonal context before interpreting change.",
    )


def compatible(a, b, days=QC["max_days"]):
    return abs(summer_day(a) - summer_day(b)) <= days


def select(rows, policy=QC, starts=None):
    """Maximize comparable city-years, then summed usable fraction."""
    days = policy["max_days"]
    ordered = sorted(rows, key=lambda r: (-r["fraction"], r["date"], r["id"]))
    options = []
    for start in range(92 - days) if starts is None else starts:
        chosen = {}
        for r in ordered:
            if (
                start <= summer_day(r["date"]) <= start + days
                and r["fraction"] >= policy["minimum_valid_fraction"]
            ):
                chosen.setdefault((r["city"], r["year"]), r)
        options.append(
            (len(chosen), sum(r["fraction"] for r in chosen.values()), -start, chosen)
        )
    _, _, negative, chosen = max(options)
    return -negative, chosen
