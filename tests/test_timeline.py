"""라이카 연대기(data/config/timeline_v1.json) — 확인 안 된 연도·쓸 수 없는 사진이 들어가지 않게."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMELINE = json.loads((ROOT / "data/config/timeline_v1.json").read_text(encoding="utf-8"))
ENTITIES = json.loads((ROOT / "data/config/entity_catalog_v1.json").read_text(encoding="utf-8"))["entities"]
CATALOG = {e["id"] for e in ENTITIES}
GROUPS = ("m-body", "body", "m-lens", "lens")
FREE_LICENSES = ("CC BY", "CC BY-SA", "CC0", "Public domain")


def test_models_exist_and_have_sourced_years():
    ids = [m["id"] for m in TIMELINE["models"]]
    assert len(ids) == len(set(ids))
    for m in TIMELINE["models"]:
        assert m["id"] in CATALOG, m["id"]
        assert isinstance(m["year"], int) and 1925 <= m["year"] <= 2030, m
        assert m["year_source"].startswith("https://"), m["id"]
        assert m["kind"] in ("film", "digital", "lens"), m["id"]
        assert m["group"] in GROUPS, m["id"]
        assert (m["kind"] == "lens") == m["id"].startswith("leica:lens:"), m["id"]
        assert m["group"].endswith("lens") == m["id"].startswith("leica:lens:"), m["id"]


def test_all_bodies_and_lenses_listed_once():
    """2026-12-19 사장님 '전부다 넣어야지': 카탈로그의 맨 위 바디·렌즈는 연대기(연도 확인) 또는 pending(연도 확인 중) 중 한 곳에 꼭."""
    models = {m["id"] for m in TIMELINE["models"]}
    pending = [p["id"] for p in TIMELINE.get("pending", [])]
    assert len(pending) == len(set(pending)) and not models & set(pending)
    for p in TIMELINE.get("pending", []):
        assert p["id"] in CATALOG and p["group"] in GROUPS, p
        assert "year" not in p, p  # 연도는 출처를 확인한 뒤 models로 옮긴다
    tops = {e["id"] for e in ENTITIES if not e.get("parent") and e["id"].startswith(("leica:body:", "leica:lens:"))}
    assert tops <= models | set(pending), sorted(tops - models - set(pending))[:10]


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


def test_other_systems_years():
    years = {m["id"]: m["year"] for m in TIMELINE["models"]}
    assert years["leica:body:i"] == 1925
    assert years["leica:body:r3"] == 1976
    assert years["leica:body:sl601"] == 2015
    assert years["leica:lens:summilux-m:35"] == 1961
    assert years["leica:lens:telyt-r:long"] == 1968  # 계열의 가장 이른 판 (Telyt-R 400)
    assert years["leica:lens:summicron-sl:50"] == 2023  # 2023-02 보도자료 (카탈로그 이름의 2024 아님)
