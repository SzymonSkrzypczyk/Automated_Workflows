import csv
import io
from zipfile import ZipFile

from PIL import Image

from pipeline.settings import INDICES, ROOT, load


def test_registered_preview_sizes_and_gate():
    published = ROOT / "snapshot"
    data = load(published / "report.json")
    expected = {r["attempt"] for r in data["observations"] if r["state"] == "accepted"}
    assert {p.stem for p in published.glob("*.zip")} == expected
    for row in data["observations"]:
        if row["attempt"] not in expected:
            continue
        height, width = row["grid"]["shape"]
        with ZipFile(published / (row["attempt"] + ".zip")) as z:
            for layer in ("rgb.webp", "cir.webp", *(k + ".png" for k in INDICES)):
                with Image.open(io.BytesIO(z.read(layer))) as image:
                    step = 2 if layer.endswith(".webp") else 1
                    assert image.size == (step * width, step * height)
                    image.verify()


def test_scene_files(monkeypatch, tmp_path):
    from dashboard.app import server
    from dashboard.components import viewer
    from dashboard.components.views import DATA

    client = server.test_client()
    row = next(iter(viewer.PUBLISHED.values()))
    held = next(r for r in DATA["cases"] if r["state"] == "rejected")
    for layer in ("rgb", "cir", "NDVI", "NDBI", "MNDWI"):
        assert client.get(viewer.url(held, layer)).status_code == 404
        response = client.get(viewer.url(row, layer) + "?download=1")
        assert response.mimetype == "image/png"
        assert response.data.startswith(b"\x89PNG")
        assert row["date"] in response.headers["Content-Disposition"]
    assert client.get(viewer.url(row, "no-such-layer")).status_code == 404
    assert client.get(viewer.url(held, "measurements")).status_code == 404
    fake = tmp_path / "unverified.tif"
    monkeypatch.setattr(viewer, "paths", lambda r: (fake, None))
    assert client.get(viewer.url(row, "measurements")).status_code == 404
    fake.write_bytes(b"bad")

    def invalid(_):
        raise ValueError("unverified")

    monkeypatch.setattr(viewer, "verify", invalid)
    assert client.get(viewer.url(row, "measurements")).status_code == 409


def test_table_export_order():
    from dashboard.app import server

    client = server.test_client()
    response = client.get(
        "/comparison.csv?year=2025&city=Warszawa&city=Lublin&index=NDVI&sort=Index"
    )
    rows = list(csv.DictReader(io.StringIO(response.data.decode("utf-8-sig"))))
    assert [r["city"] for r in rows] == ["Lublin", "Warszawa"]
    assert all(
        r["scene_id"] and float(r["nir"]) > 0 and int(r["NDVI_n"]) > 0 for r in rows
    )
