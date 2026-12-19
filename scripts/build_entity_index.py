"""검색 색인의 매물마다 엔티티 ID를 붙이고, 엔티티 요약(검색창 후보용)을 만든다.

입력·출력: data/derived/results_search_index_v1.json (records[].entity_ids 추가)
요약:      data/derived/entity_summary_v1.json
첫 화면:   data/derived/home_feed.json (새로 올라온 매물 — 모델마다 한 건)
자동 수집 워크플로에서 final_resolution_pipeline.py 다음에 실행한다.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from condition_grade import grade_of  # noqa: E402
from body_buckets import review_outliers  # noqa: E402
from entity_catalog import _with_parents, record_title, annotate_records, flag_pricey_set, flag_too_cheap, infer_by_price, is_set, krw_rates, load_catalog, merge_same_item, price_krw  # noqa: E402
from fx_history import krw_per_unit_on  # noqa: E402
import photo_background  # noqa: E402
from listing_date import as_datetime_text  # noqa: E402

INDEX = ROOT / "data" / "derived" / "results_search_index_v1.json"
SOLD_MEDIAN_DAYS = 730  # 판매 중간값에 넣는 기간: 최근 2년 (2026-11-02 사장님, 예전 가격이 지금 시세를 끌어내리지 않게)
SUMMARY = ROOT / "data" / "derived" / "entity_summary_v1.json"
HOME_FEED = ROOT / "data" / "derived" / "home_feed.json"
HOME_FEED_SIZE = 12
QUIZ_SIZE = 40       # 첫 화면 '가격 맞히기': 최근 팔린 매물, 모델마다 한 건
QUIZ_DAYS = 60


# 등급별 가격 비율 (B = 1). 데이터가 모자라면 이 기본값 (2026-10 수집분으로 계산한 등급표 초안)
DEFAULT_FACTORS = {
    "Body": {"N": 1.18, "S": 1.05, "A": 1.0, "B": 1.0, "C": 0.94, "D": 0.73},
    "Lens": {"N": 1.25, "S": 1.08, "A": 1.06, "B": 1.0, "C": 0.93, "D": 0.78},
}


def _grade_factors(stats: dict, entities: dict) -> dict:
    """모든 모델을 합쳐 등급별 가격 비율: 모델마다 (그 등급 중앙값 / B 중앙값), 그 비율들의 중앙값."""
    out = {}
    for kind, default in DEFAULT_FACTORS.items():
        ratios: dict[str, list[float]] = {}
        for eid, s in stats.items():
            if entities[eid].get("kind") != kind or entities[eid].get("children"):
                continue
            by: dict[str, list[float]] = {}
            for grade, krw, _ in s["graded"]:
                by.setdefault(grade, []).append(krw)
            if len(by.get("B", [])) < 2:
                continue
            base = statistics.median(by["B"])
            for grade, prices in by.items():
                if grade != "B" and len(prices) >= 2:
                    ratios.setdefault(grade, []).append(statistics.median(prices) / base)
        factors = dict(default)
        for grade, rs in ratios.items():
            if len(rs) >= 5:  # 모델 5개 이상에서 나온 비율만 믿음
                factors[grade] = round(min(1.6, max(0.4, statistics.median(rs))), 3)
        out[kind] = _ordered(factors)
    return out


def _ordered(factors: dict) -> dict:
    """등급이 낮은데 비율이 높으면 안 됨: N ≥ S ≥ A ≥ B(1) ≥ C ≥ D.
    (2026-10-27 수집분 바디에서 S 1.6 > N 1.26. 그대로 두면 S 기준가가 신품보다 비싸짐)"""
    out = dict(factors)
    out["S"] = min(out["S"], out["N"])
    out["A"] = min(max(out["A"], out["B"]), out["S"])
    out["C"] = min(out["C"], out["B"])
    out["D"] = min(out["D"], out["C"])
    return out


def _b_grade_price(graded: list, factors: dict) -> dict:
    """매물마다 B급 기준가로 환산(가격 / 등급 비율) → 중앙값. 판매 완료 3건 이상이면 판매 완료만, 아니면 판매 중까지."""
    sold = [krw / factors.get(g, 1.0) for g, krw, kind in graded if kind == "sold"]
    pool, basis = (sold, "sold") if len(sold) >= 3 else ([krw / factors.get(g, 1.0) for g, krw, _ in graded], "asking")
    if len(pool) < 3:
        return {}
    return {"b_price_krw": round(statistics.median(pool)), "b_price_n": len(pool), "b_price_basis": basis}


def _b_value(catalog: dict):
    """매물 → B급 환산 원화 (기본 등급 비율로). 가격 추정·너무 싼 매물 찾기에만 씀."""
    def value(record: dict) -> float | None:
        final = record.get("final_output") or {}
        krw = price_krw(final)
        status = str(final.get("sold_quality") or "")
        if not krw or not (status == "asking" or status.startswith("sold")):
            return None
        leaf = next((catalog["entities"][e] for e in record.get("entity_ids") or [] if e in catalog["entities"]), None)
        grade = grade_of(final.get("source"), final.get("condition_raw"), final.get("title_raw"))[0] or final.get("image_grade")
        factors = DEFAULT_FACTORS["Body" if leaf and leaf.get("kind") == "Body" else "Lens"]
        return krw / factors.get(grade, 1.0)
    return value


def _home_feed(records: list, catalog: dict) -> dict:
    """첫 화면 '새로 올라온 매물': 판매 중·사진·가격이 있는 매물을 최근 순으로, 같은 모델은 한 건만.
    (레딧 피드백 '흔한 AI 사이트 같다' → 첫 화면에 실제 매물이 먼저 보이게)"""
    entities = catalog["entities"]
    picked, seen = [], set()
    candidates = [r for r in records if (r.get("final_output") or {}).get("sold_quality") == "asking"]
    candidates.sort(key=lambda r: str((r.get("final_output") or {}).get("first_seen") or ""), reverse=True)
    for record in candidates:
        final = record["final_output"]
        if not (final.get("image_url") and final.get("parsed_price_numeric") and final.get("source_url")):
            continue
        leaf = next((e for e in record.get("entity_ids") or []
                     if not entities[e].get("children") and not entities[e].get("feature")
                     and entities[e].get("kind") != "Accessory"), None)  # 첫 화면은 바디·렌즈만 (부속품 모델 2026-11-15)
        if not leaf or leaf in seen:
            continue
        seen.add(leaf)
        picked.append({"entity": leaf, "title": final.get("title_raw"), "price": final.get("parsed_price_numeric"),
                       "currency": final.get("currency") or "KRW", "source": final.get("source"),
                       "url": final.get("source_url"), "image": final.get("image_url"), "first_seen": final.get("first_seen")})
        if len(picked) >= HOME_FEED_SIZE:
            break
    return {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "latest": picked}


def _home_showcase(records: list, catalog: dict, skip: set, to_krw: dict, b_prices: dict, size: int = 16, max_active: int = 40) -> list:
    """첫 화면 사진 줄 (2026-11-08 사장님: 글을 안 읽어도 뭐 하는 곳인지 보이게) — 수집가 추천 모델(home_picks.json) 중 꿈의 라이카(비싸고 귀한) 순서로
    판매 중 매물 사진 한 장(가운데 가격대 매물), 가장 싼 값(원화), 매물이 있는 나라. 사진이 있는 매물이 없는 모델은 건너뜀"""
    entities = catalog["entities"]
    picks = json.loads((ROOT / "data" / "config" / "home_picks.json").read_text(encoding="utf-8")).get("picks", [])
    countries = {k: (v or {}).get("country") for k, v in
                 json.loads((ROOT / "data" / "config" / "landed_cost_rules.json").read_text(encoding="utf-8")).get("sources", {}).items()}
    by_entity: dict[str, list] = {}
    for record in records:
        final = record.get("final_output") or {}
        if final.get("sold_quality") != "asking" or id(record) in skip or final.get("entity_note") in ("duplicate", "too_cheap", "set", "defect"):
            continue
        price, currency = final.get("parsed_price_numeric"), str(final.get("currency") or "KRW").upper()
        if not price or currency not in to_krw:
            continue
        for eid in record.get("entity_ids") or []:
            by_entity.setdefault(eid, []).append((price * to_krw[currency], final))
    out = []
    for eid in picks:
        rows = by_entity.get(eid) or []
        if eid not in entities or not rows:
            continue
        rows.sort(key=lambda x: x[0])
        with_photo = [r for r in rows if r[1].get("image_url")]
        if not with_photo:
            continue
        # 사진 배경을 맞추려고 흰 배경 사진이 많은 일본 매장 사진을 먼저 (없으면 전체에서), 그중 가운데 가격대
        white = [r for r in with_photo if countries.get(r[1].get("source")) == "JP"] or with_photo
        mid = white[len(white) // 2][1]
        ccs = sorted({countries.get(r[1].get("source")) for r in rows} - {None})
        out.append({"entity": eid, "image": mid.get("image_url"), "low_krw": round(rows[0][0], -3), "count": len(rows), "countries": ccs})
    # 꿈의 라이카 (2026-11-08 사장님: 비싸지만 구하기 어렵고, 갖고 싶지만 너무 비싼 것) —
    # 추천 모델(갖고 싶은 것) 중 판매 중 매물이 max_active개 이하(구하기 어려운 것)를, B등급 시세가 비싼 순서로
    rare = [x for x in out if x["count"] <= max_active]
    rare.sort(key=lambda x: -(b_prices.get(x["entity"]) or x["low_krw"]))
    return rare[:size]


def _home_quiz(records: list, catalog: dict, skip: set, to_krw: dict) -> list:
    """첫 화면 '이 매물, 얼마에 팔렸을까?' 문제: 최근 QUIZ_DAYS일 안에 팔린 날이 분명한 매물 중 사진 있는 것, 모델마다 한 건.
    같은 물건 중복·너무 싼 것(잘못 연결 의심)·세트는 뺌. 가격은 팔린 날 환율로 원화."""
    entities = catalog["entities"]
    cutoff = (dt.date.today() - dt.timedelta(days=QUIZ_DAYS)).isoformat()
    sold = [r for r in records if id(r) not in skip and (r.get("final_output") or {}).get("sold_quality") == "sold_confirmed"]
    sold.sort(key=lambda r: str(r["final_output"].get("sold_at") or ""), reverse=True)
    picked, seen = [], set()
    for record in sold:
        final = record["final_output"]
        when = str(final.get("sold_at") or "")
        if final.get("sold_at_unknown") or when[:10] < cutoff or not final.get("image_url") or not final.get("parsed_price_numeric"):
            continue
        leaf = next((e for e in record.get("entity_ids") or []
                     if not entities[e].get("children") and not entities[e].get("feature")
                     and entities[e].get("kind") != "Accessory"), None)  # 첫 화면은 바디·렌즈만 (부속품 모델 2026-11-15)
        if not leaf or leaf in seen:
            continue
        rate = final.get("sold_fx_krw") or krw_per_unit_on(final.get("currency"), when) or to_krw.get(str(final.get("currency") or "KRW").upper())
        if not rate:
            continue
        seen.add(leaf)
        grade = grade_of(final.get("source"), final.get("condition_raw"), final.get("title_raw"))[0] or final.get("image_grade")
        picked.append({"entity": leaf, "title": final.get("title_raw"), "image": final.get("image_url"), "source": final.get("source"),
                       "sold_at": when[:10], "grade": grade if grade and grade != "X" else None,
                       "krw": round(final["parsed_price_numeric"] * rate)})
        if len(picked) >= QUIZ_SIZE:
            break
    return picked


# 대여(Rental, €100·€160)는 판매가가 아님 (시세 이탈 2차 2026-11-15, Fotohandel Delfshaven)
_NOT_FOR_PRICE = re.compile(r"Kamerastore: issue\b|for (?:restoration|repair)|\brestoration\b|lens head only|senza lenti|without (?:glass|optics)|\brental\b|\bfor rent\b|レンタル|대여|\bparts\s*[-–:]|\bparts only\b", re.I)  # 'Parts - Leica M6 …' 부품용 (2026-11-15)
# 렌즈 시제품·선행 생산·시네 개조·두 개 묶음 — 렌즈에는 아직 '시제품·희귀' 갈래가 없어 일반 모델 시세를 6~15배로 흔듦
# (시세 이탈 본문 확인 2026-12-02: Telyt 400 Prototype HK$28,000, Super-Angulon 21 'A Pair … Pre-Production', Cine Hektor 50 €5,000).
# 바디는 catalog/buckets.py 'rare' 갈래로 따로 감
_LENS_NOT_STANDARD = re.compile(r"prototype|pre[- ]?production|pre[- ]?series|試作|プロトタイプ|\bcine\b|\ba pair of\b", re.I)


OUTLIER_AUDIT = ROOT / "data" / "derived" / "price_outlier_audit.json"
OUTLIER_OK = ROOT / "data" / "config" / "outlier_ok.json"


def held_outlier_urls() -> set[str]:
    """지난 크롤 시세 이탈 점검에 걸린 매물 중 아직 '정상'으로 확인 안 된 주소 → 시세에서 잠시 뺌.

    2026-11-16 사장님: "다음번엔 어떤 패턴으로 올라올지 모르잖아" — 단어 규칙보다 가격으로 먼저 막는다.
    ('Parts - Leica M6'·센서 부식 Monochrom·대여가 점검엔 걸렸지만 시세엔 그대로 들어가던 것)
    밤샘 2-8이 본문을 열어 정상이면 outlier_ok.json에 넣어 다시 셈. 매물 수·목록에는 그대로 남음."""
    try:
        flagged = {x.get("url") for x in json.loads(OUTLIER_AUDIT.read_text(encoding="utf-8")).get("items", [])}
    except (OSError, ValueError):
        return set()
    try:
        ok = set(json.loads(OUTLIER_OK.read_text(encoding="utf-8")).get("urls", []))
    except (OSError, ValueError):
        ok = set()
    return {u for u in flagged if u} - ok


def not_for_price(final: dict) -> bool:
    """시세·가격 범위에서 뺄 매물 (고장·부품용·대여·렌즈 시제품 등)."""
    text = f"{final.get('condition_raw') or ''} {final.get('title_raw') or ''}"
    return (final.get("entity_note") == "defect" or bool(_NOT_FOR_PRICE.search(text))
            or (final.get("category") == "Lens" and bool(_LENS_NOT_STANDARD.search(final.get("title_raw") or ""))))


HISTORY = ROOT / "data" / "history"
PRICE_DROP_DAYS = 60


def annotate_price_drops(records: list[dict]) -> int:
    """판매 중 매물에 마지막 가격 인하를 붙임: final_output.price_drop_at·prev_price_raw (크롤 변경 기록 'price' 사건, 최근 60일).
    첫 화면 '지난번 보신 모델 — 가격 내린 매물 n개'용 (2026-11-15). 마지막 변경이 인상이면 붙이지 않음."""
    from search_index import parse_price_numeric

    cutoff = (dt.datetime.now() - dt.timedelta(days=PRICE_DROP_DAYS)).strftime("%Y-%m-%d")
    last: dict[str, dict] = {}
    for path in sorted(HISTORY.glob("events_*.jsonl")):
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if '"type": "price"' not in line:
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if str(event.get("t") or "") >= cutoff and event.get("link"):
                    last[event["link"]] = event  # 시간순이라 마지막 것이 남음
    marked = 0
    for record in records:
        final = record.get("final_output") or {}
        final.pop("price_drop_at", None)
        final.pop("prev_price_raw", None)
        event = last.get(final.get("source_url") or "")
        if not event or final.get("sold_quality") != "asking":
            continue
        new, old = parse_price_numeric(event.get("price")), parse_price_numeric(event.get("prev_price"))
        if new and old and new < old:
            final["price_drop_at"] = event["t"]
            final["prev_price_raw"] = event.get("prev_price")
            marked += 1
    return marked


TIMELINE = ROOT / "data" / "config" / "timeline_v1.json"
TIMELINE_PHOTOS = ROOT / "data" / "derived" / "timeline_photos.json"
TIMELINE_PHOTO_SKIP = ROOT / "data" / "config" / "timeline_photo_skip.json"  # 정면이 아니거나 어색한 사진 (사람이 보고 뺌)


def _timeline_photos(records: list, catalog: dict, skip: set) -> dict:
    """라이카 연대기 사진 (2026-12-19 사장님: 관련 모델에도 사진 다) — 연대기 모델과 그 변형마다 매물 사진 한 장과 매장·매물 주소.
    판매 중 매물 먼저(일본 매장·가운데 가격대 후보 중 바탕이 흰 사진 — 누끼처럼 보이게), 없으면 판매 끝난 매물 중 최근 것. 사진 출처로 매장 이름을 함께 보여 준다."""
    if not TIMELINE.exists():
        return {}
    entities = catalog["entities"]
    wanted = set()
    timeline = json.loads(TIMELINE.read_text(encoding="utf-8"))
    for model in timeline.get("models", []) + timeline.get("pending", []):  # 연도 확인 중 모델도 사진은 보여 줌
        wanted.add(model["id"])
        wanted.update((entities.get(model["id"]) or {}).get("children") or [])
    countries = {k: (v or {}).get("country") for k, v in
                 json.loads((ROOT / "data" / "config" / "landed_cost_rules.json").read_text(encoding="utf-8")).get("sources", {}).items()}
    rows: dict[str, list] = {}
    for record in records:
        final = record.get("final_output") or {}
        if id(record) in skip or final.get("entity_note") in ("duplicate", "too_cheap", "set", "defect"):
            continue
        if not (final.get("image_url") and final.get("source_url") and final.get("source")):
            continue
        for eid in record.get("entity_ids") or []:
            if eid in wanted:
                rows.setdefault(eid, []).append(final)
    # 후보: 판매 중이면 가운데 가격대 6장(일본 매장 먼저), 없으면 최근 판매 끝난 4장 → 흰 바탕 점수가 높은 사진 (매물 첫 사진 = 대개 정면)
    skip_img = set(json.loads(TIMELINE_PHOTO_SKIP.read_text(encoding="utf-8")).get("skip", [])) if TIMELINE_PHOTO_SKIP.exists() else set()
    cands: dict[str, tuple[list, bool]] = {}
    for eid, finals in rows.items():
        finals = [f for f in finals if f["image_url"] not in skip_img] or finals
        asking = sorted((f for f in finals if f.get("sold_quality") == "asking"), key=lambda f: float(f.get("parsed_price_numeric") or 0))
        if asking:
            mid = len(asking) / 2
            pool = sorted(asking, key=lambda f: (countries.get(f.get("source")) != "JP", abs(asking.index(f) - mid)))[:6]
        else:
            pool = sorted(finals, key=lambda f: str(f.get("last_seen") or f.get("sold_at") or f.get("first_seen") or ""), reverse=True)[:4]
        cands[eid] = (pool, bool(asking), (asking or finals))
    measured = photo_background.measures_for([f["image_url"] for pool, _, _ in cands.values() for f in pool], prune=False)
    # 흰 바탕 후보가 없으면 같은 모델 매물에서 최대 20장까지 더 본다
    more = {}
    for eid, (pool, for_sale, every) in cands.items():
        if not any((measured.get(f["image_url"]) or [0])[0] >= 60 for f in pool):
            more[eid] = pool + [f for f in every if f not in pool][:20 - len(pool)]
    measured = photo_background.measures_for([f["image_url"] for pool, _, _ in cands.values() for f in pool]
                                             + [f["image_url"] for pool in more.values() for f in pool])
    cands = {eid: (more.get(eid, pool), for_sale) for eid, (pool, for_sale, _) in cands.items()}
    scores = {u: m[0] for u, m in measured.items()}
    out = {}
    for eid, (pool, for_sale) in cands.items():
        pick = max(pool, key=lambda f: (scores.get(f["image_url"], 0) >= 60, scores.get(f["image_url"], 0) // 10, -pool.index(f)))
        out[eid] = {"img": pick["image_url"], "source": pick["source"], "url": pick["source_url"], "for_sale": for_sale}
        if scores.get(pick["image_url"], 0) >= 60:
            out[eid]["white"] = True  # 화면: 흰 바탕 매물 사진을 위키미디어 사진보다 먼저 (누끼처럼 보이게)
            out[eid]["box"] = measured[pick["image_url"]][1:6]  # 물건 상자(%)와 사진 비율 — 화면에서 물건 크기를 맞춤
    return dict(sorted(out.items()))


def main() -> None:
    payload = json.loads(INDEX.read_text(encoding="utf-8"))
    records = payload["records"]
    annotate_records(records)
    drops = annotate_price_drops(records)
    print(f"가격 인하 표시: {drops}개")
    catalog = load_catalog()
    value = _b_value(catalog)
    moved = infer_by_price(records, value, catalog)
    duplicates = merge_same_item(records, catalog)
    dup_ids = {id(r) for r in records if (r.get("final_output") or {}).get("entity_note") == "duplicate"}
    too_cheap = flag_too_cheap(records, value, catalog)
    sets = set()
    for record in records:  # 바디·렌즈 세트: 단품 시세와 비교하지 않고, 단품 매물이 충분하면 시세 계산에서 뺌
        if id(record) not in too_cheap and id(record) not in dup_ids and is_set(record, catalog):
            record.setdefault("final_output", {})["entity_note"] = "set"
            sets.add(id(record))
    pricey = flag_pricey_set([r for r in records if id(r) not in too_cheap and id(r) not in dup_ids and id(r) not in sets], value, catalog)
    sets |= pricey
    # M 바디: 특징 없이 스탠다드 시세에서 크게 벗어난 매물 → '확인 필요' 갈래 (2026-11-21 분류 설계 시범)
    reviewed = review_outliers(records, value, catalog, _with_parents, record_title, skip=too_cheap | dup_ids | sets)
    print(f"M 바디 확인 필요로 옮김: {reviewed}개")
    INDEX.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    to_krw = krw_rates()
    held = held_outlier_urls()
    print(f"시세 이탈 확인 전 시세에서 뺌: {len(held)}개")
    sold_cutoff = (dt.date.today() - dt.timedelta(days=SOLD_MEDIAN_DAYS)).isoformat()
    stats: dict[str, dict] = {eid: {"total": 0, "active": 0, "active_prices": [], "sold_prices": [], "graded": [],
                                    "set_active": [], "set_sold": [], "set_graded": []} for eid in catalog["entities"]}
    for record in records:
        final = record.get("final_output") or {}
        if id(record) in dup_ids:
            continue  # 같은 물건의 다른 기록은 한 번만 셈
        price = final.get("parsed_price_numeric")
        active = final.get("sold_quality") == "asking"
        sold = str(final.get("sold_quality") or "").startswith("sold")
        rate = to_krw.get(str(final.get("currency") or "KRW").upper())
        recent = False
        if sold:  # 판매완료는 팔린 날 환율로 (기록된 그 순간 환율 → 날짜별 환율 → 없으면 오늘 환율)
            when = (as_datetime_text(final.get("listed_est")) if final.get("sold_at_unknown") else None) or final.get("sold_at")
            # 판매 중간값은 최근 2년 판매만 (팔린 날 모르면 게시 추정일, 그것도 모르면 넣지 않음)
            known = when if not final.get("sold_at_unknown") or final.get("listed_est") else None
            recent = bool(known) and str(known)[:10] >= sold_cutoff
            rate = (None if final.get("sold_at_unknown") else final.get("sold_fx_krw")) or krw_per_unit_on(final.get("currency"), when) or rate
        grade = grade_of(final.get("source"), final.get("condition_raw"), final.get("title_raw"))[0] or final.get("image_grade")
        # 너무 싼 매물, 고장·부품용(X)은 가격 범위·시세에서 뺌 (매물 수에는 넣음).
        # 2026-11-12: Leica Store France M5 '부품용' 790€가 M5 최저가로 보이던 것
        # 2026-11-13 전체 점검: 하자 매물(Kamerastore 'issue' = 곰팡이·심한 흐림·작동 문제)·수리용·유리 없는 경통도 가격 범위·시세에서 뺌
        defect = not_for_price(final) or final.get("source_url") in held
        krw = price * rate if price and rate and id(record) not in too_cheap and grade != "X" and not defect else None
        prefix = "set_" if id(record) in sets else ""
        for eid in record.get("entity_ids") or []:
            s = stats[eid]
            s["total"] += 1
            if active:
                s["active"] += 1
                if krw:
                    s[f"{prefix}active" if prefix else "active_prices"].append(krw)
            elif krw and sold and recent:
                s[f"{prefix}sold" if prefix else "sold_prices"].append(krw)
            if krw and grade and grade != "X" and (active or sold):
                s[f"{prefix}graded"].append((grade, krw, "sold" if sold else "asking"))
    for s in stats.values():  # 단품 매물로 시세를 낼 수 없으면(3건 미만) 세트도 넣음 (예: 늘 세트로 나오는 기념판)
        if len(s["graded"]) < 3:
            s["graded"] += s["set_graded"]
            s["active_prices"] += s["set_active"]
            s["sold_prices"] += s["set_sold"]
    factors = _grade_factors(stats, catalog["entities"])

    entities = []
    for eid, entity in catalog["entities"].items():
        s = stats[eid]
        ap, sp = sorted(s["active_prices"]), sorted(s["sold_prices"])
        entities.append({
            "id": eid, "name": entity["name"], "name_ko": entity.get("name_ko"), "kind": entity["kind"],
            "mount": entity.get("mount"), "parent": entity.get("parent"), "children": entity.get("children") or [],
            "aliases": entity["aliases"], "codes": entity.get("codes") or [], **({"edition": True} if entity.get("edition") else {}),
            "listing_count": s["total"], "active_count": s["active"],
            "active_price_krw": [round(ap[0]), round(ap[-1])] if ap else None,
            "sold_median_krw": round(statistics.median(sp)) if len(sp) >= 3 else None,
            "sold_price_count": len(sp),
            **_b_grade_price(s["graded"], factors.get(entity["kind"], factors["Lens"])),
        })
        if entity.get("feature"):  # 사양 묶음은 여러 모델이 섞여 시세를 내지 않음
            entities[-1].update({"feature": True, "members": entity["feature"]["members"], "active_price_krw": None, "sold_median_krw": None, "sold_price_count": 0,
                                 "b_price_krw": None, "b_price_n": 0, "b_price_basis": None})
    acc_types: dict[str, int] = {}  # 검색창 자동완성의 '악세사리 종류' 줄에 보여 줄 판매 중 개수
    for record in records:
        final = record.get("final_output") or {}
        if final.get("category") == "Accessory" and final.get("sold_quality") == "asking" and final.get("accessory_type") and id(record) not in dup_ids:
            acc_types[final["accessory_type"]] = acc_types.get(final["accessory_type"], 0) + 1
    SUMMARY.write_text(json.dumps({"schema_version": "entity_summary_v1",
                                   "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                   "grade_factors": factors,
                                   "accessory_types": acc_types,
                                   "entities": entities}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    feed = _home_feed(records, catalog)
    feed["quiz"] = _home_quiz(records, catalog, dup_ids | too_cheap | sets, to_krw)
    feed["showcase"] = _home_showcase(records, catalog, dup_ids | too_cheap | sets, to_krw, {e["id"]: e.get("b_price_krw") for e in entities})
    HOME_FEED.write_text(json.dumps(feed, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    TIMELINE_PHOTOS.write_text(json.dumps(_timeline_photos(records, catalog, dup_ids | too_cheap | sets), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    linked = sum(1 for r in records if r.get("entity_ids"))
    print(f"✅ 엔티티 연결: 매물 {linked}/{len(records)}, 엔티티 {len(entities)}개 요약 · 가격으로 옮김 {moved} · 시세에서 뺌 {len(too_cheap)} · 세트 {len(sets)} · 같은 물건 중복 {duplicates}")


if __name__ == "__main__":
    main()
