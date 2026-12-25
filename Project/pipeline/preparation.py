"""Adapt common EO preparation to a fixed target across tile zones."""

import math
from functools import lru_cache

import numpy as np
import rasterio
from eo_processing.acquisition import polygon_in_crs
from eo_processing.preparation import warp
from rasterio.features import geometry_mask
from rasterio.warp import transform_bounds

from .settings import CFG, DATA, bounds


@lru_cache
def grid(city):
    bbox = bounds(city)
    crs = CFG["crs"]
    res = CFG["resolution"]
    w, s, e, n = transform_bounds("EPSG:4326", crs, *bbox)
    x, y = math.floor(w / res) * res, math.ceil(n / res) * res
    shape = (math.ceil((y - s) / res), math.ceil((e - x) / res))
    transform = [res, 0, x, 0, -res, y]
    inside = geometry_mask(
        [polygon_in_crs(bbox, crs)],
        out_shape=shape,
        transform=rasterio.Affine(*transform),
        invert=True,
    )
    return dict(shape=shape, transform=transform, crs=crs), inside


def native(scene, band):
    with rasterio.open(
        DATA / "inputs" / scene["city"] / scene["id"] / (band + ".tif")
    ) as src:
        raw = src.read(1)
        valid = (raw != src.nodata) & (src.read_masks(1) > 0)
        meta = dict(
            shape=src.shape, transform=list(src.transform)[:6], crs=src.crs.to_string()
        )
        return raw, valid, meta, src.scales[0], src.offsets[0]


def classes(scene):
    target, inside = grid(scene["city"])
    raw, valid, meta, _, _ = native(scene, "scl")
    if raw.max() > 11:
        raise ValueError("Invalid SCL class")
    raw[~valid] = 0
    scl = warp(raw, meta, target, True)
    scl[~inside] = 255
    return raw, meta, scl


def screen(scene):
    _, _, scl = classes(scene)
    counts = np.bincount(scl[scl != 255], minlength=12)
    total = int(counts.sum())
    clear = int(counts[CFG["keep_scl"]].sum())
    return dict(
        clear=clear, total=total, scl_counts=counts.tolist(), fraction=clear / total
    )


def prepare(scene):
    target, inside = grid(scene["city"])
    raw_scl, scl_grid, scl = classes(scene)
    valid = inside & np.isin(scl, CFG["keep_scl"])
    bands = {}
    for role in CFG["bands"]:
        raw, usable, meta, scale, offset = native(scene, role)
        native_scl = warp(raw_scl, scl_grid, meta, True)
        usable &= np.isin(native_scl, CFG["keep_scl"])
        reflectance = raw.astype("float64") * scale + offset
        coverage = warp(usable.astype("float32"), meta, target)
        valid &= coverage >= 0.999
        summed = warp(np.where(usable, reflectance, 0).astype("float32"), meta, target)
        bands[role] = np.divide(
            summed, coverage, out=np.full_like(summed, np.nan), where=coverage > 0
        )
    for arr in bands.values():
        arr[~valid] = np.nan
    return bands, valid, scl, target
