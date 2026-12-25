import json
import os
from datetime import date
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("DATA_ROOT", "D:/Automated_Workflows"))


def load(p):
    return json.loads(p.read_bytes())


def save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_bytes(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).encode()
    )
    tmp.replace(p)


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


CITIES = load(ROOT / "config/cities.json")
CFG = load(ROOT / "config/processing.json")
QC = load(ROOT / "config/qc.json")
INDICES = ("NDVI", "NDBI", "MNDWI")
PRIMARY = "sentinel-2-c1-l2a"
FALLBACK = "sentinel-2-l2a"


def bounds(city):
    x, y = CITIES[city]
    return [round(n, 4) for n in (x - 0.04, y - 0.03, x + 0.04, y + 0.03)]


def summer_day(d):
    return (date.fromisoformat("2000" + d[4:10]) - date(2000, 6, 1)).days
