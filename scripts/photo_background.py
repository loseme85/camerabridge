"""연대기 사진 고르기용: 매물 사진 바탕이 얼마나 흰지 (2026-12-19 사장님: 누끼처럼, 공식 사진 없으면 정면샷).

사진 가장자리 띠(위·아래·왼쪽·오른쪽 6%)의 화소가 거의 흰색(밝고 색이 없음)인 비율을 0~100으로 낸다.
흰 바탕 사진은 화면에서 바탕이 사라져(mix-blend-mode: multiply) 제품만 떠 보인다.
점수는 사진 주소별로 data/derived/photo_bg_v1.json에 쌓아 두고, 크롤마다 새 사진만 받는다.
Pillow가 없으면(Vercel 함수 등) 아무것도 하지 않고 빈 점수를 돌려준다.
"""
from __future__ import annotations

import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "derived" / "photo_bg_v1.json"
UA = "Mozilla/5.0 (compatible; CameraBridgeBot/1.0; +https://camerabridge.io)"


def key_of(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def white_edge_score(data: bytes) -> int:
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((160, 160))
    w, h = img.size
    bw, bh = max(1, int(w * 0.06)), max(1, int(h * 0.06))
    px = img.load()
    total = white = 0
    for y in range(h):
        for x in range(w):
            if bw <= x < w - bw and bh <= y < h - bh:
                continue
            r, g, b = px[x, y]
            total += 1
            if min(r, g, b) >= 232 and max(r, g, b) - min(r, g, b) <= 14:
                white += 1
    return round(100 * white / total) if total else 0


def _fetch_score(url: str) -> int | None:
    try:
        import requests

        res = requests.get(url, headers={"User-Agent": UA}, timeout=8)
        res.raise_for_status()
        return white_edge_score(res.content[:3_000_000])
    except Exception:
        return None


def scores_for(urls: list[str], limit: int = 1500) -> dict[str, int]:
    """주소 → 흰 바탕 점수. 처음 보는 주소는 받아서 매기고(한 번에 limit장까지) 기록에 더한다."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    todo = [u for u in dict.fromkeys(urls) if key_of(u) not in cache][:limit]
    if todo:
        with ThreadPoolExecutor(16) as pool:
            for url, score in zip(todo, pool.map(_fetch_score, todo)):
                cache[key_of(url)] = -1 if score is None else score  # 못 받은 사진은 -1 (다시 받지 않음)
    keep = {key_of(u) for u in urls}  # 지금 후보인 사진만 남김 (기록이 끝없이 커지지 않게)
    cache = {k: v for k, v in cache.items() if k in keep}
    CACHE.write_text(json.dumps(dict(sorted(cache.items())), separators=(",", ":")), encoding="utf-8")
    return {u: cache[key_of(u)] for u in urls if key_of(u) in cache}
