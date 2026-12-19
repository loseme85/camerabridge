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


def _is_white(r: int, g: int, b: int) -> bool:
    return min(r, g, b) >= 232 and max(r, g, b) - min(r, g, b) <= 14


def measure(data: bytes) -> list[int]:
    """[흰 바탕 점수 0~100, 물건 상자 왼쪽·위·오른쪽·아래(사진 대비 %), 사진 가로/세로×100].
    물건 상자 = 흰색이 아닌 화소가 줄마다 2% 넘게 있는 범위 (그림자·티끌·작은 글씨는 대체로 빠짐).
    화면은 이 상자로 물건 크기를 맞춘다 (2026-12-19 사장님: 물건 사이즈가 일괄되게)."""
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((200, 200))
    w, h = img.size
    bw, bh = max(1, int(w * 0.06)), max(1, int(h * 0.06))
    px = img.load()
    total = white = 0
    cols, rows = [0] * w, [0] * h
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            is_white = _is_white(r, g, b)
            if not (bw <= x < w - bw and bh <= y < h - bh):
                total += 1
                white += is_white
            if min(r, g, b) < 215 or max(r, g, b) - min(r, g, b) > 24:
                cols[x] += 1
                rows[y] += 1
    score = round(100 * white / total) if total else 0
    xs = [i for i, c in enumerate(cols) if c > h * 0.02] or [0, w - 1]
    ys = [i for i, c in enumerate(rows) if c > w * 0.02] or [0, h - 1]
    box = [round(100 * xs[0] / w), round(100 * ys[0] / h), round(100 * (xs[-1] + 1) / w), round(100 * (ys[-1] + 1) / h)]
    return [score, *box, round(100 * w / h)]


def white_edge_score(data: bytes) -> int:
    return measure(data)[0]


def _fetch(url: str) -> list[int] | None:
    try:
        import requests

        res = requests.get(url, headers={"User-Agent": UA}, timeout=8)
        res.raise_for_status()
        return measure(res.content[:3_000_000])
    except Exception:
        return None


def measures_for(urls: list[str], limit: int = 1500, prune: bool = True) -> dict[str, list[int]]:
    """주소 → measure() 값. 처음 보는 주소는 받아서 재고(한 번에 limit장까지) 기록에 더한다. 못 받은 사진은 [-1]."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    cache = {k: v for k, v in cache.items() if isinstance(v, list)}  # 예전 점수만 있던 기록은 다시 잰다
    todo = [u for u in dict.fromkeys(urls) if key_of(u) not in cache][:limit]
    if todo:
        with ThreadPoolExecutor(16) as pool:
            for url, value in zip(todo, pool.map(_fetch, todo)):
                cache[key_of(url)] = value or [-1]
    if prune:  # 지금 후보인 사진만 남김 (기록이 끝없이 커지지 않게)
        keep = {key_of(u) for u in urls}
        cache = {k: v for k, v in cache.items() if k in keep}
    CACHE.write_text(json.dumps(dict(sorted(cache.items())), separators=(",", ":")), encoding="utf-8")
    return {u: cache[key_of(u)] for u in urls if key_of(u) in cache}
