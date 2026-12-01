import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_entity_index as bei  # noqa: E402


def test_held_outlier_urls(tmp_path, monkeypatch):
    """시세 이탈에 걸린 매물은 '정상' 확인 전까지 시세에서 뺌 (할일 33번, 2026-12-02)."""
    audit, ok = tmp_path / "audit.json", tmp_path / "ok.json"
    audit.write_text(json.dumps({"items": [{"url": "https://a/1"}, {"url": "https://a/2"}]}))
    ok.write_text(json.dumps({"urls": ["https://a/2"]}))
    monkeypatch.setattr(bei, "OUTLIER_AUDIT", audit)
    monkeypatch.setattr(bei, "OUTLIER_OK", ok)
    assert bei.held_outlier_urls() == {"https://a/1"}
    monkeypatch.setattr(bei, "OUTLIER_AUDIT", tmp_path / "없음.json")
    assert bei.held_outlier_urls() == set()  # 첫 크롤 등 점검 파일이 없으면 아무것도 안 뺌
