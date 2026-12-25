"""Inventory full urban boxes. Never confuse a search failure with a collection gap."""

from concurrent.futures import ThreadPoolExecutor
from threading import local

import requests
from eo_processing.acquisition import ENDPOINT
from requests.adapters import HTTPAdapter
from shapely.geometry import box, shape
from urllib3.util.retry import Retry

from .settings import (
    CFG,
    CITIES,
    DATA,
    FALLBACK,
    PRIMARY,
    bounds,
    load,
    save,
    summer_day,
)

thread = local()


def http():
    if not hasattr(thread, "session"):
        thread.session = requests.Session()
        thread.session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=3,
                    backoff_factor=0.6,
                    status_forcelist=[429, 500, 502, 503, 504],
                )
            ),
        )
    return thread.session


def search(city, year, collection):
    url = ENDPOINT + "/search"
    params = dict(
        collections=collection,
        bbox=",".join(map(str, bounds(city))),
        datetime=f"{year}-06-01T00:00:00Z/{year}-08-31T23:59:59Z",
        limit=100,
    )
    items = {}
    while url:
        response = http().get(url, params=params, timeout=60)
        response.raise_for_status()
        page = response.json()
        for item in page["features"]:
            if item["collection"] != collection:
                raise ValueError("Unexpected collection")
            items[item["id"]] = item
        if len(items) >= page["numberMatched"]:
            break
        url = next(
            (
                x["href"]
                for x in page["links"]
                if x["rel"] == "next" and x.get("method", "GET") == "GET"
            ),
            None,
        )
        if not url or not url.startswith(ENDPOINT):
            raise ValueError("Incomplete catalogue pagination")
        params = None
    return list(items.values())


def discover(key, refresh=False):
    city, year = key
    path = DATA / "stac" / f"{city}-{year}.json"
    if path.exists() and not refresh:
        return load(path)
    aoi = box(*bounds(city))
    inventory = []
    for collection in (PRIMARY, FALLBACK):
        for item in search(city, year, collection):
            props = item["properties"]
            day = props["datetime"][:10]
            full = (
                shape(item["geometry"]).covers(aoi)
                and 0 <= summer_day(day) <= 91
                and int(day[:4]) == year
            )
            inventory.append(
                dict(
                    city=city,
                    year=year,
                    id=item["id"],
                    collection=collection,
                    date=day,
                    cloud=props.get("eo:cloud_cover"),
                    full=full,
                )
            )
            if full or item["id"] in CFG["references"].get(city, []):
                save(DATA / "stac" / collection / (item["id"] + ".json"), item)
        if any(s["full"] for s in inventory):
            break
    save(path, inventory)
    print(city, year, collection, len(inventory), sum(s["full"] for s in inventory))
    return inventory


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(discover, [(c, y) for c in CITIES for y in CFG["years"]]))
