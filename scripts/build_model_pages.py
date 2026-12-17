"""모델별 시세 페이지(검색 노출용 정적 HTML)와 sitemap.xml을 만든다.

입력: data/derived/entity_summary_v1.json (모델 요약), data/derived/results_search_index_v1.json (매물), data/fx_rates.json
출력: ko/leica/<모델>/index.html · en/… · ja/… (언어별 같은 내용), 언어별 목록 ko/leica/index.html …, sitemap.xml
자동 수집 워크플로에서 build_entity_index.py 다음에 실행한다.

  python3 scripts/build_model_pages.py            # 저장소 루트에 씀
  python3 scripts/build_model_pages.py --out DIR  # 다른 곳에 (시험용)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from entity_catalog import krw_rates  # noqa: E402
from build_legal_pages import FOOTER_CSS, ICON_LINKS, footer  # noqa: E402

SUMMARY = ROOT / "data" / "derived" / "entity_summary_v1.json"
INDEX = ROOT / "data" / "derived" / "results_search_index_v1.json"
SITE = "https://camerabridge.io"
LANGS = ("ko", "en", "ja", "de", "fr", "it", "es", "pt", "zh-Hans", "zh-Hant")  # 2026-11-08 독일어·이탈리아어·스페인어·포르투갈어·중국어 2종, 2026-11-19 프랑스어 (Leica France occasions 클릭 3위인데 페이지 없음)
PATH = {l: l.lower() for l in LANGS}  # 주소: /zh-hans/leica/…
MIN_ACTIVE = 3           # 새 모델 페이지를 처음 공개할 때의 최소 판매 중 매물 수
MAX_PAGES = 400          # 신규 공개 후보의 상위 모델 수 (이미 공개한 주소는 별도로 유지)
PUBLISHED = ROOT / "data" / "derived" / "model_pages_published.json"
LASTMOD = ROOT / "data" / "derived" / "model_pages_lastmod.json"
# 2026-11-12 구글 서치 콘솔 404: 모델이 나뉘거나 이름이 바뀌어 사라진 옛 주소 → 가장 가까운 페이지로 넘김 (한 번 생기면 계속 유지)
REDIRECTS = ROOT / "data" / "derived" / "model_pages_redirects.json"  # 페이지별 내용 지문과 실제로 바뀐 날
# 2026-11-12 사장님: 모델 페이지로 들어온 사람이 판매 중 매물을 다 보게 — 개수 제한 없음 (싼 순)
DISPLAY_CURRENCY = {"ko": "KRW", "en": "USD", "ja": "JPY", "de": "EUR", "it": "EUR", "es": "EUR", "pt": "EUR", "fr": "EUR", "zh-Hans": "CNY", "zh-Hant": "HKD"}
# 잘못 연결됐을 가능성이 큰 매물은 페이지에서 뺀다: 대여 상품, 그 모델 B등급 기준가의 이 비율보다 싼 것
RENTAL = re.compile(r"\brental\b|\bfor rent\b|대여|렌탈|レンタル", re.I)
MIN_PRICE_RATIO = 0.35
# 2026-11-12 사장님: 'M6 시세'로 들어왔는데 범위 최대가 $31,233(외레순 기념판+Summilux 세트)라 일반 M6 값과 안 맞음
# → 한정판·기념판·희귀 사양·렌즈 세트는 위쪽 범위·설명 문구·답 문장에서 빼고, 목록 아래 따로 보여 줌 (매물은 다 보임)
SPECIAL = re.compile(r"limited|limitiert|limitata|limitada|限定|한정|\bedition\b|edizione|edici[oó]n|anniversar|jubil|\bjahre\b|周年|주년|기념|記念|"
                     r"commemorat|safari|사파리|サファリ|herm[eè]s|에르메스|エルメス|[aà] ?la ?carte|알라카르테|アラカルト|\bolive\b|올리브|オリーブ|"
                     r"\bLHSA\b|platin|플래티넘|플라티눔|プラチナ|\bgold\b|골드|ゴールド|\b\d{1,4}\s?(?:of|/)\s?\d{2,4}\s?(?:units|pcs|made|stück)", re.I)
REISSUE = re.compile(r"\(?\b(?:2022|2023|2024)\s+edition\)?", re.I)  # 'M6 black (2022 Edition)' = 리이슈 일반형
LENS_IN_TITLE = re.compile(r"summi|elmar|noctilux|summaron|hektor|thambar|nokton|ultron|voigtl|zeiss|planar|biogon|sonnar|"
                           r"\b\d{2,3}\s?mm\s*f\s?/?\d|\b\d{2,3}\s?/\s?\d(?:[.,]\d{1,2})?\b(?!\s?(?:\d|mm))|렌즈|レンズ", re.I)
SET_WORD = re.compile(r"\bset\b|\bkit\b|bundle|combo|セット|세트|\+|\bwith\b|\bw/|\bmit\b|\bcon\b|\bavec\b|付", re.I)
BODY_IN_TITLE = re.compile(r"\bM\s?-?(?:[2-9]|1[01])\b(?!\s?-?element)|\bM-?P\b|\bM-?A\b|\bCL\b|\bSL\d?\b|\bQ\d?\b|body|bodies|바디|ボディ|gehäuse", re.I)
FIXED_LENS_BODY = re.compile(r"^leica:body:(?:q|x|d-lux|v-lux|digilux|c-lux|minilux|cm|z2x|sofort|mini|c\d)")  # 렌즈 붙은 카메라: 제목의 렌즈 이름은 세트 아님
NOT_A_SET = re.compile(r"\b(?:for|per|für|pour)\s+(?:leica\s+)?M\s?\d+\w*|M3\s*(?:goggles|glasses|eyes)|goggles|glasses|眼鏡付?|メガネ付?|안경", re.I)  # 'Summicron 35 with M3 goggles' = 렌즈 한 버전
RARE_RATIO = 3  # 일반형 중간값의 3배 넘는 값은 희귀 사양으로 따로 (M3 블랙페인트 원판 $262,046, Summilux 50 블랙페인트 등)


def is_special(row: dict, page: dict, editions: set[str]) -> bool:
    """이 모델 페이지에서 한정판·기념판·세트로 따로 볼 매물인가"""
    if row["eids"] & editions:
        return True
    title = row["title"]
    if SPECIAL.search(REISSUE.sub("", title)):
        return True
    if page["kind"] == "Body":
        return not FIXED_LENS_BODY.match(page["id"]) and bool(LENS_IN_TITLE.search(title))
    title = NOT_A_SET.sub(" ", title)
    return bool(SET_WORD.search(title) and BODY_IN_TITLE.search(title))


def split_special(all_rows: list[dict], page: dict, editions: set[str]) -> tuple[list[dict], list[dict]]:
    """(일반형, 한정판·희귀 사양·세트). 페이지가 그 판 자체거나 일반형이 하나도 없으면 나누지 않음"""
    if page.get("edition") or SPECIAL.search(page["name"]):
        return all_rows, []
    specials = [r for r in all_rows if is_special(r, page, editions - {page["id"]})]
    ids = {id(r) for r in specials}
    rows = [r for r in all_rows if id(r) not in ids]
    if len(rows) >= 5:
        cap = rows[len(rows) // 2]["krw"] * RARE_RATIO
        rare = [r for r in rows if r["krw"] > cap]
        if rare:
            rows = [r for r in rows if r["krw"] <= cap]
            specials = sorted(specials + rare, key=lambda r: r["krw"])
    if not rows:
        return all_rows, []
    return rows, specials

# 판매처 이름 끝 '(나라)' → 나라 이름. 괄호가 없으면 한국 매장 (Leica Store Miami만 예외)
COUNTRY = {
    "한국": {"ko": "한국", "en": "Korea", "ja": "韓国"},
    "태국": {"ko": "태국", "en": "Thailand", "ja": "タイ"}, "라트비아": {"ko": "라트비아", "en": "Latvia", "ja": "ラトビア"},
    "남아공": {"ko": "남아공", "en": "South Africa", "ja": "南アフリカ"}, "브라질": {"ko": "브라질", "en": "Brazil", "ja": "ブラジル"},
    "아일랜드": {"ko": "아일랜드", "en": "Ireland", "ja": "アイルランド"}, "일본": {"ko": "일본", "en": "Japan", "ja": "日本"},
    "미국": {"ko": "미국", "en": "USA", "ja": "米国"}, "영국": {"ko": "영국", "en": "UK", "ja": "英国"},
    "독일": {"ko": "독일", "en": "Germany", "ja": "ドイツ"}, "프랑스": {"ko": "프랑스", "en": "France", "ja": "フランス"},
    "이탈리아": {"ko": "이탈리아", "en": "Italy", "ja": "イタリア"}, "네덜란드": {"ko": "네덜란드", "en": "Netherlands", "ja": "オランダ"},
    "덴마크": {"ko": "덴마크", "en": "Denmark", "ja": "デンマーク"}, "스위스": {"ko": "스위스", "en": "Switzerland", "ja": "スイス"},
    "스페인": {"ko": "스페인", "en": "Spain", "ja": "スペイン"}, "포르투갈": {"ko": "포르투갈", "en": "Portugal", "ja": "ポルトガル"},
    "오스트리아": {"ko": "오스트리아", "en": "Austria", "ja": "オーストリア"}, "핀란드": {"ko": "핀란드", "en": "Finland", "ja": "フィンランド"},
    "룩셈부르크": {"ko": "룩셈부르크", "en": "Luxembourg", "ja": "ルクセンブルク"}, "홍콩": {"ko": "홍콩", "en": "Hong Kong", "ja": "香港"},
    "싱가포르": {"ko": "싱가포르", "en": "Singapore", "ja": "シンガポール"}, "말레이시아": {"ko": "말레이시아", "en": "Malaysia", "ja": "マレーシア"},
    "아랍에미리트": {"ko": "아랍에미리트", "en": "UAE", "ja": "アラブ首長国連邦"}, "호주": {"ko": "호주", "en": "Australia", "ja": "オーストラリア"},
    "캐나다": {"ko": "캐나다", "en": "Canada", "ja": "カナダ"},
    "폴란드": {"ko": "폴란드", "en": "Poland", "ja": "ポーランド"},
    "뉴질랜드": {"ko": "뉴질랜드", "en": "New Zealand", "ja": "ニュージーランド"},
    "칠레": {"ko": "칠레", "en": "Chile", "ja": "チリ"},
    "그리스": {"ko": "그리스", "en": "Greece", "ja": "ギリシャ"},
    "노르웨이": {"ko": "노르웨이", "en": "Norway", "ja": "ノルウェー"},
    "벨기에": {"ko": "벨기에", "en": "Belgium", "ja": "ベルギー"},
    "스웨덴": {"ko": "스웨덴", "en": "Sweden", "ja": "スウェーデン"},
    "체코": {"ko": "체코", "en": "Czechia", "ja": "チェコ"},
    "헝가리": {"ko": "헝가리", "en": "Hungary", "ja": "ハンガリー"},
    "루마니아": {"ko": "루마니아", "en": "Romania", "ja": "ルーマニア"},
}
SOURCE_COUNTRY = {"Leica Store Miami": "미국"}
# 새 6개 언어 나라 이름 (de, it, es, pt, zh-Hans, zh-Hant 순서)
COUNTRY_NEW_LANGS = {'한국': ('Korea', 'Corea del Sud', 'Corea del Sur', 'Coreia do Sul', '韩国', '韓國'), '일본': ('Japan', 'Giappone', 'Japón', 'Japão', '日本', '日本'), '미국': ('USA', 'Stati Uniti', 'EE. UU.', 'EUA', '美国', '美國'), '영국': ('Vereinigtes Königreich', 'Regno Unito', 'Reino Unido', 'Reino Unido', '英国', '英國'), '독일': ('Deutschland', 'Germania', 'Alemania', 'Alemanha', '德国', '德國'), '프랑스': ('Frankreich', 'Francia', 'Francia', 'França', '法国', '法國'), '이탈리아': ('Italien', 'Italia', 'Italia', 'Itália', '意大利', '義大利'), '네덜란드': ('Niederlande', 'Paesi Bassi', 'Países Bajos', 'Países Baixos', '荷兰', '荷蘭'), '덴마크': ('Dänemark', 'Danimarca', 'Dinamarca', 'Dinamarca', '丹麦', '丹麥'), '스위스': ('Schweiz', 'Svizzera', 'Suiza', 'Suíça', '瑞士', '瑞士'), '스페인': ('Spanien', 'Spagna', 'España', 'Espanha', '西班牙', '西班牙'), '포르투갈': ('Portugal', 'Portogallo', 'Portugal', 'Portugal', '葡萄牙', '葡萄牙'), '오스트리아': ('Österreich', 'Austria', 'Austria', 'Áustria', '奥地利', '奧地利'), '핀란드': ('Finnland', 'Finlandia', 'Finlandia', 'Finlândia', '芬兰', '芬蘭'), '룩셈부르크': ('Luxemburg', 'Lussemburgo', 'Luxemburgo', 'Luxemburgo', '卢森堡', '盧森堡'), '홍콩': ('Hongkong', 'Hong Kong', 'Hong Kong', 'Hong Kong', '香港', '香港'), '싱가포르': ('Singapur', 'Singapore', 'Singapur', 'Singapura', '新加坡', '新加坡'), '말레이시아': ('Malaysia', 'Malesia', 'Malasia', 'Malásia', '马来西亚', '馬來西亞'), '아랍에미리트': ('VAE', 'Emirati Arabi Uniti', 'EAU', 'EAU', '阿联酋', '阿聯酋'), '호주': ('Australien', 'Australia', 'Australia', 'Austrália', '澳大利亚', '澳洲'), '캐나다': ('Kanada', 'Canada', 'Canadá', 'Canadá', '加拿大', '加拿大'), '폴란드': ('Polen', 'Polonia', 'Polonia', 'Polônia', '波兰', '波蘭'), '뉴질랜드': ('Neuseeland', 'Nuova Zelanda', 'Nueva Zelanda', 'Nova Zelândia', '新西兰', '紐西蘭'), '칠레': ('Chile', 'Cile', 'Chile', 'Chile', '智利', '智利'), '그리스': ('Griechenland', 'Grecia', 'Grecia', 'Grécia', '希腊', '希臘'), '노르웨이': ('Norwegen', 'Norvegia', 'Noruega', 'Noruega', '挪威', '挪威'), '벨기에': ('Belgien', 'Belgio', 'Bélgica', 'Bélgica', '比利时', '比利時'), '스웨덴': ('Schweden', 'Svezia', 'Suecia', 'Suécia', '瑞典', '瑞典'), '체코': ('Tschechien', 'Repubblica Ceca', 'Chequia', 'Chéquia', '捷克', '捷克'), '루마니아': ('Rumänien', 'Romania', 'Rumanía', 'Romênia', '罗马尼亚', '羅馬尼亞'), '헝가리': ('Ungarn', 'Ungheria', 'Hungría', 'Hungria', '匈牙利', '匈牙利'), '태국': ('Thailand', 'Thailandia', 'Tailandia', 'Tailândia', '泰国', '泰國'), '라트비아': ('Lettland', 'Lettonia', 'Letonia', 'Letónia', '拉脱维亚', '拉脫維亞'), '남아공': ('Südafrika', 'Sudafrica', 'Sudáfrica', 'África do Sul', '南非', '南非'), '브라질': ('Brasilien', 'Brasile', 'Brasil', 'Brasil', '巴西', '巴西'), '아일랜드': ('Irland', 'Irlanda', 'Irlanda', 'Irlanda', '爱尔兰', '愛爾蘭')}
for _ko, _names in COUNTRY_NEW_LANGS.items():
    COUNTRY.setdefault(_ko, {}).update(dict(zip(("de", "it", "es", "pt", "zh-Hans", "zh-Hant"), _names)))

T = {
    "ko": {
        "title": "{name} 중고 시세·매물 | 카메라브릿지",
        "title_from": "{name} 중고 시세 {low}부터 · 매물 {n}개 | 카메라브릿지",
        "q_price": "{name} 중고 가격은 얼마인가요?",
        "a_price": "지금 {countries}개 나라 {shops}개 매장에 {n}개가 올라와 있습니다. 판매 가격은 {low}부터 {high}까지, 중간값은 {median}입니다.",
        "a_sold": " 최근 팔린 매물 {k}개의 판매완료 직전 표시 가격 중간값은 {sold}입니다.",
        "q_where": "{name} 중고는 어느 나라가 가장 싼가요?",
        "a_where": "지금 나라별 최저가: {list}. 오늘 환율로 환산한 매장 표시 가격이며, 배송비·관세는 빠져 있습니다.",
        "related": "비슷한 모델", "sep": ", ",
        "new": "새 제품 정가 (라이카 영국)", "vs_new": "중고 B등급 / 정가", "vs_new_val": "정가의 {pct}%",
        "a_new": " 새 제품은 라이카 영국 공식 가격 {new}이고, 중고 B등급 시세는 그 {pct}% 수준입니다.",
        "desc": "{name} 중고 판매 중 {active}개 ({shops}개 매장), {range}. 한국·일본·유럽·미국 라이카 매장 매물과 판매완료 가격을 한곳에서.",
        "h1": "{name} 중고 시세", "active": "판매 중", "active_val": "{n}개 · {shops}개 매장",
        "range": "판매 중 가격", "sold": "팔린 매물 중간값", "sold_val": "{price} (팔린 매물 {n}개)",
        "sold_note": "판매완료로 바뀌기 직전에 본 표시 가격의 중간값입니다. 실제 거래 가격과 다를 수 있습니다.",
        "updated": "{time} 기준 · 가격은 매장 표시 가격을 오늘 환율로 원화 환산", "listings": "판매 중 매물 (싼 순)",
        "col_item": "매물", "col_shop": "매장", "col_cond": "상태", "col_price": "가격",
        "more": "카메라브릿지에서 {name} 전체 검색", "children": "세대·버전별", "parent": "전체 보기",
        "none": "지금 판매 중인 매물이 없습니다.", "index_title": "라이카 중고 카메라·렌즈 시세 · 모델별 | 카메라브릿지",
        "index_h1": "라이카 중고 카메라·렌즈 모델별 시세", "index_desc": "라이카 카메라·렌즈 모델별 중고 시세와 판매 중 매물.",
        "shops_h": "판매처별 가격", "col_count": "매물", "col_low": "최저가", "col_cur": "통화", "info_h": "모델 정보", "kind": "종류", "kind_Body": "카메라 바디", "kind_Lens": "렌즈", "mount": "마운트", "codes": "제품 코드", "bodies": "카메라 바디", "lenses": "렌즈", "aka": "다른 이름", "count": "{n}개", "home": "카메라브릿지", "list": "모델별 시세", "approx": "약 ",
    },
    "en": {
        "title": "{name} Used Price & Listings | Camera Bridge",
        "title_from": "{name} Used Price from {low} · {n} for Sale | Camera Bridge",
        "q_price": "How much is a used {name}?",
        "a_price": "Right now {n} are listed at {shops} shops in {countries} countries. Asking prices run from {low} to {high}, with a median of {median}.",
        "a_sold": " The last {k} that sold had a median final asking price of {sold}.",
        "q_where": "Where is a used {name} cheapest?",
        "a_where": "Cheapest by country right now: {list}. Shop prices converted at today's rate; shipping and import tax not included.",
        "related": "Similar models", "sep": ", ",
        "new": "New price (Leica UK)", "vs_new": "Used grade B vs new", "vs_new_val": "{pct}% of new",
        "a_new": " New, it costs {new} at Leica UK; a grade B used one runs about {pct}% of that.",
        "desc": "{active} used {name} listings from {shops} shops, {range}. Leica shops in Korea, Japan, Europe and the US, with sold prices, in one place.",
        "h1": "{name} used prices", "active": "For sale now", "active_val": "{n} listings · {shops} shops",
        "range": "Asking prices", "sold": "Sold median", "sold_val": "{price} ({n} sold listings)",
        "sold_note": "Median of the last asking price seen before a listing was marked sold. Actual sale prices may differ.",
        "updated": "As of {time} · shop prices converted to USD at today's rate", "listings": "For sale now (cheapest first)",
        "col_item": "Listing", "col_shop": "Shop", "col_cond": "Condition", "col_price": "Price",
        "more": "Search all {name} on Camera Bridge", "children": "By generation / version", "parent": "See all",
        "none": "No listings for sale right now.", "index_title": "Used Leica Cameras & Lenses: Prices by Model | Camera Bridge",
        "index_h1": "Used Leica cameras and lenses: prices by model", "index_desc": "Used prices and live listings for Leica cameras and lenses, by model.",
        "shops_h": "Prices by shop", "col_count": "Listings", "col_low": "Lowest", "col_cur": "Currency", "info_h": "Model info", "kind": "Type", "kind_Body": "Camera body", "kind_Lens": "Lens", "mount": "Mount", "codes": "Product codes", "bodies": "Camera bodies", "lenses": "Lenses", "aka": "Also known as", "count": "{n}", "home": "Camera Bridge", "list": "Prices by model", "approx": "≈ ",
    },
    "ja": {
        "title": "{name} 中古相場・在庫 | Camera Bridge",
        "title_from": "{name} 中古相場 {low}〜 · 在庫{n}点 | Camera Bridge",
        "q_price": "{name} の中古価格はいくら？",
        "a_price": "現在 {countries} か国 {shops} 店に {n} 点が出品されています。販売価格は {low} から {high}、中央値は {median} です。",
        "a_sold": " 最近販売済みになった {k} 点の、販売済み直前の表示価格の中央値は {sold} でした。",
        "q_where": "{name} の中古はどの国が安い？",
        "a_where": "現在の国別最安値：{list}。各店の表示価格を本日のレートで換算したもので、送料・関税は含みません。",
        "related": "似ているモデル", "sep": "、",
        "new": "新品価格（ライカ英国）", "vs_new": "中古B等級 / 新品", "vs_new_val": "新品の {pct}%",
        "a_new": " 新品はライカ英国の公式価格で {new}、中古B等級の相場はその約 {pct}% です。",
        "desc": "{name} の中古在庫 {active} 点（{shops} 店）、{range}。韓国・日本・欧州・米国のライカ取扱店の在庫と販売済み価格をまとめて。",
        "h1": "{name} 中古相場", "active": "販売中", "active_val": "{n} 点 · {shops} 店",
        "range": "販売価格", "sold": "販売済み中央値", "sold_val": "{price}（販売済み {n} 点）",
        "sold_note": "販売済みになる直前に確認した表示価格の中央値です。実際の取引価格とは異なる場合があります。",
        "updated": "{time} 時点 · 各店の表示価格を本日のレートで円換算", "listings": "販売中の在庫（安い順）",
        "col_item": "商品", "col_shop": "店舗", "col_cond": "状態", "col_price": "価格",
        "more": "Camera Bridge で {name} をすべて検索", "children": "世代・バージョン別", "parent": "すべて見る",
        "none": "現在販売中の在庫はありません。", "index_title": "ライカ 中古カメラ・レンズ相場 · モデル別 | Camera Bridge",
        "index_h1": "ライカ モデル別中古相場", "index_desc": "ライカのカメラ・レンズのモデル別中古相場と販売中の在庫。",
        "shops_h": "店舗別価格", "col_count": "在庫", "col_low": "最安値", "col_cur": "通貨", "info_h": "モデル情報", "kind": "種類", "kind_Body": "カメラボディ", "kind_Lens": "レンズ", "mount": "マウント", "codes": "製品コード", "bodies": "カメラボディ", "lenses": "レンズ", "aka": "別名", "count": "{n} 点", "home": "Camera Bridge", "list": "モデル別相場", "approx": "約",
    },
}

# 새 6개 언어 (2026-11-08)
T.update({'de': {'title': '{name} gebraucht: Preise & Angebote | Camera Bridge', 'title_from': '{name} gebraucht ab {low} · {n} Angebote | Camera Bridge', 'q_price': 'Was kostet eine gebrauchte {name}?', 'a_price': 'Aktuell sind {n} Stück bei {shops} Händlern in {countries} Ländern gelistet. Die Angebotspreise reichen von {low} bis {high}, der Median liegt bei {median}.', 'a_sold': ' Die letzten {k} verkauften Exemplare hatten einen mittleren letzten Angebotspreis von {sold}.', 'q_where': 'Wo ist eine gebrauchte {name} am günstigsten?', 'a_where': 'Günstigste Länder aktuell: {list}. Händlerpreise zum heutigen Kurs umgerechnet, ohne Versand und Einfuhrabgaben.', 'related': 'Ähnliche Modelle', 'sep': ', ', 'new': 'Neupreis (Leica UK)', 'vs_new': 'Gebraucht Zustand B / neu', 'vs_new_val': '{pct}% vom Neupreis', 'a_new': ' Neu kostet sie {new} bei Leica UK; gebraucht in Zustand B etwa {pct}% davon.', 'desc': '{active} gebrauchte {name} von {shops} Händlern, {range}. Leica-Händler in Korea, Japan, Europa und den USA mit Verkaufspreisen an einem Ort.', 'h1': '{name} gebraucht: Preise', 'active': 'Jetzt im Angebot', 'active_val': '{n} Angebote · {shops} Händler', 'range': 'Angebotspreise', 'sold': 'Median verkauft', 'sold_val': '{price} ({n} verkauft)', 'sold_note': 'Median des letzten Angebotspreises, bevor ein Angebot als verkauft markiert wurde. Tatsächliche Verkaufspreise können abweichen.', 'updated': 'Stand {time} · Händlerpreise zum heutigen Kurs in EUR umgerechnet', 'listings': 'Jetzt im Angebot (günstigste zuerst)', 'col_item': 'Angebot', 'col_shop': 'Händler', 'col_cond': 'Zustand', 'col_price': 'Preis', 'more': 'Alle {name} auf Camera Bridge suchen', 'children': 'Nach Generation / Version', 'parent': 'Alle ansehen', 'none': 'Derzeit keine Angebote.', 'index_title': 'Leica gebraucht: Kameras & Objektive, Preise nach Modell | Camera Bridge', 'index_h1': 'Leica Gebrauchtpreise nach Modell', 'index_desc': 'Gebrauchtpreise und aktuelle Angebote für Leica Kameras und Objektive, nach Modell.', 'shops_h': 'Preise nach Händler', 'col_count': 'Angebote', 'col_low': 'Günstigster', 'col_cur': 'Währung', 'info_h': 'Modellinfo', 'kind': 'Art', 'kind_Body': 'Kameragehäuse', 'kind_Lens': 'Objektiv', 'mount': 'Bajonett', 'codes': 'Bestellnummern', 'bodies': 'Kameragehäuse', 'lenses': 'Objektive', 'aka': 'Auch bekannt als', 'count': '{n}', 'home': 'Camera Bridge', 'list': 'Preise nach Modell', 'approx': '≈ ', 'lead': 'Gebrauchte {name}: Marktwert Zustand B {b}, {n} im Angebot bei {shops} Händlern (Stand {date}).'}, 'it': {'title': '{name} usata: prezzi e annunci | Camera Bridge', 'title_from': '{name} usata da {low} · {n} annunci | Camera Bridge', 'q_price': 'Quanto costa una {name} usata?', 'a_price': 'Al momento ce ne sono {n} in vendita in {shops} negozi di {countries} paesi. I prezzi vanno da {low} a {high}, con una mediana di {median}.', 'a_sold': ' Gli ultimi {k} venduti avevano un ultimo prezzo richiesto mediano di {sold}.', 'q_where': 'Dove costa meno una {name} usata?', 'a_where': 'Paesi più economici ora: {list}. Prezzi dei negozi convertiti al cambio di oggi, spedizione e dazi esclusi.', 'related': 'Modelli simili', 'sep': ', ', 'new': 'Prezzo nuovo (Leica UK)', 'vs_new': 'Usato grado B / nuovo', 'vs_new_val': '{pct}% del nuovo', 'a_new': ' Nuova costa {new} da Leica UK; usata in grado B circa il {pct}%.', 'desc': '{active} {name} usate da {shops} negozi, {range}. Negozi Leica in Corea, Giappone, Europa e USA, con prezzi di vendita, in un solo posto.', 'h1': '{name} usata: prezzi', 'active': 'In vendita ora', 'active_val': '{n} annunci · {shops} negozi', 'range': 'Prezzi richiesti', 'sold': 'Mediana venduti', 'sold_val': '{price} ({n} venduti)', 'sold_note': "Mediana dell'ultimo prezzo visto prima che l'annuncio fosse segnato come venduto. I prezzi reali possono differire.", 'updated': 'Aggiornato {time} · prezzi convertiti in EUR al cambio di oggi', 'listings': 'In vendita ora (dal più economico)', 'col_item': 'Annuncio', 'col_shop': 'Negozio', 'col_cond': 'Condizione', 'col_price': 'Prezzo', 'more': 'Cerca tutte le {name} su Camera Bridge', 'children': 'Per generazione / versione', 'parent': 'Vedi tutto', 'none': 'Nessun annuncio al momento.', 'index_title': 'Leica usate: fotocamere e obiettivi, prezzi per modello | Camera Bridge', 'index_h1': 'Prezzi Leica usate per modello', 'index_desc': "Prezzi dell'usato e annunci attuali di fotocamere e obiettivi Leica, per modello.", 'shops_h': 'Prezzi per negozio', 'col_count': 'Annunci', 'col_low': 'Minimo', 'col_cur': 'Valuta', 'info_h': 'Scheda modello', 'kind': 'Tipo', 'kind_Body': 'Corpo macchina', 'kind_Lens': 'Obiettivo', 'mount': 'Innesto', 'codes': 'Codici prodotto', 'bodies': 'Corpi macchina', 'lenses': 'Obiettivi', 'aka': 'Conosciuta anche come', 'count': '{n}', 'home': 'Camera Bridge', 'list': 'Prezzi per modello', 'approx': '≈ ', 'lead': '{name} usata: valore di mercato grado B {b}, {n} in vendita in {shops} negozi (al {date}).'}, 'es': {'title': '{name} usada: precios y anuncios | Camera Bridge', 'title_from': '{name} usada desde {low} · {n} anuncios | Camera Bridge', 'q_price': '¿Cuánto cuesta una {name} usada (de segunda mano)?', 'a_price': 'Ahora hay {n} a la venta en {shops} tiendas de {countries} países. Los precios van de {low} a {high}, con una mediana de {median}.', 'a_sold': ' Las últimas {k} vendidas tuvieron un último precio pedido mediano de {sold}.', 'q_where': '¿Dónde es más barata una {name} usada?', 'a_where': 'Países más baratos ahora: {list}. Precios de tienda convertidos al cambio de hoy, sin envío ni impuestos de importación.', 'related': 'Modelos similares', 'sep': ', ', 'new': 'Precio nueva (Leica UK)', 'vs_new': 'Usada grado B / nueva', 'vs_new_val': '{pct}% de la nueva', 'a_new': ' Nueva cuesta {new} en Leica UK; usada en grado B, cerca del {pct}%.', 'desc': '{active} {name} usadas (de segunda mano) de {shops} tiendas, {range}. Tiendas Leica de Corea, Japón, Europa y EE. UU., con precios de venta, en un solo lugar.', 'h1': '{name} usada: precios', 'active': 'A la venta ahora', 'active_val': '{n} anuncios · {shops} tiendas', 'range': 'Precios pedidos', 'sold': 'Mediana vendidas', 'sold_val': '{price} ({n} vendidas)', 'sold_note': 'Mediana del último precio visto antes de que el anuncio se marcara como vendido. El precio real puede variar.', 'updated': 'A {time} · precios convertidos a EUR al cambio de hoy', 'listings': 'A la venta ahora (más baratas primero)', 'col_item': 'Anuncio', 'col_shop': 'Tienda', 'col_cond': 'Estado', 'col_price': 'Precio', 'more': 'Buscar todas las {name} en Camera Bridge', 'children': 'Por generación / versión', 'parent': 'Ver todo', 'none': 'No hay anuncios ahora.', 'index_title': 'Leica usadas y de segunda mano: cámaras y objetivos por modelo | Camera Bridge', 'index_h1': 'Precios de Leica usadas por modelo', 'index_desc': 'Precios de segunda mano y anuncios actuales de cámaras y objetivos Leica, por modelo.', 'shops_h': 'Precios por tienda', 'col_count': 'Anuncios', 'col_low': 'Más barato', 'col_cur': 'Moneda', 'info_h': 'Ficha del modelo', 'kind': 'Tipo', 'kind_Body': 'Cuerpo de cámara', 'kind_Lens': 'Objetivo', 'mount': 'Montura', 'codes': 'Códigos de producto', 'bodies': 'Cuerpos de cámara', 'lenses': 'Objetivos', 'aka': 'También conocida como', 'count': '{n}', 'home': 'Camera Bridge', 'list': 'Precios por modelo', 'approx': '≈ ', 'lead': '{name} usada: valor de mercado grado B {b}, {n} a la venta en {shops} tiendas (a {date}).'}, 'pt': {'title': '{name} usada: preços e anúncios | Camera Bridge', 'title_from': '{name} usada (segunda mão) desde {low} · {n} anúncios | Camera Bridge', 'q_price': 'Quanto custa uma {name} usada (em segunda mão)?', 'a_price': 'Agora há {n} à venda em {shops} lojas de {countries} países. Os preços vão de {low} a {high}, com mediana de {median}.', 'a_sold': ' As últimas {k} vendidas tiveram um último preço pedido mediano de {sold}.', 'q_where': 'Onde uma {name} usada é mais barata?', 'a_where': 'Países mais baratos agora: {list}. Preços das lojas convertidos ao câmbio de hoje, sem frete nem impostos de importação.', 'related': 'Modelos semelhantes', 'sep': ', ', 'new': 'Preço nova (Leica UK)', 'vs_new': 'Usada grau B / nova', 'vs_new_val': '{pct}% da nova', 'a_new': ' Nova custa {new} na Leica UK; usada em grau B, cerca de {pct}%.', 'desc': '{active} {name} usadas (em segunda mão) de {shops} lojas, {range}. Lojas Leica na Coreia, Japão, Europa e EUA, com preços de venda, num só lugar.', 'h1': '{name} usada: preços', 'active': 'À venda agora', 'active_val': '{n} anúncios · {shops} lojas', 'range': 'Preços pedidos', 'sold': 'Mediana vendidas', 'sold_val': '{price} ({n} vendidas)', 'sold_note': 'Mediana do último preço visto antes de o anúncio ser marcado como vendido. O preço real pode variar.', 'updated': 'Em {time} · preços convertidos em EUR ao câmbio de hoje', 'listings': 'À venda agora (mais baratas primeiro)', 'col_item': 'Anúncio', 'col_shop': 'Loja', 'col_cond': 'Estado', 'col_price': 'Preço', 'more': 'Procurar todas as {name} na Camera Bridge', 'children': 'Por geração / versão', 'parent': 'Ver tudo', 'none': 'Nenhum anúncio agora.', 'index_title': 'Leica usadas em segunda mão: câmeras e objetivas por modelo | Camera Bridge', 'index_h1': 'Preços de Leica usadas por modelo', 'index_desc': 'Preços de usados e anúncios atuais de câmeras e objetivas Leica, por modelo.', 'shops_h': 'Preços por loja', 'col_count': 'Anúncios', 'col_low': 'Mais barato', 'col_cur': 'Moeda', 'info_h': 'Ficha do modelo', 'kind': 'Tipo', 'kind_Body': 'Corpo de câmera', 'kind_Lens': 'Objetiva', 'mount': 'Encaixe', 'codes': 'Códigos do produto', 'bodies': 'Corpos de câmera', 'lenses': 'Objetivas', 'aka': 'Também conhecida como', 'count': '{n}', 'home': 'Camera Bridge', 'list': 'Preços por modelo', 'approx': '≈ ', 'lead': '{name} usada: valor de mercado grau B {b}, {n} à venda em {shops} lojas (em {date}).'}, 'zh-Hans': {'title': '{name} 二手价格与在售 | Camera Bridge', 'title_from': '{name} 二手价格 {low} 起 · 在售 {n} 件 | Camera Bridge', 'q_price': '二手 {name} 多少钱？', 'a_price': '目前 {countries} 个国家的 {shops} 家店铺共有 {n} 件在售，售价从 {low} 到 {high}，中位数为 {median}。', 'a_sold': ' 最近售出的 {k} 件，售出前最后标价的中位数为 {sold}。', 'q_where': '二手 {name} 哪个国家最便宜？', 'a_where': '目前各国最低价：{list}。按今日汇率换算的店铺标价，不含运费和进口税。', 'related': '相似型号', 'sep': '、', 'new': '新品价格（徕卡英国）', 'vs_new': '二手 B 级 / 新品', 'vs_new_val': '新品的 {pct}%', 'a_new': ' 新品在徕卡英国官方售价 {new}，二手 B 级约为其 {pct}%。', 'desc': '二手 {name} 在售 {active} 件（{shops} 家店铺），{range}。汇集韩国、日本、欧洲、美国徕卡店铺的在售与成交价格。', 'h1': '{name} 二手行情', 'active': '在售', 'active_val': '{n} 件 · {shops} 家店铺', 'range': '在售价格', 'sold': '成交中位数', 'sold_val': '{price}（已售 {n} 件）', 'sold_note': '这是标记为已售前最后看到的标价中位数，可能与实际成交价不同。', 'updated': '{time} · 店铺标价按今日汇率换算为人民币', 'listings': '在售商品（价格从低到高）', 'col_item': '商品', 'col_shop': '店铺', 'col_cond': '成色', 'col_price': '价格', 'more': '在 Camera Bridge 搜索全部 {name}', 'children': '按代数 / 版本', 'parent': '查看全部', 'none': '目前没有在售商品。', 'index_title': '徕卡二手行情 · 按型号 | Camera Bridge', 'index_h1': '徕卡二手行情（按型号）', 'index_desc': '徕卡相机和镜头的二手行情与在售商品，按型号查看。', 'shops_h': '各店铺价格', 'col_count': '在售', 'col_low': '最低价', 'col_cur': '货币', 'info_h': '型号信息', 'kind': '类别', 'kind_Body': '相机机身', 'kind_Lens': '镜头', 'mount': '卡口', 'codes': '产品编号', 'bodies': '相机机身', 'lenses': '镜头', 'aka': '别名', 'count': '{n} 件', 'home': 'Camera Bridge', 'list': '按型号行情', 'approx': '约', 'lead': '二手 {name}：B 级市场价 {b}，{shops} 家店铺在售 {n} 件（{date}）。'}, 'zh-Hant': {'title': '{name} 二手價格與在售 | Camera Bridge', 'title_from': '{name} 二手價格 {low} 起 · 在售 {n} 件 | Camera Bridge', 'q_price': '二手 {name} 多少錢？', 'a_price': '目前 {countries} 個國家的 {shops} 家店鋪共有 {n} 件在售，售價從 {low} 到 {high}，中位數為 {median}。', 'a_sold': ' 最近售出的 {k} 件，售出前最後標價的中位數為 {sold}。', 'q_where': '二手 {name} 哪個國家最便宜？', 'a_where': '目前各國最低價：{list}。按今日匯率換算的店鋪標價，不含運費和進口稅。', 'related': '相似型號', 'sep': '、', 'new': '新品價格（徠卡英國）', 'vs_new': '二手 B 級 / 新品', 'vs_new_val': '新品的 {pct}%', 'a_new': ' 新品在徠卡英國官方售價 {new}，二手 B 級約為其 {pct}%。', 'desc': '二手 {name} 在售 {active} 件（{shops} 家店鋪），{range}。匯集韓國、日本、歐洲、美國徠卡店鋪的在售與成交價格。', 'h1': '{name} 二手行情', 'active': '在售', 'active_val': '{n} 件 · {shops} 家店鋪', 'range': '在售價格', 'sold': '成交中位數', 'sold_val': '{price}（已售 {n} 件）', 'sold_note': '這是標記為已售前最後看到的標價中位數，可能與實際成交價不同。', 'updated': '{time} · 店鋪標價按今日匯率換算為港幣', 'listings': '在售商品（價格由低到高）', 'col_item': '商品', 'col_shop': '店鋪', 'col_cond': '成色', 'col_price': '價格', 'more': '在 Camera Bridge 搜尋全部 {name}', 'children': '按代數 / 版本', 'parent': '查看全部', 'none': '目前沒有在售商品。', 'index_title': '徠卡二手行情 · 按型號 | Camera Bridge', 'index_h1': '徠卡二手行情（按型號）', 'index_desc': '徠卡相機和鏡頭的二手行情與在售商品，按型號查看。', 'shops_h': '各店鋪價格', 'col_count': '在售', 'col_low': '最低價', 'col_cur': '貨幣', 'info_h': '型號資訊', 'kind': '類別', 'kind_Body': '相機機身', 'kind_Lens': '鏡頭', 'mount': '卡口', 'codes': '產品編號', 'bodies': '相機機身', 'lenses': '鏡頭', 'aka': '別名', 'count': '{n} 件', 'home': 'Camera Bridge', 'list': '按型號行情', 'approx': '約', 'lead': '二手 {name}：B 級市場價 {b}，{shops} 家店鋪在售 {n} 件（{date}）。'}})
# 한정판·희귀 사양·세트 따로 보기 문구 (2026-11-12)
X = {
    "ko": {"range_note": "일반형 기준 · 한정판·희귀 사양·세트 {n}개는 아래 따로", "special_h": "한정판·기념판·희귀 사양·렌즈 세트 (싼 순)"},
    "en": {"range_note": "Standard models · {n} limited editions, rare versions & sets listed separately below", "special_h": "Limited editions, rare versions & sets (cheapest first)"},
    "ja": {"range_note": "通常品のみ · 限定品・希少仕様・セット {n} 点は下に別掲", "special_h": "限定品・記念モデル・希少仕様・レンズセット（安い順）"},
    "de": {"range_note": "Nur Standardmodelle · {n} Sondereditionen, seltene Versionen & Sets unten separat", "special_h": "Sondereditionen, seltene Versionen & Sets (günstigste zuerst)"},
    "it": {"range_note": "Solo modelli standard · {n} edizioni limitate, versioni rare e set qui sotto", "special_h": "Edizioni limitate, versioni rare e set (dal più economico)"},
    "es": {"range_note": "Solo modelos estándar · {n} ediciones limitadas, versiones raras y kits abajo", "special_h": "Ediciones limitadas, versiones raras y kits (más baratos primero)"},
    "pt": {"range_note": "Só modelos padrão · {n} edições limitadas, versões raras e kits abaixo", "special_h": "Edições limitadas, versões raras e kits (mais baratos primeiro)"},
    "zh-Hans": {"range_note": "仅标准版 · {n} 件限量版、稀有版本和套装另列于下方", "special_h": "限量版、纪念版、稀有版本和镜头套装（价格从低到高）"},
    "zh-Hant": {"range_note": "僅標準版 · {n} 件限量版、稀有版本和套裝另列於下方", "special_h": "限量版、紀念版、稀有版本和鏡頭套裝（價格由低到高）"},
}
# 첫 줄 한 줄 답 (AI 검색·검색엔진이 인용하기 쉬운 숫자 문장)
for _l, _v in {'ko': '{name} 중고: B등급 시세 {b}, {shops}개 매장에 {n}개 판매 중 ({date} 기준).', 'en': 'Used {name}: grade B market value {b}, {n} for sale at {shops} shops (as of {date}).', 'ja': '中古 {name}：B等級の相場 {b}、{shops} 店で {n} 点販売中（{date} 時点）。'}.items():
    T[_l]["lead"] = _v

# 숫자 칸 바로 밑 큰 버튼: 모델 페이지로 들어온 손님 98명 중 3명만 검색 화면으로 넘어와서 (2026-11-12 사장님)
CTA = {'ko': ('전 세계 매물 {n}개 전부 보기', '사진 · 등급(S~D) · 내 나라까지 배송비·관세 포함 예상 총액으로 비교'), 'en': ('See all {n} listings worldwide', 'Photos · condition grades (S–D) · estimated total to your country with shipping and duties'), 'ja': ('世界中の在庫 {n} 点をすべて見る', '写真 · 状態ランク（S〜D）· 送料・関税込みの到着予想総額で比較'), 'de': ('Alle {n} Angebote weltweit ansehen', 'Fotos · Zustandsnoten (S–D) · geschätzter Gesamtpreis inkl. Versand und Zoll in dein Land'), 'it': ('Vedi tutti i {n} annunci nel mondo', 'Foto · gradi di condizione (S–D) · totale stimato nel tuo paese con spedizione e dazi'), 'es': ('Ver los {n} anuncios de todo el mundo', 'Fotos · grados de estado (S–D) · total estimado a tu país con envío e impuestos'), 'pt': ('Ver todos os {n} anúncios do mundo', 'Fotos · graus de estado (S–D) · total estimado até o seu país com frete e impostos'), 'zh-Hans': ('查看全球全部 {n} 件在售', '照片 · 成色等级（S–D）· 含运费和关税的到手预估总价'), 'zh-Hant': ('查看全球全部 {n} 件在售', '照片 · 成色等級（S–D）· 含運費和關稅的到手預估總價')}

CSS = """
:root{--bg:#ffffff;--text:#212529;--soft:#495057;--muted:#868e96;--border:#E6EAED;--accent:#1f4a3a;--row:#F2F4F6}
@media not all{:root{--bg:#141617;--text:#e8eaea;--soft:#a9afb2;--muted:#7d8488;--border:#2c3133;--accent:#8cc5ad;--row:#1b1e1f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 "Jost","Noto Sans KR",system-ui,-apple-system,"Segoe UI","Malgun Gothic",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:960px;margin:0 auto;padding:24px 16px 64px}
nav{font-size:13px;color:var(--muted);margin-bottom:20px}
nav a{color:var(--soft)}
h1{font:500 34px/1.2 "EB Garamond","Noto Sans KR",Georgia,serif;margin:0 0 6px;letter-spacing:-.005em}
h2{font-family:"EB Garamond","Noto Sans KR",Georgia,serif;font-weight:500}
.ko-name{color:var(--soft);margin:0 0 20px}
.lead{font-size:16px;margin:0 0 18px}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0;margin:0 0 8px;border-top:1px solid var(--border)}
dl div{padding:12px 0;border-bottom:1px solid var(--border)}
dt{font-size:13px;color:var(--muted)}
dd{margin:2px 0 0;font-size:18px;font-weight:600}
dd.small{font-size:14px;font-weight:400}
.note{font-size:13px;color:var(--muted);margin:8px 0 28px}
h2{font-size:17px;margin:32px 0 10px}
.table{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-weight:500;color:var(--muted);border-bottom:1px solid var(--border);padding:8px 8px 8px 0}
td{border-bottom:1px solid var(--border);padding:8px 8px 8px 0;vertical-align:top}
td.price,th.price{text-align:right;white-space:nowrap;padding-right:0}
td .orig{display:block;font-size:12px;color:var(--muted)}
a{color:var(--accent)}
.more{display:inline-block;margin-top:20px;padding:10px 14px;border:1px solid var(--accent);text-decoration:none}
.cta{display:flex;align-items:center;justify-content:space-between;gap:16px;margin:16px 0 6px;padding:16px 20px;background:var(--text);color:var(--bg);text-decoration:none}
.cta b{display:block;font-size:17px;font-weight:600}
.cta small{display:block;font-size:13px;opacity:.75;margin-top:3px}
.cta i{font-style:normal;font-size:22px}
ul.links{padding-left:18px}
ul.links li{margin:4px 0}
ul.links span{color:var(--muted);font-size:13px}
"""

# 비교 페이지 (2026-11-19 사장님 '가능하다면 제공하자'): 쌍은 구글 트렌드(5년, 전 세계)에서 실제로 'A vs B'로 찾는 것만
# 숫자는 그 모델 관련 검색어 중 비교 검색어의 관심도(0~100), 급상승은 Breakout. 둘 다 모델 페이지가 있을 때만 만든다.
# 주소 /<lang>/leica/compare/<a>-vs-<b>/
COMPARE_PAIRS = [
    ("leica:body:q", "leica:body:q2"),           # leica q vs q2 35 (+170%)
    ("leica:body:q2", "leica:body:q3"),          # leica q2 vs q3 23 (+3,000%)
    ("leica:body:q3", "leica:body:q3-43"),       # leica q3 vs q3 43 100 (Breakout)
    ("leica:body:m11", "leica:body:q3"),         # leica m11 vs q3 15 (Breakout)
    ("leica:body:m6", "leica:body:mp-film"),     # leica m6 vs mp 71 (+90%)
    ("leica:body:m6", "leica:body:m7"),          # leica m6 vs m7 52
    ("leica:body:m8", "leica:body:m9"),          # leica m8 vs m9 43
    ("leica:body:m9", "leica:body:m240"),        # leica m9 vs m240 45
    ("leica:body:m9", "leica:body:m10"),         # leica m9 vs m10 28
    ("leica:body:m9", "leica:body:m9-p"),        # 트렌드엔 없음 — 대화창 예시 질문 (사장님)
    ("leica:body:m240", "leica:body:m10"),       # leica m240 vs m10 100
    ("leica:body:m11", "leica:body:m10"),        # leica m11 vs m10 31 (Breakout)
    ("leica:body:m11", "leica:body:m11-p"),      # leica m11 vs m11p 7 (Breakout)
    ("leica:body:sl601", "leica:body:sl2"),      # leica sl vs sl2 41
    ("leica:body:sl3", "leica:body:sl3-s"),      # leica sl3 vs sl3s 15 (Breakout)
    ("leica:body:x2", "leica:body:x1"),          # leica x2 vs x1 24
]
SPECS = ROOT / "data" / "derived" / "specs_v1.json"
# 사양 값은 한국어로만 저장돼 있어(catalog/specs.py) 다른 언어에서는 한글이 없는 값(연도·화소·무게·셔터 속도 등)만 보여 준다
COMPARE_FIELDS = ["years", "kind", "mount", "sensor_mp", "sensor", "mono", "finder", "framelines", "meter", "shutter",
                  "top_speed", "flash_ttl", "ibis", "video", "battery", "weight_g", "note"]
C = {
    "ko": {"title": "{a} vs {b} 중고 시세·사양 비교 | 카메라브릿지", "h1": "{a} vs {b} 중고 시세·사양 비교",
           "desc": "{a}와 {b}의 중고 B등급 시세, 판매 중 매물 수, 최저가, 사양 차이를 한눈에. 한국·일본·유럽·미국 라이카 매장 기준.",
           "lead": "중고 B등급 시세: {a} {pa} · {b} {pb} (차이 {diff}). 지금 판매 중: {a} {na}개 · {b} {nb}개 ({date} 기준).",
           "price_h": "중고 시세 비교", "spec_h": "사양 비교", "b": "B등급 시세", "low": "최저가", "model_h": "모델별 시세 페이지",
           "see": "{name} 중고 시세 전체 보기", "compare_h": "비교", "index_h": "모델 비교", "yes": "있음", "no": "없음",
           "f": {"years": "출시", "kind": "종류", "mount": "마운트·렌즈", "sensor_mp": "화소", "sensor": "센서", "mono": "흑백 전용", "finder": "파인더", "framelines": "프레임라인", "meter": "노출계", "shutter": "셔터", "top_speed": "최고 셔터 속도", "flash_ttl": "TTL 플래시", "ibis": "손떨림 보정", "video": "동영상", "battery": "배터리", "weight_g": "무게", "note": "특징"}},
    "en": {"title": "{a} vs {b}: Used Price & Specs Compared | Camera Bridge", "h1": "{a} vs {b}: used prices and specs",
           "desc": "{a} vs {b}: grade B used market value, listings for sale, lowest price and spec differences, from Leica shops in Korea, Japan, Europe and the US.",
           "lead": "Grade B used market value: {a} {pa}, {b} {pb} — a {diff} difference. For sale now: {a} {na}, {b} {nb} (as of {date}).",
           "price_h": "Used prices", "spec_h": "Specs", "b": "Grade B market value", "low": "Lowest price", "model_h": "Model price pages",
           "see": "All {name} used prices", "compare_h": "Compare", "index_h": "Model comparisons", "yes": "Yes", "no": "No",
           "f": {"years": "Years", "kind": "Type", "mount": "Mount / lens", "sensor_mp": "Resolution", "sensor": "Sensor", "mono": "Monochrome", "finder": "Viewfinder", "framelines": "Framelines", "meter": "Light meter", "shutter": "Shutter", "top_speed": "Top shutter speed", "flash_ttl": "TTL flash", "ibis": "Stabilization", "video": "Video", "battery": "Battery", "weight_g": "Weight", "note": "Notes"}},
    "ja": {"title": "{a} vs {b} 中古相場・仕様比較 | Camera Bridge", "h1": "{a} vs {b} 中古相場・仕様比較",
           "desc": "{a} と {b} の中古B等級相場、販売中の在庫数、最安値、仕様の違いを比較。韓国・日本・欧州・米国のライカ取扱店から。",
           "lead": "中古B等級の相場は {a} {pa}、{b} {pb}、差は {diff}。販売中：{a} {na} 点、{b} {nb} 点（{date} 時点）。",
           "price_h": "中古相場の比較", "spec_h": "仕様の比較", "b": "B等級の相場", "low": "最安値", "model_h": "モデル別相場ページ",
           "see": "{name} の中古相場をすべて見る", "compare_h": "比較", "index_h": "モデル比較", "yes": "あり", "no": "なし",
           "f": {"years": "発売", "kind": "種類", "mount": "マウント・レンズ", "sensor_mp": "画素数", "sensor": "センサー", "mono": "モノクローム", "finder": "ファインダー", "framelines": "ブライトフレーム", "meter": "露出計", "shutter": "シャッター", "top_speed": "最高シャッター速度", "flash_ttl": "TTL フラッシュ", "ibis": "手ブレ補正", "video": "動画", "battery": "電池", "weight_g": "重さ", "note": "特徴"}},
    "de": {"title": "{a} vs. {b}: Gebrauchtpreise & Daten im Vergleich | Camera Bridge", "h1": "{a} vs. {b}: Gebrauchtpreise und Daten",
           "desc": "{a} vs. {b}: Marktwert gebraucht (Zustand B), Angebote, günstigster Preis und Unterschiede bei den Daten – von Leica-Händlern in Korea, Japan, Europa und den USA.",
           "lead": "Marktwert gebraucht in Zustand B: {a} {pa}, {b} {pb} – {diff} Unterschied. Jetzt im Angebot: {a} {na}, {b} {nb} (Stand {date}).",
           "price_h": "Gebrauchtpreise", "spec_h": "Technische Daten", "b": "Marktwert Zustand B", "low": "Günstigster Preis", "model_h": "Preisseiten der Modelle",
           "see": "Alle Gebrauchtpreise der {name}", "compare_h": "Vergleichen", "index_h": "Modellvergleiche", "yes": "Ja", "no": "Nein",
           "f": {"years": "Baujahre", "kind": "Art", "mount": "Bajonett / Objektiv", "sensor_mp": "Auflösung", "sensor": "Sensor", "mono": "Monochrom", "finder": "Sucher", "framelines": "Leuchtrahmen", "meter": "Belichtungsmesser", "shutter": "Verschluss", "top_speed": "Kürzeste Verschlusszeit", "flash_ttl": "TTL-Blitz", "ibis": "Bildstabilisierung", "video": "Video", "battery": "Batterie", "weight_g": "Gewicht", "note": "Besonderheiten"}},
    "it": {"title": "{a} vs {b}: prezzi dell'usato e caratteristiche | Camera Bridge", "h1": "{a} vs {b}: prezzi dell'usato e caratteristiche",
           "desc": "{a} vs {b}: valore di mercato dell'usato in grado B, annunci, prezzo minimo e differenze tecniche, dai negozi Leica di Corea, Giappone, Europa e USA.",
           "lead": "Valore di mercato dell'usato in grado B: {a} {pa}, {b} {pb}, una differenza di {diff}. In vendita ora: {a} {na}, {b} {nb} (al {date}).",
           "price_h": "Prezzi dell'usato", "spec_h": "Caratteristiche", "b": "Valore grado B", "low": "Prezzo minimo", "model_h": "Pagine dei modelli",
           "see": "Tutti i prezzi dell'usato di {name}", "compare_h": "Confronta", "index_h": "Confronti tra modelli", "yes": "Sì", "no": "No",
           "f": {"years": "Anni", "kind": "Tipo", "mount": "Innesto / obiettivo", "sensor_mp": "Risoluzione", "sensor": "Sensore", "mono": "Monocromatica", "finder": "Mirino", "framelines": "Cornici", "meter": "Esposimetro", "shutter": "Otturatore", "top_speed": "Tempo più veloce", "flash_ttl": "Flash TTL", "ibis": "Stabilizzazione", "video": "Video", "battery": "Batteria", "weight_g": "Peso", "note": "Note"}},
    "es": {"title": "{a} vs {b}: precios de segunda mano y especificaciones | Camera Bridge", "h1": "{a} vs {b}: precios de segunda mano y especificaciones",
           "desc": "{a} vs {b}: valor de mercado usada en grado B, anuncios, precio más bajo y diferencias técnicas, de tiendas Leica de Corea, Japón, Europa y EE. UU.",
           "lead": "Valor de mercado usada en grado B: {a} {pa}, {b} {pb}, una diferencia de {diff}. A la venta ahora: {a} {na}, {b} {nb} (a {date}).",
           "price_h": "Precios de segunda mano", "spec_h": "Especificaciones", "b": "Valor grado B", "low": "Precio más bajo", "model_h": "Páginas de cada modelo",
           "see": "Todos los precios de {name} usada", "compare_h": "Comparar", "index_h": "Comparativas de modelos", "yes": "Sí", "no": "No",
           "f": {"years": "Años", "kind": "Tipo", "mount": "Montura / objetivo", "sensor_mp": "Resolución", "sensor": "Sensor", "mono": "Monocromo", "finder": "Visor", "framelines": "Marcos", "meter": "Fotómetro", "shutter": "Obturador", "top_speed": "Velocidad máxima", "flash_ttl": "Flash TTL", "ibis": "Estabilización", "video": "Vídeo", "battery": "Batería", "weight_g": "Peso", "note": "Notas"}},
    "pt": {"title": "{a} vs {b}: preços em segunda mão e especificações | Camera Bridge", "h1": "{a} vs {b}: preços usados e especificações",
           "desc": "{a} vs {b}: valor de mercado usada (em segunda mão) grau B, anúncios, preço mais baixo e diferenças técnicas, de lojas Leica na Coreia, Japão, Europa e EUA.",
           "lead": "Valor de mercado usada em grau B: {a} {pa}, {b} {pb}, uma diferença de {diff}. À venda agora: {a} {na}, {b} {nb} (em {date}).",
           "price_h": "Preços usados", "spec_h": "Especificações", "b": "Valor grau B", "low": "Preço mais baixo", "model_h": "Páginas de cada modelo",
           "see": "Todos os preços da {name} usada", "compare_h": "Comparar", "index_h": "Comparações de modelos", "yes": "Sim", "no": "Não",
           "f": {"years": "Anos", "kind": "Tipo", "mount": "Encaixe / objetiva", "sensor_mp": "Resolução", "sensor": "Sensor", "mono": "Monocromática", "finder": "Visor", "framelines": "Molduras", "meter": "Fotômetro", "shutter": "Obturador", "top_speed": "Velocidade máxima", "flash_ttl": "Flash TTL", "ibis": "Estabilização", "video": "Vídeo", "battery": "Bateria", "weight_g": "Peso", "note": "Notas"}},
    "zh-Hans": {"title": "{a} vs {b} 二手价格与规格对比 | Camera Bridge", "h1": "{a} vs {b} 二手价格与规格对比",
           "desc": "{a} 与 {b} 的二手 B 级行情、在售数量、最低价和规格差异。汇集韩国、日本、欧洲、美国徕卡店铺。",
           "lead": "二手 B 级行情：{a} {pa}，{b} {pb}，相差 {diff}。目前在售：{a} {na} 件，{b} {nb} 件（{date}）。",
           "price_h": "二手价格对比", "spec_h": "规格对比", "b": "B 级行情", "low": "最低价", "model_h": "各型号行情页",
           "see": "查看 {name} 全部二手行情", "compare_h": "对比", "index_h": "型号对比", "yes": "有", "no": "无",
           "f": {"years": "年份", "kind": "类别", "mount": "卡口 / 镜头", "sensor_mp": "像素", "sensor": "传感器", "mono": "黑白", "finder": "取景器", "framelines": "取景框线", "meter": "测光表", "shutter": "快门", "top_speed": "最高快门速度", "flash_ttl": "TTL 闪光", "ibis": "防抖", "video": "视频", "battery": "电池", "weight_g": "重量", "note": "特点"}},
    "zh-Hant": {"title": "{a} vs {b} 二手價格與規格比較 | Camera Bridge", "h1": "{a} vs {b} 二手價格與規格比較",
           "desc": "{a} 與 {b} 的二手 B 級行情、在售數量、最低價和規格差異。匯集韓國、日本、歐洲、美國徠卡店鋪。",
           "lead": "二手 B 級行情：{a} {pa}，{b} {pb}，相差 {diff}。目前在售：{a} {na} 件，{b} {nb} 件（{date}）。",
           "price_h": "二手價格比較", "spec_h": "規格比較", "b": "B 級行情", "low": "最低價", "model_h": "各型號行情頁",
           "see": "查看 {name} 全部二手行情", "compare_h": "比較", "index_h": "型號比較", "yes": "有", "no": "無",
           "f": {"years": "年份", "kind": "類別", "mount": "卡口 / 鏡頭", "sensor_mp": "像素", "sensor": "感光元件", "mono": "黑白", "finder": "觀景窗", "framelines": "框線", "meter": "測光表", "shutter": "快門", "top_speed": "最高快門速度", "flash_ttl": "TTL 閃光", "ibis": "防手震", "video": "影片", "battery": "電池", "weight_g": "重量", "note": "特點"}},
}

# 비교 페이지 시세 흐름 (2026-11-19 사장님 '붙여보자'): data/dealer/price_weekly.json → build_dealer_data.price_trend
for _l, (_h, _lead, _up, _down, _same, _col, _gap, _note) in {'ko': ('시세 흐름', '{since}부터 {a} {ca}, {b} {cb}. 두 모델 차이: {d0} → {d1} ({verb}).', '늘어남', '줄어듦', '거의 그대로', '주', '차이', '매장 표시 가격 기준 추정치입니다. 같은 매장끼리 주마다 가격 변화를 이어 붙였고, 지금 B등급 시세에 맞췄습니다. 새로 붙은 매장과 환율은 흐름에 넣지 않습니다.'), 'en': ('Price trend', 'Since {since}: {a} {ca}, {b} {cb}. The gap between them {verb} from {d0} to {d1}.', 'widened', 'narrowed', 'held', 'Week of', 'Gap', "Estimated from shop asking prices: week-to-week changes at the same shops, chained and scaled to today's grade B value. Newly added shops and exchange rates don't move the trend."), 'ja': ('相場の推移', '{since} から {a} {ca}、{b} {cb}。両モデルの差は {d0} から {d1} に{verb}。', '広がりました', '縮まりました', '変わりません', '週', '差', '各店の表示価格からの推定値です。同じ店どうしの週ごとの変化をつなぎ、現在のB等級相場に合わせました。新しく加わった店や為替は推移に含めません。'), 'de': ('Preisentwicklung', 'Seit {since}: {a} {ca}, {b} {cb}. Der Abstand hat sich von {d0} auf {d1} {verb}.', 'vergrößert', 'verringert', 'kaum verändert', 'Woche', 'Abstand', 'Schätzung aus Händlerpreisen: Wochenveränderungen bei denselben Händlern, verkettet und auf den heutigen Marktwert (Zustand B) skaliert. Neue Händler und Wechselkurse bewegen den Verlauf nicht.'), 'it': ('Andamento dei prezzi', 'Da {since}: {a} {ca}, {b} {cb}. La differenza è {verb} da {d0} a {d1}.', 'aumentata', 'diminuita', 'rimasta stabile', 'Settimana', 'Differenza', "Stima dai prezzi dei negozi: variazioni settimanali negli stessi negozi, concatenate e riportate al valore attuale in grado B. Nuovi negozi e cambi non spostano l'andamento."), 'es': ('Evolución del precio', 'Desde {since}: {a} {ca}, {b} {cb}. La diferencia {verb} de {d0} a {d1}.', 'creció', 'se redujo', 'se mantuvo', 'Semana', 'Diferencia', 'Estimación a partir de precios de tiendas: cambios semanales en las mismas tiendas, encadenados y ajustados al valor actual en grado B. Las tiendas nuevas y el tipo de cambio no mueven la tendencia.'), 'pt': ('Evolução do preço', 'Desde {since}: {a} {ca}, {b} {cb}. A diferença {verb} de {d0} para {d1}.', 'aumentou', 'diminuiu', 'manteve-se', 'Semana', 'Diferença', 'Estimativa a partir de preços das lojas: variações semanais nas mesmas lojas, encadeadas e ajustadas ao valor atual em grau B. Lojas novas e câmbio não alteram a tendência.'), 'zh-Hans': ('价格走势', '自 {since} 起：{a} {ca}，{b} {cb}。两者差价从 {d0} {verb}到 {d1}。', '扩大', '缩小', '维持', '周', '差价', '根据店铺标价估算：同一店铺每周价格变化连乘，并按当前 B 级行情换算。新加入的店铺和汇率不影响走势。'), 'zh-Hant': ('價格走勢', '自 {since} 起：{a} {ca}，{b} {cb}。兩者差價從 {d0} {verb}到 {d1}。', '擴大', '縮小', '維持', '週', '差價', '根據店鋪標價估算：同一店鋪每週價格變化連乘，並按目前 B 級行情換算。新加入的店鋪和匯率不影響走勢。')}.items():
    C[_l].update({"trend_h": _h, "trend_lead": _lead, "trend_up": _up, "trend_down": _down, "trend_same": _same, "trend_col": _col, "trend_gap": _gap, "trend_note": _note})

TREND_MIN_N = 3  # 그 주 두 모델 모두 매물이 이만큼 있어야 흐름 시작 (7월 전엔 매장 6곳뿐이라 흔들림)


def pct_text(r: float) -> str:
    return f"{(r - 1) * 100:+.0f}%"


def compare_trend(series_a: list, series_b: list, weeks: list[str], b_a: float, b_b: float) -> list[tuple[str, float, float]]:
    """두 모델 주별 지수 → [(주, A 추정 시세, B 추정 시세)] 달마다 첫 주 + 마지막 주. 지금 B등급 시세에 맞춤"""
    ia = {i: (v, n) for i, v, n in series_a}
    ib = {i: (v, n) for i, v, n in series_b}
    common = [i for i in sorted(set(ia) & set(ib)) if ia[i][1] >= TREND_MIN_N and ib[i][1] >= TREND_MIN_N]
    if len(common) < 2:
        return []
    last = common[-1]
    picked, seen = [], set()
    for i in common:
        month = weeks[i][:7]
        if month not in seen:
            seen.add(month)
            picked.append(i)
    if picked[-1] != last:
        picked.append(last)
    return [(weeks[i], b_a * ia[i][0] / ia[last][0], b_b * ib[i][0] / ib[last][0]) for i in picked]

# ── 프랑스어 (2026-11-19): 'leica d'occasion' 검색, 프랑스·벨기에·스위스 서부·퀘벡 ──
COUNTRY_FR = {"한국": "Corée du Sud", "일본": "Japon", "미국": "États-Unis", "영국": "Royaume-Uni", "독일": "Allemagne", "프랑스": "France",
              "이탈리아": "Italie", "네덜란드": "Pays-Bas", "덴마크": "Danemark", "스위스": "Suisse", "스페인": "Espagne", "포르투갈": "Portugal",
              "오스트리아": "Autriche", "핀란드": "Finlande", "룩셈부르크": "Luxembourg", "홍콩": "Hong Kong", "싱가포르": "Singapour",
              "말레이시아": "Malaisie", "아랍에미리트": "Émirats arabes unis", "호주": "Australie", "캐나다": "Canada", "폴란드": "Pologne",
              "뉴질랜드": "Nouvelle-Zélande", "칠레": "Chili", "그리스": "Grèce", "노르웨이": "Norvège", "벨기에": "Belgique", "스웨덴": "Suède",
              "체코": "Tchéquie", "헝가리": "Hongrie", "루마니아": "Roumanie", "태국": "Thaïlande", "라트비아": "Lettonie", "남아공": "Afrique du Sud", "브라질": "Brésil", "아일랜드": "Irlande"}
for _ko, _fr in COUNTRY_FR.items():
    COUNTRY.setdefault(_ko, {})["fr"] = _fr
for _ko, _names in COUNTRY.items():  # 프랑스어 이름이 없는 나라는 영어 이름
    _names.setdefault("fr", _names.get("en", _ko))
T["fr"] = {
    "title": "{name} d'occasion : prix et annonces | Camera Bridge",
    "title_from": "{name} d'occasion dès {low} · {n} annonces | Camera Bridge",
    "q_price": "Combien coûte un {name} d'occasion ?",
    "a_price": "Actuellement, {n} sont en vente dans {shops} boutiques de {countries} pays. Les prix vont de {low} à {high}, avec une médiane de {median}.",
    "a_sold": " Les {k} derniers vendus avaient un dernier prix affiché médian de {sold}.",
    "q_where": "Où un {name} d'occasion est-il le moins cher ?",
    "a_where": "Pays les moins chers en ce moment : {list}. Prix des boutiques convertis au taux du jour, hors livraison et taxes d'importation.",
    "related": "Modèles similaires", "sep": ", ",
    "new": "Prix neuf (Leica UK)", "vs_new": "Occasion grade B / neuf", "vs_new_val": "{pct} % du prix neuf",
    "a_new": " Neuf, il coûte {new} chez Leica UK ; d'occasion en grade B, environ {pct} % de ce prix.",
    "desc": "{active} {name} d'occasion dans {shops} boutiques, {range}. Boutiques Leica en Corée, au Japon, en Europe et aux États-Unis, avec les prix de vente, au même endroit.",
    "h1": "{name} d'occasion : prix", "active": "En vente", "active_val": "{n} annonces · {shops} boutiques",
    "range": "Prix affichés", "sold": "Médiane des ventes", "sold_val": "{price} ({n} vendus)",
    "sold_note": "Médiane du dernier prix vu avant que l'annonce soit marquée comme vendue. Le prix réel peut différer.",
    "updated": "Au {time} · prix des boutiques convertis en EUR au taux du jour", "listings": "En vente maintenant (du moins cher)",
    "col_item": "Annonce", "col_shop": "Boutique", "col_cond": "État", "col_price": "Prix",
    "more": "Chercher tous les {name} sur Camera Bridge", "children": "Par génération / version", "parent": "Tout voir",
    "none": "Aucune annonce pour le moment.", "index_title": "Leica d'occasion : appareils et objectifs, prix par modèle | Camera Bridge",
    "index_h1": "Leica d'occasion : prix par modèle", "index_desc": "Prix d'occasion et annonces en cours des appareils et objectifs Leica, par modèle.",
    "shops_h": "Prix par boutique", "col_count": "Annonces", "col_low": "Le moins cher", "col_cur": "Devise", "info_h": "Fiche du modèle",
    "kind": "Type", "kind_Body": "Boîtier", "kind_Lens": "Objectif", "mount": "Monture", "codes": "Références", "bodies": "Boîtiers",
    "lenses": "Objectifs", "aka": "Aussi appelé", "count": "{n}", "home": "Camera Bridge", "list": "Prix par modèle", "approx": "≈ ",
    "lead": "{name} d'occasion : valeur de marché grade B {b}, {n} en vente dans {shops} boutiques (au {date}).",
}
X["fr"] = {"range_note": "Modèles standard uniquement · {n} éditions limitées, versions rares et lots listés à part ci-dessous",
           "special_h": "Éditions limitées, versions rares et lots (du moins cher)"}
CTA["fr"] = ("Voir les {n} annonces dans le monde", "Photos · grades d'état (S–D) · total estimé jusqu'à chez vous, livraison et droits compris")
C["fr"] = {"title": "{a} vs {b} : prix d'occasion et caractéristiques | Camera Bridge", "h1": "{a} vs {b} : prix d'occasion et caractéristiques",
           "desc": "{a} vs {b} : valeur d'occasion en grade B, annonces en vente, prix le plus bas et différences techniques, dans les boutiques Leica de Corée, du Japon, d'Europe et des États-Unis.",
           "lead": "Valeur d'occasion en grade B : {a} {pa}, {b} {pb}, soit {diff} d'écart. En vente : {a} {na}, {b} {nb} (au {date}).",
           "price_h": "Prix d'occasion", "spec_h": "Caractéristiques", "b": "Valeur grade B", "low": "Prix le plus bas", "model_h": "Pages des modèles",
           "see": "Tous les prix du {name} d'occasion", "compare_h": "Comparer", "index_h": "Comparatifs de modèles", "yes": "Oui", "no": "Non",
           "f": {"years": "Années", "kind": "Type", "mount": "Monture / objectif", "sensor_mp": "Définition", "sensor": "Capteur", "mono": "Monochrome",
                 "finder": "Viseur", "framelines": "Cadres", "meter": "Posemètre", "shutter": "Obturateur", "top_speed": "Vitesse maximale",
                 "flash_ttl": "Flash TTL", "ibis": "Stabilisation", "video": "Vidéo", "battery": "Batterie", "weight_g": "Poids", "note": "Particularités"},
           "trend_h": "Évolution des prix", "trend_lead": "Depuis le {since} : {a} {ca}, {b} {cb}. L'écart est passé de {d0} à {d1} ({verb}).",
           "trend_up": "en hausse", "trend_down": "en baisse", "trend_same": "stable", "trend_col": "Semaine du", "trend_gap": "Écart",
           "trend_note": "Estimation à partir des prix affichés : variations hebdomadaires dans les mêmes boutiques, enchaînées et ramenées à la valeur actuelle en grade B. Les nouvelles boutiques et les taux de change ne modifient pas la tendance."}


def compare_slug(a_slug: str, b_slug: str) -> str:
    return f"compare/{a_slug}-vs-{b_slug}"


def spec_value(field: str, value, lang: str) -> str | None:
    """사양 값 → 화면 글자. 한글 값은 한국어 페이지에서만 (번역 없이 한글을 보이면 안 됨)"""
    if value is None or value == "":
        return None
    if value is True or value is False:
        return C[lang]["yes"] if value else C[lang]["no"]
    if field == "weight_g":
        text = f"{value} g"
    elif field == "sensor_mp" and isinstance(value, (int, float)):
        text = f"{value} MP"
    else:
        text = str(value)
    if lang != "ko" and re.search(r"[가-힣]", text):
        return None
    return text


def short_name(name_a: str, name_b: str) -> str:
    """'Leica Q2' vs 'Leica Q3' → 'Q3' (같은 앞말이면 뒤 이름에서 뺌)"""
    for prefix in ("Leica ", "라이카 "):
        if name_a.startswith(prefix) and name_b.startswith(prefix):
            return name_b[len(prefix):]
    return name_b

SYMBOL = {"KRW": "₩", "USD": "$", "JPY": "¥", "EUR": "€", "CNY": "CN¥", "TWD": "NT$", "GBP": "£", "HKD": "HK$", "CHF": "CHF ", "DKK": "DKK ",
          "AUD": "A$", "SGD": "S$", "CAD": "C$", "MYR": "RM ", "PLN": "zł ", "NZD": "NZ$", "CLP": "CLP ", "SEK": "SEK ", "CZK": "Kč ", "HUF": "Ft ", "RON": "lei ", "THB": "฿"}


def money(amount: float, currency: str, lang: str, approx: bool = False) -> str:
    """approx=True: 환산 가격이라 원 1,000·엔 100·달러 1 단위로 반올림"""
    if approx:
        amount = round(amount, -3 if currency == "KRW" else -2 if currency == "JPY" else 0)
    if currency == "KRW" and lang == "ko":
        return f"{round(amount):,}원"
    digits = 0 if currency in ("KRW", "JPY") else 0 if amount >= 1000 else 2
    return f"{SYMBOL.get(currency, currency + ' ')}{amount:,.{digits}f}"


def title_money(amount: float, currency: str, lang: str) -> str:
    """제목용 짧은 가격: 한국어 원화는 만원 단위(365만원), 나머지는 money(approx)"""
    if currency == "KRW" and lang == "ko":
        return f"{round(amount / 10000):,}만원"
    return money(amount, currency, lang, True)


def slug_of(entity_id: str) -> str:
    return entity_id.split(":", 2)[2].replace(":", "-").replace(".", "")


def display_name(entity: dict, lang: str) -> str:
    if lang == "ko" and entity.get("name_ko"):
        return entity["name_ko"].replace(" (전체)", "")
    return entity["name"].replace(" (all)", "")


def condition_text(raw: str) -> str:
    """'Harrison: Good' → 'Good', '정보없음' → '—'. 매장 자체 표기를 그대로 보여 준다."""
    text = re.sub(r"^[^:]{2,30}:\s*", "", raw or "").strip()
    if not text or text in ("정보없음", "Unknown"):
        return "—"
    return text if len(text) <= 32 else text[:31] + "…"


def shop_parts(source: str) -> tuple[str, str]:
    """'Calumet (독일)' → ('Calumet', '독일')"""
    if source.endswith(")") and " (" in source:
        name, country = source[:-1].rsplit(" (", 1)
        if country in COUNTRY:
            return name, country
    return source, SOURCE_COUNTRY.get(source, "한국")


def pick_entities(entities: list[dict], published: set[str] | None = None) -> list[dict]:
    """새 페이지에는 수량·중복 기준을 적용하되 이미 공개한 모델 주소는 유지한다.

    재고 감소·상위 순위 변화·기본형 비율 변화가 기존 URL의 404로 이어지면 안 된다.
    카탈로그에서 제거된 모델이나 기능·세대 미표기 묶음은 보존 대상이 아니다.
    """
    published = published or set()
    by_id = {e["id"]: e for e in entities}
    pool = []
    retained = []
    for e in entities:
        if e.get("feature") or e["kind"] not in ("Body", "Lens"):
            continue
        if "unspecified" in e["id"] or e["id"].endswith(":review"):
            continue  # '확인 필요' 갈래는 분류가 덜 된 매물 모음이라 검색 페이지를 만들지 않음 (2026-11-21)
        if e["id"] in published:
            retained.append(e)
        if (e.get("active_count") or 0) < MIN_ACTIVE:
            continue
        parent = by_id.get(e.get("parent") or "")
        if e["id"].endswith(":standard") and parent and parent["listing_count"] <= e["listing_count"] * 1.5:
            continue
        pool.append(e)
    pool.sort(key=lambda e: (-e["listing_count"], e["id"]))
    selected = {e["id"]: e for e in pool[:MAX_PAGES]}
    selected.update({e["id"]: e for e in retained})
    return sorted(selected.values(), key=lambda e: (-e["listing_count"], e["id"]))


def footer_for(lang: str) -> str:
    """법적 고지 페이지는 한·영·일만 있어 새 언어는 영어 바닥글, '모델별 시세' 링크만 그 언어로"""
    if lang in ("ko", "en", "ja"):
        return footer(lang)
    return footer("en").replace('href="/en/leica/"', f'href="/{PATH[lang]}/leica/"', 1)


def redirect_target(old: str, live: set[str]) -> str:
    """옛 주소의 가장 가까운 지금 페이지: 끝 마디를 하나씩 떼어 봄 (summilux-m-35-v1 → summilux-m-35). 없으면 '' = 언어별 목록"""
    parts = old.split("-")
    for n in range(len(parts) - 1, 0, -1):
        if "-".join(parts[:n]) in live:
            return "-".join(parts[:n])
    return ""


def redirect_page(url: str) -> str:
    """정적 페이지라 서버 리디렉트 대신 즉시 이동 + canonical (구글은 0초 meta refresh를 영구 이동으로 봄)"""
    u = html.escape(url)
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>Camera Bridge</title>'
            f'<link rel="canonical" href="{u}">'
            f'<meta http-equiv="refresh" content="0; url={u}"><script>location.replace({json.dumps(url)})</script>'
            f'</head><body><a href="{u}">{u}</a></body></html>\n')


def page_url(lang: str, slug: str | None = None) -> str:
    return f"{SITE}/{PATH[lang]}/leica/{slug}/" if slug else f"{SITE}/{PATH[lang]}/leica/"


def head(lang: str, title: str, desc: str, url_for, json_ld: dict | None) -> str:
    alternates = "".join(f'<link rel="alternate" hreflang="{l}" href="{url_for(l)}">' for l in LANGS)
    alternates += f'<link rel="alternate" hreflang="x-default" href="{url_for("en")}">'
    blocks = json_ld if isinstance(json_ld, list) else [json_ld] if json_ld else []
    ld = "".join(f'<script type="application/ld+json">{json.dumps(b, ensure_ascii=False)}</script>' for b in blocks)
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="UTF-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
            f"<title>{html.escape(title)}</title><meta name=\"description\" content=\"{html.escape(desc)}\">"
            f'<link rel="canonical" href="{url_for(lang)}">{alternates}'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="Camera Bridge">'
            f'<meta property="og:url" content="{url_for(lang)}"><meta property="og:title" content="{html.escape(title)}">'
            f'<meta property="og:description" content="{html.escape(desc)}">{ld}<link rel=\"stylesheet\" href=\"/img/fonts/fonts.css\"><link rel=\"stylesheet\" href=\"https://cdn.jsdelivr.net/npm/@fontsource-variable/noto-sans-kr@5/index.css\"><style>{CSS}{FOOTER_CSS}</style>'
            # 방문 기록(어디서 왔나·매장 클릭, 첫 화면과 같은 /api/usage)과 Vercel 방문 통계
            f'<script defer src="/track.js"></script><script defer src="/_vercel/insights/script.js"></script>{ICON_LINKS}</head><body><main>')


def build(out: Path) -> dict:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    entities = summary["entities"]
    by_id = {e["id"]: e for e in entities}
    # 시험 출력은 실서비스의 공개 기록을 읽기만 하고 변경하지 않는다.
    published = set(json.loads(PUBLISHED.read_text(encoding="utf-8"))["entity_ids"]) if PUBLISHED.exists() else set()
    # 기존 lastmod도 읽어 배포·크롤 병합 시 새로 공개된 주소를 놓치지 않는다.
    old_marks = json.loads(LASTMOD.read_text(encoding="utf-8")) if LASTMOD.exists() else {}
    published.update(e["id"] for e in entities if any(page_url(lang, slug_of(e["id"])) in old_marks for lang in LANGS))
    picked = pick_entities(entities, published)
    slugs = {e["id"]: slug_of(e["id"]) for e in picked}
    assert len(set(slugs.values())) == len(slugs), "모델 주소가 겹침"
    to_krw = krw_rates()
    usd_krw = to_krw.get("USD", 1350)
    jpy_krw = to_krw.get("JPY", 9)
    convert = {"KRW": lambda k: k, "USD": lambda k: k / usd_krw, "JPY": lambda k: k / jpy_krw}
    for _cur in set(DISPLAY_CURRENCY.values()) - set(convert):
        convert[_cur] = (lambda rate: (lambda k: k / rate))(to_krw[_cur])
    updated = dt.datetime.fromisoformat(summary["generated_at"]).astimezone(dt.timezone(dt.timedelta(hours=9)))
    updated_text = updated.strftime("%Y-%m-%d %H:%M KST")

    from condition_grade import grade_of
    # 판매 중 매물을 모델별로
    listings: dict[str, list[dict]] = {eid: [] for eid in slugs}
    for record in json.loads(INDEX.read_text(encoding="utf-8"))["records"]:
        final = record.get("final_output") or {}
        if final.get("sold_quality") != "asking":
            continue
        price, currency = final.get("parsed_price_numeric"), str(final.get("currency") or "KRW").upper()
        rate = to_krw.get(currency)
        if not price or not rate or not final.get("source_url"):
            continue
        # 고장·부품용(X)은 가격 범위·최저가에서 뺌 — entity_summary와 같은 기준
        # (2026-11-12: Leica Store France M5 '부품용' 790€가 M5 최저가 $878로 보이던 것)
        if grade_of(final.get("source"), final.get("condition_raw"), final.get("title_raw"))[0] == "X":
            continue
        for eid in record.get("entity_ids") or []:
            if eid in listings:
                listings[eid].append({"title": final.get("title_raw") or "", "source": final.get("source") or "",
                                      "url": final["source_url"], "cond": final.get("condition_raw") or "",
                                      "price": price, "currency": currency, "krw": price * rate,
                                      "eids": set(record.get("entity_ids") or [])})

    for lang in LANGS:
        shutil.rmtree(out / PATH[lang] / "leica", ignore_errors=True)
    marks: dict[str, dict] = {}
    today = updated.date().isoformat()

    def mark(url: str, html_text: str) -> None:
        """기준 시각 줄을 뺀 내용이 지난번과 같으면 그때 날짜를, 바뀌었으면 오늘을 lastmod로"""
        digest = hashlib.sha256(html_text.replace(updated_text, "").encode()).hexdigest()[:16]
        prev = old_marks.get(url) or {}
        marks[url] = {"h": digest, "d": prev["d"] if prev.get("h") == digest else today}

    # 새 제품 정가: 라이카 영국 공식 가격(부가세 포함, scripts/update_leica_msrp.py) — 제품 번호로 모델에 연결
    msrp_path = ROOT / "data" / "config" / "leica_msrp.json"
    msrp = json.loads(msrp_path.read_text(encoding="utf-8")).get("prices", {}) if msrp_path.exists() else {}
    from catalog import codes as catalog_codes
    new_price: dict[str, float] = {}  # 모델 → 영국 정가(GBP)
    for eid, numbers in catalog_codes.CODES.items():
        gb = [msrp[n]["GB"][0] for n in numbers if n in msrp and "GB" in msrp[n] and msrp[n]["GB"][1] == "GBP"]
        if gb:
            new_price[eid] = min(gb)
    gbp_krw = to_krw.get("GBP")

    def series(slug: str) -> str:
        """비슷한 모델 묶음: 주소 앞의 글자 부분 (q2→q, m262→m, sl2→sl, summilux-m-35…→summilux)"""
        return re.match(r"[a-z]+", slug).group(0) if re.match(r"[a-z]+", slug) else slug

    editions = {x["id"] for x in entities if x.get("edition")}
    pairs = [(a, b) for a, b in COMPARE_PAIRS if a in slugs and b in slugs]
    stats: dict[str, dict] = {}  # 비교 페이지용 모델 숫자 (일반형 기준, 모델 페이지와 같은 계산)
    for e in picked:
        eid = e["id"]
        slug = slugs[eid]
        floor = (e.get("b_price_krw") or 0) * MIN_PRICE_RATIO
        all_rows = sorted((r for r in listings[eid] if r["krw"] >= floor and not RENTAL.search(r["title"])), key=lambda r: r["krw"])
        shops = len({r["source"] for r in all_rows})
        rows, specials = split_special(all_rows, e, editions)  # 범위·답 문장은 일반형(rows)으로
        children = [by_id[c] for c in e.get("children") or [] if c in slugs]
        parent = by_id.get(e.get("parent") or "") if (e.get("parent") or "") in slugs else None
        family_ids = {c["id"] for c in children} | ({parent["id"]} if parent else set()) | {eid}
        related = sorted((x for x in picked if x["id"] not in family_ids and x["kind"] == e["kind"] and not x.get("parent")
                          and series(slugs[x["id"]]) == series(slug)), key=lambda x: (-x.get("active_count", 0), x["id"]))[:8]
        by_country: dict[str, float] = {}
        for r in rows:
            c = shop_parts(r["source"])[1]
            by_country[c] = min(by_country.get(c, r["krw"]), r["krw"])
        stats[eid] = {"n": len(all_rows), "shops": shops, "lo": rows[0]["krw"] if rows else None, "hi": rows[-1]["krw"] if rows else None,
                      "b": e.get("b_price_krw") or (rows[len(rows) // 2]["krw"] if rows else None),
                      "sold": e.get("sold_median_krw") if e.get("sold_price_count") else None, "sold_n": e.get("sold_price_count") or 0}
        my_pairs = [(a, b) for a, b in pairs if eid in (a, b)]
        for lang in LANGS:
            t, cur = T[lang], DISPLAY_CURRENCY[lang]
            conv = convert[cur]
            name = display_name(e, lang)
            lo_hi = (rows[0]["krw"], rows[-1]["krw"]) if rows else None
            range_text = f"{money(conv(lo_hi[0]), cur, lang, True)} – {money(conv(lo_hi[1]), cur, lang, True)}" if lo_hi else "—"
            # 2026-12-07 시험: 11-27 구글 순위 급락(노출 810→50) 뒤 제목에서 크롤마다 바뀌는 최저가·매물 수를 뺌.
            # 11-19~12-07에는 t["title_from"](최저가·매물 수 포함)을 썼다. 효과가 없으면 되돌린다.
            title = t["title"].format(name=name)
            desc = t["desc"].format(name=name, active=len(all_rows), shops=shops, range=range_text)
            json_ld = {"@context": "https://schema.org", "@type": "Product", "name": e["name"].replace(" (all)", ""),
                       "brand": {"@type": "Brand", "name": "Leica"}, "url": page_url(lang, slug)}
            if lo_hi:
                json_ld["offers"] = {"@type": "AggregateOffer", "priceCurrency": cur, "offerCount": len(rows),
                                     "lowPrice": round(conv(lo_hi[0]), 2), "highPrice": round(conv(lo_hi[1]), 2)}
            crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": t["home"], "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": t["list"], "item": page_url(lang)},
                {"@type": "ListItem", "position": 3, "name": name, "item": page_url(lang, slug)}]}
            parts = [head(lang, title, desc, lambda l, s=slug: page_url(l, s), [json_ld, crumbs])]
            parts.append(f'<nav><a href="/">{t["home"]}</a> › <a href="/{PATH[lang]}/leica/">{t["list"]}</a></nav>')
            parts.append(f"<h1>{html.escape(t['h1'].format(name=name))}</h1>")
            if lang in ("en", "ja") and e.get("name_ko"):
                parts.append(f'<p class="ko-name">{html.escape(e["name_ko"].replace(" (전체)", ""))}</p>')
            elif lang == "ko":
                parts.append(f'<p class="ko-name">{html.escape(e["name"].replace(" (all)", ""))}</p>')
            if rows:  # 한 줄 답: AI 검색·검색엔진이 그대로 인용하기 쉬운 숫자 문장
                b = e.get("b_price_krw") or rows[len(rows) // 2]["krw"]
                parts.append(f'<p class="lead">{html.escape(t["lead"].format(name=name, b=money(conv(b), cur, lang, True), n=len(all_rows), shops=shops, date=updated.date().isoformat()))}</p>')
            parts.append("<dl>")
            parts.append(f"<div><dt>{t['active']}</dt><dd>{t['active_val'].format(n=len(all_rows), shops=shops)}</dd></div>")
            range_note = f'<span class="orig">{X[lang]["range_note"].format(n=len(specials))}</span>' if specials else ""
            parts.append(f"<div><dt>{t['range']}</dt><dd>{range_text}{range_note}</dd></div>")
            if e.get("sold_median_krw") and e.get("sold_price_count"):
                sold = t["sold_val"].format(price=money(conv(e["sold_median_krw"]), cur, lang, True), n=e["sold_price_count"])
                parts.append(f"<div><dt>{t['sold']}</dt><dd>{sold}</dd></div>")
            vs_new = None
            if new_price.get(eid) and gbp_krw and e.get("b_price_krw") and not children:
                vs_new = round(e["b_price_krw"] / (new_price[eid] * gbp_krw) * 100)
                if 40 <= vs_new <= 130:  # 벗어나면 옛 제품과 복각판이 한 번호로 섞였을 수 있어 안 보임 (틀린 숫자보다 안 보이는 게 나음)
                    parts.append(f"<div><dt>{t['new']}</dt><dd>£{new_price[eid]:,.0f}</dd></div>")
                    parts.append(f"<div><dt>{t['vs_new']}</dt><dd>{t['vs_new_val'].format(pct=vs_new)}</dd></div>")
                else:
                    vs_new = None
            parts.append("</dl>")
            if rows:
                cta_title, cta_sub = CTA[lang]
                parts.append(f'<a class="cta" href="/?entity={html.escape(eid)}&amp;utm_source=model_page&amp;utm_medium=cta&amp;utm_content={slug}">'
                             f'<span><b>{html.escape(cta_title.format(n=len(rows)))}</b><small>{html.escape(cta_sub)}</small></span><i aria-hidden="true">→</i></a>')
            note = t["updated"].format(time=updated_text)
            if e.get("sold_median_krw"):
                note += "<br>" + t["sold_note"]
            parts.append(f'<p class="note">{note}</p>')
            if len(rows) >= 2:  # 검색하는 질문에 그대로 답하는 문장 (데이터로 매번 새로 씀)
                mid = rows[len(rows) // 2]["krw"]
                answer = t["a_price"].format(n=len(rows), shops=shops, countries=len(by_country), low=money(conv(lo_hi[0]), cur, lang, True),
                                             high=money(conv(lo_hi[1]), cur, lang, True), median=money(conv(mid), cur, lang, True))
                if e.get("sold_median_krw") and e.get("sold_price_count"):
                    answer += t["a_sold"].format(k=e["sold_price_count"], sold=money(conv(e["sold_median_krw"]), cur, lang, True))
                if vs_new:
                    answer += t["a_new"].format(new=f"£{new_price[eid]:,.0f}", pct=vs_new)
                parts.append(f"<h2>{html.escape(t['q_price'].format(name=name))}</h2><p>{html.escape(answer)}</p>")
                if len(by_country) >= 2:
                    cheap = t["sep"].join(f"{COUNTRY[c][lang]} {money(conv(v), cur, lang, True)}" for c, v in sorted(by_country.items(), key=lambda kv: kv[1])[:4])
                    parts.append(f"<h2>{html.escape(t['q_where'].format(name=name))}</h2><p>{html.escape(t['a_where'].format(list=cheap))}</p>")
            if children or parent:
                parts.append(f"<h2>{t['children'] if children else t['parent']}</h2><ul class=\"links\">")
                for c in children or [parent]:
                    parts.append(f'<li><a href="/{PATH[lang]}/leica/{slugs[c["id"]]}/">{html.escape(display_name(c, lang))}</a> '
                                 f'<span>{t["count"].format(n=c["active_count"])}</span></li>')
                parts.append("</ul>")
            info = [(t["kind"], t["kind_" + e["kind"]])]
            if e.get("mount"):
                info.append((t["mount"], html.escape(str(e["mount"]))))
            if e.get("codes"):
                info.append((t["codes"], html.escape(", ".join(e["codes"][:8]))))
            aka = [a for a in e.get("aliases") or [] if a.lower() != name.lower() and (lang == "ko" or not re.search(r"[가-힣]", a))][:5]
            if aka:
                info.append((t["aka"], html.escape(", ".join(aka))))
            parts.append(f"<h2>{t['info_h']}</h2><dl>" + "".join(f"<div><dt>{k}</dt><dd class=\"small\">{v}</dd></div>" for k, v in info) + "</dl>")
            if rows:
                by_shop: dict[str, list[dict]] = {}
                for r in all_rows:
                    by_shop.setdefault(r["source"], []).append(r)
                parts.append(f'<h2>{t["shops_h"]}</h2><div class="table"><table><thead><tr><th>{t["col_shop"]}</th>'
                             f'<th>{t["col_count"]}</th><th>{t["col_cur"]}</th><th class="price">{t["col_low"]}</th></tr></thead><tbody>')
                for source, shop_rows in sorted(by_shop.items(), key=lambda kv: kv[1][0]["krw"]):
                    shop, country = shop_parts(source)
                    low = shop_rows[0]
                    shown = money(conv(low["krw"]), cur, lang, low["currency"] != cur)
                    if low["currency"] != cur:
                        shown = t["approx"] + shown
                    parts.append(f'<tr><td>{html.escape(shop)}<span class="orig">{COUNTRY[country][lang]}</span></td>'
                                 f'<td>{len(shop_rows)}</td><td>{html.escape(low["currency"])}</td><td class="price">{shown}</td></tr>')
                parts.append("</tbody></table></div>")
            for heading, group in ((t["listings"], rows), (X[lang]["special_h"], specials)):
              if heading != t["listings"] and not group:
                continue
              parts.append(f"<h2>{heading}</h2>")
              if group:
                parts.append(f'<div class="table"><table><thead><tr><th>{t["col_item"]}</th><th>{t["col_shop"]}</th>'
                             f'<th>{t["col_cond"]}</th><th class="price">{t["col_price"]}</th></tr></thead><tbody>')
                for r in group:
                    shop, country = shop_parts(r["source"])
                    shown = money(conv(r["krw"]), cur, lang, r["currency"] != cur)
                    orig = "" if r["currency"] == cur else f'<span class="orig">{money(r["price"], r["currency"], lang)}</span>'
                    if r["currency"] != cur:
                        shown = t["approx"] + shown
                    parts.append(f'<tr><td><a href="{html.escape(r["url"])}" rel="noopener" target="_blank">{html.escape(r["title"])}</a></td>'
                                 f'<td>{html.escape(shop)}<span class="orig">{COUNTRY[country][lang]}</span></td>'
                                 f'<td>{html.escape(condition_text(r["cond"]))}</td><td class="price">{shown}{orig}</td></tr>')
                parts.append("</tbody></table></div>")
              else:
                parts.append(f"<p>{t['none']}</p>")
            if my_pairs:
                parts.append(f"<h2>{C[lang]['compare_h']}</h2><ul class=\"links\">" + "".join(
                    f'<li><a href="/{PATH[lang]}/leica/{compare_slug(slugs[a], slugs[b])}/">{html.escape(display_name(by_id[a], lang))} vs {html.escape(short_name(display_name(by_id[a], lang), display_name(by_id[b], lang)))}</a></li>'
                    for a, b in my_pairs) + "</ul>")
            if related:
                parts.append(f"<h2>{t['related']}</h2><ul class=\"links\">" + "".join(
                    f'<li><a href="/{PATH[lang]}/leica/{slugs[x["id"]]}/">{html.escape(display_name(x, lang))}</a> <span>{t["count"].format(n=x.get("active_count", 0))}</span></li>'
                    for x in related) + "</ul>")
            parts.append(f'<a class="more" href="/?entity={html.escape(eid)}&amp;utm_source=model_page&amp;utm_content={slug}">{html.escape(t["more"].format(name=name))}</a>')
            parts.append(f"</main>{footer_for(lang)}</body></html>\n")
            path = out / PATH[lang] / "leica" / slug / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(parts), encoding="utf-8")
            mark(page_url(lang, slug), "".join(parts))

    # 언어별 목록
    for lang in LANGS:
        t = T[lang]
        parts = [head(lang, t["index_title"], t["index_desc"], lambda l: page_url(l), None)]
        parts.append(f'<nav><a href="/">{t["home"]}</a></nav><h1>{t["index_h1"]}</h1>')
        for kind, heading in (("Body", t["bodies"]), ("Lens", t["lenses"])):
            parts.append(f'<h2>{heading}</h2><ul class="links">')
            for e in picked:
                if e["kind"] == kind:
                    parts.append(f'<li><a href="/{PATH[lang]}/leica/{slugs[e["id"]]}/">{html.escape(display_name(e, lang))}</a> '
                                 f'<span>{t["count"].format(n=e["active_count"])}</span></li>')
            parts.append("</ul>")
        if pairs:
            parts.append(f'<h2>{C[lang]["index_h"]}</h2><ul class="links">' + "".join(
                f'<li><a href="/{PATH[lang]}/leica/{compare_slug(slugs[a], slugs[b])}/">{html.escape(display_name(by_id[a], lang))} vs {html.escape(short_name(display_name(by_id[a], lang), display_name(by_id[b], lang)))}</a></li>'
                for a, b in pairs) + "</ul>")
        parts.append(f'<p class="note">{t["updated"].format(time=updated_text)}</p></main>{footer_for(lang)}</body></html>\n')
        (out / PATH[lang] / "leica" / "index.html").write_text("".join(parts), encoding="utf-8")
        mark(page_url(lang), "".join(parts))

    # 비교 페이지
    specs = json.loads(SPECS.read_text(encoding="utf-8")).get("specs", {}) if SPECS.exists() else {}
    from build_dealer_data import price_trend
    # 주간 기록은 세부 모델(q2:standard, m6:classic …)에 쌓이므로, 모델마다 한정판이 아닌 자기·세부 모델 중 기록이 가장 긴 것을 씀
    cand = {x: [x] + [ch for ch in (by_id[x].get("children") or []) if ch in by_id and not by_id[ch].get("edition")]
            for pair in pairs for x in pair}
    trend = price_trend({c for cs in cand.values() for c in cs}, lambda site: "all", to_krw) if pairs else {"weeks": [], "e": {}}
    for x, cs in cand.items():
        best = max((c for c in cs if c in trend["e"]), key=lambda c: (len(trend["e"][c]["all"]), sum(n for _, _, n in trend["e"][c]["all"])), default=None)
        if best:
            trend["e"][x] = trend["e"][best]
    for a, b in pairs:
        cslug = compare_slug(slugs[a], slugs[b])
        sa, sb = stats[a], stats[b]
        points = (compare_trend(trend["e"][a]["all"], trend["e"][b]["all"], trend["weeks"], sa["b"], sb["b"])
                  if sa["b"] and sb["b"] and a in trend["e"] and b in trend["e"] else [])
        for lang in LANGS:
            t, c, cur = T[lang], C[lang], DISPLAY_CURRENCY[lang]
            conv = convert[cur]
            na, nb_full = display_name(by_id[a], lang), display_name(by_id[b], lang)
            nb = short_name(na, nb_full)
            m = lambda k: money(conv(k), cur, lang, True) if k else "—"
            title = c["title"].format(a=na, b=nb)
            desc = c["desc"].format(a=na, b=nb_full)
            crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": t["home"], "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": t["list"], "item": page_url(lang)},
                {"@type": "ListItem", "position": 3, "name": f"{na} vs {nb}", "item": page_url(lang, cslug)}]}
            parts = [head(lang, title, desc, lambda l, s=cslug: page_url(l, s), [crumbs])]
            parts.append(f'<nav><a href="/">{t["home"]}</a> › <a href="/{PATH[lang]}/leica/">{t["list"]}</a></nav>')
            parts.append(f"<h1>{html.escape(c['h1'].format(a=na, b=nb))}</h1>")
            if sa["b"] and sb["b"]:
                parts.append(f'<p class="lead">{html.escape(c["lead"].format(a=na, b=nb, pa=m(sa["b"]), pb=m(sb["b"]), diff=m(abs(sa["b"] - sb["b"])), na=sa["n"], nb=sb["n"], date=updated.date().isoformat()))}</p>')
            head_row = f'<tr><th></th><th>{html.escape(na)}</th><th>{html.escape(nb_full)}</th></tr>'
            price_rows = [(c["b"], m(sa["b"]), m(sb["b"])),
                          (t["active"], t["active_val"].format(n=sa["n"], shops=sa["shops"]), t["active_val"].format(n=sb["n"], shops=sb["shops"])),
                          (c["low"], m(sa["lo"]), m(sb["lo"])),
                          (t["range"], f'{m(sa["lo"])} – {m(sa["hi"])}' if sa["lo"] else "—", f'{m(sb["lo"])} – {m(sb["hi"])}' if sb["lo"] else "—")]
            if sa["sold"] or sb["sold"]:
                price_rows.append((t["sold"], m(sa["sold"]), m(sb["sold"])))
            parts.append(f'<h2>{c["price_h"]}</h2><div class="table"><table><thead>{head_row}</thead><tbody>'
                         + "".join(f"<tr><th>{k}</th><td>{html.escape(x)}</td><td>{html.escape(y)}</td></tr>" for k, x, y in price_rows)
                         + "</tbody></table></div>")
            if len(points) >= 2:
                (w0, a0, b0), (_, a1, b1) = points[0], points[-1]
                d0, d1 = abs(a0 - b0), abs(a1 - b1)
                verb = c["trend_same"] if abs(d1 - d0) <= 0.03 * max(d0, 1) else c["trend_up"] if d1 > d0 else c["trend_down"]
                lead = c["trend_lead"].format(since=w0, a=na, b=nb, ca=pct_text(a1 / a0), cb=pct_text(b1 / b0), d0=m(d0), d1=m(d1), verb=verb)
                parts.append(f'<h2>{c["trend_h"]}</h2><p>{html.escape(lead)}</p><div class="table"><table><thead>'
                             f'<tr><th>{c["trend_col"]}</th><th>{html.escape(na)}</th><th>{html.escape(nb_full)}</th><th>{c["trend_gap"]}</th></tr></thead><tbody>'
                             + "".join(f"<tr><td>{w}</td><td>{html.escape(m(x))}</td><td>{html.escape(m(y))}</td><td>{html.escape(m(abs(x - y)))}</td></tr>" for w, x, y in points)
                             + f'</tbody></table></div><p class="note">{c["trend_note"]}</p>')
            spec_a, spec_b = specs.get(a) or {}, specs.get(b) or {}
            spec_rows = []
            for f in COMPARE_FIELDS:
                va, vb = spec_value(f, spec_a.get(f), lang), spec_value(f, spec_b.get(f), lang)
                # 한쪽 값이 한글이라 숨겨졌으면 행째 뺌 ('—'는 '정보 없음'으로 읽힘)
                if (va is None and spec_a.get(f) not in (None, "")) or (vb is None and spec_b.get(f) not in (None, "")):
                    continue
                if va or vb:
                    spec_rows.append((c["f"][f], va or "—", vb or "—", va != vb))
            if spec_rows:
                parts.append(f'<h2>{c["spec_h"]}</h2><div class="table"><table><thead>{head_row}</thead><tbody>'
                             + "".join(f'<tr><th>{k}</th><td>{"<b>" if d else ""}{html.escape(x)}{"</b>" if d else ""}</td><td>{"<b>" if d else ""}{html.escape(y)}{"</b>" if d else ""}</td></tr>' for k, x, y, d in spec_rows)
                             + "</tbody></table></div>")
            parts.append(f'<p class="note">{t["updated"].format(time=updated_text)}</p>')
            parts.append(f'<h2>{c["model_h"]}</h2><ul class="links">' + "".join(
                f'<li><a href="/{PATH[lang]}/leica/{slugs[x]}/">{html.escape(c["see"].format(name=display_name(by_id[x], lang)))}</a> <span>{t["count"].format(n=stats[x]["n"])}</span></li>'
                for x in (a, b)) + "</ul>")
            parts.append(f"</main>{footer_for(lang)}</body></html>\n")
            path = out / PATH[lang] / "leica" / cslug / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(parts), encoding="utf-8")
            mark(page_url(lang, cslug), "".join(parts))

    # 사라진 옛 모델 주소: 지난번에 있던 페이지가 이번에 없으면 기록해 두고, 매번 넘김 페이지를 만듦
    redirects = json.loads(REDIRECTS.read_text(encoding="utf-8")) if REDIRECTS.exists() else {}
    live = set(slugs.values())
    for url in old_marks:
        m = re.match(re.escape(SITE) + r"/[^/]+/leica/([^/]+)/$", url)
        if m and m.group(1) not in live:
            redirects.setdefault(m.group(1), "")
    redirects = {old: redirect_target(old, live) for old in redirects if old not in live}
    for old, target in redirects.items():
        for lang in LANGS:
            path = out / PATH[lang] / "leica" / old / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(redirect_page(page_url(lang, target or None)), encoding="utf-8")

    # 사이트맵: 첫 화면 + 언어별 목록 + 모델 페이지 (언어별 짝 표시)
    urls = ['  <url><loc>https://camerabridge.io/</loc><changefreq>daily</changefreq></url>']
    for slug in [None] + [slugs[e["id"]] for e in picked] + [compare_slug(slugs[a], slugs[b]) for a, b in pairs]:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{page_url(l, slug)}"/>' for l in LANGS)
        for lang in LANGS:
            urls.append(f"  <url><loc>{page_url(lang, slug)}</loc><lastmod>{marks[page_url(lang, slug)]['d']}</lastmod>{alts}</url>")
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(urls) + "\n</urlset>\n", encoding="utf-8")
    # llms.txt (2026-11-08): ChatGPT 등 AI 검색이 사이트를 이해하고 모델 페이지를 인용하기 쉽게 — 무엇인지·숫자 기준·언어별 목록·인기 모델
    top = sorted(picked, key=lambda e: -(e.get("active_count") or 0))[:40]
    shops_n = len({r["source"] for rows in listings.values() for r in rows})
    lines = ["# Camera Bridge", "",
             "> Used Leica cameras and lenses listed at dealers worldwide, matched to the exact model, graded on one condition scale, "
             "and priced as an estimated total to your door (shipping and import tax). Updated several times a day.", "",
             f"- Coverage as of {updated.date().isoformat()}: {sum(len(v) for v in listings.values()) and len({r['url'] for rows in listings.values() for r in rows}):,} listings "
             f"linked to {len(picked)} model pages, from about {shops_n} shops.",
             "- Prices on model pages are shop asking prices converted at the day's exchange rate. 'Sold median' is the median of the last "
             "asking price seen before a listing was marked sold, not a confirmed transaction price.",
             "- Grade scale: S (like new), A, B, C, D. 'Grade B market value' is the typical price for a grade B example.", "",
             "## Model price pages by language", ""]
    for lang in LANGS:
        lines.append(f"- [{lang}]({page_url(lang)})")
    lines += ["", "## Most listed models (English)", ""]
    for e in top:
        lines.append(f"- [{e['name'].replace(' (all)', '')}]({page_url('en', slugs[e['id']])}): {e.get('active_count')} for sale")
    lines += ["", "## Search", "", "- Search any model, nickname (e.g. Bokeh King, Double Stroke), old Leitz code word (e.g. SOOIC) "
              "or order number (e.g. 11873): https://camerabridge.io/", ""]
    (out / "llms.txt").write_text("\n".join(lines), encoding="utf-8")
    if out == ROOT:  # 시험 출력(--out)에서는 기록을 건드리지 않음
        LASTMOD.write_text(json.dumps(marks, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        REDIRECTS.write_text(json.dumps(redirects, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        PUBLISHED.write_text(json.dumps({"entity_ids": sorted(published | set(slugs))}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"pages": len(picked) * len(LANGS), "models": [slugs[e["id"]] for e in picked], "lastmod": marks,
            "compare": [compare_slug(slugs[a], slugs[b]) for a, b in pairs]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT)
    result = build(parser.parse_args().out)
    print(f"모델 페이지 {result['pages']}개 ({len(result['models'])}개 모델 × {len(LANGS)}개 언어, 신규는 판매 중 {MIN_ACTIVE}개 이상·기존 주소 유지)")


if __name__ == "__main__":
    main()
