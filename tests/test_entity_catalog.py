from __future__ import annotations

import json
import re
from pathlib import Path

from entity_catalog import Suggester, load_catalog, match_entities

ROOT = Path(__file__).resolve().parents[1]


def _record(title: str, category: str = "Lens", mount: str | None = "M") -> dict:
    return {"final_output": {"title_raw": title, "category": category, "mount": mount}}


def test_listing_links_to_exact_model_and_parent() -> None:
    ids = match_entities(_record("[중고] M 35/1.4 Summilux ASPH 6bit FLE2 (Black)"))
    assert "leica:lens:summilux-m:35:asph-fle2" in ids
    assert "leica:lens:summilux-m:35" in ids
    assert "leica:lens:summilux-m:35:asph-fle" not in ids


def test_noctilux_is_not_summilux_and_copies_are_excluded() -> None:
    assert "leica:lens:summilux-m:50:asph" not in match_entities(_record("[중고] M 50/0.95 Noctilux ASPH 6bit (Black)"))
    assert match_entities(_record("Leeworks M 50mm f1.1 Noctilux M Silver")) == []
    assert "leica:lens:noctilux-m:50:f1.0" in match_entities(_record("LEICA 50mm F1.0 NOCTILUX-M sn.3220"))


def test_noctilux_f1_generations() -> None:
    nx = "leica:lens:noctilux-m:50:f1.0"
    cases = {
        "[중고] M 50/1.0 Noctilux 2세대 E58 (Black)": "v2-e58",
        "LEICA 50mm F1 NOCTILUX E58 sn.2854": "v2-e58",
        "[중고] M 50/1.0 Noctilux 3세대 E60 (Black)": "v3-e60",
        "[중고] M 50/1.0 Noctilux 4세대 6bit (Black)": "v4-builtin-hood",
        "LEICA 50mm F1.0 NOCTILUX-M sn.3928": "v4-builtin-hood",
        "LEICA 50mm F1.0 NOCTILUX-M sn.3442": "unspecified",  # 3세대·4세대 경계 시리얼은 미표기
        "[중고] M50/1 Noctilux (Black)": "unspecified",
    }
    for title, gen in cases.items():
        ids = match_entities(_record(title))
        assert f"{nx}:{gen}" in ids and nx in ids, title
        assert len([i for i in ids if i.startswith(nx + ":")]) == 1, title


def test_noctilux_generation_markers_from_foreign_dealers() -> None:
    nx = "leica:lens:noctilux-m:50:f1.0"
    cases = {
        "LEITZ Leica Noctilux-M 50mm/F1.0 E60 II Lens Yr.1982 Canada": "v3-e60",
        "Leica 50mm f1 Noctilux-M (Type III) (11821)": "v3-e60",
        "Leica Noctilux-M 50mm/F1.0 E60 V4 Ver.IV Lens Yr.1996 Canada 11822": "v4-builtin-hood",
        "Leica Noctilux M 50mm/F1.0 E58 Ver.I V1 boxed": "v2-e58",
    }
    for title, gen in cases.items():
        assert f"{nx}:{gen}" in match_entities(_record(title)), title


def test_noctilux_f12_original_by_marker_and_price() -> None:
    orig, asph = "leica:lens:noctilux:50:f1.2-original", "leica:lens:noctilux-m:50:f1.2-asph"

    def rec(title, price=None, currency="KRW", category="Lens"):
        r = _record(title, category)
        r["final_output"].update({"parsed_price_numeric": price, "currency": currency})
        return r

    assert orig in match_entities(rec("[중고]Leica M50/1.2 1세대 Noctilux", 33_000_000, category="Body"))
    assert orig in match_entities(rec("[중고] M 50/2 Noctilux Original (Black)"))
    # 표기 없는 f/1.2: 2,000만 원 미만이면 복각, 이상이거나 가격 없으면 오리지널
    ids = match_entities(rec("[중고] M50/1.2 Noctilux (Black)", 8_380_000))
    assert asph in ids and orig not in ids
    assert orig in match_entities(rec("Leica Noctilux-M 50mm F1.2", 3_916_000, "JPY"))
    assert orig in match_entities(rec("LEICA 50mm F1.2 NOCTILUX sn.2556"))
    # 표기가 있으면 가격과 상관없이 표기대로
    assert orig in match_entities(rec("[위탁] M50/1.2 Noctilux 오리지널 1세대 (Black)", 15_000_000))


def test_summilux_r50_generations_do_not_overlap() -> None:
    sx = "leica:lens:summilux-r:50"
    cases = {
        "Leica Summilux-R 50mm/F1.4 E55 Ver.II V2 Safari 11776": "v1",  # 해외 Ver.II = 1세대 후기
        "Leica 50mm f1.4 Summilux-R (Type I v2) (3-Cam) (11776)": "v1",
        "Leica Summilux-R 50mm F1.4 N 3-CAM": "v1",
        "LEICA 50mm F1.4 SUMMILUX-R sn.3290": "v1",
        "LEICA 50mm F1.4 ROM SUMMILUX-R sn.3729": "v1",
        "[중고] R 50/1.4 Summilux E60 ROM (Black)": "v2",
        "LEICA 50mm F1.4 E60 ROM SUMMILUX-R sn.3798": "v2",
        "LEICA 50mm F1.4 SUMMILUX-R sn.3775": "unspecified",
    }
    for title, gen in cases.items():
        kids = [i for i in match_entities(_record(title, mount="R")) if i.startswith(sx + ":")]
        assert kids == [f"{sx}:{gen}"], (title, kids)
    cheap = _record("Leica R 50mm f1.4 Summilux Black", mount="R")
    cheap["final_output"].update({"parsed_price_numeric": 1_000_000, "currency": "KRW"})
    assert f"{sx}:v1" in match_entities(cheap)


def test_summicron_28_asph_three_versions() -> None:
    sc = "leica:lens:summicron-m:28:asph"
    cases = {
        "Leica Summicron-M 28mm/F2.0 ASPH Black Lens Yr.2001 Germany 11604": "v1",
        "LEICA 28mm F2 ASPH (6bit) SUMMICRON-M sn.4075": "v1",
        "[위탁] M 28/2 Summicron ASPH NEW (Black)": "v2",
        "LEICA 28mm F2 ASPH II SUMMICRON-M sn.4922": "v2",
        "SUMMICRON-M 28 mm f/2 ASPH ( 2016-ACTU )": "v2",
        "Leica 28mm F2 Asph M Black (11672)": "v2",
        "SUMMICRON-M 28 mm f/2 ASPH. close focus (2024-ACTU)": "v3",
        "Brand New Leica Summicron-M 28mm/F2.0 E46 Asph.11618 Black Lens Germany 11618": "v3",
        "LEICA 28mm F2 ASPH SUMMICRON-M MATT BLACK PAINT FINISH sn.4792": "unspecified",
    }
    for title, gen in cases.items():
        kids = [i for i in match_entities(_record(title)) if i.startswith(sc + ":")]
        assert kids == [f"{sc}:{gen}"], (title, kids)
    assert "leica:lens:summicron-m:28:safari" in match_entities(_record("[중고] M 28/2 Safari Summicron"))
    assert not any(i.startswith(sc + ":") for i in match_entities(_record("[중고] M 28/2 Safari Summicron")))


def test_generation_candidates_listed_under_parent_in_order() -> None:
    import json
    from pathlib import Path

    from entity_catalog import Suggester

    catalog = json.loads((Path(__file__).resolve().parents[1] / "data/config/entity_catalog_v1.json").read_text(encoding="utf-8"))
    names = [e["id"].rsplit(":", 1)[-1] for e in Suggester(catalog["entities"]).suggest("nocti 1.0")[:5]]
    assert names == ["f1.0", "v2-e58", "v3-e60", "v4-builtin-hood", "unspecified"]


def test_korean_shop_body_misfiled_as_lens_still_links_but_accessories_do_not() -> None:
    assert "leica:body:m7" in match_entities(_record("[중고] M7 0.72 (Black)", category="Lens"))
    assert match_entities(_record("[중고] JNK M7 케이스 (Brown)", category="Accessory")) == []
    assert "leica:body:m10" not in match_entities(_record("[중고] Leica M10 하프케이스 (Black)", category="Body"))


def test_edition_numbers_are_not_focal_lengths() -> None:
    ids = match_entities(_record("LEICA 35mm F2 ASPH SUMMICRON-M sn.4618 (33/50)"))
    assert "leica:lens:summicron-m:35:asph" in ids
    assert "leica:lens:summicron-m:50:current" not in ids


def _suggester() -> Suggester:
    summary = ROOT / "data" / "derived" / "entity_summary_v1.json"
    return Suggester(json.loads(summary.read_text(encoding="utf-8"))["entities"])


def test_suggest_understands_shorthand_korean_typos_and_units() -> None:
    s = _suggester()
    assert s.suggest("m6 ttl 0.72", 1)[0]["id"] == "leica:body:m6:ttl"
    assert s.suggest("주미룩스 35 fle", 1)[0]["id"] == "leica:lens:summilux-m:35:asph-fle"
    assert s.suggest("notilux 0.95", 1)[0]["id"] == "leica:lens:noctilux-m:50:f0.95"
    assert s.suggest("summicron 90mm", 1)[0]["id"] == "leica:lens:summicron-m:90"
    assert s.suggest("엠6", 1)[0]["id"] == "leica:body:m6"


def test_suggest_does_not_fill_nonexistent_models() -> None:
    s = _suggester()
    assert s.suggest("summilux 135", 3) == []
    assert s.suggest("24 cron", 3) == []
    assert s.suggest("summicron sl 24", 3) == []


def test_catalog_entities_have_aliases_and_rules() -> None:
    catalog = load_catalog()
    for entity in catalog["entities"].values():
        assert entity["aliases"], entity["id"]
        assert entity["match"] or entity["children"] or entity.get("feature"), entity["id"]


def test_summilux_35_korean_generation_numbers() -> None:
    sl = "leica:lens:summilux-m:35"
    assert f"{sl}:aa" in match_entities(_record("[중고] M 35/1.4 Summilux 3세대 (2매) (Black)"))
    assert f"{sl}:asph-1994" in match_entities(_record("[위탁] M 35/1.4 Summilux 4세대 (Black)"))
    ids = match_entities(_record("[중고] M 35/1.4 Summilux 4세대 (Titan)"))
    assert f"{sl}:titan" in ids and f"{sl}:asph-1994" not in ids


def test_price_relevant_variants_are_separate_models():
    def leaf(title, category="Body"):
        return {i for i in match_entities(_record(title, category=category, mount=None))}
    q3m = leaf("Leica Q3 Monochrom")
    assert "leica:body:q3-monochrom" in q3m and "leica:body:q3" not in q3m
    ttl_ti = leaf("LEICA M6 TTL Titan sn.2754", "Body")
    assert "leica:body:m6:ttl-titan" in ttl_ti and "leica:body:m6:ttl" not in ttl_ti and "leica:body:m6:titan" not in ttl_ti
    assert "leica:body:m6:titan" in leaf("[중고] M6 non ttl (Titan)")
    mp_bp = leaf("신품 Leica MP Blackpaint x0.72")
    assert "leica:body:mp-film:black-paint" in mp_bp and "leica:body:mp-film:standard" not in mp_bp
    assert "leica:body:sl3:reporter" in leaf("Leica SL3 Reporter Body [10662]")
    lux = match_entities(_record("Leica Summilux-M 50mm f1.4 ASPH. Safari [11736]"))
    assert "leica:lens:summilux-m:50:asph-safari" in lux and "leica:lens:summilux-m:50:asph" not in lux
    cron = match_entities(_record("LEICA 35mm F2 ASPH SUMMICRON-M Black paint sn.4000"))
    assert "leica:lens:summicron-m:35:asph-black-paint" in cron and "leica:lens:summicron-m:35:asph" not in cron
    apo = match_entities(_record("Leica APO-Summicron M 50mm F2.0 ASPH.LHSA Silver"))
    assert "leica:lens:apo-summicron-m:50:lhsa" in apo and "leica:lens:summicron-m:50:current" not in apo


def test_suggest_by_leica_product_code() -> None:
    # 2026-10 레딧 피드백: "11873으로 검색하면 아무것도 안 나온다"
    s = _suggester()
    assert s.suggest("11873", 1)[0]["id"] == "leica:lens:summilux-m:35:aa"
    assert s.suggest("leica 11874", 1)[0]["id"] == "leica:lens:summilux-m:35:asph-1994"
    assert s.suggest("20200", 1)[0]["id"] == "leica:body:m11:standard"
    # 앞부분만 같은 번호는 후보가 아님: 초점거리 검색이 바디 번호(10043 R4, 10502 M5)로 새지 않게
    ids = {e["id"] for e in s.suggest("100", 12) + s.suggest("105", 12)}
    assert not ids & {"leica:body:r4", "leica:body:m5:standard", "leica:body:m4-2:standard"}
    assert s.suggest("1187", 3) == []
    # 라이카가 다시 쓴 번호: 두 제품 모두 후보
    ids = {e["id"] for e in s.suggest("11135", 5)}
    assert {"leica:lens:elmarit-m:21:asph", "leica:lens:hektor:135"} <= ids


def test_listing_with_only_product_code_links_to_model() -> None:
    assert "leica:lens:summilux-m:35:asph-fle" in match_entities(_record("Leica 35mm F1.4 Asph M Black 6bit (11663)"))
    assert "leica:body:m6:classic" in match_entities(_record("Leica M6 (0.72x) (Silver, 10414)", category="Body"))
    # 후드·호환품 매물은 번호가 있어도 본품에 연결하지 않음
    assert match_entities(_record("Leica Lens Hood for 11663 Black", category="Accessory")) == []


def test_product_codes_point_to_existing_entities() -> None:
    catalog = load_catalog()
    for number, entity_ids in catalog["codes"].items():
        assert (len(number) == 5 and number.isdigit()) or re.fullmatch(r"[a-z]{5}( [a-z]{1,2})?", number), number
        assert all(entity_id in catalog["entities"] for entity_id in entity_ids), number


def test_search_by_body_feature() -> None:
    # 2026-10 레딧 피드백: "28mm 프레임라인, TTL 같은 사양으로 찾고 싶다"
    s = _suggester()
    assert s.suggest("28mm frameline", 1)[0]["id"] == "leica:feature:frameline-28"
    assert s.suggest("28mm 프레임라인", 1)[0]["id"] == "leica:feature:frameline-28"
    assert s.suggest("ttl", 1)[0]["id"] == "leica:feature:ttl-flash"
    assert s.suggest("노출계 없는", 1)[0]["id"] == "leica:feature:no-meter"
    assert s.suggest("28", 1)[0]["id"].startswith("leica:lens:")  # 숫자만 치면 여전히 28mm 렌즈가 먼저
    assert s.suggest("m6 ttl 0.72", 1)[0]["id"] == "leica:body:m6:ttl"


def test_feature_groups_follow_body_specs() -> None:
    def ids(title):
        return match_entities(_record(title, category="Body", mount="M"))
    assert "leica:feature:frameline-28" in ids("Leica M6 0.72 Black")
    assert "leica:feature:frameline-28" not in ids("Leica M6 TTL 0.85 Black")  # 0.85 파인더엔 28mm 프레임 없음
    assert "leica:feature:frameline-28" not in ids("Leica M3 Double Stroke")
    assert "leica:feature:ttl-flash" in ids("Leica M7 0.72 Silver")
    assert "leica:feature:ttl-flash" not in ids("Leica MP 0.72 Black Paint")
    assert "leica:feature:mechanical" not in ids("Leica M7 0.72 Silver")
    assert "leica:feature:no-meter" in ids("Leica M-A Typ 127 Silver")


def test_suggest_by_leitz_code_word() -> None:
    s = _suggester()
    assert s.suggest("SOOIC", 1)[0]["id"] == "leica:lens:summicron:50:collapsible"
    assert s.suggest("sooic-m", 1)[0]["id"] == "leica:lens:summicron:50:collapsible"
    assert s.suggest("SUMMITAR", 1)[0]["id"] == "leica:lens:summitar:50"  # 이름 검색은 그대로
    assert s.suggest("SOORE", 1)[0]["id"] == "leica:lens:summitar:50"


def test_military_and_special_bodies_are_separate() -> None:
    def ids(title):
        return match_entities(_record(title, category="Body", mount=None))
    luft = ids("Leica IIIc Luftwaffen-Eigentum Fl.Nr 38079")
    assert "leica:body:barnack-military" in luft and "leica:body:iiic" not in luft
    assert "leica:body:iiic" in ids("Leica IIIc chrome")
    assert "leica:body:iiig-swedish" in ids("Leica IIIg Swedish Army three crowns")
    ke = ids("Leica KE-7A US Army")
    assert "leica:body:ke-7a" in ke and "leica:body:m4:standard" not in ke
    assert "leica:body:c2-zoom" in ids("Leica C2-Zoom")
    assert "leica:body:c-series" not in ids("Leica C2-Zoom")
    assert "leica:body:digilux-2" in ids("Leica Digilux 2")
    assert "leica:body:d-lux-1" in ids("Leica D-Lux 1")


def test_lens_bundled_with_hood_still_links() -> None:
    # 'with hood'는 렌즈 매물 (후드 단품은 그대로 제외)
    assert "leica:lens:summarex:85" in match_entities(_record("Leica Summarex L39 85mm/F1.5 with hood", mount=None))
    # 후드 단품은 렌즈 모델이 아니라 후드 모델에만 (부속품 모델, 2026-11-15)
    assert match_entities(_record("Leica 12585 Metal Hood for Summaron M 35 / 50mm", category="Accessory")) == ["leica:acc:hood:12585"]


def test_r_lenses_from_hong_kong_titles() -> None:
    assert "leica:lens:telyt-r:long" in match_entities(_record("LEITZ Leica Telyt-R 250mm/F4.0 Ver.II V2 Lens", mount="R"))
    assert "leica:lens:mr-telyt-r:500" in match_entities(_record("LEITZ Leica MR-Telyt-R 500mm/F8.0 Lens Yr.1981", mount="R"))
    assert "leica:lens:elmarit-r:100" in match_entities(_record("LEITZ Leica Macro-Elmar-R 100mm/F4.0 Lens Yr.1980", mount="R"))
    assert "leica:lens:summicron:50:collapsible" in match_entities(_record("LEITZ Leica Summicron L39 50mm/F2.0 Silver Lens Yr.1955 LTM", mount=None))


def test_top20_collector_terms_find_their_models() -> None:
    """프리미엄 빈티지 수요 가설 TOP 20(2026-10-08)의 검색어가 맞는 모델로."""
    catalog = json.loads((ROOT / "data/config/entity_catalog_v1.json").read_text(encoding="utf-8"))
    s = Suggester(catalog["entities"])
    top = lambda q: s.suggest(q, 1)[0]["id"]
    for q in ("king of bokeh", "kob", "35 크론 v4", "35 cron v4"):
        assert top(q) == "leica:lens:summicron-m:35:v4", q
    for q in ("35 cron v1", "35 크론 1세대", "6군8매"):
        assert top(q) == "leica:lens:summicron-m:35:v1-8element", q
    assert top("elmarit 28 v1") == "leica:lens:elmarit-m:28:v1"
    assert top("m3 싱글스트로크") == "leica:body:m3:single-stroke"
    assert top("35lux aspherical") == "leica:lens:summilux-m:35:aa"
    # 붙여 쓴 '50lux'를 '35lux'로 고쳐 읽지 않음
    assert top("50lux pre asph") == "leica:lens:summilux-m:50"
    assert all("summilux-m:35" not in e["id"] for e in s.suggest("50lux pre asph", 5))


def test_king_of_bokeh_listing_is_summicron_35_v4() -> None:
    ids = match_entities(_record('Leica 35mm f/2 SUMMICRON-M "KING OF BOKEH"'))
    assert "leica:lens:summicron-m:35:v4" in ids
    assert "leica:lens:summicron-m:35:unspecified" not in ids


def test_summicron_50_first_second_not_current_generation() -> None:
    # 한국·일본 매장의 '2nd'는 1969년형(서양 3세대), 서양 매장의 2nd는 리지드 — 셈법이 달라 4·5세대(현행)에도, 특정 세대에도 붙이지 않음
    cur = "leica:lens:summicron-m:50:current"
    gen12 = "leica:lens:summicron:50:gen12-unspecified"
    for title in ("LEICA 50mm F2 (2nd) SUMMICRON sn.2445", "[중고] M 50/2 Summicron 2세대 (Black)",
                  "Leica Summicron M 50/2 (2nd)", "Leica Summicron-M 50mm f2.0 2nd"):
        ids = match_entities(_record(title))
        assert cur not in ids and gen12 in ids and "leica:lens:summicron:50" in ids
    assert "leica:lens:summicron:50:rigid-late" in match_entities(_record("Leica Summicron 50mm f2 Rigid 2nd"))
    assert gen12 not in match_entities(_record("Leica Summicron 50mm f2 Rigid 2nd"))
    assert cur in match_entities(_record("Leica Summicron-M 50mm f2 4th Black"))


def test_cl_film_and_digital_by_marker_and_price() -> None:
    film, digital, f50 = "leica:body:cl-film", "leica:body:cl-digital:standard", "leica:body:cl-film-50-jahre"

    def rec(title, price=None, currency="KRW", category="Lens"):
        r = _record(title, category, None)
        r["final_output"].update({"parsed_price_numeric": price, "currency": currency})
        return r

    # 표기가 있으면 표기대로
    assert film in match_entities(rec("Leitz MINOLTA CL Body", 121_000, "JPY", "Body"))
    assert film in match_entities(rec("Leica CL film Body", 7_995, "DKK", "Body"))
    assert match_entities(rec("Leica CL 50주년기념 serviced.노출계정상", 1_280_000))[:1] == [f50]
    assert digital not in match_entities(rec("Leica CL 50주년기념 serviced.노출계정상", 1_280_000))
    assert digital in match_entities(rec("Leica 19301 CL black Body", 1_800, "EUR", "Body"))
    # 표기 없는 CL: 170만 원 미만은 필름, 이상이거나 가격 없으면 디지털
    for title, price, cur in (("Leica CL Body", 108_600, "JPY"), ("Leica CL (10700)", 624, "EUR"), ("LEICA CL sn.1409", 1_000_000, "KRW")):
        ids = match_entities(rec(title, price, cur))
        assert film in ids and digital not in ids, title
    for title, price in (("[중고] CL (Silver)", 2_480_000), ("Leica CL black", 2_300_000), ("LEICA CL sn.5352", None)):
        ids = match_entities(rec(title, price))
        assert digital in ids and film not in ids, title


def test_macro_elmar_100_bellows_head_is_its_own_model() -> None:
    head, r_lens = "leica:lens:macro-elmar:100:bellows", "leica:lens:elmarit-r:100"
    ids = match_entities(_record("Leica Leitz Macro-Elmar 100mm f4, lens head for bellows", mount=None))
    assert head in ids and r_lens not in ids
    ids = match_entities(_record("Leica Macro-Elmar 100/4(for bellows)", mount=None))
    assert head in ids and r_lens not in ids
    assert r_lens in match_entities(_record("Leica R Macro-Elmar 100mm F4 3CAM", mount="R"))


def test_elmar_50_f28_old_and_elmar_m_split() -> None:
    old, new, unspec = (f"leica:lens:elmar-m:50:f2.8:{k}" for k in ("v1", "elmar-m", "unspecified"))
    for title in ("Leitz 5cm f2.8 Elmar, screw mount", "Leitz 50mm f2.8 Elmar, M", "LEICA 50mm F2.8 ELMAR sn.1625",
                  "LEITZ Leica Elmar M 50mm/F2.8 Ver.I Silver Lens Yr.1959 Germany", "Leica Elmar-M 50mm F2.8 Old Collapsible"):
        assert old in match_entities(_record(title, mount=None)), title
    for title in ("Leica 50mm F2.8 M Black (11831)", "LEICA 50mm F2.8 ELMAR-M sn.3911", "ELMAR-M 50 mm f/2.8 (1994-2007)",
                  "LEICA M-System MP + 50mmF2.8 ELMAR-M sn.2939"):  # sn.2939는 바디 번호
        assert new in match_entities(_record(title, mount=None)), title
    ids = match_entities(_record("Leica 50mm F2.8 Elmar", mount=None))
    assert unspec in ids and "leica:lens:elmar-m:50:f2.8" in ids
    assert not any("elmar-m:50" in i for i in match_entities(_record("Leitz 50mm f3.5 Elmar", mount=None)))


def test_accessories_for_a_lens_are_not_the_lens() -> None:
    for title in ("Leitz 'VTOOX' aperture setting ring for 50mm f2.8 Elmar", "Leitz 14071 short focusing mount for 135mm f4 Elmar",
                  "Leica 12549 Elmar-M 50mm f2.8용)", "LEICA Visoflex EVF2 - Electronic Viewfinder for Leica M (Typ 240)",
                  "Leica (14021) SVOOP Film Take-Up Spool for Barnack LTM I II IIIc IIIf",
                  "Leitz HEBOO Slow Speed Shutter Release for Leica Standard and II"):
        assert match_entities(_record(title, mount=None)) == [], title
    # 렌즈에 부속품이 딸린 매물은 그대로 렌즈
    assert "leica:lens:elmar:65" in match_entities(_record("Leitz 65mm f3.5 Elmar + 16464 universal focusing mount", mount=None))


def test_m6_special_editions_are_split_from_classic_and_ttl() -> None:
    def m6(title: str) -> list[str]:
        return [i for i in match_entities(_record(title, "Body")) if i.startswith("leica:body:m6:")]
    assert m6("LEICA M6 PANDA sn.1773") == ["leica:body:m6:panda"]
    assert m6("LEICA M6 PANDA 'sh' 125th ANNIVERSARY 106/125") == ["leica:body:m6:siber-hegner"]
    assert m6('[중고] M6 "Colombo 92" -200대한정-') == ["leica:body:m6:columbus"]
    assert m6("LEICA M6 chrome Gold Dragon Edition, 1995") == ["leica:body:m6:gold-dragon"]
    assert m6("Leica M 6 플라티늄 (75주년)") == ["leica:body:m6:platinum"]
    assert m6("Leica M6 LEITZ WETZLAR刻印 Silver") == ["leica:body:m6:leitz-wetzlar"]
    assert m6("Leica 【世界300台 Limited品】M6 TTL 0.85 GreenPaint 10478") == ["leica:body:m6:ttl-green"]
    assert m6("Leica M6 TTL Olive Green x0.85 [Custom]") == ["leica:body:m6:ttl"]  # 개인 도색은 그린페인트 한정판이 아님
    assert m6("LEICA M6 TTL 0.85 NSH black paint finish SH124/400 sn.2680") == ["leica:body:m6:ttl-nsh"]
    assert m6("Leica M6 TTL 0.85 Øresundsbron Black Paint set with Summilux-M 50mm f1.4 10492") == ["leica:body:m6:ttl-oresund"]
    assert m6("Leica M6 “Royal-Photo Austria” Black chromium") == ["leica:body:m6:royal-foto"]
    assert m6("LEICA M6 ROYAL CENTENARY 1994 043/100") == ["leica:body:m6:royal"]
    assert m6("Leica M6 with 35mm f2 Summicron-M Danish Royal Wedding (028/200)") == ["leica:body:m6:royal-wedding"]
    assert m6('Leica M6 "EIN STÜCK Leica" + 35mm f1.4 - 306/996') == ["leica:body:m6:ein-stueck"]
    assert m6("LEICA M6 TTL the last 999 sn.2756") == ["leica:body:m6:last-999"]
    assert m6("LEICA M6 TTL ICS Black paint sn.2555") == ["leica:body:m6:ttl-ics"]
    assert m6("Black Paint Leica M6 TTL 0.85 Dragon 2000") == ["leica:body:m6:ttl-dragon"]
    assert m6("LEICA M6 black paint") == ["leica:body:m6:classic"]
    assert m6("Leica M6 Safari 타조 custom 0.85") == ["leica:body:m6:classic"]  # 개인 도색은 한정판이 아님
    assert m6("Leica MP 0.72 Black Paint w/ M6 Dial FIRST BATCH") == []
    assert m6("[중고] M6 CLASSIC") == ["leica:body:m6:classic"]
    # 2026-11-19: 일본어 표기 기념판이 클래식에 섞이던 것
    assert m6("Leica M6 タイ王国50周年(50/2)Set") == ["leica:body:m6:thailand"]
    assert m6("Leica M6 アインシュトック Summilux 35/1.4ASPHSet") == ["leica:body:m6:ein-stueck"]
    assert m6("Leica M6 チタン Body") == ["leica:body:m6:titan"]
    assert m6("Leica M6 0.72 Silver Body") == ["leica:body:m6:classic"]
    assert m6("Leica M6 TTL 0.72 Black") == ["leica:body:m6:ttl"]


def test_m6_editions_are_flagged_for_the_version_bar() -> None:
    entities = load_catalog()["entities"]
    assert entities["leica:body:m6:titan"].get("edition") and entities["leica:body:m6:ttl-millennium"].get("edition")
    assert not any(entities[f"leica:body:m6:{k}"].get("edition") for k in ("classic", "ttl", "leitz-wetzlar", "panda"))


def test_m9p_foto_rahn_is_a_separate_special_edition() -> None:
    family = "leica:body:m9-p"
    edition = f"{family}:foto-rahn-grey"
    for title in (
        'Leica M9-P Set “GREY” Foto Rahn 18.0 MP 35 Lens',
        'LEICA M9-P Set GREY Foto Rahn with SUMMICRON-M 35mm f2 ASPH',
        'Leica M9P Foto Rahn GREY',
    ):
        ids = match_entities(_record(title, "Body"))
        assert edition in ids and family in ids, title
        assert f"{family}:standard" not in ids and f"{family}:black-paint" not in ids
    assert f"{family}:standard" in match_entities(_record("LEICA M9-P Silver", "Body"))
    assert f"{family}:black-paint" in match_entities(_record("Leica M9-P Black Paint 10703", "Body"))
    assert edition not in match_entities(_record("Leica M9-P grey leather", "Body"))
    assert edition not in match_entities(_record("Leica M9 Grey Hammertone", "Body"))
    assert edition not in match_entities(_record("Leica M9-P Foto Rahn custom repaint", "Body"))
    assert load_catalog()["entities"][edition]["edition"] is True
    suggester = Suggester(list(load_catalog()["entities"].values()))
    assert suggester.suggest("m9-p foto rahn", 1)[0]["id"] == edition


def test_m9p_foto_rahn_35_lens_is_treated_as_a_body_lens_set() -> None:
    from entity_catalog import is_set

    record = _record('Leica M9-P Set “GREY” Foto Rahn 18.0 MP 35 Lens', "Body")
    record["entity_ids"] = match_entities(record)
    assert is_set(record)
    body = _record("Leica M9-P Silver 18.0 MP", "Body")
    body["entity_ids"] = match_entities(body)
    assert not is_set(body)


def test_generation_counts_differ_by_country_and_steel_rim_reissue_without_label() -> None:
    def lens(title: str, prefix: str) -> list[str]:
        return sorted(i for i in match_entities(_record(title, "Lens")) if i.startswith(prefix) and i.count(":") >= 4)  # 부모 칸 제외
    sr = "leica:lens:summilux-m:35:"
    # 복각 표기가 없어도 11301·2022·오리지널 근거 없는 'Summilux-M … steel rim'은 복각
    assert lens("Leica Summilux 35mm f1.4 Steel Rim (11301)", sr) == [sr + "steel-rim-reissue"]
    assert lens("LEICA 35mm F1.4 steel rim SUMMILUX-M sn.4836", sr) == [sr + "steel-rim-reissue"]
    assert lens("Leica 35mm f1.4 Summilux-M Steel Rim", sr) == [sr + "steel-rim-reissue"]
    assert lens("Leica Summilux-M 35mm f1.4 M3 Steel Rim With Goggles 11870", sr) == [sr + "v1-steel-rim-goggles"]
    assert lens('Leica Summilux-M 35mm f1.4 "Original Steel Rim 1960"', sr) == [sr + "v1-steel-rim"]
    assert lens("LEICA 35mm F1.4 steel rim SUMMILUX sn.1765", sr) == [sr + "v1-steel-rim"]
    # 'V2'·'Ver.2'·'第2世代'는 세대 칸에만 (미표기 칸에 같이 들어가지 않음)
    assert lens("Leica Summilux-M 35mm f1.4 V2 Infinity Lock 11870", sr) == [sr + "infinity-lock"]  # 사장님 2026-11-21: 일반 V2와 따로
    assert lens("Leica Summilux-M 35/1.4 2nd ストッパー無 Germany", sr) == [sr + "v2"]  # 스토퍼 없음은 일반 V2
    assert lens("LEICA 35mm F1.4 Ver.2 infinity Lock SUMMILUX sn.2347", sr) == [sr + "infinity-lock"]
    lux = "leica:lens:summilux-m:50:"
    # 해외 'Type III'(11868·11856)는 E46 후드 내장 = 한국 4세대, 한국 '5th'는 ASPH
    assert lens("Leica 50mm f1.4 Summilux-M (Type III) (Black, 11868)", lux) == [lux + "v4"]
    assert lens("Leica Summilux 50mm f1.4 Silver 5th", lux) == [lux + "asph:silver-chrome"]  # 5th = ASPH, 실버는 크롬 (2026-11-02)
    assert lens("Leica Summilux M 50/1.4 (第2世代)", lux) == [lux + "v2"]
    # 주미크론 50: 해외·일본 세대 표기는 현행(4·5세대)이 아님
    sc50 = "leica:lens:summicron"
    assert lens("Leica 50mm f2 Summicron (Type II) (Silver, SOOIC-MS / SOSIC / 11118)", sc50) == ["leica:lens:summicron:50:gen12-unspecified"]
    assert lens("Leica Summicron-M 50mm f2.0 Version III", sc50) == ["leica:lens:summicron:50:v3"]
    assert lens("Leica Summicron M 50/2 第3世代", sc50) == ["leica:lens:summicron:50:v3"]
    assert lens("Leica SUMMICRON-M 50mm F2.0(VER.4)", sc50) == ["leica:lens:summicron-m:50:current"]
    # 주미크론 35: 4세대가 7매, 2·3세대가 6매 (overgaard.dk, 2026-12-11) → 매수가 세대 숫자보다 먼저
    sc35 = "leica:lens:summicron-m:35:"
    assert lens("LEICA 35mm F2 (4th) 7 element SUMMICRON-M sn.3554", sc35) == [sc35 + "v4"]
    assert lens("Leica Summicron-M 35mm F2 3rd 7 elements", sc35) == [sc35 + "v4"]
    assert lens("Leica Summicron-M 35mm F2 4th 6 elements", sc35) == []
    assert lens("Leica Summicron-M 35mm F2 6枚 第3世代 カナダ", sc35) == [sc35 + "v3"]
    assert lens("Leica Summicron 35mm f2 6매", sc35) == [sc35 + "unspecified"]
    assert lens("Leica Summicron-M 35mm F2 7매", sc35) == [sc35 + "v4"]
    assert lens("Leica SUMMICRON M 35mm F2.0 ver.4", sc35) == [sc35 + "v4"]
    assert lens("Leica SUMMICRON-M 35mm F2.0(VER.1)", sc35) == [sc35 + "v1-8element"]
    assert lens("Leica Elmarit-M 28/2.8 第2世代 Late E48", "leica:lens:elmarit-m:28") == ["leica:lens:elmarit-m:28:v2"]


def _priced(title: str, krw: float) -> dict:
    record = _record(title)
    record["entity_ids"] = match_entities(record)
    record["_v"] = krw
    return record


def test_price_band_decides_original_or_reissue_only_when_title_is_silent() -> None:
    from entity_catalog import infer_by_price
    orig, re_ = "leica:lens:summilux-m:35:v1-steel-rim", "leica:lens:summilux-m:35:steel-rim-reissue"
    records = [_priced("Leica Summilux 35mm f1.4 Steel Rim 1st original", v) for v in (9_000_000, 14_000_000, 20_000_000)]
    records += [_priced("Leica Summilux 35mm f1.4 Steel Rim Reissue 11301", v) for v in (4_500_000, 5_000_000, 5_500_000)]
    silent_cheap = _priced("[중고] M 35/1.4 Summilux 스틸림 (Silver)", 5_100_000)
    silent_between = _priced("[위탁] M 35/1.4 Summilux 스틸림 (Black)", 7_000_000)  # 어느 가격대에도 안 들어감 → 그대로
    cheap_but_marked = _priced("Leica Summilux 35mm f1.4 Steel Rim M3 goggles", 5_000_000)  # 제목 근거가 이김
    records += [silent_cheap, silent_between, cheap_but_marked]
    assert orig in silent_cheap["entity_ids"]
    assert infer_by_price(records, lambda r: r["_v"]) == 1
    assert re_ in silent_cheap["entity_ids"] and orig not in silent_cheap["entity_ids"]
    assert "leica:lens:summilux-m:35" in silent_cheap["entity_ids"]  # 부모는 그대로
    assert silent_cheap["final_output"]["entity_note"] == "price_inferred"
    assert orig in silent_between["entity_ids"] and "entity_note" not in silent_between["final_output"]
    assert "leica:lens:summilux-m:35:v1-steel-rim-goggles" in cheap_but_marked["entity_ids"]


def test_far_too_cheap_listing_is_flagged_and_left_out_of_market_price() -> None:
    from entity_catalog import flag_too_cheap
    records = [_priced("Leica Summicron-M 50mm f2 Silver", v) for v in (2_000_000, 2_200_000, 2_400_000, 2_300_000, 2_100_000)]
    manual = _priced("Leica Summicron-M 50mm f2 (heavy fungus)", 15_000)  # 설명서는 2026-11-02부터 아예 모델에 안 붙음
    records.append(manual)
    flagged = flag_too_cheap(records, lambda r: r["_v"])
    assert flagged == {id(manual)} and manual["final_output"]["entity_note"] == "too_cheap"


# 분류 오류 케이스 (2026-10-30): 렌즈 표기 속 숫자·'…용'·렌즈 세대 표기를 바디로 읽던 매물
BODY_MISREAD_CASES = [
    # (케이스, 제목, 분류, 연결되면 안 되는 바디)
    ("조리개 숫자", "Leica Summaron M3.5/3.5", "Lens", "leica:body:m3:standard"),
    ("캠 수", "Leica 75-200 Vario-Elmarit-R 3 Cam", "Lens", "leica:body:r3:standard"),
    ("렌즈 세대", "Leica 9cm f4 Elmar (Type II, Collapsible) (ILNOO / 11631 / 11131)", "Lens", "leica:body:ii"),
    ("렌즈 세대", "Leica 9cm f4 Elmar (Type III) (11830)", "Lens", "leica:body:iii"),
    ("…용 렌즈", "Leica Summaron-M 35mm f2.8 for Leica M3", "Body", "leica:body:m3:standard"),
    ("…용 렌즈", "Leica Telyt-R 400mm/F6.8 Leicaflex 11960", "Body", "leica:body:leicaflex"),
    ("…용 액세서리", "Leica Handgriff schwarz für M11", "Body", "leica:body:m11:standard"),
    ("…용 액세서리", "LEICA Barnack VIT for IIIg", "Body", "leica:body:iiig"),
    ("이름 뒤 소수점", "Leica M 8.2 Silver", "Body", "leica:body:m8"),
]


def test_lens_notation_and_for_words_are_not_read_as_bodies() -> None:
    for case, title, category, body in BODY_MISREAD_CASES:
        ids = match_entities(_record(title, category))
        assert not any(i == body or i.startswith(body + ":") for i in ids), (case, title, ids)
    assert "leica:lens:summaron:35:f2.8" in match_entities(_record("Leica Summaron-M 35mm f2.8 for Leica M3", "Body"))  # 바디로 분류돼도 렌즈로
    # 바디 이름이 먼저 나오면 그대로 바디 (렌즈 뒤 기념판 이름도 읽음)
    assert "leica:body:m3:standard" in match_entities(_record("LEICA M3 50mm F2 SUMMICRON sn.1139", "Body"))
    assert "leica:body:m6:ttl-millennium" in match_entities(_record("LEICA M6 TTL 0.72 35mm 50mm black paint Millennium 3 piece", "Body"))
    assert match_entities(_record("[중고] Q3 43mm", "Body", None)) == ["leica:body:q3-43"]  # 렌즈 일체형은 렌즈 표기가 이름의 일부


def test_body_with_lens_is_a_set_but_fixed_lens_camera_is_not() -> None:
    from entity_catalog import is_set
    def rec(title: str, category: str = "Body", mount: str | None = "M") -> dict:
        r = _record(title, category, mount)
        r["entity_ids"] = match_entities(r)
        return r
    assert is_set(rec("LEICA M3 50mm F2 SUMMICRON sn.1139"))
    assert is_set(rec("Leica IIIf + Elmar 3.5 / 50mm lens", mount=None))
    assert not is_set(rec("Leica M6 .72mm Black Chrome"))
    assert not is_set(rec("Leica R3 Electronic Black 35mm SLR Film Body", mount="R"))
    assert not is_set(rec("[중고] Q3 43mm", mount=None))
    assert not is_set(rec("Leica Minilux Zoom Vario-Elmar 35-70mm silber", mount=None))


def test_apo_summicron_50_finishes_are_split() -> None:
    def apo(title: str) -> list[str]:
        return sorted(i for i in match_entities(_record(title)) if i.startswith("leica:lens:apo-summicron-m:50"))
    assert apo("[중고] M 50/2 Summicron APO (Black Chrome)") == ["leica:lens:apo-summicron-m:50:black-chrome"]
    assert apo("Leica APO-Summicron-M 50mm f2 ASPH. (Black-Chrome Edition)") == ["leica:lens:apo-summicron-m:50:black-chrome"]
    assert apo("Leica APO Summicron 50mm f2.0 red anodised") == ["leica:lens:apo-summicron-m:50:red"]
    assert apo("Leica APO-Summicron M 50mm F2.0 ASPH.Titan") == ["leica:lens:apo-summicron-m:50:titan"]
    assert apo("Leica M 50mm f2 APO-Summicron ASPH 6bit Silver") == ["leica:lens:apo-summicron-m:50"]
    assert apo("LEICA 50mm F2 ASPH APO-SUMMICRON-M LHSA Edition 161/200") == ["leica:lens:apo-summicron-m:50:lhsa"]


def test_remaining_misreads_from_outlier_check() -> None:
    def bodies(title: str, mount: str | None = None) -> set[str]:
        return {i for i in match_entities(_record(title, "Body", mount)) if i.startswith("leica:body:")}
    # 라이카플렉스 SL2는 디지털 SL2가 아니고, 'Mark II'는 바르낙 II가 아님
    assert "leica:body:sl2" not in bodies("Leicaflex SL2 chrome 10021 pre series Body", "R")
    assert "leica:body:leicaflex-sl2" in bodies("Leicaflex SL2 chrome 10021 pre series Body", "R")
    assert "leica:body:ii" not in bodies("Leicaflex Mark II Black Paint Film SLR Camera", "R")
    # 'SL-2'·'SL-3'·'SL-2S' 표기
    assert "leica:body:sl2" in bodies("LEICA SL-2", "SL") and "leica:body:sl601" not in bodies("LEICA SL-2", "SL")
    assert "leica:body:sl3" in bodies("Leica SL-3", "SL")
    assert "leica:body:sl2-s" in bodies("Leica SL-2S Body", "SL")
    # 화소 수 'MP'는 필름 MP가 아님
    for t in ["Leica Q3 Black 60.3 MP Digital Camera", "Leica M Typ262 24.0 MP Digital Rangefinder Camera Body",
              "Leica D-LUX 6 G-STAR RAW Edition 10.1 MP Digital Camera"]:
        assert "leica:body:mp-film" not in bodies(t)
    assert "leica:body:mp-film" in bodies("Leica 10302 MP 0.72 ブラツクPaint", "M")
    # 'M 10-R'은 M10이 아님
    assert "leica:body:m10" not in bodies("Leica M 10-R Black Paint", "M")
    # 에디션
    assert "leica:body:m3:olive" in bodies("Leica M3 オリーブ Body(Earlyロット)", "M")
    assert "leica:body:mp-film:terry-oneill" in bodies("Leica MP 'Terry O'Nelll'", "M")
    assert "leica:body:q2:disney" in bodies("Leica Q2 Disney 100 Years of Wonder Edition 19092 Body")
    assert "leica:body:q2:daniel-craig" in bodies("Leica Q2 Daniel Craig x Greg Williams Body")
    assert "leica:body:q2:007" in bodies("Leica Q2 James Bond Limited Edition boxed as new")


def test_long_telyt_is_split_by_focal_length() -> None:
    def telyt(title: str, mount: str | None = None) -> list[str]:
        return sorted(i for i in match_entities(_record(title, "Lens", mount)) if ":telyt" in i)
    v, r = "leica:lens:telyt:visoflex", "leica:lens:telyt-r:long"
    assert telyt("Leica 20cm f4.5 Telyt (OTPLO / 11063)") == [v, f"{v}:200"]
    assert telyt("Leica Telyt 40cm f5.0 TLCOO 1. Type") == [v, f"{v}:400-f5"]
    assert telyt("Leica Telyt 400mm f5.0 L39") == [v, f"{v}:400-f5"]
    assert telyt("TELYT-VISO 400 MM F/6.8 1971-1984") == [v, f"{v}:400-f68"]
    assert telyt("Leica 250mm f4 Telyt-R (Type I) (3-Cam) (11920)", "R") == [r, f"{r}:250"]
    assert telyt("Leica Telyt-R 350mm f4.8 11915", "R") == [r, f"{r}:350"]


def test_mixed_models_found_on_2026_11_02() -> None:
    def ids(title, category="Lens", mount="M"):
        return set(match_entities(_record(title, category, mount)))
    # 에디션은 세대 모델에 같이 붙지 않음
    assert "leica:lens:summilux-m:50:v4" not in ids("Leica 50mm f1.4 Summilux Titan 4th")
    assert "leica:lens:summilux-m:50:titan" in ids("Leica 50mm f1.4 Summilux Titan 4th")
    assert "leica:lens:summilux-m:50:v2" not in ids("Leica 50mm f1.4 Summilux Chrome Classic Silver 2세대 Reissue")
    assert "leica:lens:summicron-m:35:v1-eyes" in ids("Leica Summicron-M 35mm F2.0 眼鏡付 Black")
    assert "leica:lens:summicron-m:35:unspecified" not in ids("Leica Summicron-M 35mm f2.0 goggles")
    assert "leica:lens:summicron-m:35:v4" not in ids("Leica 6 Elements V2 Leica Leitz Summicron M 35mm F2")
    assert "leica:lens:summicron-l:35" in ids("Leica Summicron 35mm f2 LTM 8 elements 11008")
    assert not any(i.startswith("leica:lens:summicron-m:35") for i in ids("Leica Summicron 35mm f2 LTM 8 elements 11008"))
    assert not any(i.startswith("leica:lens:summicron-m:35") for i in ids("LEICA 35mm F2 SUMMICRON-L sn.1743"))
    # 'Leica L 35mm …'처럼 L 바로 뒤에 초점거리가 오는 표기도 스크루 (2026-12-11)
    assert "leica:lens:summicron-l:35" in ids("Leica L 35mm f2 Summicron 1st 8elements Silver")
    assert not any(i.startswith("leica:lens:summicron-m:35") for i in ids("Leica L 35mm f2 Summicron 1st 8elements Silver"))
    assert "leica:lens:summicron-m:50:current" not in ids("Leica 50mm f/2 RADIOACTIVE SUMMICRON chrome")
    assert "leica:lens:elmarit-m:28:v1" in ids("Leica Elmarit-M 28mm f2.8 9 Element Red Scale 11801")
    # 부품은 렌즈가 아님, 포커싱 마운트에 단 렌즈는 렌즈
    assert not {i for i in ids("Leica GHIERA DIAFRAMMA 12509 35mm f/2 SUMMICRON-R", mount="R") if i.startswith("leica:lens:")}
    assert "leica:lens:hektor:135" in ids("Leitz 13.5cm f4.5 Hektor, chrome, in short focusing mount", mount=None)
    # 바디: M3 '블랙'은 블랙페인트, 재도색은 일반, 초기형, 일본어 에디션, 라이카플렉스
    assert "leica:body:m3:black-paint" in ids("Leica M3 Body Black", "Body")
    assert "leica:body:m3:standard" in ids("Leica M3 Black Repaint", "Body")
    assert "leica:body:m3:early" in ids("Leica M3 (段付き) Body Chrome", "Body")
    assert "leica:body:m7:a-la-carte" in ids("Leica M7 アラカルト BlackPaint", "Body")
    assert "leica:body:leicaflex-sl2" in ids("Leicaフレックス SL2 Black", "Body", "R")
    assert "leica:body:sl2" not in ids("Leicaフレックス SL2 Black", "Body", "R")


def test_body_lens_sets_seen_from_lens_side() -> None:
    from entity_catalog import is_set
    def rec(title):
        r = _record(title)
        r["entity_ids"] = match_entities(r)
        return r
    assert is_set(rec("[위탁] M6+M 50/1.4 Summilux 4세대 150주년 Edition"))
    assert is_set(rec("Leica CL con Summicron C 40mm F2"))
    assert not is_set(rec("Leica 35mm f1.4 Summilux Version II with Infinity Lock"))
    assert not is_set(rec("Leica Elmarit-M 135mm f2.8 with goggles M3"))
    assert not is_set(rec("Leica 200mm f4 Telyt-M 11063 with Visoflex III 16498"))


def test_summilux_50_asph_finishes_and_ii() -> None:
    def lux(title):
        return sorted(i for i in match_entities(_record(title)) if i.startswith("leica:lens:summilux-m:50:asph"))
    assert lux("[위탁] M 50/1.4 Summilux ASPH II (Black)") == ["leica:lens:summilux-m:50:asph:asph-ii"]
    assert lux("Leica Summilux-M 50mm f1.4 ASPH Black Chrome 11688") == ["leica:lens:summilux-m:50:asph:black-chrome"]
    assert lux("Leica Summilux-M 50mm f1.4 ASPH Silver Chrome 11892") == ["leica:lens:summilux-m:50:asph:silver-chrome"]
    assert lux("[위탁] M 50/1.4 Summilux ASPH 6bit (Silver)") == ["leica:lens:summilux-m:50:asph:silver-chrome"]
    assert lux("Leica 50mm F1.4 Asph Black 6bit - 11891") == ["leica:lens:summilux-m:50:asph"]


def test_mixed_models_second_pass() -> None:
    def ids(title, category="Lens", mount="M"):
        return set(match_entities(_record(title, category, mount)))
    for t in ["Leica Mini Zoom Instructions", "box ROSSA LEICA IIIF", "Leica IIIg for Close-up Device ADVOO",
              "PARASOLEIL SOOMP POUR SUMMAR 50mm A VIS", "Leica Mini treppiede Leica Leitz"]:
        assert ids(t, "Accessory", None) == set() and ids(t, "Body", None) == set(), t
    assert "leica:lens:hektor:135:military" in ids("Leica Hektor 135mm f4.5 olive Bundeseigentum", mount=None)
    assert "leica:lens:summar:50:tropen" in ids("Leica TROPEN Summar 5cm f2.0", mount=None)
    assert "leica:lens:summicron:50:50-jahre" in ids('Leica Summicron-M 50mm f2.0 "50Years Summicron"')
    assert "leica:lens:summicron:50:compur" in ids("Leica Compur-Summicron 5cm f2.0", mount=None)
    assert "leica:lens:summicron-m:35:asph-black-chrome" in ids("Leica Summicron-M 35mm f2 ASPH Black Chrome 11689")
    assert "leica:lens:summicron-m:35:v1-8element" in ids("Leica M Summicron 35mm F2 8枚玉 カナダ製")
    assert "leica:lens:noctilux-m:50:f1.0:last-100" in ids('Leica NOCTILUX-M 50mm /f1 "The last 100" (11603)')
    assert "leica:body:barnack-military" in ids("Leica IIIc グレー", "Body", None)
    assert "leica:body:barnack-military" in ids("LEICA IIIc Militaire + Moteur MOOLY-C", "Body", None)
    assert "leica:body:m4:black-paint" in ids("Leica M4, black lacquered Body", "Body")
    assert "leica:body:m-a:titan" in ids("Leica M-A 10372 'Titan' set Body", "Body")
    assert "leica:body:i" in ids("Leica A型(Old Elmar)", "Body", None)


def test_listing_date_from_image_url() -> None:
    import datetime as dt
    from listing_date import as_datetime_text, estimate_listed
    today = dt.date(2026, 11, 2)
    assert estimate_listed("https://jangcamera.com/web/product/medium/202412/487bee.jpg", today) == ("2024-12", "month")
    assert estimate_listed("https://x.com/wp-content/uploads/2026/06/2-38.jpg", today) == ("2026-06", "month")
    assert estimate_listed("https://cdn.shopify.com/s/files/1/files/CM23058.webp?v=1783637860", today) == ("2026-07-10", "day")
    assert estimate_listed("https://lecuit.lu/WebRoot/E/0074/260915-occ-leica-q2.jpg", today) == ("2026-09-15", "day")
    assert estimate_listed("https://x.com/web/product/big/203012/a.jpg", today) == (None, None)  # 미래 날짜는 버림
    assert estimate_listed("https://images.sumup.com/img_3NP3", today) == (None, None)
    assert as_datetime_text("2024-12") == "2024-12-15 00:00:00"


def test_unknown_sale_date_uses_listing_date_for_weight() -> None:
    import sys
    sys.path.insert(0, "app/services")
    from price_engine import sold_when
    assert sold_when({"sold_at": "2026-10-04 10:00:00", "sold_at_unknown": True, "listed_est": "2023-05"}) == "2023-05-15 00:00:00"
    assert sold_when({"sold_at": "2026-10-20 10:00:00", "listed_est": "2026-10"}) == "2026-10-20 10:00:00"


def test_m3_first_batch_separate_from_early():
    first = match_entities(_record("Leica M3 シリアルナンバー700001~701000 Body Chrome", category="Body"))
    early = match_entities(_record("Leica M3 (段付き) Body Chrome", category="Body"))
    assert "leica:body:m3:first-batch" in first and "leica:body:m3:early" not in first
    assert "leica:body:m3:early" in early and "leica:body:m3:first-batch" not in early


def test_summilux_35_steel_rim_goggles_separate():
    eye = "leica:lens:summilux-m:35:v1-steel-rim-goggles"
    plain = "leica:lens:summilux-m:35:v1-steel-rim"
    for title in ("[위탁] M 35/1.4 Steel Rim EYE (Silver)", "Leica Summilux-M 35mm f1.4 M3 Steel Rim With Goggles 11870",
                  "Leica 35mm f1.4 Summilux 1st steel rim Silver eye 앰버코팅"):
        ids = match_entities(_record(title))
        assert eye in ids and plain not in ids, title
    for title in ("[위탁] M 35/1.4 Summilux Steel Rim", "Leica Summilux 35mm f1.4 Steel Rim without goggles"):
        ids = match_entities(_record(title))
        assert plain in ids and eye not in ids, title
    assert eye not in match_entities(_record("[중고] M 35/1.4 Summilux 스틸림 복각 (Silver)"))


def test_same_shop_same_number_is_one_item():
    from entity_catalog import merge_same_item

    def rec(title, price=None, quality="sold_confirmed", seen="2026-01-01"):
        r = _record(title, category="Body")
        r["final_output"].update({"source": "장씨카메라", "parsed_price_numeric": price, "sold_quality": quality, "first_seen": seen})
        r["entity_ids"] = match_entities(r)
        return r
    bp, plain, other = rec("LEICA MP Black Paint sn.2890", 9_000_000), rec("LEICA MP sn.2890"), rec("LEICA M6 sn.2890")
    assert merge_same_item([bp, plain, other]) == 1
    assert "leica:body:mp-film:black-paint" in plain["entity_ids"]
    assert plain["final_output"]["entity_note"] == "duplicate" and "entity_note" not in bp["final_output"]
    assert "entity_note" not in other["final_output"]  # 번호가 같아도 다른 계열이면 다른 물건
    a, b = rec("LEICA M6 Titan sn.1929"), rec("LEICA M6 Panda sn.1929")
    merge_same_item([a, b])
    assert "leica:body:m6:titan" in a["entity_ids"] and "leica:body:m6:titan" not in b["entity_ids"]  # 자세한 모델끼리 다르면 그대로


def test_modified_with_other_body_part():
    # 'M1 modified with télémètre de M6' — 개조에 쓴 M6 거리계는 모델이 아님 (2026-11-05)
    from entity_catalog import body_view
    assert "M6" not in body_view("Leica M1 modified with télémètre de M6")
    assert "IIIf" in body_view("Leica IIIc body, war-time, converted to IIIf")


def test_leicaflex_written_apart_is_not_digital_sl() -> None:
    # 2026-11-12 사장님: 디지털 SL2 검색에 'Leica FLEX SL2 50 JAHRE'(필름 Leicaflex SL2)가 섞임
    from entity_catalog import load_catalog, match_entities
    cat = load_catalog()
    def ids(title):
        return match_entities({"final_output": {"title": title, "title_raw": title, "category": "Body", "brand": "Leica"}}, cat)
    assert "leica:body:leicaflex-sl2" in ids("Leica FLEX SL2 50 JAHRE Black")
    assert "leica:body:sl2" not in ids("Leica FLEX SL2 50 JAHRE Black")
    assert "leica:body:sl2" in ids("Leica SL2 Body")
    assert "leica:body:sl3" in ids("Leica SL3 Reporter")


def test_m6_reissue_code_and_partner_aktion_not_classic() -> None:
    # 2026-11-12 밤: M6 클래식에 2022 복각판(10557)·Partner-Aktion 한정판이 섞여 있었음
    from entity_catalog import load_catalog, match_entities
    cat = load_catalog()
    def ids(title):
        return match_entities({"final_output": {"title": title, "title_raw": title, "category": "Body", "brand": "Leica"}}, cat)
    assert "leica:body:m6:reissue" in ids("Leica M6 Body black paint (10557)")
    assert "leica:body:m6:classic" not in ids("Leica M6 0.72 10557")
    assert "leica:body:m6:partner-aktion" in ids("Leica M6 Partner Aktion Deutschland (nur 500 Stück) Body")
    assert "leica:body:m6:classic" in ids("Leica M6 black Body")


def test_accessory_models_link_by_order_code() -> None:
    """부속품 모델 (2026-11-15): 주문 번호·라이츠 코드로 연결, 렌즈 이름이 앞에 오는 세트는 부속품 모델에 안 붙임."""
    assert match_entities(_record("Leica Lens Hood (90mm f2.8-4 / 135mm f4-4.5) (IUFOO / 12575)", category="Accessory")) == ["leica:acc:hood:12575"]
    assert match_entities(_record("Leica OUBIO 16466M", category="Accessory")) == ["leica:acc:visoflex-adapter:16466"]
    assert match_entities(_record("Leica E55 UVa 13373", category="Accessory")) == ["leica:acc:filter:13373"]
    assert match_entities(_record("LEICA 400mm f/5 TELYT pour Visoflex with BAGUE 16466M", category="Accessory")) == []
    assert "leica:acc:hood:12504" not in match_entities(_record("Leica 35mm f2 Summicron (11309) + Lens Hood (12504)", category="Lens"))


def test_m3_excludes_m4_with_m3_finder_and_boba_fett_mod() -> None:
    def bodies(title: str) -> list[str]:
        return [i for i in match_entities(_record(title, "Body")) if i.startswith("leica:body:m")]
    assert not any(i.startswith("leica:body:m3") for i in bodies("Leica M4 Black Chrome (fitted with M3 finder)"))
    assert any(i.startswith("leica:body:m4") for i in bodies("Leica M4 schwarz verchromt with M3 Viewfinder Body"))
    assert not any(i.startswith("leica:body:m3") for i in bodies("Leica M3 Project Boba Fett 1977 Set"))
    assert "leica:body:m3:standard" in bodies("Leica M3 Body")
    assert "leica:body:m2:black-paint" in bodies("LEICA M2 Blcak paint")


def test_pricey_set_word_on_standard_body_is_flagged_as_set() -> None:
    from entity_catalog import flag_pricey_set
    catalog = load_catalog()
    def rec(title: str, krw: float, entity: str = "leica:body:m3:standard") -> dict:
        return {"entity_ids": [entity], "final_output": {"title_raw": title, "_krw": krw}}
    base = [rec(f"Leica M3 Body {i}", 2_500_000) for i in range(6)]
    set_item = rec("Leica M3 - wunderbares Set", 13_000_000)
    plain = rec("Leica M3 Black Repaint", 13_000_000)  # Set 말이 없으면 비싸도 그대로
    cheap_set = rec("Leica M3 Set", 3_000_000)         # 시세의 2배 안쪽이면 그대로
    records = base + [set_item, plain, cheap_set]
    flagged = flag_pricey_set(records, lambda r: r["final_output"]["_krw"], catalog)
    assert flagged == {id(set_item)} and set_item["final_output"]["entity_note"] == "set"
    assert "entity_note" not in plain["final_output"] and "entity_note" not in cheap_set["final_output"]

def test_m4p_anniversary_titles_go_to_70_jahre_not_standard() -> None:
    def m4p(title: str) -> list[str]:
        return [i for i in match_entities(_record(title, "Body")) if i.startswith("leica:body:m4-p:")]
    assert m4p("Leica M4-P Anniversary") == ["leica:body:m4-p:70-jahre"]
    assert m4p("Leica M4-P 70th Anniversary Edition") == ["leica:body:m4-p:70-jahre"]
    assert m4p("Leica M4-P") == ["leica:body:m4-p:standard"]
    assert m4p("Leica M4-P Everest 82") == ["leica:body:m4-p:everest"]


def test_summilux35_early_chrome_goggles_double_a_leave_unspecified() -> None:
    """2026-11-21 렌즈 갈래 시범: 세대 미표기 칸에 섞인 희귀 버전을 가격이 맞는 갈래로"""
    from entity_catalog import annotate_records
    def leaves(title: str) -> set[str]:
        rec = {"final_output": {"title_raw": title, "category": "Lens", "mount": "M", "sold_quality": "asking"}}
        annotate_records([rec])
        return {e.split(":")[-1] for e in rec["entity_ids"] if e.startswith("leica:lens:summilux-m:35:")}
    assert "v1-steel-rim" in leaves("Leica Summilux-M 35mm F1.4 EarlyChrome")
    assert "v1-steel-rim-goggles" in leaves("Leica Summilux M 35mm f1.4 with Goggles")
    assert "aa" in leaves('Leica 35mm f1.4 Summilux-M "Double A"')
    assert "pre-asph-unspecified" not in leaves('Leica Summilux-M 35mm f1.4 "Leica M Edition 60" Lens Only')
    assert leaves("Leica Summilux-M 35/1.4 2nd 眼鏡付 Black") == {"v2"}
    assert "pre-asph-unspecified" in leaves("Leica Summilux-M 35mm f1.4 11870")


def test_steel_rim_goggles_from_description_and_remove_goggles_title() -> None:
    """2026-11-21 친구 지적: 제목 'V1'뿐이어도 설명 'mit Brille'(아이 달림)이면 아이 버전, 'remove Goggle'은 아이 없음"""
    from entity_catalog import annotate_records
    def leaf(title: str, desc: str = "", link: str = "") -> str:
        rec = {"final_output": {"title_raw": title, "category": "Lens", "mount": "M", "sold_quality": "asking"},
               "raw_item": {"상품명": title, "링크": link, "매장정보": {"desc": desc} if desc else None}}
        annotate_records([rec])
        return next(e.split(":")[-1] for e in rec["entity_ids"] if e.startswith("leica:lens:summilux-m:35:"))
    assert leaf("Leica Summilux-M 35mm V1 f1.4", "Das Leica Summilux-M 35mm f/1.4 „Steel Rim“ mit Brille ist eine wahre Ikone") == "v1-steel-rim-goggles"
    assert leaf("Leica Summilux-M 35mm V1 f1.4", "Steel Rim original, ohne Brille.") != "v1-steel-rim-goggles"  # 아이 없음은 안 옮김 (V1뿐이면 가격 추정 단계에서 스틸림으로)
    assert leaf("Leica Summilux-M 35mm V1 f1.4") != "v1-steel-rim-goggles"
    assert leaf("Leica Summilux M 35mm/F1.4 Steel Rim remove Goggles Version") == "v1-steel-rim"


def test_owner_confirmed_goggles_links_override_rules() -> None:
    """2026-11-21 사장님이 직접 확인: 제목·설명에 단서가 없어도 확정 목록의 주소는 아이 버전"""
    from entity_catalog import annotate_records
    link = "https://www.leica-camera-france-occasions.com/en/occasion/summilux-m-35-mm-f14-steel-rim-1961-1964"
    rec = {"final_output": {"title_raw": "SUMMILUX-M 35 mm f/1.4 STEEL RIM (1961-1964)", "category": "Lens", "mount": "M", "sold_quality": "asking"},
           "raw_item": {"상품명": "SUMMILUX-M 35 mm f/1.4 STEEL RIM (1961-1964)", "링크": link}}
    annotate_records([rec])
    leaves = [e.split(":")[-1] for e in rec["entity_ids"] if e.startswith("leica:lens:summilux-m:35:")]
    assert leaves == ["v1-steel-rim-goggles"]
    other = {"final_output": dict(rec["final_output"]), "raw_item": {"상품명": "SUMMILUX-M 35 mm f/1.4 STEEL RIM (1961-1964)", "링크": "https://x.example/other"}}
    annotate_records([other])
    assert [e.split(":")[-1] for e in other["entity_ids"] if e.startswith("leica:lens:summilux-m:35:")] == ["v1-steel-rim"]


def test_dlux_hyphen_generation_and_edition100() -> None:
    """2026-11-22: 'D-Lux-6'(하이픈)이 세대 미표기로 빠지던 것, D-Lux 6 Edition 100(2014)과 D-Lux 8 100 Years(2025)는 다른 에디션"""
    from entity_catalog import annotate_records
    def leaves(title: str) -> set[str]:
        rec = {"final_output": {"title_raw": title, "category": "Body", "sold_quality": "asking"}, "raw_item": {"상품명": title}}
        annotate_records([rec])
        return {e.split("leica:body:")[-1] for e in rec["entity_ids"] if e.startswith("leica:body:d-lux")}
    assert "d-lux-6:edition-100" in leaves("Leica D-Lux-6 New Centennial Edition 100 Point & Shoot Camera")
    assert "d-lux-6:edition-100" in leaves('Leica D-Lux 6 “Edition 100”')
    assert "d-lux-6:standard" in leaves("Leica D-LUX 6")
    assert "d-lux-unspecified" not in leaves("Leica D-Lux-6 Black")
    assert "d-lux-8:100-years" in leaves("Leica D-Lux 8 100 Years of Leica Digital Camera")
    assert not any("d-lux-6" in e for e in leaves("Leica D-Lux 8 100 Years of Leica Digital Camera"))
    assert "d-lux-unspecified" in leaves("Leica D-Lux")


def test_elmarit90_visoflex_head_is_not_the_m_mount_lens() -> None:
    """2026-11-22 사장님: 1세대 Elmarit 90 렌즈 헤드를 16464K(OTZFO) 포커싱 마운트에 끼운 비조플렉스용은 M마운트 렌즈와 따로"""
    from entity_catalog import annotate_records
    def leaves(title: str) -> set[str]:
        rec = {"final_output": {"title_raw": title, "category": "Lens", "mount": "M", "sold_quality": "asking"}, "raw_item": {"상품명": title}}
        annotate_records([rec])
        return {e.split(":")[-1] for e in rec["entity_ids"] if e.startswith("leica:lens:elmarit-m:90:")}
    for title in ("Leica Leitz Elmarit 90mm f/2.8 lens head in 16464K focusing mount for visofex",
                  "Leica Elmarit 90mm f/2.8 mit OTZFO/16464K Adapter",
                  "Leica M Elmarit 90mm f2.8 2085713 e 16464K"):
        assert leaves(title) == {"visoflex-head"}, title
    assert leaves("Leica Elmarit-M 90mm f2.8") == {"unspecified"}
    assert leaves("Leica Elmarit-M 90mm f2.8 2nd") == {"v2"}


def test_summicron_35_asph_two_generations() -> None:
    """주미크론 35 ASPH 1세대(1997–2016, 11879·11882)·2세대(2016–, 11673·11674) (2026-12-11)."""
    a = "leica:lens:summicron-m:35:asph"
    leaf = lambda t: [i for i in match_entities(_record(t)) if i.startswith(a + ":")]
    assert leaf("Used Leica Summicron-M 35mm f/2 ASPH, black (11879) - 6-Bit") == [a + ":v1"]
    assert leaf("Leica Summicron-M 35mm f/2 ASPH V2 11673") == [a + ":v2"]
    assert leaf("Leica Summicron-M 35mm f/2 ASPH V1 11882") == [a + ":v1"]
    assert leaf("Leica M 35mm f2 Summicron ASPH 6bit NEW Type Black") == [a + ":v2"]
    assert leaf("LEICA 35mm F2 ASPH SUMMICRON-M sn.3907") == [a + ":v1"]
    assert leaf("LEICA 35mm F2 ASPH (6bit) SUMMICRON-M sn.4130") == [a + ":v1"]
    assert leaf("Leica Summicron-M 35mm f2 ASPH #4100762") == [a + ":v1"]
    # 420만 이상은 세대를 정하지 않음, 'new'만 있으면 새 상품 상태일 수 있음
    assert leaf("LEICA 35mm F2 ASPH SUMMICRON-M sn.4618") == [a + ":unspecified"]
    assert leaf("LEICA 35mm F2 ASPH SUMMICRON-M (new) sn.4756") == [a + ":unspecified"]
    assert leaf("[중고] M 35/2 Summicron ASPH 6bit (Black)") == [a + ":unspecified"]
    assert a in match_entities(_record("[중고] M 35/2 Summicron ASPH 6bit (Black)"))


def test_summilux_35_steel_rim_reissue_years() -> None:
    """스틸림 복각은 2022년 말 발표·2023년 판매(11301), 블랙 한정 2024(11300) (2026-12-12)."""
    sl = "leica:lens:summilux-m:35:"
    for t in ("Leica Summilux 35mm f1.4 Steel Rim 2023", "Leica Summilux 35mm f/1.4 Steel Rim Black 11300"):
        ids = match_entities(_record(t))
        assert sl + "steel-rim-reissue" in ids and sl + "v1-steel-rim" not in ids, t
    assert sl + "v1-steel-rim" in match_entities(_record("Leica Summilux 35mm f1.4 Steel Rim 1962 11869"))



def test_m11p_hammertone_split_by_code():
    # 제품 번호가 다르면 다른 모델 (20254 = M11-P 해머톤, 2026-11 특별판)
    for title in ["Brand New Leica M11-P Hammertone Digital Rangefinder Camera 20254",
                  "Leica M11-P Hammerschlag", "라이카 M11-P 해머톤", "Leica M11-P 20254"]:
        ids = match_entities(_record(title))
        assert "leica:body:m11-p:hammertone" in ids and "leica:body:m11-p:standard" not in ids, (title, ids)
    ids = match_entities(_record("Leica M11-P 20211 Black Digital Rangefinder Camera"))
    assert "leica:body:m11-p:standard" in ids and "leica:body:m11-p:hammertone" not in ids
    assert "leica:body:m-a:hammertone" not in match_entities(_record("Leica M11-P Hammertone"))


def test_special_edition_names_fixed_2026_12_19():
    # M-P 그립은 Rolf Sachs 디자인, Ralph Gibson은 M Monochrom(CCD) 한정판 (2013)
    ids = match_entities(_record("Leica M Monochrom Ralph Gibson", "Body"))
    assert "leica:body:m-monochrom-ccd:ralph-gibson" in ids and "leica:body:m-monochrom-ccd:standard" not in ids, ids
    ids = match_entities(_record("Leica M Monochrom CCD", "Body"))
    assert "leica:body:m-monochrom-ccd:standard" in ids and "leica:body:m-monochrom-ccd:ralph-gibson" not in ids, ids
    # LHSA 해머톤은 MP — M-A 해머톤으로 가지 않음
    assert "leica:body:m-a:hammertone" not in match_entities(_record("Leica M-A LHSA 2016", "Body"))
    # Edition 60은 제목에 240이 없어도 연결 (Leica Classic 'Leica M Edition 60 Set', AGF 'Leica M60')
    for title in ["Leica M Edition 60 Set with Summilux-M 35mm f1.4 10779", "Leica M60 'Edition 60' Camera Kit"]:
        assert "leica:body:m240:edition-60" in match_entities(_record(title, "Body")), title
