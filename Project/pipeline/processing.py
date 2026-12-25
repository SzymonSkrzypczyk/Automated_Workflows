"""Produce a versioned measurement and its input/output receipts."""

import numpy as np
import rasterio
from eo_processing.common import digest
from eo_processing.preparation import validate_result

from extensions.urban_profile import PRODUCT

from .acquisition import metadata
from .preparation import grid, prepare, screen
from .settings import CFG, DATA, INDICES, ROOT, bounds, checksum, load, save


def paths(row):
    base = DATA / "rasters" / row["attempt"]
    return base / "measurements.tif", base / "result.json"


def verify(row):
    file, receipt = paths(row)
    if (
        not file.exists()
        or checksum(file) != row["output_hash"]
        or not receipt.exists()
        or any(
            load(receipt).get(k) != row.get(k)
            for k in ("attempt", "hashes", "output_hash")
        )
    ):
        raise ValueError(f"Unverified evidence for {row['attempt']}")
    return file


def process(scene):
    row = {**scene, "screened": CFG["keep_scl"] == [4, 5, 6], "execution": "failed"}
    row["attempt"] = digest([scene["city"], scene["id"], scene.get("error")])[:16]
    if row.get("error"):
        return row
    try:
        folder = DATA / "inputs" / row["city"] / row["id"]
        receipts = {r: load(folder / (r + ".json")) for r in ["scl", *CFG["bands"]]}
        row["hashes"] = {r: rec["sha256"] for r, rec in receipts.items()}
        row["calibration"] = {
            r: [rec["stac"], rec["effective"]]
            for r, rec in receipts.items()
            if r != "scl"
        }
        row["boa_applied"] = metadata(row)["properties"].get(
            "earthsearch:boa_offset_applied"
        )
        code = [
            checksum(ROOT / f)
            for f in [
                "extensions/urban_profile.py",
                "pipeline/preparation.py",
                "pipeline/processing.py",
                "pipeline/acquisition.py",
            ]
        ]
        row["attempt"] = digest(
            [
                row["id"],
                row["hashes"],
                CFG,
                bounds(row["city"]),
                code,
                rasterio.__version__,
                rasterio.__gdal_version__,
            ]
        )[:20]
        file, receipt = paths(row)
        if receipt.exists():
            old = load(receipt)
            if (
                file.exists()
                and old["attempt"] == row["attempt"]
                and checksum(file) == old["output_hash"]
            ):
                return {
                    **old,
                    "priority": bool(row.get("priority")),
                    "reference": bool(row.get("reference")),
                }
        row.update(screen(row))
        bands, valid, scl, target = prepare(row)
        result = PRODUCT.calculate(
            bands, valid, {"epsilon": CFG["epsilon"]}, CFG["resolution"] ** 2
        )
        validate_result(result, PRODUCT, valid, grid(row["city"])[1])
        row.update(
            result.metrics,
            clear=int(valid.sum()),
            fraction=float(valid.sum() / row["total"]),
            grid={**target, "shape": list(target["shape"])},
        )
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(".part")
        layers = {k: result.layers[k] for k in INDICES}
        layers.update(
            scl=np.where(scl == 255, np.nan, scl),
            valid=np.where(scl == 255, np.nan, valid),
        )
        with rasterio.open(
            tmp,
            "w",
            driver="GTiff",
            height=scl.shape[0],
            width=scl.shape[1],
            count=len(layers),
            dtype="float32",
            crs=target["crs"],
            transform=rasterio.Affine(*target["transform"]),
            nodata=np.nan,
            compress="deflate",
            predictor=3,
        ) as dst:
            for i, (name, arr) in enumerate(layers.items(), 1):
                dst.write(arr, i)
                dst.set_band_description(i, name)
        tmp.replace(file)
        row.update(output_hash=checksum(file), execution="succeeded")
        save(receipt, row)
    except Exception as exc:
        row["error"] = f"{type(exc).__name__} {exc}"
    return row


def layers(row):
    with rasterio.open(verify(row)) as src:
        return dict(zip(src.descriptions, src.read()))
