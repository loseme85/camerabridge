"""라이카 연대기(data/config/timeline_v1.json) — 확인 안 된 연도·쓸 수 없는 사진이 들어가지 않게."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMELINE = json.loads((ROOT / "data/config/timeline_v1.json").read_text(encoding="utf-8"))
CATALOG = {e["id"] for e in json.loads((ROOT / "data/config/entity_catalog_v1.json").read_text(encoding="utf-8"))["entities"]}
FREE_LICENSES = ("CC BY", "CC BY-SA", "CC0", "Public domain")


def test_models_exist_and_have_sourced_years():
    ids = [m["id"] for m in TIMELINE["models"]]
    assert len(ids) == len(set(ids))
    for m in TIMELINE["models"]:
        assert m["id"] in CATALOG, m["id"]
        assert isinstance(m["year"], int) and 1925 <= m["year"] <= 2030, m
        assert m["year_source"].startswith("https://"), m["id"]
        assert m["kind"] in ("film", "digital"), m["id"]


def test_photos_are_free_licensed_and_credited():
    photos = [(m["id"], m.get("photo")) for m in TIMELINE["models"]] + list(TIMELINE.get("variant_photos", {}).items())
    for mid, p in photos:
        if not p:
            continue
        assert p["license"].startswith(FREE_LICENSES), (mid, p["license"])
        assert p["artist"] and p["page"].startswith("https://commons.wikimedia.org/"), mid
        assert p["thumb"].startswith(("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")) and "?" not in p["thumb"], mid


def test_known_years():
    years = {m["id"]: m["year"] for m in TIMELINE["models"]}
    assert years["leica:body:m3"] == 1954
    assert years["leica:body:m240"] == 2012  # 2012-09 발표 (사양표의 2013 아님)
    assert years["leica:body:m-p240"] == 2014  # 2014-08 발표
