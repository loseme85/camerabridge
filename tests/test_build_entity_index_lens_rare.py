import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_entity_index import not_for_price  # noqa: E402


def test_lens_prototype_cine_pair_not_for_price():
    """렌즈 시제품·선행 생산·시네·두 개 묶음은 시세에서 뺌 (시세 이탈 본문 확인 2026-12-02)."""
    for t in ["Leica Telyt 400mm f/8 Prototype Visoflex-M", "A Pair of Leica Super-Angulon-M 21mm F3.4 - Silver / Pre-Production",
              "Leitz Cine Hektor 50mm T2.1", "Leica Super-Angulon-R 21mm F4 - Pre-Series"]:
        assert not_for_price({"category": "Lens", "title_raw": t})
    assert not not_for_price({"category": "Lens", "title_raw": "Leica Summicron-M 35mm f/2 Ver.1 8-Element"})
    assert not not_for_price({"category": "Body", "title_raw": "Leica M6A (M7 Prototype)"})  # 바디는 'rare' 갈래로
    assert not_for_price({"category": "Body", "title_raw": "Parts - Leica M6 Classic"})
