from itertools import combinations

import numpy as np

from extensions.urban_profile import describe

from .processing import layers
from .settings import CITIES, INDICES, QC, summer_day


def paired(a, b):
    common = np.isfinite(a) & np.isfinite(b)
    diffs = b[common].astype("float64") - a[common]
    info = describe(diffs)
    info.pop("outside")
    # Include the tails in the end bins. Never clip the underlying observations.
    bins = np.linspace(-0.5, 0.5, 41)
    info["hist"] = np.histogram(np.clip(diffs, -0.5, 0.5), bins)[0].tolist()
    return info


def comparisons(rows, policy=QC):
    out = []
    for city in CITIES:
        cases = sorted(
            [r for r in rows if r["city"] == city and r["state"] == "accepted"],
            key=lambda r: r["year"],
        )
        data = {r["year"]: layers(r) for r in cases}
        for a, b in combinations(cases, 2):
            days = abs(summer_day(a["date"]) - summer_day(b["date"]))
            row = dict(
                city=city,
                base=a["year"],
                target=b["year"],
                days=days,
                attempts=[a["attempt"], b["attempt"]],
            )
            if days > policy["max_days"] or a["grid"] != b["grid"]:
                row.update(state="review", reason="Grid or seasonal mismatch")
            else:
                stats = {
                    k: paired(data[a["year"]][k], data[b["year"]][k]) for k in INDICES
                }
                if all(m["n"] for m in stats.values()):
                    row.update(state="accepted", stats=stats)
                else:
                    row.update(state="rejected", reason="No common valid pixels")
            out.append(row)
    return out
