"""Display-only Sentinel-2 composites registered to the measurement grid."""

from io import BytesIO
from zipfile import ZipFile, ZipInfo

import numpy as np
from eo_processing.preparation import warp
from PIL import Image, ImageColor

from .preparation import grid, native
from .settings import DATA, INDICES, checksum

SCALES = {
    "NDVI": ["#824d31", "#e3c690", "#f7f3dd", "#82c981", "#005437"],
    "NDBI": ["#205844", "#90bd90", "#faf2d8", "#e9884a", "#953919"],
    "MNDWI": ["#784a34", "#ddb676", "#faf5e8", "#80cee7", "#125691"],
}
COMPOSITES = {"rgb": ("red", "green", "blue"), "cir": ("nir", "red", "green")}


def channels(row):
    # Split each 20 m cell into four cells with the identical outer edges.
    base, inside = grid(row["city"])
    transform = list(base["transform"])
    transform[0] /= 2
    transform[4] /= 2
    target = dict(base, transform=transform, shape=tuple(2 * n for n in base["shape"]))
    usable = np.repeat(np.repeat(inside, 2, axis=0), 2, axis=1)
    output = {}
    for band in ("red", "green", "blue", "nir"):
        path = DATA / "inputs" / row["city"] / row["id"] / (band + ".tif")
        if checksum(path) != row["hashes"][band]:
            raise ValueError(f"Unverified {band} input for {row['attempt']}")
        raw, valid, meta, scale, offset = native(row, band)
        usable &= warp(valid.astype("float32"), meta, target) >= 0.999
        surface = warp((raw.astype("float32") * scale + offset), meta, target)
        # One fixed display stretch across every city and summer.
        lo, hi = (0.01, 0.50) if band == "nir" else (0.012, 0.285)
        output[band] = np.rint(
            255 * np.clip((surface - lo) / (hi - lo), 0, 1) ** 0.70
        ).astype("uint8")
    return output, usable


def color_index(values, colors):
    # Quantize only the colour lookup. Retain the original floats in the GeoTIFF.
    stops = np.array([ImageColor.getrgb(c) for c in colors])
    lut = np.array(
        [
            np.interp(
                np.linspace(0, len(colors) - 1, 81), np.arange(len(colors)), channel
            )
            for channel in stops.T
        ]
    ).T
    codes = np.where(
        np.isfinite(values), np.rint((np.clip(values, -1, 1) + 1) * 40), 81
    ).astype("uint8")
    image = Image.fromarray(codes)
    image.putpalette(np.vstack((lut, [187, 194, 191])).astype("uint8").tobytes())
    return image


def render(path, row, arrays):
    channels_by_band, usable = channels(row)
    with ZipFile(path, "w") as archive:

        def add(name, image, fmt, **kwargs):
            buf = BytesIO()
            image.save(buf, format=fmt, **kwargs)
            archive.writestr(ZipInfo(name), buf.getvalue())

        for name, roles in COMPOSITES.items():
            rgb = np.stack([channels_by_band[k] for k in roles], axis=-1)
            rgb[~usable] = [187, 194, 191]
            add(name + ".webp", Image.fromarray(rgb), "WEBP", quality=85, method=4)
        for key in INDICES:
            add(
                key + ".png",
                color_index(arrays[key], SCALES[key]),
                "PNG",
                optimize=True,
            )


def gallery_name(row):
    return row["attempt"] + ".zip"
