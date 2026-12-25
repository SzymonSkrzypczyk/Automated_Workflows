"""Lab 08 optical product contract. Reflectance has already been calibrated."""

import numpy as np
from eo_processing.products import ProductResult, normalized_difference


def describe(arr):
    v = arr[np.isfinite(arr)].astype("float64")
    if not v.size:
        return dict(n=0, mean=None, median=None, std=None, outside=0)
    return dict(
        n=int(v.size),
        mean=float(v.mean()),
        median=float(np.median(v)),
        std=float(v.std()),
        outside=int((np.abs(v) > 1).sum()),
    )


class UrbanProfile:
    name = "urban_profile"
    version = "1.0.0"
    required_bands = ("blue", "green", "red", "nir", "swir16", "swir22")
    output_roles = ("clear", "NDVI", "NDBI", "MNDWI")
    primary_role = "clear"
    nominal_range = (0, 1)
    default_parameters = {"epsilon": 1e-6}

    def calculate(self, bands, valid, parameters, pixel_area_m2):
        pairs = {
            "NDVI": ("nir", "red"),
            "NDBI": ("swir16", "nir"),
            "MNDWI": ("green", "swir16"),
        }
        layers = {"clear": np.where(valid, 1.0, np.nan).astype("float32")}
        for name, (a, b) in pairs.items():
            value = normalized_difference(bands[a], bands[b], parameters["epsilon"])
            value[~valid] = np.nan
            layers[name] = value
        return ProductResult(
            layers,
            dict(
                stats={k: describe(layers[k]) for k in pairs},
                bands={k: describe(v[valid])["mean"] for k, v in bands.items()},
            ),
        )


PRODUCT = UrbanProfile()
