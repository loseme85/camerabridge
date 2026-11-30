from __future__ import annotations

import json
from unittest.mock import patch
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from search_index import build_search_index, clear_search_index_cache, write_search_index
from search_service import load_and_search, search_records


def _record(index: int, final_output: dict, override_applied: bool = False) -> dict:
    return {
        "record_index": index,
        "raw_item": {
            "site": final_output.get("source"),
            "상품명": final_output.get("title_raw"),
            "링크": final_output.get("source_url"),
            "system": final_output.get("system"),
        },
        "classifier_output": {
            "brand": "Unknown",
            "mount": "Unknown",
            "category": "Lens",
            "label": "Lens",
            "model_canonical": None,
        },
        "final_output": final_output,
        "override_applied": override_applied,
        "audit_trail": [
            {"changed_fields": {"mount": {"before": "Unknown", "after": "M"}}}
        ] if override_applied else [],
    }


SUMMILUX_HIGH = _record(
    1,
    {
        "source": "A dealer",
        "source_url": "https://example.invalid/high",
        "title_raw": "Leica M 35mm Summilux ASPH AA",
        "price_raw": "7,300,000원",
        "currency": "KRW",
        "condition_raw": "98%",
        "brand": "Leica",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Summilux",
        "model_canonical": "Summilux-M",
        "variant": ["ASPH", "AA"],
        "focal_length": "35",
        "sold_quality": "asking",
    },
)

SUMMILUX_LOW = _record(
    2,
    {
        "source": "B dealer",
        "source_url": "https://example.invalid/low",
        "title_raw": "Leica M 35mm Summilux ASPH AA",
        "price_raw": "6,100,000원",
        "currency": "KRW",
        "condition_raw": "95%",
        "brand": "Leica",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Summilux",
        "model_canonical": "Summilux-M",
        "variant": ["ASPH", "AA"],
        "focal_length": "35",
        "sold_quality": "sold_confirmed",
    },
)

SUMMICRON_50 = _record(
    3,
    {
        "source": "C dealer",
        "source_url": "https://example.invalid/cron",
        "title_raw": "Leica M 50mm Summicron",
        "price_raw": "2,000,000원",
        "currency": "KRW",
        "condition_raw": "90%",
        "brand": "Leica",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Summicron",
        "model_canonical": "Summicron-M",
        "variant": [],
        "focal_length": "50",
        "sold_quality": "asking",
    },
)

MP3_SILVER = _record(
    4,
    {
        "source": "Trusted dealer",
        "source_url": "https://example.invalid/mp3",
        "title_raw": "[위탁] MP3 (Silver)",
        "price_raw": "20,500,000원",
        "currency": "KRW",
        "condition_raw": "93%",
        "brand": "Leica",
        "mount": "M",
        "category": "Body",
        "label": "M Body",
        "model_raw": None,
        "model_canonical": "MP3",
        "variant": ["Silver"],
        "focal_length": None,
        "sold_quality": "asking",
    },
    override_applied=True,
)

EBAY_M10_BODY_RECORD = _record(
    901,
    {
        "source": "eBay",
        "source_url": "https://www.ebay.com/itm/1001",
        "affiliate_url": "https://www.ebay.com/itm/1001?mkcid=1",
        "title_raw": "Leica M10 Silver Body",
        "price_raw": "USD 3,499",
        "currency": "USD",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Body",
        "label": "M Body",
        "model_raw": "M10",
        "model_canonical": "M10",
        "variant": ["Silver"],
        "focal_length": None,
        "sold_quality": "asking",
        "last_seen": "2026-08-05T00:00:00+00:00",
        "seller": "rangefinder_store",
        "country": "US",
        "city": "Miami",
        "source_marketplace": "EBAY_US",
        "source_item_id": "v1|1001|0",
        "legacy_item_id": "1001",
        "buying_options": ["FIXED_PRICE"],
        "evidence_role": "asking",
        "price_role": "asking_only",
    },
)

EBAY_M10_CASE_RECORD = _record(
    902,
    {
        "source": "eBay",
        "source_url": "https://www.ebay.com/itm/1004",
        "title_raw": "Leica M10 Half Case Protector",
        "price_raw": "USD 99",
        "currency": "USD",
        "condition_raw": "New",
        "brand": "Leica",
        "mount": "M",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "case",
        "sold_quality": "asking",
        "last_seen": "2026-08-05T00:00:00+00:00",
        "seller": "accessoryonly",
        "country": "US",
        "city": "Austin",
        "source_marketplace": "EBAY_US",
        "source_item_id": "v1|1004|0",
        "legacy_item_id": "1004",
        "buying_options": ["FIXED_PRICE"],
        "evidence_role": "asking",
        "price_role": "asking_only",
    },
)

EBAY_M10_BODY = build_search_index([EBAY_M10_BODY_RECORD])[0]
EBAY_M10_CASE = build_search_index([EBAY_M10_CASE_RECORD])[0]

LOCAL_M10_BODY = _record(
    903,
    {
        "source": "Local dealer",
        "source_url": "https://example.invalid/local-m10",
        "title_raw": "Leica M10 Black Body",
        "price_raw": "4,800,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Body",
        "label": "M Body",
        "model_raw": "M10",
        "model_canonical": "M10",
        "variant": ["Black"],
        "focal_length": None,
        "sold_quality": "asking",
    },
)

SUMMARON_L_35 = _record(
    5,
    {
        "source": "L dealer",
        "source_url": "https://example.invalid/summaron",
        "title_raw": "L 35mm Summaron f2.8",
        "price_raw": "900,000원",
        "currency": "KRW",
        "condition_raw": "92%",
        "brand": "Leica",
        "mount": "L",
        "category": "Lens",
        "label": "L Lens",
        "model_raw": "Summaron",
        "model_canonical": "Summaron",
        "variant": [],
        "focal_length": "35",
        "sold_quality": "asking",
    },
)

L_BODY_WEAK_LOW_PRICE = _record(
    6,
    {
        "source": "Cheap dealer",
        "source_url": "https://example.invalid/l-body",
        "title_raw": "Leica IF Red Scale + 50mm F2.8",
        "price_raw": "100,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "L",
        "category": "Body",
        "label": "L Body",
        "model_raw": "If",
        "model_canonical": "If",
        "variant": [],
        "focal_length": None,
        "sold_quality": "asking",
    },
)


M6_BODY = _record(
    40,
    {
        "source": "Body dealer",
        "source_url": "https://example.invalid/m6-body",
        "title_raw": "Leica M6 TTL 0.72 Body",
        "price_raw": "4,800,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Body",
        "label": "M Body",
        "model_raw": "M6",
        "model_canonical": "M6",
        "variant": [],
        "focal_length": None,
        "sold_quality": "asking",
    },
)


M6_CASE_ACCESSORY = _record(
    41,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/m6-case",
        "title_raw": "Leica M6 Leather Case",
        "price_raw": "250,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "case",
        "sold_quality": "asking",
    },
)


Q3_BODY = _record(
    42,
    {
        "source": "Body dealer",
        "source_url": "https://example.invalid/q3-body",
        "title_raw": "Leica Q3 Digital Camera",
        "price_raw": "7,900,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "Q",
        "system": "Q",
        "category": "Body",
        "label": "Q Body",
        "model_raw": "Q3",
        "model_canonical": "Q3",
        "variant": [],
        "focal_length": None,
        "sold_quality": "asking",
    },
)


Q3_CASE_ACCESSORY = _record(
    43,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/q3-case",
        "title_raw": "Leica Q3 Half Case",
        "price_raw": "300,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "Q",
        "system": "Q",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "case",
        "sold_quality": "asking",
    },
)


R8_BODY = _record(
    44,
    {
        "source": "Body dealer",
        "source_url": "https://example.invalid/r8-body",
        "title_raw": "Leica R8 Body Black",
        "price_raw": "1,200,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "R",
        "category": "Body",
        "label": "R Body",
        "model_raw": "R8",
        "model_canonical": "R8",
        "variant": [],
        "focal_length": None,
        "sold_quality": "asking",
    },
)


BARNACK_IIIF_BODY = _record(
    45,
    {
        "source": "Body dealer",
        "source_url": "https://example.invalid/iiif-body",
        "title_raw": "Leica Barnack IIIF Silver",
        "price_raw": "1,500,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "L",
        "category": "Body",
        "label": "L Body",
        "model_raw": "IIIf",
        "model_canonical": "IIIf",
        "variant": [],
        "focal_length": None,
        "sold_quality": "asking",
    },
)


HOOD_ACCESSORY = _record(
    7,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/hood",
        "title_raw": "Leica 12538 Hood Black",
        "price_raw": "200,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "hood",
        "sold_quality": "asking",
    },
)

HOOD_CODE_ACCESSORY = _record(
    8,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/12586",
        "title_raw": "LEICA 12586 50mm F1.4 Hood",
        "price_raw": "250,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "hood",
        "sold_quality": "asking",
    },
)

ZEISS_HOOD_BUNDLE = _record(
    9,
    {
        "source": "Lens dealer",
        "source_url": "https://example.invalid/zeiss-hood-bundle",
        "title_raw": "Zeiss 21mm F2.8 ZM + Hood - Silver",
        "price_raw": "900,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Zeiss",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Biogon",
        "model_canonical": "Biogon ZM",
        "variant": ["ZM"],
        "focal_length": "21",
        "sold_quality": "asking",
    },
)

FILTER_ND_ACCESSORY = _record(
    10,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/nd-filter",
        "title_raw": "B+W ND 1000 E46 Black",
        "price_raw": "180,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "B+W",
        "mount": "Unknown",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "filter",
        "sold_quality": "asking",
    },
)

FILTER_E39_ACCESSORY = _record(
    11,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/e39-filter",
        "title_raw": "Leica UVa E39 & Skylight E39",
        "price_raw": "120,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "Unknown",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "filter",
        "sold_quality": "asking",
    },
)

E39_HOOD_ACCESSORY = _record(
    12,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/e39-hood",
        "title_raw": "Leica E39 Lens Hood",
        "price_raw": "160,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "hood",
        "sold_quality": "asking",
    },
)

SUMMILUX_FILTER_BUNDLE = _record(
    13,
    {
        "source": "Lens dealer",
        "source_url": "https://example.invalid/summilux-filter-bundle",
        "title_raw": "Leica Summilux-M 35mm ASPH with UVa Filter",
        "price_raw": "5,900,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Summilux",
        "model_canonical": "Summilux-M",
        "variant": ["ASPH"],
        "focal_length": "35",
        "sold_quality": "asking",
    },
)


FINDER_ACCESSORY = _record(
    14,
    {
        "source": "Accessory dealer",
        "source_url": "https://example.invalid/finder",
        "title_raw": "Leica 28mm Brightline Finder Black",
        "price_raw": "420,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "Unknown",
        "category": "Accessory",
        "label": "Accessory",
        "model_raw": None,
        "model_canonical": None,
        "variant": [],
        "focal_length": None,
        "accessory_type": "finder",
        "sold_quality": "asking",
    },
)


TRI_ELMAR_FINDER_BUNDLE = _record(
    15,
    {
        "source": "Lens dealer",
        "source_url": "https://example.invalid/tri-elmar-finder-bundle",
        "title_raw": "Leica M 16-18-21mm F4 Tri-Elmar + Finder set",
        "price_raw": "6,300,000원",
        "currency": "KRW",
        "condition_raw": "Used",
        "brand": "Leica",
        "mount": "M",
        "category": "Lens",
        "label": "M Lens",
        "model_raw": "Tri-Elmar",
        "model_canonical": "Tri-Elmar-M",
        "variant": [],
        "focal_length": "16-18-21",
        "sold_quality": "asking",
    },
)


def test_pagination_fields_and_next_offset() -> None:
    response = search_records("35lux aa", [SUMMILUX_HIGH, SUMMILUX_LOW, SUMMICRON_50], limit=1)
    assert response["pagination"]["limit"] == 1
    assert response["pagination"]["offset"] == 0
    assert response["pagination"]["has_more"] is True
    assert response["pagination"]["next_offset"] == 1
    assert response["result_count"] == 1


def test_ebay_active_results_can_merge_into_search_results_without_breaking_response() -> None:
    diagnostics = {"ebay": {"enabled": True, "status": "ok", "accepted_count": 1, "returned_count": 1}}
    with patch("search_service._load_external_active_records", return_value=([EBAY_M10_BODY], diagnostics)):
        response = search_records("Leica M10", [], limit=10, min_score=1, include_live=True)

    assert any(result["source"] == "eBay" for result in response["results"])
    ebay_result = next(result for result in response["results"] if result["source"] == "eBay")
    assert ebay_result["seller"] == "rangefinder_store"
    assert ebay_result["final_output"]["sold_quality"] == "asking"
    assert response["live_source_diagnostics"]["ebay"]["accepted_count"] == 1
    assert response["live_external_record_count"] == 1


def test_ebay_accessory_false_positive_does_not_outrank_clean_body_match() -> None:
    diagnostics = {"ebay": {"enabled": True, "status": "ok", "accepted_count": 1, "returned_count": 1}}
    with patch("search_service._load_external_active_records", return_value=([EBAY_M10_CASE], diagnostics)):
        response = search_records("Leica M10", [LOCAL_M10_BODY], limit=10, min_score=1, include_live=True)

    assert response["results"][0]["source"] == "Local dealer"
    assert response["results"][0]["final_output"]["category"] == "Body"
    ebay_rows = [result for result in response["results"] if result["source"] == "eBay"]
    assert all(result["final_output"]["category"] != "Accessory" or result["match_quality"] != "strong" for result in ebay_rows)


def test_external_source_error_does_not_break_existing_search_results() -> None:
    diagnostics = {"ebay": {"enabled": True, "status": "timeout", "accepted_count": 0, "returned_count": 0}}
    with patch("search_service._load_external_active_records", return_value=([], diagnostics)):
        response = search_records("35lux aa", [SUMMILUX_HIGH], limit=1, include_live=True)

    assert response["result_count"] == 1
    assert response["results"][0]["source_url"] == "https://example.invalid/high"
    assert response["live_source_diagnostics"]["ebay"]["status"] == "timeout"


def test_main_search_does_not_call_ebay_or_mix_it_in() -> None:
    """본 검색은 eBay를 부르지 않음 (eBay 약관: 다른 매물과 섞지 말 것, 검색 속도)."""
    with patch("search_service._load_external_active_records") as live:
        response = search_records("Leica M10", [LOCAL_M10_BODY], limit=10, min_score=1)
    live.assert_not_called()
    assert all(result["source"] != "eBay" for result in response["results"])


def test_offset_pagination_returns_second_page() -> None:
    response = search_records("35lux aa", [SUMMILUX_HIGH, SUMMILUX_LOW], limit=1, offset=1)
    assert response["pagination"]["offset"] == 1
    assert response["result_count"] == 1
    assert response["pagination"]["has_more"] is False


def test_sold_quality_category_brand_filters() -> None:
    response = search_records(
        "35lux aa",
        [SUMMILUX_HIGH, SUMMILUX_LOW, MP3_SILVER],
        filters={"sold_quality": "asking", "category": "Lens", "brand": "Leica"},
    )
    assert response["result_count"] == 1
    assert response["results"][0]["source_url"] == "https://example.invalid/high"


def test_relevance_default_sort_is_preserved() -> None:
    response = search_records("35lux aa", [SUMMICRON_50, SUMMILUX_HIGH], limit=2)
    assert response["applied_sort"] == "relevance"
    assert response["results"][0]["final_output"]["model_canonical"] == "Summilux-M"
    assert response["results"][0]["match_quality"] == "strong"


def test_price_sort_ascending() -> None:
    response = search_records("35lux aa", [SUMMILUX_HIGH, SUMMILUX_LOW], limit=2, sort="price_asc")
    assert response["applied_sort"] == "price_asc"
    assert response["results"][0]["price"] == "6,100,000원"


def test_default_min_score_filters_mount_only_weak_matches() -> None:
    response = search_records(
        "ltm summaron 35",
        [L_BODY_WEAK_LOW_PRICE],
        filters={"brand": "Leica", "mount": "L"},
    )
    assert response["total_ranked"] == 0
    assert response["result_count"] == 0
    assert response["applied_quality_filter"]["min_score"] == 25.0


def test_price_sort_keeps_strong_match_above_cheap_weak_match() -> None:
    response = search_records(
        "ltm summaron 35",
        [L_BODY_WEAK_LOW_PRICE, SUMMARON_L_35],
        sort="price_asc",
        min_score=1,
    )
    assert response["results"][0]["final_output"]["model_canonical"] == "Summaron"
    assert response["results"][0]["match_quality"] == "strong"
    assert response["results"][1]["match_quality"] == "weak"


def test_quality_summary_keeps_weak_as_broader_matches_after_strong() -> None:
    response = search_records(
        "ltm summaron 35",
        [L_BODY_WEAK_LOW_PRICE, SUMMARON_L_35],
        min_score=1,
    )
    summary = response["result_quality_summary"]

    assert summary["strong_result_count"] == 1
    assert summary["weak_result_count"] == 1
    assert summary["fallback_applied"] is False
    assert summary["fallback_reason"] == "strong_results_first_broader_matches_available"
    assert "Broader matches" in summary["display_message"]


def test_quality_summary_marks_fallback_when_no_strong_results() -> None:
    response = search_records(
        "ltm summaron 35",
        [L_BODY_WEAK_LOW_PRICE],
        min_score=1,
    )
    summary = response["result_quality_summary"]

    assert summary["strong_result_count"] == 0
    assert summary["weak_result_count"] == 1
    assert summary["fallback_applied"] is True
    assert summary["fallback_reason"] == "no_strong_results_weak_matches_included"


def test_strong_only_filters_medium_and_weak_matches() -> None:
    response = search_records(
        "ltm summaron 35",
        [L_BODY_WEAK_LOW_PRICE, SUMMARON_L_35],
        strong_only=True,
        min_score=1,
    )
    assert response["result_count"] == 1
    assert response["results"][0]["match_quality"] == "strong"
    assert response["applied_quality_filter"]["strong_only"] is True
    assert response["result_quality_summary"]["fallback_applied"] is False
    assert response["result_quality_summary"]["fallback_reason"] == "strong_only_enabled"


def test_debug_hidden_by_default() -> None:
    response = search_records("mp3 silver", [MP3_SILVER], limit=1)
    assert "debug" not in response["results"][0]


def test_debug_visible_when_requested() -> None:
    response = search_records("mp3 silver", [MP3_SILVER], limit=1, include_debug=True)
    assert response["results"][0]["debug"]["classifier_output"]["brand"] == "Unknown"
    assert response["results"][0]["debug"]["audit_trail"][0]["changed_fields"]["mount"]["after"] == "M"


def test_empty_result_response() -> None:
    response = search_records("35lux aa", [], limit=5)
    assert response["total_ranked"] == 0
    assert response["result_count"] == 0
    assert response["pagination"]["has_more"] is False
    assert "no_results" in response["warnings"]
    assert response["result_quality_summary"]["fallback_applied"] is False
    assert response["result_quality_summary"]["fallback_reason"] == "no_results"


def test_out_of_range_offset_warning() -> None:
    response = search_records("35lux aa", [SUMMILUX_HIGH], limit=5, offset=99)
    assert response["result_count"] == 0
    assert "offset_out_of_range" in response["warnings"]


def test_load_and_search_uses_compact_index_cache_without_changing_results() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        resolved_path = tmp_path / "resolved.json"
        output_path = tmp_path / "search_index.json"
        resolved_path.write_text(json.dumps([SUMMILUX_HIGH], ensure_ascii=False), encoding="utf-8")
        write_search_index(resolved_path, output_path)

        clear_search_index_cache(output_path)
        cached = load_and_search("35lux aa", path=output_path, limit=1)
        uncached = load_and_search("35lux aa", path=output_path, limit=1, use_cache=False)

        assert cached["result_count"] == uncached["result_count"] == 1
        assert cached["results"][0]["final_output"] == uncached["results"][0]["final_output"]
        assert cached["results"][0]["match_quality"] == "strong"


def test_candidate_narrowing_reduces_scored_records_without_changing_top_result() -> None:
    distractors = [
        _record(
            1000 + index,
            {
                "source": "Distractor dealer",
                "source_url": f"https://example.invalid/distractor-{index}",
                "title_raw": f"Leica M body listing {index}",
                "price_raw": "1,000,000원",
                "currency": "KRW",
                "condition_raw": "Used",
                "brand": "Leica",
                "mount": "M",
                "category": "Body",
                "label": "M Body",
                "model_raw": "M",
                "model_canonical": "M Body",
                "variant": [],
                "focal_length": None,
                "sold_quality": "asking",
            },
        )
        for index in range(1500)
    ]
    records = [SUMMARON_L_35, L_BODY_WEAK_LOW_PRICE] + distractors

    narrowed = search_records("ltm summaron 35", records, limit=2, min_score=1)
    full = search_records("ltm summaron 35", records, limit=2, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert narrowed["results"][0]["match_quality"] == "strong"


def test_candidate_narrowing_uses_precomputed_search_fields_when_available() -> None:
    distractors = [
        _record(
            2000 + index,
            {
                "source": "Distractor dealer",
                "source_url": f"https://example.invalid/precomputed-distractor-{index}",
                "title_raw": f"Leica M body listing {index}",
                "price_raw": "1,000,000원",
                "currency": "KRW",
                "condition_raw": "Used",
                "brand": "Leica",
                "mount": "M",
                "category": "Body",
                "label": "M Body",
                "model_raw": "M",
                "model_canonical": "M Body",
                "variant": [],
                "focal_length": None,
                "sold_quality": "asking",
            },
        )
        for index in range(1500)
    ]
    records = build_search_index([SUMMARON_L_35, L_BODY_WEAK_LOW_PRICE] + distractors)

    response = search_records("ltm summaron 35", records, limit=2, min_score=1)

    assert response["candidate_narrowing"]["applied"] is True
    assert response["candidate_narrowing"]["precomputed_field_record_count"] == len(records)
    assert response["candidate_narrowing"]["scored_record_count"] < len(records)
    assert response["results"][0]["title"] == "L 35mm Summaron f2.8"
    assert response["results"][0]["match_quality"] == "strong"


def _accessory_narrowing_distractors(count: int = 1500) -> list[dict]:
    return [
        _record(
            3000 + index,
            {
                "source": "Distractor dealer",
                "source_url": f"https://example.invalid/accessory-distractor-{index}",
                "title_raw": f"Leica M lens listing {index}",
                "price_raw": "1,000,000원",
                "currency": "KRW",
                "condition_raw": "Used",
                "brand": "Leica",
                "mount": "M",
                "category": "Lens",
                "label": "M Lens",
                "model_raw": "Elmarit",
                "model_canonical": "Elmarit-M",
                "variant": [],
                "focal_length": "50",
                "sold_quality": "asking",
            },
        )
        for index in range(count)
    ]


def test_accessory_intent_candidate_narrowing_reduces_scored_records_without_changing_top() -> None:
    records = [HOOD_ACCESSORY, HOOD_CODE_ACCESSORY] + _accessory_narrowing_distractors()

    narrowed = search_records("leica hood", records, limit=2, min_score=1)
    full = search_records("leica hood", records, limit=2, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["accessory_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert narrowed["results"][0]["final_output"]["category"] == "Accessory"


def test_accessory_code_candidate_narrowing_keeps_code_match_top() -> None:
    records = [HOOD_ACCESSORY, HOOD_CODE_ACCESSORY] + _accessory_narrowing_distractors()

    response = search_records("12586 hood", records, limit=2, min_score=1)

    assert response["candidate_narrowing"]["applied"] is True
    assert response["candidate_narrowing"]["accessory_intent_applied"] is True
    assert response["candidate_narrowing"]["accessory_code_applied"] is True
    assert response["candidate_narrowing"]["scored_record_count"] < response["candidate_narrowing"]["input_record_count"]
    assert response["results"][0]["title"] == "LEICA 12586 50mm F1.4 Hood"
    assert response["results"][0]["final_output"]["category"] == "Accessory"


def test_accessory_intent_candidate_narrowing_keeps_bundle_lens_visible() -> None:
    records = [HOOD_ACCESSORY, ZEISS_HOOD_BUNDLE] + _accessory_narrowing_distractors()

    narrowed = search_records("zeiss 21mm f2.8 zm hood", records, limit=5, min_score=1)
    full = search_records("zeiss 21mm f2.8 zm hood", records, limit=5, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["accessory_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert narrowed["results"][0]["final_output"]["category"] == "Lens"
    assert any(result["title"] == "Leica 12538 Hood Black" for result in narrowed["results"])


def test_filter_intent_candidate_narrowing_uses_filter_detail_without_changing_top() -> None:
    records = build_search_index([FILTER_ND_ACCESSORY, FILTER_E39_ACCESSORY] + _accessory_narrowing_distractors())

    narrowed = search_records("nd filter", records, limit=2, min_score=1)
    full = search_records("nd filter", records, limit=2, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["filter_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["filter_detail_applied"] is True
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert narrowed["results"][0]["final_output"]["accessory_type"] == "filter"


def test_filter_thread_candidate_narrowing_keeps_related_accessory_visible() -> None:
    records = build_search_index(
        [FILTER_E39_ACCESSORY, E39_HOOD_ACCESSORY] + _accessory_narrowing_distractors()
    )

    response = search_records("e39 filter", records, limit=5, min_score=1)

    assert response["candidate_narrowing"]["applied"] is True
    assert response["candidate_narrowing"]["filter_detail_applied"] is True
    assert response["results"][0]["title"] == "Leica UVa E39 & Skylight E39"
    assert response["results"][0]["final_output"]["accessory_type"] == "filter"
    assert any(result["title"] == "Leica E39 Lens Hood" for result in response["results"])


def test_filter_intent_candidate_narrowing_keeps_lens_bundle_visible() -> None:
    records = build_search_index(
        [FILTER_E39_ACCESSORY, SUMMILUX_FILTER_BUNDLE] + _accessory_narrowing_distractors()
    )

    narrowed = search_records("summilux uva filter", records, limit=5, min_score=1)
    full = search_records("summilux uva filter", records, limit=5, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["filter_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["filter_detail_applied"] is False
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert any(result["final_output"]["category"] == "Lens" for result in narrowed["results"])


def test_finder_intent_candidate_narrowing_keeps_lens_bundle_visible() -> None:
    records = build_search_index(
        [FINDER_ACCESSORY, TRI_ELMAR_FINDER_BUNDLE] + _accessory_narrowing_distractors()
    )

    narrowed = search_records("tri-elmar finder set", records, limit=5, min_score=1)
    full = search_records("tri-elmar finder set", records, limit=5, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["accessory_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["finder_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["finder_detail_applied"] is False
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert any(result["final_output"]["category"] == "Lens" for result in narrowed["results"])
    assert any(result["final_output"]["category"] == "Accessory" for result in narrowed["results"])


def _finder_narrowing_distractors(count: int = 300) -> list[dict]:
    return [
        _record(
            4000 + index,
            {
                "source": "Finder distractor dealer",
                "source_url": f"https://example.invalid/finder-distractor-{index}",
                "title_raw": f"Leica Finder Accessory {index}",
                "price_raw": "300,000원",
                "currency": "KRW",
                "condition_raw": "Used",
                "brand": "Leica",
                "mount": "Unknown",
                "category": "Accessory",
                "label": "Accessory",
                "model_raw": None,
                "model_canonical": None,
                "variant": [],
                "focal_length": None,
                "accessory_type": "finder",
                "sold_quality": "asking",
            },
        )
        for index in range(count)
    ]


def test_finder_intent_candidate_narrowing_uses_finder_specific_cap() -> None:
    records = build_search_index(
        [FINDER_ACCESSORY, TRI_ELMAR_FINDER_BUNDLE]
        + _finder_narrowing_distractors()
        + _accessory_narrowing_distractors()
    )

    narrowed = search_records("finder", records, limit=5, min_score=1)
    full = search_records("finder", records, limit=5, min_score=1, use_candidate_narrowing=False)

    assert narrowed["candidate_narrowing"]["applied"] is True
    assert narrowed["candidate_narrowing"]["finder_intent_applied"] is True
    assert narrowed["candidate_narrowing"]["finder_detail_applied"] is False
    assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
    assert narrowed["candidate_narrowing"]["scored_record_count"] < full["candidate_narrowing"]["scored_record_count"]
    assert narrowed["results"][0]["title"] == full["results"][0]["title"]
    assert narrowed["results"][0]["final_output"]["accessory_type"] == "finder"


def test_finder_detail_candidate_narrowing_reduces_pool_more_than_generic_finder() -> None:
    records = build_search_index(
        [FINDER_ACCESSORY, TRI_ELMAR_FINDER_BUNDLE]
        + _finder_narrowing_distractors()
        + _accessory_narrowing_distractors()
    )

    generic = search_records("finder", records, limit=5, min_score=1)
    detail = search_records("28mm finder", records, limit=5, min_score=1)
    detail_full = search_records("28mm finder", records, limit=5, min_score=1, use_candidate_narrowing=False)

    assert detail["candidate_narrowing"]["applied"] is True
    assert detail["candidate_narrowing"]["finder_intent_applied"] is True
    assert detail["candidate_narrowing"]["finder_detail_applied"] is True
    assert detail["candidate_narrowing"]["scored_record_count"] < generic["candidate_narrowing"]["scored_record_count"]
    assert detail["results"][0]["title"] == detail_full["results"][0]["title"]
    assert detail["results"][0]["final_output"]["accessory_type"] == "finder"


def _body_narrowing_distractors(count: int = 1500) -> list[dict]:
    return [
        _record(
            5000 + index,
            {
                "source": "Distractor dealer",
                "source_url": f"https://example.invalid/body-distractor-{index}",
                "title_raw": f"Leica M 50mm lens listing {index}",
                "price_raw": "1,000,000원",
                "currency": "KRW",
                "condition_raw": "Used",
                "brand": "Leica",
                "mount": "M",
                "category": "Lens",
                "label": "M Lens",
                "model_raw": "Summicron",
                "model_canonical": "Summicron-M",
                "variant": [],
                "focal_length": "50",
                "sold_quality": "asking",
            },
        )
        for index in range(count)
    ]


def test_body_intent_candidate_narrowing_reduces_scored_records_without_changing_top() -> None:
    records = build_search_index(
        [M6_BODY, Q3_BODY, R8_BODY, BARNACK_IIIF_BODY, M6_CASE_ACCESSORY, Q3_CASE_ACCESSORY]
        + _body_narrowing_distractors()
    )

    for query, expected_model in [
        ("m6", "M6"),
        ("q3", "Q3"),
        ("r8", "R8"),
        ("barnack", "IIIf"),
        ("iiif", "IIIf"),
    ]:
        narrowed = search_records(query, records, limit=5, min_score=1)
        full = search_records(query, records, limit=5, min_score=1, use_candidate_narrowing=False)

        assert narrowed["candidate_narrowing"]["applied"] is True
        assert narrowed["candidate_narrowing"]["body_intent_applied"] is True
        assert narrowed["candidate_narrowing"]["body_family_applied"] is True
        assert narrowed["candidate_narrowing"]["scored_record_count"] < narrowed["candidate_narrowing"]["input_record_count"]
        assert narrowed["results"][0]["title"] == full["results"][0]["title"]
        assert narrowed["results"][0]["final_output"]["category"] == "Body"
        assert narrowed["results"][0]["final_output"]["model_canonical"] == expected_model
        assert narrowed["results"][0]["match_quality"] == "strong"


def test_body_intent_candidate_narrowing_keeps_accessory_and_lens_visible() -> None:
    records = build_search_index([M6_BODY, M6_CASE_ACCESSORY] + _body_narrowing_distractors())

    response = search_records("m6", records, limit=10, min_score=1)

    assert response["candidate_narrowing"]["applied"] is True
    assert response["candidate_narrowing"]["body_intent_applied"] is True
    assert response["results"][0]["final_output"]["category"] == "Body"
    assert any(result["final_output"]["category"] == "Accessory" for result in response["results"])
    assert any(result["final_output"]["category"] == "Lens" for result in response["results"])


if __name__ == "__main__":
    test_pagination_fields_and_next_offset()
    test_ebay_active_results_can_merge_into_search_results_without_breaking_response()
    test_ebay_accessory_false_positive_does_not_outrank_clean_body_match()
    test_external_source_error_does_not_break_existing_search_results()
    test_offset_pagination_returns_second_page()
    test_sold_quality_category_brand_filters()
    test_relevance_default_sort_is_preserved()
    test_price_sort_ascending()
    test_default_min_score_filters_mount_only_weak_matches()
    test_price_sort_keeps_strong_match_above_cheap_weak_match()
    test_quality_summary_keeps_weak_as_broader_matches_after_strong()
    test_quality_summary_marks_fallback_when_no_strong_results()
    test_strong_only_filters_medium_and_weak_matches()
    test_debug_hidden_by_default()
    test_debug_visible_when_requested()
    test_empty_result_response()
    test_out_of_range_offset_warning()
    test_load_and_search_uses_compact_index_cache_without_changing_results()
    test_candidate_narrowing_reduces_scored_records_without_changing_top_result()
    test_candidate_narrowing_uses_precomputed_search_fields_when_available()
    test_accessory_intent_candidate_narrowing_reduces_scored_records_without_changing_top()
    test_accessory_code_candidate_narrowing_keeps_code_match_top()
    test_accessory_intent_candidate_narrowing_keeps_bundle_lens_visible()
    test_filter_intent_candidate_narrowing_uses_filter_detail_without_changing_top()
    test_filter_thread_candidate_narrowing_keeps_related_accessory_visible()
    test_filter_intent_candidate_narrowing_keeps_lens_bundle_visible()
    test_finder_intent_candidate_narrowing_keeps_lens_bundle_visible()
    test_finder_intent_candidate_narrowing_uses_finder_specific_cap()
    test_finder_detail_candidate_narrowing_reduces_pool_more_than_generic_finder()
    test_body_intent_candidate_narrowing_reduces_scored_records_without_changing_top()
    test_body_intent_candidate_narrowing_keeps_accessory_and_lens_visible()
    print("test_search_service: ok")


def test_body_candidate_cap_keeps_all_active_listings_from_late_sources() -> None:
    """판매 중 후보가 바디 후보 한도(260)보다 많아도 목록 끝(늦게 붙은 매장)의 판매 중 매물이 빠지지 않음 (2026-11-30, 'leica m3')"""
    from search_service import narrow_candidate_records, parse_query, BODY_CANDIDATE_MAX_RECORDS

    def body(index: int, sold: str, source: str) -> dict:
        return _record(
            5000 + index,
            {
                "source": source,
                "source_url": f"https://example.invalid/{source}-{index}",
                "title_raw": f"Leica M3 body {index}",
                "price_raw": "$2,000",
                "currency": "USD",
                "brand": "Leica",
                "mount": "M",
                "category": "Body",
                "label": "M Body",
                "model_raw": "M3",
                "model_canonical": "M3",
                "variant": [],
                "focal_length": None,
                "sold_quality": sold,
            },
        )

    sold = [body(i, "sold_confirmed", "old-sold") for i in range(200)]
    early = [body(1000 + i, "asking", "early") for i in range(BODY_CANDIDATE_MAX_RECORDS)]
    late = [body(2000 + i, "asking", "late") for i in range(30)]
    filler = [_record(9000 + i, {"source": "x", "source_url": f"https://example.invalid/x-{i}", "title_raw": f"Leica R lens {i}",
                                 "brand": "Leica", "mount": "R", "category": "Lens", "sold_quality": "asking"}) for i in range(1000)]
    records = sold + early + late + filler

    selected, stats = narrow_candidate_records(parse_query("leica m3"), records)

    assert stats["applied"] is True
    chosen = {id(r) for r in selected}
    assert all(id(r) in chosen for r in late)
    assert all(id(r) in chosen for r in early)
