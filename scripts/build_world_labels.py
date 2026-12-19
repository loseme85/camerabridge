"""세계 지도(첫 화면 '매물을 모으는 곳') 확대용 지역 자료 → data/config/world_labels_v1.json

2026-12-19 사장님: 스크롤로 확대하면 구글 지도처럼 지역도 나오게.
Natural Earth 1:1천만 자료(퍼블릭 도메인)에서 화면에 필요한 만큼만 골라 작게 만든다.
- countries: 나라 이름 자리(경도·위도)와 보이기 시작하는 확대 단계 — 이름은 화면이 언어별로(Intl) 붙인다. 매장 점 위치에도 씀
- regions: 매장이 있는 나라의 주·도·현 이름 자리 (10개 언어 이름)
- borders: 매장이 있는 나라의 주·도 경계선 (단순화)
- cities: 도시 이름 자리 (매장이 있는 나라는 더 많이)

min은 웹 지도 확대 단계(0~10)와 같은 눈금. 화면은 지금 확대 배율로 단계를 계산해 그 단계 이하인 것만 보여 준다.

쓰는 법: python3 scripts/build_world_labels.py [내려받은 geojson 폴더]
"""
from __future__ import annotations

import json
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "config" / "world_labels_v1.json"
BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
FILES = ["ne_50m_admin_0_countries", "ne_10m_admin_1_label_points_details", "ne_10m_admin_1_states_provinces_lines", "ne_10m_populated_places"]
# 화면 언어 → Natural Earth 이름 칸
LANGS = {"ko": "ko", "en": "en", "ja": "ja", "zh-Hans": "zh", "zh-Hant": "zht", "pt": "pt", "es": "es", "de": "de", "it": "it", "fr": "fr"}


def load(folder: Path, name: str) -> list:
    path = folder / f"{name}.geojson"
    if not path.exists():
        urllib.request.urlretrieve(BASE + name + ".geojson", path)
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def names(props: dict) -> dict:
    low = {k.lower(): v for k, v in props.items()}
    en = low.get("name_en") or low.get("name")
    out = {"en": en}
    for ui, ne in LANGS.items():
        value = low.get(f"name_{ne}")
        if ui != "en" and value and value != en:
            out[ui] = value
    return out


def simplify(points: list, tol: float) -> list:
    """더글러스-퍼커 단순화 (경위도 그대로, 화면 확대 상한에서 눈에 안 띄는 만큼)."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        norm = (dx * dx + dy * dy) ** 0.5 or 1e-12
        best, idx = 0.0, -1
        for i in range(a + 1, b):
            x0, y0 = points[i]
            d = abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / norm
            if d > best:
                best, idx = d, i
        if best > tol and idx > 0:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(points, keep) if k]


def r2(v: float) -> float:
    return round(v, 2)


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    shop_countries = {(v or {}).get("country") for v in json.loads((ROOT / "data/config/landed_cost_rules.json").read_text(encoding="utf-8"))["sources"].values()} - {None}

    countries, a3_to_a2 = {}, {}
    for f in load(folder, FILES[0]):
        p = f["properties"]
        a2 = p.get("ISO_A2_EH") if p.get("ISO_A2_EH") not in (None, "-99") else p.get("ISO_A2")
        if not a2 or a2 == "-99":
            continue
        a3_to_a2[p["ADM0_A3"]] = a2
        if a2 not in countries or p.get("HOMEPART") == 1:
            countries[a2] = [r2(p["LABEL_X"]), r2(p["LABEL_Y"]), round(float(p.get("MIN_LABEL") or 5), 1)]
    shop_a3 = {a3 for a3, a2 in a3_to_a2.items() if a2 in shop_countries}

    regions = []
    for f in load(folder, FILES[1]):
        p = f["properties"]
        if p.get("adm0_a3") not in shop_a3:
            continue
        minz = round(float(p.get("min_label") or p.get("min_zoom") or 6), 1)
        if minz > 9:  # 아주 작은 지역(영국 자치구 등)은 뺌
            continue
        x, y = f["geometry"]["coordinates"][:2]
        if names(p)["en"]:
            regions.append([r2(x), r2(y), minz, names(p)])

    borders = []
    for f in load(folder, FILES[2]):
        p = f["properties"]
        if p.get("ADM0_A3") not in shop_a3:
            continue
        minz = round(float(p.get("MIN_ZOOM") or 5), 1)
        if minz > 6:  # 아주 작은 단위(군·구) 경계는 뺌
            continue
        geom = f["geometry"]
        if not geom:
            continue
        lines = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
        for line in lines:
            pts = simplify([(x, y) for x, y in line], 0.015)
            if len(pts) >= 2:
                borders.append([minz, [c for x, y in pts for c in (r2(x), r2(y))]])

    cities = []
    for f in load(folder, FILES[3]):
        p = f["properties"]
        in_shop = p.get("ISO_A2") in shop_countries
        minz = float(p.get("MIN_ZOOM") or 9)
        if minz > (6 if in_shop else 5):
            continue
        if names(p)["en"]:
            cities.append([r2(p["LONGITUDE"]), r2(p["LATITUDE"]), round(minz, 1), names(p)])
    cities.sort(key=lambda c: c[2])
    regions.sort(key=lambda c: c[2])

    payload = {
        "version": 1,
        "source": "Natural Earth 1:10m / 1:50m (public domain, naturalearthdata.com) — scripts/build_world_labels.py",
        "countries": dict(sorted(countries.items())),
        "regions": regions,
        "borders": borders,
        "cities": cities,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"나라 {len(countries)} · 지역 {len(regions)} · 경계 {len(borders)} · 도시 {len(cities)} · {OUT.stat().st_size // 1024}KB")


if __name__ == "__main__":
    main()
