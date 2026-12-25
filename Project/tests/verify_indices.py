"""Optional offline check of the baseline using the full local input and raster cache."""

from io import BytesIO
from zipfile import ZipFile

import numpy as np
from PIL import Image

from pipeline.preparation import prepare
from pipeline.processing import layers
from pipeline.publication import current, verify_bundle
from pipeline.settings import DATA, ROOT, checksum, load


def check_stats(values, stats):
    finite = values[np.isfinite(values)].astype("float64")
    assert len(finite) == stats["n"]
    for key, fn in (("mean", np.mean), ("median", np.median), ("std", np.std)):
        np.testing.assert_allclose(fn(finite), stats[key], rtol=0, atol=1e-10)
    if "outside" in stats:
        assert np.count_nonzero(abs(finite) > 1) == stats["outside"]
    if "hist" in stats:
        bins = np.linspace(-0.5, 0.5, 41)
        counts, _ = np.histogram(finite.clip(-0.5, 0.5), bins)
        np.testing.assert_array_equal(counts, stats["hist"])


def test_full_baseline():
    folder = ROOT / "snapshot"
    verify_bundle(folder)
    verify_bundle(current())
    report = load(folder / "report.json")
    active = load(current() / "report.json")
    assert active["pairs"] == report["pairs"]
    live = {r["attempt"]: r for r in active["observations"]}
    assert len(live) == len(report["observations"]) == 54
    assert len(report["pairs"]) == 135
    results = {}
    for r in report["observations"]:
        attempt = r["attempt"]
        row = live[attempt]
        assert row["stats"] == r["stats"]
        assert row["state"] == r["state"] == "accepted"
        for band, digest in r["hashes"].items():
            path = DATA / "inputs" / r["city"] / r["id"] / (band + ".tif")
            assert checksum(path) == digest
        arrays = layers(r)
        bands, valid, scl, _ = prepare(r)
        assert valid.sum() == r["clear"]
        assert np.isin(scl[valid], [4, 5, 6]).all()
        np.testing.assert_array_equal(valid, arrays["valid"] == 1)
        results[attempt] = {}
        for name, left, right in (
            ("NDVI", "nir", "red"),
            ("NDBI", "swir16", "nir"),
            ("MNDWI", "green", "swir16"),
        ):
            # Independent of the product extension and its normalized_difference helper.
            a, b = (bands[k].astype("float64") for k in (left, right))
            keep = valid & (np.abs(a + b) > 1e-6)
            index = np.full(valid.shape, np.nan, dtype="float32")
            index[keep] = (a[keep] - b[keep]) / (a[keep] + b[keep])
            np.testing.assert_array_equal(index, arrays[name])
            check_stats(index, r["stats"][name])
            results[attempt][name] = index
            for source in {current(), folder}:
                with np.load(source / (attempt + ".npz")) as preview:
                    np.testing.assert_array_equal(preview[name], index[::3, ::3])
                with ZipFile(source / (attempt + ".zip")) as files:
                    with Image.open(BytesIO(files.read(name + ".png"))) as image:
                        codes = np.where(keep, np.rint((index.clip(-1, 1) + 1) * 40), 81)
                        np.testing.assert_array_equal(np.asarray(image), codes)
    for pair in report["pairs"]:
        assert pair["state"] == "accepted"
        first, last = (results[k] for k in pair["attempts"])
        for name in ("NDVI", "NDBI", "MNDWI"):
            change = last[name].astype("float64") - first[name]
            check_stats(change, pair["stats"][name])
