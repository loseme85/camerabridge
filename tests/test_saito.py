"""斎藤カメラ (일본) 수집기: 목록 한 쪽(POST max=100)에서 이름·가격·등급을 읽고 이름을 정리하는지"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SRC = (ROOT / "app" / "test.py").read_text(encoding="utf-8")


def _load(name):
    start = SRC.index(f"def {name}(")
    end = SRC.index("\ndef ", start + 10)
    ns = {"re": re}
    exec(SRC[start:end], ns)
    return ns[name]


saito_name = _load("_saito_name")


@pytest.mark.parametrize("raw, want", [
    ("Leica M4 後塗りBlackPaint 代引き不可", "Leica M4 Black Repaint"),
    ("Leica M2 Body Repaint 黒", "Leica M2 Body Black Repaint"),
    ("Leica R for APO-Telyt-R 280mm F2.8 (3CAM)", "Leica APO-Telyt-R 280mm F2.8 (3CAM)"),
    ("Leica パリオElmar-R 105-280mm F4.2 ROM付", "Leica Vario-Elmar-R 105-280mm F4.2 ROM付"),
    ("Leica Elmarit-R 16mmF2.8フィッシュアイ 3CAM", "Leica Fisheye-Elmarit-R 16mmF2.8 3CAM"),
    ("Leica M6TTL Titanium0.72 SUMMILUX-M 35mm", "Leica M6 TTL Titanium 0.72 SUMMILUX-M 35mm"),
    ("Leica Elmar90mm F4.0 (Collapsible)", "Leica Elmar 90mm F4.0 (Collapsible)"),
    ("Leica 0型 復刻", "Leica 0-Series Replica"),
    ("Leica minilux zoom", "Leica Minilux Zoom"),
    ("Leica M3 2ストローク Silver", "Leica M3 Double Stroke Silver"),
    ("Leica IIIf フラッシュガンAdapter", "Leica Flash Gun Adapter for IIIf"),
    ("Leica Leitz 85mm Finder SGOOD", "Leitz 85mm Finder SGOOD"),
])
def test_saito_name(raw, want):
    assert saito_name(raw) == want


def test_crawl_saito_parses_list(monkeypatch):
    import importlib.util
    import requests
    # app/ 는 이 시험 안에서만 경로에 넣음 (모듈 전체에 넣으면 다른 시험의 'import app'이 app/app.py를 잡음)
    monkeypatch.syspath_prepend(str(ROOT))
    monkeypatch.syspath_prepend(str(ROOT / "app"))
    spec = importlib.util.spec_from_file_location("saito_app_test", ROOT / "app" / "test.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)

    html = """<tr><td class="ct"><a href="det.php?id=40438"><img src="./dat/img/40438_0i.jpg?1" border="0" alt="M3" /></a>
</td>
					<td><pre>ライカ</pre></td>
					<td><pre>M3 2ストローク シルバー</pre></td>
					<td class="ot">&yen;268,000</td>
					<td><pre><span class="i_chuko">中古良上品</span></pre></td>
					<td><pre>x</pre></td></tr> 1件""".encode("euc-jp")

    class R:
        content = html

        def raise_for_status(self):
            pass

    sent = {}

    def fake_post(self, url, data=None, timeout=None):
        sent["url"], sent["data"] = url, data
        return R()

    monkeypatch.setattr(requests.Session, "post", fake_post)
    rows = T.crawl_saito()
    assert sent["data"] == {"max": "100"} and "mk=610" in sent["url"] and "cd=2" in sent["url"]
    assert len(rows) == 1
    r = rows[0]
    assert r["상품명"] == "Leica M3 Double Stroke Silver"
    assert r["가격"] == "¥268,000" and r["통화"] == "JPY"
    assert r["컨디션"].endswith("中古良上品")
    assert r["링크"] == "https://www.saito-camera.com/det.php?id=40438"
    assert r["이미지"] == "https://www.saito-camera.com/dat/img/40438_0m.jpg"
