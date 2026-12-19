"""세계 지도 확대용 지역 자료(data/config/world_labels_v1.json) — scripts/build_world_labels.py로 만든 Natural Earth(퍼블릭 도메인) 자료."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = json.loads((ROOT / "data/config/world_labels_v1.json").read_text(encoding="utf-8"))
SHOP_COUNTRIES = {(v or {}).get("country") for v in json.loads((ROOT / "data/config/landed_cost_rules.json").read_text(encoding="utf-8"))["sources"].values()} - {None}


def test_source_and_shape():
    assert "Natural Earth" in LABELS["source"] and "public domain" in LABELS["source"]
    for lon, lat, minz in LABELS["countries"].values():
        assert -180 <= lon <= 180 and -90 <= lat <= 90 and 0 <= minz <= 11
    for kind in ("regions", "cities"):
        for lon, lat, minz, names in LABELS[kind]:
            assert -180 <= lon <= 180 and -90 <= lat <= 90 and names.get("en"), (kind, names)
    for minz, flat in LABELS["borders"]:
        assert len(flat) >= 4 and len(flat) % 2 == 0


def test_every_shop_country_has_a_place_on_the_map():
    """매장이 있는 나라는 지도에 점·이름 자리가 있어야 함 (자료 위치표 COUNTRY_LONLAT와 함께)."""
    html = (ROOT / "beta.html").read_text(encoding="utf-8")
    block = html[html.index("const COUNTRY_LONLAT"):html.index("const worldState")]
    missing = sorted(cc for cc in SHOP_COUNTRIES if f"{cc}: [" not in block)
    assert not missing, f"COUNTRY_LONLAT에 없는 나라: {missing}"
    assert not SHOP_COUNTRIES - set(LABELS["countries"])


def test_korean_names_for_big_cities():
    names = {c[3]["en"]: c[3] for c in LABELS["cities"]}
    assert names["Seoul"]["ko"].startswith("서울") and names["Tokyo"]["ja"].startswith("東京")
