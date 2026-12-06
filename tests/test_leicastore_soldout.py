"""라이카스토어 충무로 2026-12-02 스킨 변경: 모든 카드에 숨은 'SOLD OUT' 버튼이 들어감 → 품절 아이콘으로만 판단."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("crawl_engine", Path(__file__).resolve().parents[1] / "app" / "crawl_engine.py")
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

SITE = {"name": "라이카스토어 충무로", "base": "https://leica-storebando.co.kr", "통화": "KRW"}


def _card(name, icon):
    return f'''<ul class="prdList"><li class="item xans-record-">
<a href="/product/x/1/"><img src="/web/product/medium/1.jpg"></a>
<div class="name"><a href="/product/x/1/">{name}</a></div>
<div class="text-info"><div class="prd-cart"><div class="btn s-btn">+ 장바구니에 담기</div></div>
<div class="prd-sold-btn"><div class="btn">SOLD OUT</div></div></div>
<span>판매가 1,000,000원</span><img src="//leica-storebando.co.kr/web/upload/icon_{icon}"></li></ul>'''


def _active(html):
    cards = ce.parse_cafe24_cards(html, SITE, lambda n: True, lambda u, b: u, lambda p: p)
    return cards[0]["active"]


def test_hidden_sold_button_is_not_soldout():
    assert _active(_card("[중고] M11-P (Silver)", "202209171535434100.gif")) is True


def test_sold_icon_is_soldout():
    assert _active(_card("[위탁] Q3 43", "202209171535309800.gif")) is False
