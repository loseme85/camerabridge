import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_shop_locations_shape():
    doc = json.loads((ROOT / "data/config/shop_locations_v1.json").read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "data/config/landed_cost_rules.json").read_text(encoding="utf-8"))["sources"]
    assert doc["shops"]
    for site, loc in doc["shops"].items():
        assert site in sources, site  # 지도는 landed_cost_rules의 매장 이름으로 찾음
        lon, lat = loc["lonlat"]
        assert -180 <= lon <= 180 and -90 <= lat <= 90, site
        assert loc["place"]["en"] and loc["place"]["ko"], site
        assert loc["source"] == "name" or loc["source"].startswith("https://"), site
