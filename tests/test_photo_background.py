"""연대기 사진 흰 바탕 점수 (scripts/photo_background.py) — 누끼처럼 보이는 사진을 먼저 고르기 위한 것."""
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PIL = pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

import photo_background  # noqa: E402


def _jpeg(bg, fg=(20, 20, 20)):
    img = Image.new("RGB", (200, 150), bg)
    img.paste(Image.new("RGB", (120, 80), fg), (40, 35))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def test_white_background_scores_high():
    assert photo_background.white_edge_score(_jpeg((255, 255, 255))) >= 90


def test_grey_or_dark_background_scores_low():
    assert photo_background.white_edge_score(_jpeg((150, 150, 150))) <= 10
    assert photo_background.white_edge_score(_jpeg((30, 30, 30))) <= 10
    assert photo_background.white_edge_score(_jpeg((250, 225, 200))) <= 10  # 누런 바탕은 흰색 아님


def test_skip_list_shape():
    data = json.loads((ROOT / "data/config/timeline_photo_skip.json").read_text(encoding="utf-8"))
    assert all(isinstance(u, str) and u.startswith("http") for u in data["skip"])


def test_measure_finds_object_box():
    score, x0, y0, x1, y1, aspect = photo_background.measure(_jpeg((255, 255, 255)))
    assert score >= 90
    assert (x0, y0, x1, y1) == pytest.approx((20, 23, 80, 77), abs=3)  # 200×150 중 (40,35)~(160,115)
    assert aspect == 133
