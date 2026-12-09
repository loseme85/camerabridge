"""사진 등급 대기열: 매장 표기로 등급을 못 정한 판매 중 매물을 모아 두었다가, 루틴 때 조금씩 사진으로 등급을 매긴다.

크롤링 때마다 API로 사진을 보내는 대신(요금), 저녁루틴·등급 점검 때 Claude가 30개씩 시트를 보고 매긴다 (2026-11-02 사장님).
결과는 data/config/photo_grades.json (링크 → {grade, at, note})에 쌓이고, final_resolution_pipeline이 image_grade로 붙여
화면에 '사진으로 추정'으로 나온다. 한 번 본 매물은 다시 대기열에 오르지 않는다 ('?' = 사진으로 판단 못 함도 기록).

  python3 scripts/photo_grade_queue.py status
  python3 scripts/photo_grade_queue.py queue --n 15 --out <폴더>
      → 비싼 매물부터 n개: 매물마다 상세 페이지에서 사진을 최대 10장 모아(listing_photos) 시트 2장
        (item000a.jpg = 1~5번째, item000b.jpg = 6~10번째)·key.json. 크롤링은 대표 사진 1장만 저장해서
        평가할 때만 상세 페이지를 연다 (2026-12-09 사장님: 사진 1장으로는 뒷면·윗면·유리·마운트를 못 봄).
        이 맥은 Shopify 매장에 막혀(403·429) GitHub 서버에서 돌린다: .github/workflows/photo-queue.yml
  (시트를 보고 번호마다 N·S·A·B·C·D·X 또는 ?를 mine.json에 {"0": "B", "1": "?", …})
  python3 scripts/photo_grade_queue.py apply --key <폴더>/key.json --mine <폴더>/mine.json

사진 평가 기준: 매장 표기 대응을 맞출 때 사진이 매장 표기보다 평균 0.3~0.9등급 후했다 (grade_audit). 그래서 사진만 볼 때는
한 단계 엄하게 본다 — 흠이 안 보이면 A(새것 같음·박스는 S), 가벼운 사용감 B, 뚜렷한 사용감·도장 벗겨짐 C, 찍힘·큰 흠 D, 부품·고장 X.
닦으면 없어지는 겉의 먼지·때·지문은 감점하지 않는다 (2026-12-09 사장님). 상자·설명서만 찍힌 사진은 넘기고 본체·유리 사진으로 본다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from condition_grade import GRADES, grade_of  # noqa: E402
from entity_catalog import load_catalog, price_krw  # noqa: E402
from listing_photos import listing_photos  # noqa: E402

INDEX = ROOT / "data/derived/results_search_index_v1.json"
GRADES_PATH = ROOT / "data/config/photo_grades.json"
SKIP_NOTES = ("too_cheap", "set", "duplicate", "defect")
# 사진이 실제 상품이 아니라 참고용 이미지인 매장 (설명에 'Images shown are not the actual product') — 사진으로 등급을 매기면 틀림
SKIP_SOURCES = ("Ted's Camera (호주)",)


def _load_grades() -> dict:
    if GRADES_PATH.exists():
        return json.loads(GRADES_PATH.read_text(encoding="utf-8"))
    return {"grades": {}}


def candidates() -> list[dict]:
    """판매 중 · 가격 있음 · 모델 연결 · 매장 표기로 등급 모름 · 사진 있음 · 아직 안 본 매물, 비싼 순"""
    seen = _load_grades()["grades"]
    ents = load_catalog()["entities"]
    out = []
    for record in json.loads(INDEX.read_text(encoding="utf-8"))["records"]:
        final = record.get("final_output") or {}
        link = final.get("source_url") or (record.get("raw_item") or {}).get("링크")
        if final.get("sold_quality") != "asking" or not final.get("image_url") or not link or link in seen:
            continue
        if (final.get("entity_note") or "") in SKIP_NOTES:
            continue
        if final.get("source") in SKIP_SOURCES:
            continue
        leaves = [e for e in record.get("entity_ids") or [] if e in ents and not ents[e].get("children") and not ents[e].get("feature")]
        krw = price_krw(final)
        if not leaves or not krw:
            continue
        if grade_of(final.get("source"), final.get("condition_raw"), final.get("title_raw"))[0] or final.get("image_grade"):
            continue
        out.append({"link": link, "image": final["image_url"], "title": final.get("title_raw"), "site": final.get("source"),
                    "model": ents[leaves[0]].get("name_ko") or ents[leaves[0]]["name"], "krw": round(krw)})
    return sorted(out, key=lambda c: -c["krw"])


def status(_args) -> None:
    rows = candidates()
    by_site: dict[str, int] = {}
    for row in rows:
        by_site[row["site"]] = by_site.get(row["site"], 0) + 1
    done = _load_grades()["grades"]
    print(f"대기 {len(rows)}개 · 평가함 {sum(1 for g in done.values() if g.get('grade'))}개 · 사진으로 판단 못 함 {sum(1 for g in done.values() if not g.get('grade'))}개")
    for site, n in sorted(by_site.items(), key=lambda kv: -kv[1])[:10]:
        print(f"  {site}: {n}")


PHOTOS_PER_ITEM = 10
TILE, COLS, PER_SHEET = 520, 3, 5  # 5장씩 3×2 — 2026-12-09 비교 시험에서 쓴 크기 (작게 줄이면 긁힘·백화가 안 보임)


def _fingerprint(path: Path):
    """크기만 다르고 파일 이름도 다른 같은 사진(cafe24 medium↔big 등)을 거르는 작은 그림 지문 (64×64 흑백)"""
    from PIL import Image  # noqa: WPS433
    try:
        img = Image.open(path)
        if max(img.size) < 300:  # 목록용 작은 썸네일은 흠이 안 보여 뺀다
            return None
        return img.convert("L").resize((64, 64)).tobytes()
    except Exception:  # noqa: BLE001
        return None


def _same_photo(a: bytes, b: bytes) -> bool:
    # 2026-12-09 시험: 같은 사진의 크기 변형은 크게 다른 점 0%, 같은 배경에서 돌려 찍은 다른 사진은 0.66% 이상
    return sum(1 for x, y in zip(a, b) if abs(x - y) > 24) <= len(a) * 0.002


def _split_tall(path: Path) -> list[Path]:
    """국내 매장이 상세 설명에 여러 장을 세로로 이어 붙인 긴 그림(예: 2100×5012)은 가로:세로 4:3 조각으로 나눈다"""
    from PIL import Image  # noqa: WPS433
    try:
        img = Image.open(path).convert("RGB")
    except Exception:  # noqa: BLE001
        return [path]
    w, h = img.size
    if h <= w * 2:
        return [path]
    step = int(w * 0.75)
    parts = []
    for k, top in enumerate(range(0, h, step)):
        if h - top < step * 0.3:
            break
        part = path.with_name(f"{path.stem}_p{k}.jpg")
        img.crop((0, top, w, min(h, top + step))).save(part, quality=88)
        parts.append(part)
    path.unlink(missing_ok=True)
    return parts


def _download(item: dict, out: Path) -> dict:
    urls = listing_photos(item["link"], item["image"], PHOTOS_PER_ITEM + 6)  # 이름만 다른 같은 사진을 거르고도 10장이 남게
    kept, prints = [], []
    for url in urls:
        if len(kept) >= PHOTOS_PER_ITEM:
            break
        path = out / f"dl_{item['n']:03d}_{len(prints)}_{len(kept)}.jpg"
        subprocess.run(["curl", "-sL", "-m", "25", "-A", "Mozilla/5.0", "-o", str(path), url], check=False)
        for piece, part in enumerate(_split_tall(path)):
            if len(kept) >= PHOTOS_PER_ITEM:
                part.unlink(missing_ok=True)
                break
            fp = _fingerprint(part)
            if fp is None or any(_same_photo(fp, old) for old in prints):
                part.unlink(missing_ok=True)
                continue
            target = out / f"{item['n']:03d}_{len(kept):02d}.jpg"
            if part != target:
                part.rename(target)
            prints.append(fp)
            kept.append(url + (f"#조각{piece + 1}" if part != path else ""))
    for left in out.glob(f"dl_{item['n']:03d}_*"):
        left.unlink(missing_ok=True)
    item["photos"] = kept
    item["_prints"] = prints
    return item


def _drop_shop_banners(items: list[dict], out: Path) -> None:
    """같은 매장 다른 매물에 똑같이 들어간 그림(매장 안내·약도·배너)은 상품 사진이 아니라서 뺀다"""
    seen: dict[tuple, set] = {}
    for item in items:
        for fp in item["_prints"]:
            for key in seen:
                if key[0] == item["site"] and _same_photo(key[1], fp):
                    seen[key].add(item["n"])
                    break
            else:
                seen[(item["site"], fp)] = {item["n"]}
    shared = [key for key, owners in seen.items() if len(owners) >= 2]
    for item in items:
        keep = [k for k, fp in enumerate(item["_prints"])
                if k == 0 or not any(site == item["site"] and _same_photo(fp, s) for site, s in shared)]
        files = [out / f"{item['n']:03d}_{k:02d}.jpg" for k in range(len(item["photos"]))]
        for k, path in enumerate(files):
            if k not in keep:
                path.unlink(missing_ok=True)
        for new, old in enumerate(keep):
            if new != old:
                files[old].rename(out / f"{item['n']:03d}_{new:02d}.jpg")
        item["photos"] = [item["photos"][k] for k in keep]
        del item["_prints"]


def _item_sheets(item: dict, out: Path) -> int:
    from PIL import Image, ImageDraw  # noqa: WPS433
    files = [out / f"{item['n']:03d}_{k:02d}.jpg" for k in range(len(item["photos"]))]
    sheets = 0
    for start in range(0, max(len(files), 1), PER_SHEET):
        group = files[start:start + PER_SHEET]
        canvas = Image.new("RGB", (TILE * COLS, TILE * 2), "white")
        draw = ImageDraw.Draw(canvas)
        for k, path in enumerate(group):
            x, y = (k % COLS) * TILE, (k // COLS) * TILE
            try:
                img = Image.open(path).convert("RGB")
                img.thumbnail((TILE - 8, TILE - 8))
                canvas.paste(img, (x + 4, y + 4))
            except Exception:  # noqa: BLE001
                draw.text((x + 20, y + 40), "no image", fill="black")
            draw.text((x + 8, y + 6), str(start + k + 1), fill="red")
        draw.rectangle([TILE * 2 + 10, TILE + 10, TILE * 2 + 110, TILE + 50], fill="yellow")
        draw.text((TILE * 2 + 20, TILE + 22), f"#{item['n']}", fill="black")  # 모델 이름은 key.json (시트 글꼴이 한글을 못 씀)
        canvas.save(out / f"item{item['n']:03d}{'abcdefgh'[sheets]}.jpg", quality=85)
        sheets += 1
    return sheets


def queue(args) -> None:
    from concurrent.futures import ThreadPoolExecutor  # noqa: WPS433
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    items = candidates()[: args.n]
    for n, item in enumerate(items):
        item["n"] = n
    with ThreadPoolExecutor(6) as pool:
        items = list(pool.map(lambda it: _download(it, out), items))
    _drop_shop_banners(items, out)
    sheets = sum(_item_sheets(item, out) for item in items)
    (out / "key.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    one = sum(1 for item in items if len(item["photos"]) <= 1)
    print(f"매물 {len(items)}개 · 사진 {sum(len(i['photos']) for i in items)}장 (1장뿐 {one}개) · 시트 {sheets}장 → {out}"
          f" (대기 남음 {max(0, len(candidates()) - len(items))}개)")


def apply(args) -> None:
    key = json.loads(Path(args.key).read_text(encoding="utf-8"))["items"]
    mine = {int(k): str(v).strip().upper() for k, v in json.loads(Path(args.mine).read_text(encoding="utf-8")).items()}
    data = _load_grades()
    today = dt.date.today().isoformat()
    added = unsure = 0
    for item in key:
        mark = mine.get(item["n"])
        if mark is None:
            continue  # 안 매긴 번호는 다음에 다시
        if mark in GRADES:
            data["grades"][item["link"]] = {"grade": mark, "at": today, "site": item["site"]}
            added += 1
        else:
            data["grades"][item["link"]] = {"grade": None, "at": today, "site": item["site"], "note": "사진으로 판단 못 함"}
            unsure += 1
    data["grades"] = dict(sorted(data["grades"].items()))
    GRADES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"등급 {added}개 · 판단 못 함 {unsure}개 → {GRADES_PATH.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(fn=status)
    q = sub.add_parser("queue")
    q.add_argument("--n", type=int, default=15)
    q.add_argument("--out", required=True)
    q.set_defaults(fn=queue)
    a = sub.add_parser("apply")
    a.add_argument("--key", required=True)
    a.add_argument("--mine", required=True)
    a.set_defaults(fn=apply)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
