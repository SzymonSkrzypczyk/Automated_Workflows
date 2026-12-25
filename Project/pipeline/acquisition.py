"""Cache small native subsets. Keep provider metadata separate from effective calibration."""

import re
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from eo_processing.acquisition import ENDPOINT, MAX_BYTES_PER_ASSET, make_plan
from eo_processing.range_reader import RangeFailure, RangeSession
from rasterio.windows import Window

from .discovery import http
from .settings import DATA, FALLBACK, bounds, checksum, load, save


class CalibrationError(ValueError):
    pass


class Ranges(RangeSession):
    """Reuse the lab's bounded block cache, with pooled HTTP connections."""

    def fetch(self, start, end):
        size = end - start + 1
        if size + self.network_bytes > self.byte_budget:
            raise RangeFailure("Range budget exceeded")
        headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
        if self.etag:
            headers["If-Match"] = self.etag
        with http().get(self.url, headers=headers, stream=True, timeout=40) as response:
            response.raise_for_status()
            match = re.fullmatch(
                rf"bytes {start}-{end}/(\d+)", response.headers.get("Content-Range", "")
            )
            if (
                response.status_code != 206
                or not match
                or int(response.headers.get("Content-Length", -1)) != size
            ):
                raise RangeFailure("Server did not return requested range")
            total = int(match[1])
            tag = response.headers.get("ETag")
            if (
                not tag
                or self.etag not in (None, tag)
                or self.size not in (None, total)
            ):
                raise RangeFailure("Source changed during read")
            self.etag, self.size = tag, total
            data = response.raw.read(size)
            if len(data) != size:
                raise RangeFailure("Short range")
            self.network_bytes += size
            return data


def metadata(scene):
    path = DATA / "stac" / scene["collection"] / (scene["id"] + ".json")
    if not path.exists():
        r = http().get(
            f"{ENDPOINT}/collections/{scene['collection']}/items/{scene['id']}",
            timeout=45,
        )
        r.raise_for_status()
        save(path, r.json())
    item = load(path)
    if (item["id"], item["collection"], item["properties"]["datetime"][:10]) != (
        scene["id"],
        scene["collection"],
        scene["date"],
    ):
        raise ValueError("STAC identity mismatch")
    return item


def calibration(item, role):
    if role == "scl":
        return 1, 0
    rb = item["assets"][role]["raster:bands"][0]
    if rb.get("scale") != 0.0001 or rb.get("offset") not in (0, -0.1):
        raise CalibrationError("Unrecognised STAC calibration")
    if item["collection"] == FALLBACK:
        if item["properties"].get("earthsearch:boa_offset_applied") is not True:
            raise CalibrationError("Legacy BOA offset status unresolved")
        return 0.0001, 0
    return rb["scale"], rb["offset"]


def subset(scene, role):
    folder = DATA / "inputs" / scene["city"] / scene["id"]
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / (role + ".tif")
    receipt = folder / (role + ".json")
    bbox = bounds(scene["city"])
    expected = scene.get("hashes", {}).get(role)
    item = metadata(scene)
    scale, offset = calibration(item, role)
    if receipt.exists() and file.exists():
        rec = load(receipt)
        if (
            rec["bbox"] == bbox
            and rec["sha256"] == checksum(file)
            and (not expected or rec["sha256"] == expected)
            and [scale, offset] == rec["effective"]
        ):
            return file
    plan = make_plan(item, role, bbox)
    session = Ranges(plan["source_url"], byte_budget=MAX_BYTES_PER_ASSET)
    session.prepare(0, 0)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(session.url, opener=session.opener) as src:
            if (
                src.count != 1
                or src.crs.to_string() != plan["crs"]
                or list(src.transform)[:6] != plan["source_transform"]
                or list(src.shape) != plan["source_shape"]
                or src.dtypes[0] != plan["dtype"]
                or src.nodata != plan["nodata"]
            ):
                raise ValueError("COG geometry or nodata differs from STAC")
            actual = (src.scales[0], src.offsets[0])
            if not np.allclose(actual, (scale, offset)) and not (
                scene["collection"] == FALLBACK and actual == (1, 0)
            ):
                raise CalibrationError(f"COG calibration mismatch {actual}")
            data = src.read(1, window=Window(*plan["window"]))
    if session.last_error or list(data.shape) != plan["shape"]:
        raise OSError(session.last_error or "Window size mismatch")
    tmp = file.with_suffix(".part")
    with rasterio.open(
        tmp,
        "w",
        driver="GTiff",
        height=data.shape[0],
        width=data.shape[1],
        count=1,
        dtype=data.dtype,
        crs=plan["crs"],
        transform=rasterio.Affine(*plan["transform"]),
        nodata=plan["nodata"],
        compress="deflate",
    ) as dst:
        dst.write(data, 1)
        dst.scales = (scale,)
        dst.offsets = (offset,)
    digest = checksum(tmp)
    if expected and digest != expected:
        raise ValueError("Pinned subset checksum mismatch")
    tmp.replace(file)
    save(
        receipt,
        dict(
            sha256=digest,
            bbox=bbox,
            source=plan["source_url"],
            etag=session.etag,
            bytes=session.network_bytes,
            stac=[plan["scale"], plan["offset"]],
            effective=[scale, offset],
            header=actual,
        ),
    )
    return file


def acquire(scene, role):
    for attempt in range(3):
        try:
            return subset(scene, role)
        except (OSError, rasterio.errors.RasterioError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def batch(scenes, roles, workers=10):
    with ThreadPoolExecutor(workers) as pool:
        # Fetch each missing STAC document once before parallel band reads.
        missing = [
            (s, pool.submit(metadata, s))
            for s in scenes
            if not (DATA / "stac" / s["collection"] / (s["id"] + ".json")).exists()
        ]
        for scene, task in missing:
            try:
                task.result()
            except Exception as exc:
                scene["error"] = f"Metadata failure {exc}"
        jobs = [
            (s, r, pool.submit(acquire, s, r))
            for s in scenes
            if not s.get("error")
            for r in roles
        ]
        for i, (s, r, job) in enumerate(jobs):
            try:
                job.result()
            except Exception as exc:
                s["error"] = f"{type(exc).__name__} {r} {exc}"
                print(s["city"], s["id"], s["error"])
            if (i + 1) % 25 == 0 or i + 1 == len(jobs):
                print("Subsets", i + 1, "/", len(jobs))
