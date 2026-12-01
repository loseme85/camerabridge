"""
search_service.py
=================
Endpoint-friendly search service layer.

Responsibilities:
  - Apply pagination, filters, and sort to query_resolver results.
  - Return API/UI-ready response shape through search_response formatting.

Non-responsibilities:
  - Do not classify listings.
  - Do not parse aliases directly.
  - Do not apply or infer trusted metadata overrides.
  - Do not import classifier_v2.py.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from query_parser import parse_query
from query_resolver import DEFAULT_MIN_SCORE, DEFAULT_RESOLVED_PATH, load_resolved_records, rank_listings
from search_response import format_search_response, summarize_result_quality
from search_index import DEFAULT_SEARCH_INDEX_PATH, load_search_index


SEARCH_SERVICE_SCHEMA_VERSION = "search_service.v1"
DEFAULT_LIMIT = 20
MAX_LIMIT = 100
CANDIDATE_MIN_BROAD_RECORDS = 120
CANDIDATE_MAX_RECORDS = 900
ACCESSORY_CANDIDATE_MAX_RECORDS = 260
ACCESSORY_CANDIDATE_BROAD_RECORDS = 120
FILTER_DETAIL_CANDIDATE_MAX_RECORDS = 140
FILTER_DETAIL_CANDIDATE_BROAD_RECORDS = 40
FINDER_CANDIDATE_MAX_RECORDS = 120
FINDER_CANDIDATE_BROAD_RECORDS = 60
FINDER_DETAIL_CANDIDATE_MAX_RECORDS = 90
FINDER_DETAIL_CANDIDATE_BROAD_RECORDS = 35
BODY_CANDIDATE_MAX_RECORDS = 260
BODY_CANDIDATE_BROAD_RECORDS = 80
EXTERNAL_ACTIVE_LIMIT_BUFFER = 20
MAX_EXTERNAL_ACTIVE_LIMIT = 60
SUPPORTED_SORTS = {
    "relevance",
    "price_asc",
    "price_desc",
    "title",
    "source",
    "condition",
    "newest",
}

QUALITY_RANKS = {
    "none": 0,
    "weak": 1,
    "medium": 2,
    "strong": 3,
}


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _normalize_search_text(value: Any) -> str:
    text = str(value or "").lower()
    text = text.replace("㎜", "mm").replace("ｍｍ", "mm")
    text = re.sub(r"[^a-z0-9가-힣]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def parse_price_number(value: Any) -> Optional[float]:
    """Parse a raw listing price into a same-currency numeric value."""
    text = str(value or "")
    if not text or any(keyword in text for keyword in ["문의", "ASK", "Ask", "상담"]):
        return None
    digits = re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))
    if not digits:
        return None
    try:
        return float("".join(digits[:1]))
    except ValueError:
        return None


def _filter_values_match(actual: Any, expected: Any) -> bool:
    expected_values = {_normalize_text(item) for item in _as_list(expected)}
    if not expected_values:
        return True
    actual_values = {_normalize_text(item) for item in _as_list(actual)}
    return bool(actual_values & expected_values)


def _sold_quality_matches(actual: Any, expected: Any) -> bool:
    expected_values = {_normalize_text(item) for item in _as_list(expected)}
    actual_norm = _normalize_text(actual or "unknown")
    if not expected_values:
        return True

    for expected_norm in expected_values:
        if expected_norm == "sold" and actual_norm.startswith("sold"):
            return True
        if expected_norm == "unknown" and actual_norm in {"", "unknown", "none"}:
            return True
        if actual_norm == expected_norm:
            return True
    return False


def _listing_system(result: dict[str, Any], source_record: Optional[dict[str, Any]]) -> Any:
    final = result.get("final_output") or {}
    if final.get("system"):
        return final.get("system")
    if isinstance(source_record, dict):
        raw = source_record.get("raw_item") or {}
        return raw.get("system")
    return None


def _filter_values_include(actual: Any, expected: str) -> bool:
    expected_norm = _normalize_text(expected)
    if not expected_norm:
        return True
    return any(_normalize_text(item) == expected_norm for item in _as_list(actual))


def _should_fetch_external_active_records(filters: Optional[dict[str, Any]] = None) -> bool:
    filters = filters or {}
    if "source" in filters and not _filter_values_include(filters.get("source"), "eBay"):
        return False

    if "sold_quality" in filters:
        sold_filters = {_normalize_text(item) for item in _as_list(filters.get("sold_quality"))}
        if sold_filters and "asking" not in sold_filters and "unknown" not in sold_filters:
            return False

    return True


def _external_active_limit(limit: int, offset: int) -> int:
    requested = max(int(limit or DEFAULT_LIMIT) + int(offset or 0), DEFAULT_LIMIT)
    return min(MAX_EXTERNAL_ACTIVE_LIMIT, requested + EXTERNAL_ACTIVE_LIMIT_BUFFER)


def _load_external_active_records(
    query: str,
    *,
    limit: int,
    offset: int,
    filters: Optional[dict[str, Any]] = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    diagnostics: dict[str, Any] = {
        "ebay": {
            "source": "eBay",
            "enabled": False,
            "status": "disabled",
            "accepted_count": 0,
            "returned_count": 0,
            "rejected_count": 0,
            "duplicate_count": 0,
            "cache": "none",
        }
    }
    if not _should_fetch_external_active_records(filters):
        diagnostics["ebay"]["status"] = "skipped_filters"
        return [], diagnostics

    try:
        from sources.ebay import search_active_listings
    except Exception as exc:  # pragma: no cover - import failure should never crash search
        diagnostics["ebay"]["status"] = "import_error"
        diagnostics["ebay"]["error_code"] = "adapter_import_error"
        diagnostics["ebay"]["message"] = str(exc)
        return [], diagnostics

    ebay_result = search_active_listings(
        query=query,
        limit=_external_active_limit(limit, offset),
    )
    diagnostics["ebay"] = dict(ebay_result.get("diagnostics") or diagnostics["ebay"])
    return list(ebay_result.get("records") or []), diagnostics


EXTERNAL_LIVE_SOURCES = {"ebay"}
EXTERNAL_MAX_PER_BLOCK = 1
EXTERNAL_BLOCK_SIZE = 3


def _is_external_live_result(result: dict[str, Any]) -> bool:
    final = result.get("final_output") or {}
    source = result.get("source") or final.get("source") or ""
    return _normalize_text(source) in EXTERNAL_LIVE_SOURCES


def balance_external_sources(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """국내 매물 우선: 결과 3칸마다 eBay 같은 실시간 외부 매물은 최대 1개.

    순서는 뒤로 미루기만 하고 앞당기지 않는다. 국내 매물이 떨어지면 남은 외부 매물로 채운다.
    """
    local = [index for index, result in enumerate(results) if not _is_external_live_result(result)]
    external = [index for index, result in enumerate(results) if _is_external_live_result(result)]
    if not local or not external:
        return list(results)

    ordered: list[int] = []
    local_pos = external_pos = 0
    block_external = 0
    while local_pos < len(local) or external_pos < len(external):
        if len(ordered) % EXTERNAL_BLOCK_SIZE == 0:
            block_external = 0
        take_external = external_pos < len(external) and (
            local_pos >= len(local)
            or (external[external_pos] < local[local_pos] and block_external < EXTERNAL_MAX_PER_BLOCK)
        )
        if take_external:
            ordered.append(external[external_pos])
            external_pos += 1
            block_external += 1
        else:
            ordered.append(local[local_pos])
            local_pos += 1
    return [results[index] for index in ordered]


def _price_value(final: dict[str, Any]) -> Optional[float]:
    numeric = final.get("parsed_price_numeric")
    if isinstance(numeric, (int, float)):
        return float(numeric)
    return parse_price_number(final.get("price_raw"))


def _source_record_by_index(records: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    output = {}
    for record in records:
        index = record.get("record_index")
        if isinstance(index, int):
            output[index] = record
    return output


def _final_output(record: dict[str, Any]) -> dict[str, Any]:
    final = record.get("final_output")
    return final if isinstance(final, dict) else record


def _search_fields(record: dict[str, Any]) -> dict[str, Any]:
    fields = record.get("search_fields")
    return fields if isinstance(fields, dict) else {}


def _search_field_tokens(record: dict[str, Any], field_name: str) -> set[str]:
    value = _search_fields(record).get(field_name)
    if isinstance(value, list):
        return {_normalize_search_text(item) for item in value if item}
    return set()


def _candidate_search_text(record: dict[str, Any]) -> str:
    search_fields = _search_fields(record)
    searchable_text = search_fields.get("searchable_text")
    if isinstance(searchable_text, str) and searchable_text:
        return searchable_text

    final = _final_output(record)
    raw = record.get("raw_item") if isinstance(record.get("raw_item"), dict) else {}
    parts = [
        final.get("model_canonical"),
        final.get("model_raw"),
        final.get("label"),
        final.get("title_raw"),
        final.get("normalized_name"),
        final.get("normalized_title"),
        raw.get("상품명"),
        raw.get("label"),
        " ".join(str(item) for item in _as_list(final.get("variant"))),
    ]
    return _normalize_search_text(" ".join(str(part) for part in parts if part))


def _contains_word(text: str, value: Any) -> bool:
    return _contains_normalized_word(text, _normalize_search_text(value))


def _contains_normalized_word(text: str, needle: str) -> bool:
    if not needle:
        return False
    if " " not in needle and needle in set(text.split()):
        return True
    return bool(re.search(rf"\b{re.escape(needle)}\b", text))


def _aperture_from_intent(intent: dict[str, Any]) -> str:
    aperture = str(intent.get("aperture") or "")
    if aperture:
        return aperture
    for token in intent.get("tokens", []):
        if token.get("type") in {"aperture", "aperture_hint"}:
            return str(token.get("value") or "")
    return ""


def _candidate_anchor_query(intent: dict[str, Any]) -> dict[str, Any]:
    aperture = _aperture_from_intent(intent)
    return {
        "model_family": _normalize_search_text(intent.get("model_family")),
        "focal_length": str(intent.get("focal_length") or ""),
        "focal_length_norm": _normalize_search_text(intent.get("focal_length")),
        "mount": _normalize_search_text(intent.get("mount")),
        "system": _normalize_search_text(intent.get("system")),
        "body_intent": _normalize_search_text(intent.get("body_intent")),
        "variant": [_normalize_search_text(item) for item in intent.get("variant") or [] if item],
        "generation": _normalize_search_text(intent.get("generation")),
        "filter_size": _normalize_search_text(intent.get("filter_size")),
        "optical_formula": _normalize_search_text(intent.get("optical_formula")),
        "aperture": aperture,
        "aperture_norm": _normalize_search_text(aperture),
        "accessory_intent": _normalize_search_text(intent.get("accessory_intent")),
        "accessory_code": _normalize_search_text(intent.get("accessory_code")),
        "filter_details": _filter_detail_values(intent),
    }


def _filter_detail_values(intent: dict[str, Any]) -> list[str]:
    if _normalize_search_text(intent.get("accessory_intent")) != "filter":
        return []

    values: list[str] = []
    for token in intent.get("tokens", []):
        if token.get("type") not in {"filter_kind", "filter_brand", "filter_color"}:
            continue
        for value in [token.get("value"), token.get("raw")]:
            value_norm = _normalize_search_text(value)
            if value_norm and value_norm not in values:
                values.append(value_norm)
    return values


def _record_has_precomputed_search_fields(record: dict[str, Any]) -> bool:
    fields = _search_fields(record)
    return bool(fields.get("searchable_text"))


def _search_field_value(record: dict[str, Any], field_name: str) -> str:
    value = _search_fields(record).get(field_name)
    return value if isinstance(value, str) else ""


def _contains_precomputed_token(record: dict[str, Any], field_name: str, value: str) -> bool:
    if not value:
        return False
    return value in _search_field_tokens(record, field_name)


def _candidate_focal_match(anchor_query: dict[str, Any], record: dict[str, Any], final: dict[str, Any], text: str) -> bool:
    focal = str(anchor_query.get("focal_length") or "")
    if not focal:
        return False
    focal_norm = str(anchor_query.get("focal_length_norm") or _normalize_search_text(focal))
    if _search_field_value(record, "focal_token") == focal_norm:
        return True
    listing_focal = final.get("focal_length")
    if listing_focal:
        if _normalize_search_text(listing_focal) == focal_norm:
            return True
        if focal in re.findall(r"\d{2,3}", str(listing_focal)):
            return True
    if re.search(rf"\b{re.escape(focal)}\s*(mm|/)\b", text):
        return True

    range_parts = re.findall(r"\d{2,3}", focal)
    if len(range_parts) == 2:
        start, end = range_parts
        range_patterns = (
            rf"\b{re.escape(start)}\s+{re.escape(end)}\b",
            rf"\b{re.escape(start)}\s*(?:-|/)\s*{re.escape(end)}\b",
            rf"\b{re.escape(start)}mm\s*(?:-|/|\s)\s*{re.escape(end)}(?:mm)?\b",
        )
        if any(re.search(pattern, text) for pattern in range_patterns):
            return True

    return False


def _candidate_aperture_match(anchor_query: dict[str, Any], record: dict[str, Any], text: str) -> bool:
    aperture = str(anchor_query.get("aperture") or "")
    if not aperture:
        return False
    if _contains_precomputed_token(record, "aperture_tokens", str(anchor_query.get("aperture_norm") or aperture)):
        return True
    parts = aperture.split(".")
    if len(parts) == 1:
        pattern = rf"\bf\s*{re.escape(parts[0])}\b"
    else:
        pattern = rf"\bf\s*{re.escape(parts[0])}\s+{re.escape(parts[1])}\b"
    return bool(re.search(pattern, text))


def _candidate_accessory_intent_match(anchor_query: dict[str, Any], final: dict[str, Any], text: str) -> bool:
    accessory_intent = str(anchor_query.get("accessory_intent") or "")
    if not accessory_intent:
        return False

    category = _normalize_search_text(final.get("category"))
    accessory_type = _normalize_search_text(final.get("accessory_type"))
    if accessory_intent == "hood":
        has_hood_text = bool(re.search(r"\bhood\b|후드", text))
        if category == "accessory" and (accessory_type == "hood" or has_hood_text):
            return True
        # Keep lens bundles such as "Zeiss 21mm + Hood" eligible, but let the
        # resolver keep them behind standalone accessory records.
        return has_hood_text

    if accessory_intent == "finder":
        has_finder_text = bool(re.search(r"\b(?:finder|viewfinder|brightline|external|visoflex)\b|파인더", text))
        if category == "accessory" and (accessory_type == "finder" or has_finder_text):
            return True
        # Keep lens/body bundles such as "Tri-Elmar + Finder set" eligible,
        # while the resolver keeps them behind standalone finder accessories.
        return has_finder_text

    return category == "accessory" and accessory_type == accessory_intent


def _candidate_accessory_code_match(anchor_query: dict[str, Any], text: str) -> bool:
    code = str(anchor_query.get("accessory_code") or "")
    return bool(code and _contains_normalized_word(text, code))


def _candidate_filter_detail_match(anchor_query: dict[str, Any], record: dict[str, Any], text: str) -> bool:
    details = anchor_query.get("filter_details") or []
    if not details:
        return False

    token_fields = [
        _search_field_tokens(record, "tokens"),
        _search_field_tokens(record, "normalized_title_tokens"),
        _search_field_tokens(record, "model_tokens"),
        _search_field_tokens(record, "variant_tokens"),
    ]
    for detail in details:
        if any(detail in tokens for tokens in token_fields):
            return True
        if _contains_normalized_word(text, detail):
            return True
    return False


def _candidate_body_intent_text_hit(body_intent: str, text: str) -> bool:
    body_norm = _normalize_search_text(body_intent)
    if not body_norm:
        return False
    if body_norm == "m":
        return bool(
            re.search(
                r"\bm(?:2|3|4|5|6|7|8|9|10|11|12|240|246|262)\b|\bmp\b|\bma\b|\bm(?:10|11)[ -]?(?:p|r|d)\b",
                text,
            )
        )
    if body_norm == "barnack":
        return bool(
            re.search(
                r"\bbarnack\b|\bleica\s+i{1,3}[cfg]?\b|\biii[cfg]\b|\biiif\b|\biiig\b|\biiic\b",
                text,
            )
        )
    return _contains_normalized_word(text, body_norm)


def _candidate_body_intent_match(anchor_query: dict[str, Any], final: dict[str, Any], text: str) -> str:
    body_intent = str(anchor_query.get("body_intent") or "")
    if not body_intent:
        return ""

    body_norm = _normalize_search_text(body_intent)
    category = _normalize_search_text(final.get("category"))
    model_values = [
        _normalize_search_text(final.get("model_canonical")),
        _normalize_search_text(final.get("model_raw")),
        _normalize_search_text(final.get("label")),
    ]
    model_hit = body_norm in model_values
    text_hit = _candidate_body_intent_text_hit(body_intent, text)

    if category == "body" and (model_hit or text_hit):
        return "body_exact"
    if text_hit:
        return "body_text_hint"
    return ""


def _candidate_system(record: dict[str, Any], final: dict[str, Any]) -> str:
    raw = record.get("raw_item") if isinstance(record.get("raw_item"), dict) else {}
    return str(final.get("system") or raw.get("system") or "")


def _candidate_anchor_matches(
    intent: dict[str, Any],
    record: dict[str, Any],
    anchor_query: Optional[dict[str, Any]] = None,
) -> set[str]:
    anchor_query = anchor_query or _candidate_anchor_query(intent)
    final = _final_output(record)
    text = _candidate_search_text(record)
    matches: set[str] = set()

    model_family = anchor_query.get("model_family")
    model_text = _search_field_value(record, "model_text")
    if model_family and (
        _contains_normalized_word(model_text, model_family)
        or _contains_normalized_word(text, model_family)
    ):
        matches.add("model_family")

    if _candidate_focal_match(anchor_query, record, final, text):
        matches.add("focal_length")

    body_match = _candidate_body_intent_match(anchor_query, final, text)
    if body_match == "body_exact":
        matches.add("body_intent")
    elif body_match == "body_text_hint":
        matches.add("body_text_hint")

    query_mount = anchor_query.get("mount")
    if query_mount and query_mount == (_search_field_value(record, "mount_token") or _normalize_search_text(final.get("mount"))):
        matches.add("mount")

    query_system = anchor_query.get("system")
    if query_system:
        system_values = {
            _search_field_value(record, "mount_token") or _normalize_search_text(final.get("mount")),
            _search_field_value(record, "system_token") or _normalize_search_text(_candidate_system(record, final)),
        }
        if query_system in system_values:
            matches.add("system")

    listing_variant_tokens = _search_field_tokens(record, "variant_tokens")
    for variant_norm in anchor_query.get("variant") or []:
        listing_variants = listing_variant_tokens or {_normalize_search_text(item) for item in _as_list(final.get("variant"))}
        if variant_norm in listing_variants or _contains_normalized_word(text, variant_norm):
            matches.add("variant")
            break

    if anchor_query.get("generation") and _contains_normalized_word(text, anchor_query["generation"]):
        matches.add("generation")

    if anchor_query.get("filter_size") and _contains_normalized_word(text, anchor_query["filter_size"]):
        matches.add("filter_size")

    if _candidate_filter_detail_match(anchor_query, record, text):
        matches.add("filter_detail")

    if anchor_query.get("optical_formula"):
        formula_norm = anchor_query["optical_formula"]
        if formula_norm in text or "8 element" in text or "8매" in text:
            matches.add("optical_formula")

    if _candidate_aperture_match(anchor_query, record, text):
        matches.add("aperture")

    if _candidate_accessory_intent_match(anchor_query, final, text):
        matches.add("accessory_intent")

    if _candidate_accessory_code_match(anchor_query, text):
        matches.add("accessory_code")

    return matches


def _candidate_anchor_fields(intent: dict[str, Any]) -> set[str]:
    fields = {
        field
        for field in [
            "model_family",
            "body_intent",
            "focal_length",
            "mount",
            "system",
            "generation",
            "filter_size",
            "optical_formula",
            "accessory_intent",
            "accessory_code",
        ]
        if intent.get(field)
    }
    if intent.get("variant"):
        fields.add("variant")
    if intent.get("aperture") or any(token.get("type") in {"aperture", "aperture_hint"} for token in intent.get("tokens", [])):
        fields.add("aperture")
    if _filter_detail_values(intent):
        fields.add("filter_detail")
    return fields


def _accessory_anchor_active(intent: dict[str, Any]) -> bool:
    return bool(intent.get("accessory_intent") or intent.get("accessory_code"))


def _body_anchor_active(intent: dict[str, Any]) -> bool:
    return bool(intent.get("body_intent"))


def _filter_detail_anchor_active(intent: dict[str, Any]) -> bool:
    lens_like_anchor = bool(intent.get("model_family") or intent.get("focal_length") or _aperture_from_intent(intent))
    return (
        _normalize_search_text(intent.get("accessory_intent")) == "filter"
        and bool(intent.get("filter_size") or _filter_detail_values(intent))
        and not lens_like_anchor
    )


def _finder_anchor_active(intent: dict[str, Any]) -> bool:
    return _normalize_search_text(intent.get("accessory_intent")) == "finder"


def _finder_detail_anchor_active(intent: dict[str, Any]) -> bool:
    if not _finder_anchor_active(intent):
        return False
    normalized = _normalize_search_text(intent.get("normalized_query"))
    return bool(
        intent.get("focal_length")
        or re.search(r"\b(?:visoflex|viewfinder|brightline|external)\b", normalized)
    )


_NARROW_CACHE: dict[tuple[int, int, str], tuple[list[dict[str, Any]], dict[str, Any]]] = {}
_NARROW_CACHE_SIZE = 64


def _narrow_cached(query, intent, records, all_records, has_live):
    """같은 색인(같은 records 객체)·같은 검색어면 후보 좁히기 결과를 다시 씀.
    한 요청이 결과용·가격 근거용으로 검색을 두 번 돌리고, 인기 검색어는 여러 번 오므로 (2026-10-30 속도 점검)."""
    if has_live:
        return narrow_candidate_records(intent, all_records)
    key = (id(records), len(records), str(query or "").strip().lower())
    hit = _NARROW_CACHE.get(key)
    if hit is None:
        if len(_NARROW_CACHE) >= _NARROW_CACHE_SIZE:
            _NARROW_CACHE.pop(next(iter(_NARROW_CACHE)))
        hit = narrow_candidate_records(intent, all_records)
        _NARROW_CACHE[key] = hit
    return list(hit[0]), dict(hit[1])


def narrow_candidate_records(
    intent: dict[str, Any],
    records: list[dict[str, Any]],
    max_records: int = CANDIDATE_MAX_RECORDS,
    min_broad_records: int = CANDIDATE_MIN_BROAD_RECORDS,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Reduce expensive resolver scoring to likely candidates.

    The resolver still owns scoring and match quality. This helper only builds a
    cheap candidate pool from already-classified compact fields.
    """
    input_count = len(records)
    anchor_fields = _candidate_anchor_fields(intent)
    accessory_anchor_active = _accessory_anchor_active(intent)
    stats = {
        "applied": False,
        "input_record_count": input_count,
        "scored_record_count": input_count,
        "anchor_fields": sorted(anchor_fields),
        "strong_candidate_count": 0,
        "broad_candidate_count": 0,
        "precomputed_field_record_count": 0,
        "live_external_record_count": 0,
        "accessory_intent_applied": False,
        "accessory_code_applied": False,
        "filter_intent_applied": False,
        "filter_detail_applied": False,
        "finder_intent_applied": False,
        "finder_detail_applied": False,
        "body_intent_applied": False,
        "body_family_applied": False,
    }
    if input_count <= max_records or not anchor_fields:
        return records, stats

    anchor_query = _candidate_anchor_query(intent)
    strong: list[tuple[int, int, int, dict[str, Any]]] = []
    broad: list[tuple[int, int, int, dict[str, Any]]] = []
    precomputed_count = 0
    for position, record in enumerate(records):
        if _record_has_precomputed_search_fields(record):
            precomputed_count += 1
        matches = _candidate_anchor_matches(intent, record, anchor_query=anchor_query)
        match_count = len(matches)
        if match_count:
            # 같은 맞춤 수끼리는 판매 중 매물을 먼저 남김. 예전에는 목록 순서로만 잘라서
            # 나중에 붙은 사이트의 판매 중 매물이 빠지고 팔린 매물이 남았음
            # ('leica m6' 판매 중 217개 빠짐, 2026-11-12).
            sold_rank = 0 if _final_output(record).get("sold_quality") == "asking" else 1
            item = (-match_count, sold_rank, position, record)
            (strong if match_count >= 2 else broad).append(item)

    # 기준이 하나뿐인 검색어('noctilux'·'summilux' 등)는 2개 맞는 후보가 없어 전체(2만 개+)를 점수 매기던 것 →
    # 그 기준이 맞는 후보만 (개수 제한 없이) 점수 매김. 'noctilux' 9초 → 1초 안팎 (2026-11-05 속도 점검)
    single_anchor = len(anchor_fields) == 1 and not strong and bool(broad)
    if not strong and not (accessory_anchor_active and broad) and not single_anchor:
        stats["precomputed_field_record_count"] = precomputed_count
        return records, stats

    strong.sort()
    broad.sort()
    filter_detail_active = _filter_detail_anchor_active(intent)
    finder_anchor_active = _finder_anchor_active(intent)
    finder_detail_active = _finder_detail_anchor_active(intent)
    body_anchor_active = _body_anchor_active(intent)
    if filter_detail_active:
        candidate_max = FILTER_DETAIL_CANDIDATE_MAX_RECORDS
        candidate_broad_records = FILTER_DETAIL_CANDIDATE_BROAD_RECORDS
    elif finder_detail_active:
        candidate_max = FINDER_DETAIL_CANDIDATE_MAX_RECORDS
        candidate_broad_records = FINDER_DETAIL_CANDIDATE_BROAD_RECORDS
    elif finder_anchor_active:
        candidate_max = FINDER_CANDIDATE_MAX_RECORDS
        candidate_broad_records = FINDER_CANDIDATE_BROAD_RECORDS
    elif accessory_anchor_active:
        candidate_max = ACCESSORY_CANDIDATE_MAX_RECORDS
        candidate_broad_records = ACCESSORY_CANDIDATE_BROAD_RECORDS
    elif body_anchor_active:
        candidate_max = BODY_CANDIDATE_MAX_RECORDS
        candidate_broad_records = BODY_CANDIDATE_BROAD_RECORDS
    else:
        candidate_max = max_records
        candidate_broad_records = min_broad_records

    if single_anchor and not accessory_anchor_active:
        selected = [item[-1] for item in broad]
    elif accessory_anchor_active and not strong and broad:
        selected = [item[-1] for item in broad[:candidate_max]]
    else:
        strong_limit = candidate_max
        if body_anchor_active and broad:
            strong_limit = max(candidate_max - min(candidate_broad_records, len(broad)), 0)
        # 판매 중 후보는 개수 제한으로 자르지 않음. 목록 순서로 자르니 늦게 붙은 매장의 판매 중 매물이 늘 빠졌음
        # ('leica m3' 판매 중 후보 378개 중 260개만 남아 Foto Prisma M3가 안 보임, 2026-11-30). 팔린 매물만 남는 자리만큼.
        strong.sort(key=lambda item: (item[1], item[0], item[2]))
        active_strong = sum(1 for item in strong if item[1] == 0)
        strong_limit = max(strong_limit, active_strong)
        selected = [item[-1] for item in strong[:strong_limit]]
        remaining_slots = candidate_max - len(selected)
        broad_limit = min(candidate_broad_records, remaining_slots) if remaining_slots > 0 else 0
        selected.extend(item[-1] for item in broad[:broad_limit])

    # 실시간 eBay 매물은 목록 맨 뒤에 붙어서 위의 개수 제한(목록 순서)에 늘 잘렸음 — 'leica m6'에서 eBay 39개를 받고도 0개 표시
    # (2026-11-14 eBay 켠 날). 기준이 하나라도 맞는 실시간 매물은 개수 제한 밖에서 전부 남긴다 (검색당 최대 50개)
    chosen = {id(record) for record in selected}
    selected.extend(
        item[-1] for item in strong + broad
        if id(item[-1]) not in chosen and str(item[-1].get("search_id") or "").startswith("ebay:")
    )

    if not selected or len(selected) >= input_count:
        return records, stats

    stats.update(
        {
            "applied": True,
            "scored_record_count": len(selected),
            "strong_candidate_count": len(strong),
            "broad_candidate_count": len(broad),
            "precomputed_field_record_count": precomputed_count,
            "accessory_intent_applied": bool(intent.get("accessory_intent")),
            "accessory_code_applied": bool(intent.get("accessory_code")),
            "filter_intent_applied": _normalize_search_text(intent.get("accessory_intent")) == "filter",
            "filter_detail_applied": filter_detail_active,
            "finder_intent_applied": finder_anchor_active,
            "finder_detail_applied": finder_detail_active,
            "body_intent_applied": body_anchor_active,
            "body_family_applied": body_anchor_active and bool(intent.get("mount") or intent.get("system")),
        }
    )
    return selected, stats


def _matches_filters(
    result: dict[str, Any],
    filters: dict[str, Any],
    source_record: Optional[dict[str, Any]] = None,
) -> bool:
    final = result.get("final_output") or {}

    if "sold_quality" in filters and not _sold_quality_matches(final.get("sold_quality"), filters["sold_quality"]):
        return False
    if "category" in filters and not _filter_values_match(final.get("category"), filters["category"]):
        return False
    if "brand" in filters and not _filter_values_match(final.get("brand"), filters["brand"]):
        return False
    if "mount" in filters and not _filter_values_match(final.get("mount"), filters["mount"]):
        return False
    if "system" in filters and not _filter_values_match(_listing_system(result, source_record), filters["system"]):
        return False
    if "used_override" in filters and bool(result.get("used_override")) is not bool(filters["used_override"]):
        return False
    if "source" in filters and not _filter_values_match(result.get("source") or final.get("source"), filters["source"]):
        return False

    price = _price_value(final)
    if filters.get("price_min") is not None:
        if price is None or price < float(filters["price_min"]):
            return False
    if filters.get("price_max") is not None:
        if price is None or price > float(filters["price_max"]):
            return False

    return True


def apply_filters(
    ranked_results: list[dict[str, Any]],
    filters: Optional[dict[str, Any]] = None,
    records: Optional[list[dict[str, Any]]] = None,
) -> list[dict[str, Any]]:
    filters = filters or {}
    if not filters:
        return ranked_results

    source_records = _source_record_by_index(records or [])
    return [
        result
        for result in ranked_results
        if _matches_filters(
            result,
            filters,
            source_record=source_records.get(result.get("record_index")),
        )
    ]


def apply_quality_filter(
    ranked_results: list[dict[str, Any]],
    strong_only: bool = False,
) -> list[dict[str, Any]]:
    if not strong_only:
        return ranked_results
    return [
        result
        for result in ranked_results
        if result.get("match_quality") == "strong"
    ]


def _quality_rank(result: dict[str, Any]) -> int:
    value = result.get("match_quality_rank")
    if isinstance(value, int):
        return value
    return QUALITY_RANKS.get(str(result.get("match_quality") or "none"), 0)


def _sort_key_price(result: dict[str, Any]) -> tuple[int, float]:
    price = _price_value(result.get("final_output") or {})
    if price is None:
        return (1, 0.0)
    return (0, price)


def _sort_key_text(result: dict[str, Any], field_name: str) -> str:
    final = result.get("final_output") or {}
    if field_name == "title":
        return _normalize_text(result.get("title_raw") or final.get("title_raw"))
    return _normalize_text(result.get(field_name) or final.get(field_name))


def _sort_key_newest(result: dict[str, Any]) -> str:
    final = result.get("final_output") or {}
    return str(final.get("crawl_time") or final.get("first_seen") or "")


def _body_query_response_summary(intent: dict[str, Any], ranked_results: list[dict[str, Any]]) -> dict[str, Any]:
    body_intent = str(intent.get("body_intent") or "")
    body_query_detected = bool(body_intent)
    if not body_query_detected:
        return {
            "body_query_detected": False,
            "body_intent_confidence": 0.0,
            "category_boundary_conflict_detected": False,
            "weak_brand_lens_fallback_suppressed": False,
            "body_query_result_state": "not_body_query",
        }

    top_three = ranked_results[:3]
    exact_or_strong_body_count = 0
    top_three_boundary_conflicts = 0
    top_three_weak_brand_lens_count = 0

    body_norm = _normalize_text(body_intent)
    for result in ranked_results:
        final = result.get("final_output") or {}
        matched = set(result.get("matched_fields") or [])
        model_norm = _normalize_text(final.get("model_canonical") or final.get("model_raw") or final.get("label"))
        if (
            _normalize_text(final.get("category")) == "body"
            and result.get("match_quality") == "strong"
            and "body_intent" in matched
            and body_norm
            and body_norm in model_norm
        ):
            exact_or_strong_body_count += 1

    for result in top_three:
        final = result.get("final_output") or {}
        matched = list(result.get("matched_fields") or [])
        if _normalize_text(final.get("category")) != "body":
            top_three_boundary_conflicts += 1
        if (
            _normalize_text(final.get("category")) == "lens"
            and result.get("match_quality") == "weak"
            and matched == ["brand"]
        ):
            top_three_weak_brand_lens_count += 1

    if exact_or_strong_body_count > 0:
        body_query_result_state = "exact_or_strong_body_results"
    elif ranked_results:
        body_query_result_state = "limited_body_results"
    else:
        body_query_result_state = "no_safe_body_results"

    return {
        "body_query_detected": True,
        "body_intent_confidence": float(intent.get("confidence") or 0.0),
        "category_boundary_conflict_detected": top_three_boundary_conflicts > 0,
        "weak_brand_lens_fallback_suppressed": top_three_weak_brand_lens_count == 0,
        "body_query_result_state": body_query_result_state,
        "body_exact_or_strong_result_count": exact_or_strong_body_count,
        "top_three_boundary_conflict_count": top_three_boundary_conflicts,
        "top_three_weak_brand_lens_count": top_three_weak_brand_lens_count,
    }


def apply_sort(
    ranked_results: list[dict[str, Any]],
    sort: str = "relevance",
) -> tuple[list[dict[str, Any]], str, list[str]]:
    warnings: list[str] = []
    sort_name = sort or "relevance"
    if sort_name not in SUPPORTED_SORTS:
        warnings.append(f"unsupported_sort:{sort_name}")
        sort_name = "relevance"

    if sort_name == "relevance":
        return ranked_results, sort_name, warnings
    if sort_name == "price_asc":
        return sorted(
            ranked_results,
            key=lambda result: (
                -_quality_rank(result),
                _sort_key_price(result)[0],
                _sort_key_price(result)[1],
                -float(result.get("score") or 0),
            ),
        ), sort_name, warnings
    if sort_name == "price_desc":
        return sorted(
            ranked_results,
            key=lambda result: (
                -_quality_rank(result),
                _sort_key_price(result)[0],
                -_sort_key_price(result)[1],
                -float(result.get("score") or 0),
            ),
        ), sort_name, warnings
    if sort_name == "title":
        return sorted(ranked_results, key=lambda result: (-_quality_rank(result), _sort_key_text(result, "title"))), sort_name, warnings
    if sort_name == "source":
        return sorted(ranked_results, key=lambda result: (-_quality_rank(result), _sort_key_text(result, "source"))), sort_name, warnings
    if sort_name == "condition":
        return sorted(ranked_results, key=lambda result: (-_quality_rank(result), _sort_key_text(result, "condition_raw"))), sort_name, warnings
    if sort_name == "newest":
        return sorted(ranked_results, key=lambda result: (_quality_rank(result), _sort_key_newest(result)), reverse=True), sort_name, warnings

    return ranked_results, "relevance", warnings


def _normalize_pagination(limit: int = DEFAULT_LIMIT, offset: int = 0) -> tuple[int, int, list[str]]:
    warnings = []
    try:
        normalized_limit = int(limit)
    except (TypeError, ValueError):
        normalized_limit = DEFAULT_LIMIT
        warnings.append("invalid_limit_defaulted")

    try:
        normalized_offset = int(offset)
    except (TypeError, ValueError):
        normalized_offset = 0
        warnings.append("invalid_offset_defaulted")

    if normalized_limit < 1:
        normalized_limit = DEFAULT_LIMIT
        warnings.append("invalid_limit_defaulted")
    if normalized_limit > MAX_LIMIT:
        normalized_limit = MAX_LIMIT
        warnings.append("limit_capped")
    if normalized_offset < 0:
        normalized_offset = 0
        warnings.append("invalid_offset_defaulted")

    return normalized_limit, normalized_offset, warnings


def paginate_results(
    results: list[dict[str, Any]],
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    normalized_limit, normalized_offset, warnings = _normalize_pagination(limit, offset)
    total = len(results)
    if normalized_offset >= total and total > 0:
        warnings.append("offset_out_of_range")

    page = results[normalized_offset:normalized_offset + normalized_limit]
    next_offset = normalized_offset + normalized_limit
    has_more = next_offset < total
    pagination = {
        "limit": normalized_limit,
        "offset": normalized_offset,
        "result_count": len(page),
        "total_ranked": total,
        "has_more": has_more,
        "next_offset": next_offset if has_more else None,
    }
    return page, pagination, warnings


def search_records(
    query: str,
    records: list[dict[str, Any]],
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
    filters: Optional[dict[str, Any]] = None,
    sort: str = "relevance",
    include_debug: bool = False,
    min_score: float = DEFAULT_MIN_SCORE,
    strong_only: bool = False,
    use_candidate_narrowing: bool = True,
    include_live: bool = False,
) -> dict[str, Any]:
    # eBay 실시간 매물은 본 검색에 섞지 않음 (2026-11-14 eBay API 약관 8.1(b)(2)(2): eBay 매물은 다른 매물과 섞지 말고
    # 따로 보여야 함). 화면이 /api/search?live=ebay로 따로 불러 'eBay 매물' 칸에 둠 → 본 검색은 eBay 응답을 기다리지 않음
    if include_live:
        live_source_records, live_source_diagnostics = _load_external_active_records(
            query,
            limit=limit,
            offset=offset,
            filters=filters,
        )
    else:
        live_source_records, live_source_diagnostics = [], {"ebay": {"source": "eBay", "status": "separate_request"}}
    entity_id = (filters or {}).get("entity")
    if entity_id:
        # 엔티티 모드: 그 엔티티에 연결된 매물만 (실시간 eBay 매물은 카탈로그 규칙으로 판정)
        from entity_catalog import match_entities  # noqa: WPS433

        records = [record for record in records if entity_id in (record.get("entity_ids") or [])]
        live_source_records = [record for record in live_source_records if entity_id in match_entities(record)]
    all_records = list(records) + list(live_source_records)
    if entity_id:
        use_candidate_narrowing = False  # 이미 그 모델 매물만 남았으므로 더 좁히지 않음
    intent = parse_query(query)
    candidate_records, candidate_stats = (
        _narrow_cached(query, intent, records, all_records, bool(live_source_records))
        if use_candidate_narrowing
        else (
            all_records,
            {
                "applied": False,
                "input_record_count": len(all_records),
                "scored_record_count": len(all_records),
                "anchor_fields": sorted(_candidate_anchor_fields(intent)),
                "strong_candidate_count": 0,
                "broad_candidate_count": 0,
                "precomputed_field_record_count": 0,
                "live_external_record_count": len(live_source_records),
            },
        )
    )
    ranked_payload = rank_listings(
        intent,
        candidate_records,
        limit=len(candidate_records),
        min_score=min_score,
    )
    candidate_stats["live_external_record_count"] = len(live_source_records)
    ranked_results = ranked_payload["results"]
    total_before_filters = len(ranked_results)
    quality_filtered_results = apply_quality_filter(ranked_results, strong_only=strong_only)
    filtered_results = apply_filters(quality_filtered_results, filters=filters, records=candidate_records)
    sorted_results, applied_sort, sort_warnings = apply_sort(filtered_results, sort=sort)
    if applied_sort == "relevance":
        if entity_id:
            # 엔티티 모드: 지금 살 수 있는 매물이 먼저. eBay 섞기는 그다음에 해야 판매 중 매물 안에서 3칸마다 1개로 지켜짐
            # (먼저 섞고 정렬하면 판매 완료 국내 매물이 빠지면서 판매 중 eBay가 맨 앞에 몰림)
            sorted_results = sorted(
                sorted_results,
                key=lambda result: (result.get("final_output") or {}).get("sold_quality") != "asking",
            )
        sorted_results = balance_external_sources(sorted_results)
    paginated_results, pagination, pagination_warnings = paginate_results(
        sorted_results,
        limit=limit,
        offset=offset,
    )

    response = format_search_response(
        {
            "intent": ranked_payload["intent"],
            "results": paginated_results,
            "total_ranked": len(sorted_results),
        },
        records=all_records,
        include_debug=include_debug,
    )
    response["schema_version"] = SEARCH_SERVICE_SCHEMA_VERSION
    response["total_before_filters"] = total_before_filters
    response["total_ranked"] = len(sorted_results)
    # 판매 중 매물 수: 지금 불러온 한 페이지가 아니라 검색 결과 전체 기준 (화면 숫자가 더 불러올 때마다 바뀌지 않게)
    response["active_total"] = sum(1 for result in sorted_results if (result.get("final_output") or {}).get("sold_quality") == "asking")
    response["result_count"] = len(response["results"])
    response["pagination"] = pagination
    response["applied_filters"] = filters or {}
    response["applied_sort"] = applied_sort
    response["applied_quality_filter"] = {"min_score": min_score, "strong_only": strong_only}
    response["candidate_narrowing"] = candidate_stats
    response["live_source_diagnostics"] = live_source_diagnostics
    response["live_external_record_count"] = len(live_source_records)
    response["result_quality_summary"] = summarize_result_quality(
        sorted_results,
        strong_only=strong_only,
    )
    response.update(_body_query_response_summary(intent, sorted_results))
    response["warnings"] = list(response.get("warnings") or []) + sort_warnings + pagination_warnings
    return response


def load_and_search(
    query: str,
    path: str | Path = DEFAULT_SEARCH_INDEX_PATH,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
    filters: Optional[dict[str, Any]] = None,
    sort: str = "relevance",
    include_debug: bool = False,
    min_score: float = DEFAULT_MIN_SCORE,
    strong_only: bool = False,
    use_cache: bool = True,
    use_candidate_narrowing: bool = True,
) -> dict[str, Any]:
    records = load_search_records(path=path, include_debug=include_debug, use_cache=use_cache)
    return search_records(
        query=query,
        records=records,
        limit=limit,
        offset=offset,
        filters=filters,
        sort=sort,
        include_debug=include_debug,
        min_score=min_score,
        strong_only=strong_only,
        use_candidate_narrowing=use_candidate_narrowing,
    )


def load_search_records(
    path: str | Path = DEFAULT_SEARCH_INDEX_PATH,
    include_debug: bool = False,
    use_cache: bool = True,
) -> list[dict[str, Any]]:
    """
    Load compact records for normal search and full resolved records for debug.

    The compact index is the production default. If it has not been generated
    yet, local development falls back to the full resolved file without changing
    search semantics.
    """
    data_path = Path(path)
    if include_debug and data_path == DEFAULT_SEARCH_INDEX_PATH and DEFAULT_RESOLVED_PATH.exists():
        return load_resolved_records(DEFAULT_RESOLVED_PATH)
    try:
        return load_search_index(data_path, use_cache=use_cache)
    except FileNotFoundError:
        if data_path == DEFAULT_SEARCH_INDEX_PATH:
            return load_resolved_records(DEFAULT_RESOLVED_PATH)
        raise


def run_service_demo(path: str | Path = DEFAULT_SEARCH_INDEX_PATH) -> dict[str, Any]:
    records = load_search_records(path)
    return {
        "basic_mp3_silver": search_records("mp3 silver", records, limit=2),
        "filter_q3_28_body_asking": search_records(
            "q3 28",
            records,
            limit=2,
            filters={"category": "Body", "sold_quality": "asking"},
        ),
        "sort_ltm_summaron_35_price_asc": search_records(
            "ltm summaron 35",
            records,
            limit=2,
            filters={"brand": "Leica", "category": "Lens", "mount": "L"},
            sort="price_asc",
            min_score=80,
        ),
        "pagination_35lux_aa": search_records(
            "35lux aa",
            records,
            limit=2,
            offset=2,
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_service_demo(), ensure_ascii=False, indent=2))
