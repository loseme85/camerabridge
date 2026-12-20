"""즐거운카메라(서울 용산, cafe24) 제목 다듬기·카드 링크 테스트."""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# app/ 을 sys.path에 넣으면 'import app'이 app/app.py로 잡혀 다른 테스트가 깨짐 → 파일 경로로 불러옴
_spec = importlib.util.spec_from_file_location("crawl_engine_fugall", ROOT / "app" / "crawl_engine.py")
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)


def _fugall_name():
    src = (ROOT / "app" / "test.py").read_text(encoding="utf-8")
    m = re.search(r"def _fugall_name\(title\):.*?(?=\ndef )", src, re.S)
    ns = {"re": re}
    exec(m.group(0), ns)
    return ns["_fugall_name"]


def test_name_uses_english_in_parentheses():
    f = _fugall_name()
    assert f("[위탁]라이카 주미크론-M 50mm f2 3세대 블랙 (Leica Summicron-M 50mm f2 3rd)") == "Leica Summicron-M 50mm f2 3rd"
    assert f("[위탁]라이카 엘마 5cm f3.5 (Leitz Elmar 50mm f3.5 L39)") == "Leitz Elmar 50mm f3.5 L39"


def test_name_without_english():
    f = _fugall_name()
    assert f("[판매완료]라이카 D-LUX 8 블랙  99% (박스 풀, 아티산 스트랩, 필터 등)") == "Leica D-LUX 8 Black"
    assert f("[위탁]라이카 LEICA E39 UVa 13131 블랙 필터 39mm (상태 최상)") == "Leica E39 UVa 13131 Black 필터 39mm"


def test_name_drops_new_third_party_and_non_leica():
    f = _fugall_name()
    assert f("라이카 M 마운트 광각 수동 렌즈(블랙)[런칭이벤트]") == ""
    assert f("타이포크 TP-K35M-SR Ksana 35mm F2 ASPH 라이카 M 마운트") == ""


def test_card_link_skips_empty_first_anchor():
    html = """<ul class="prdList"><li id="anchorBoxId_6048">
      <a href="#none" class="wish"></a>
      <a href="/product/위탁라이카-주미크론/6048/category/621/display/1/"><img src="//fu-gall.com/web/product/small/a.jpg"></a>
      <div class="name"><a href="/product/위탁라이카-주미크론/6048/category/621/display/1/">[판매완료]라이카 주미크론 (Leica Summicron-M 50mm f2)</a></div>
      <span class="price">1,900,000원</span></li></ul>"""
    site = {"name": "즐거운카메라", "base": "https://fu-gall.com", "통화": "KRW", "name_fix": _fugall_name()}
    cards = ce.parse_cafe24_cards(html, site, lambda n: True, lambda raw, base: raw, lambda p: p)
    row = cards[0]["row"]
    assert row["링크"] == "https://fu-gall.com/product/위탁라이카-주미크론/6048/category/621/display/1/"
    assert row["품절"] is True  # '[판매완료]' 머리말
    assert row["상품명"] == "Leica Summicron-M 50mm f2"
