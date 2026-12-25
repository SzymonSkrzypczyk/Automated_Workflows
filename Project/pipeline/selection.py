"""Inventory and SCL preflight for new summers. Rebuild uses the locked subset."""

from concurrent.futures import ThreadPoolExecutor

from .acquisition import batch
from .discovery import discover
from .preparation import screen
from .processing import process
from .quality import assess, select
from .settings import CFG, CITIES, DATA, QC, save


def inspect(scene):
    if not scene.get("error"):
        try:
            scene.update(screen(scene))
        except Exception as exc:
            scene["error"] = str(exc)


def measure(selected, start, candidates=()):
    """Run full QC in rounds, acquiring at most one new scene per failed city-year."""
    measured = {}
    pending = selected
    while pending:
        # A reference scene may already have been measured in the first round.
        fresh = [s for s in pending if (s["city"], s["id"]) not in measured]
        batch([s for s in fresh if not s.get("error")], ["scl", *CFG["bands"]])
        retry = set()
        for scene in pending:
            key = scene["city"], scene["id"]
            if key not in measured:
                measured[key] = process(scene)
            if not scene.get("priority") or not candidates:
                continue
            row = measured[key]
            row["priority"] = True
            # Technical failures still block publication. Only scientific
            # rejections and reviews trigger a search for a different date.
            if assess(row)[0] in ("rejected", "review"):
                retry.add((scene["city"], scene["year"]))
        if not retry:
            break
        remaining = [
            s
            for s in candidates
            if (s["city"], s["year"]) in retry
            and s["full"]
            and not s.get("error")
            and not measured.get((s["city"], s["id"]), {}).get("priority")
        ]
        _, picks = select(remaining, starts=[start])
        pending = list(picks.values())
        for scene in pending:
            scene["priority"] = True
    return list(measured.values())


def inventory(years, refresh=False, starts=None):
    keys = [(city, year) for city in CITIES for year in years]

    def search(key):
        try:
            return discover(key, refresh)
        except Exception as exc:
            city, year = key
            return [
                dict(
                    city=city,
                    year=year,
                    id=f"search-{city}-{year}",
                    full=False,
                    error=str(exc),
                )
            ]

    with ThreadPoolExecutor(5) as pool:
        items = [s for group in pool.map(search, keys) for s in group]
    scenes = [s for s in items if s["full"]]
    batch(scenes, ["scl"])
    for s in scenes:
        inspect(s)
    usable = [s for s in scenes if not s.get("error")]
    start, picks = select(usable, starts=starts)
    print("Window", start, start + QC["max_days"], "matches", len(picks))
    selected = []
    for key in keys:
        choices = sorted(
            [s for s in usable if (s["city"], s["year"]) == key],
            key=lambda r: (-r["fraction"], r["date"], r["id"]),
        )
        if choices:
            chosen = picks.get(key, choices[0])
            chosen["priority"] = True
            selected.append(chosen)
        else:
            selected.extend(
                s for s in items if (s["city"], s["year"]) == key and s.get("error")
            )
    for s in usable:
        if s["id"] in CFG["references"].get(s["city"], []):
            s["reference"] = True
            if s not in selected:
                selected.append(s)
    # Include a genuine failed case for the open-house exercise.
    failed = [s for s in usable if s["fraction"] < QC["minimum_valid_fraction"]]
    if failed:
        example = max(failed, key=lambda s: s["fraction"])
        if example not in selected:
            selected.append(example)
    save(DATA / "cache" / "inventory.json", items)
    save(DATA / "cache" / "selection.json", {"start": start, "scenes": selected})
    return start, selected, items


if __name__ == "__main__":
    start, selected, _ = inventory(CFG["years"])
    batch([s for s in selected if not s.get("error")], CFG["bands"])
