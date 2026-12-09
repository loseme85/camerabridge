"""매물 상세 페이지에서 상품 사진 주소를 여러 장 모은다 (사진 등급 대기열용, 2026-12-09).

크롤링은 대표 사진 1장(image_url)만 저장한다. 사진 한 장으로는 뒷면·윗면·렌즈 유리·마운트를 못 봐서, 평가할 때만
상세 페이지를 한 번 열어 사진을 더 모은다. 매장마다 화면이 달라 쉬운 것부터 차례로 시도한다:
  1. Shopify 상품 JSON (`/products/<handle>.js`)
  2. 페이지 안 JSON-LD Product의 image
  3. og:image 메타 태그
  4. 페이지의 <img>·data-* 주소 중 대표 사진과 같은 서버·같은 폴더 계열인 것
대표 사진을 맨 앞에 두고, 크기만 다른 같은 사진은 하나로 친다.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
from urllib.parse import urljoin, urlsplit

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
IMG_EXT = re.compile(r"\.(jpe?g|png|webp)(\?|$|/)", re.I)
NOT_PRODUCT = re.compile(r"logo|icon|banner|sprite|placeholder|payment|badge|flag|avatar|loading|blank|social|footer|header|_thumb_|/thumb/", re.I)
# 같은 사진의 크기 변형: _1200x1200, -300x300, .1200.1200, ?width=, /big/·/small/ 등
SIZE_BITS = re.compile(r"([_-]\d{2,4}x\d{0,4}|[_-]\d{2,4}x|\.\d{2,4}\.\d{2,4}(?=\.)|_(?:small|medium|large|grande|compact|master)|-scaled)", re.I)


def _get(url: str, timeout: int = 20) -> str:
    proc = subprocess.run(["curl", "-sL", "-m", str(timeout), "-A", UA, "-H", "Accept-Language: en", url],
                          capture_output=True, check=False)
    return proc.stdout.decode("utf-8", "replace") if proc.returncode == 0 else ""


def same_photo_key(url: str) -> str:
    """크기·쿼리만 다른 같은 사진을 하나로 묶는 열쇠 (파일 이름까지 다른 크기 변형은 받은 뒤 그림으로 한 번 더 거름)"""
    path = urlsplit(url).path.lower()
    path = re.sub(r"-[a-z]+_default(?=/)", "", path)  # Prestashop: /488520-large_default/이름.jpg
    path = re.sub(r"/(?:big|medium|small|tiny|large|thumb|thumbnail|zoom|extra|\d{2,4}x\d{2,4}(?:x\d)?)(?=/)", "", path)
    path = SIZE_BITS.sub("", path)
    return re.sub(r"\.(jpe?g|png|webp)$", "", path)


def _shopify(link: str) -> list[str]:
    parts = urlsplit(link)
    if "/products/" not in parts.path:
        return []
    raw = _get(f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}.js")
    try:
        data = json.loads(raw)
    except ValueError:
        return []
    return [("https:" + u if u.startswith("//") else u) for u in data.get("images") or [] if isinstance(u, str)]


def _jsonld(page: str) -> list[str]:
    out: list[str] = []
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(html.unescape(block.strip()))
        except ValueError:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop(0)
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                if "@graph" in node:
                    stack.extend(node["@graph"] if isinstance(node["@graph"], list) else [node["@graph"]])
                kind = node.get("@type")
                kinds = kind if isinstance(kind, list) else [kind]
                if "Product" in kinds:
                    img = node.get("image")
                    for one in img if isinstance(img, list) else [img]:
                        if isinstance(one, dict):
                            one = one.get("url") or one.get("contentUrl")
                        if isinstance(one, str):
                            out.append(one)
    return out


def _og(page: str) -> list[str]:
    return re.findall(r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)', page, re.I) + \
        re.findall(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', page, re.I)


def _folder(path: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"-[a-z]+_default", "", path))


def _page_imgs(page: str, main: str, base: str) -> list[str]:
    """페이지의 사진 주소 중 대표 사진과 같은 서버이고 폴더 앞부분이 같은 것"""
    main_parts = urlsplit(main)
    main_dir = main_parts.path.rsplit("/", 1)[0].lower()
    # 폴더 앞 두 단계까지 같으면 같은 상품 사진 계열로 본다 (cafe24: /web/product/big ↔ /web/product/extra/big,
    # Prestashop: /488520-large_default ↔ /488521-medium_default — 숫자·크기 이름은 빼고 비교)
    prefix = _folder("/".join(main_dir.split("/")[:3]))
    found = re.findall(r'(?:src|href|data-src|data-zoom-image|data-large_image|data-full|data-image|srcset)=["\']([^"\'\s,]+)', page, re.I)
    found += re.findall(r'"(https?:\\?/\\?/[^"]+?\.(?:jpe?g|png|webp)[^"]*)"', page, re.I)
    # cafe24 상세 설명의 스마트에디터 사진(네이버 사진 서버 등 다른 서버) — 서버가 달라도 받는다
    described = re.findall(r'ec-data-src=["\']([^"\']+)', page, re.I)
    out = [urljoin(base, u) for u in described if IMG_EXT.search(urlsplit(urljoin(base, u)).path + "?")]
    for url in found:
        url = html.unescape(url.replace("\\/", "/"))
        url = urljoin(base, url)
        parts = urlsplit(url)
        if not parts.netloc or parts.netloc != main_parts.netloc or not IMG_EXT.search(parts.path + ("?" if parts.query else "")):
            continue
        # 상세 설명에 넣은 사진 (cafe24 NNEditor 등 — 국내 매장은 실물 사진을 주로 여기 올림)
        if not _folder(parts.path.lower()).startswith(prefix) and "editor/" not in parts.path.lower():
            continue
        out.append(url)
    return out


def listing_photos(link: str, main: str, limit: int = 10) -> list[str]:
    """대표 사진(main)을 맨 앞에 두고 상세 페이지 사진을 최대 limit장"""
    candidates = _shopify(link)
    if len(candidates) < 2:
        page = _get(link)
        if page:
            base = link
            candidates += [urljoin(base, u) for u in _jsonld(page) + _og(page)]
            candidates += _page_imgs(page, main, base)
    out, keys = [main], {same_photo_key(main)}
    for url in candidates:
        if NOT_PRODUCT.search(url) or not IMG_EXT.search(urlsplit(url).path + "?"):
            continue
        key = same_photo_key(url)
        if key in keys:
            continue
        keys.add(key)
        out.append(url)
        if len(out) >= limit:
            break
    return out
