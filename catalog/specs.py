"""모델 사양표 v1 (2026-11-16 시작) — 대화창·모델 페이지·비교 페이지가 함께 쓰는 사양.

2026-11-16 사장님: "SL과 SL2 차이", "M6와 M6 TTL 차이", "M 50mm 1.4 최단거리" 같은 질문에
떠 있는 대화창이 답하게 하려면 사양표가 먼저. 사이트는 질문 때마다 찾아보지 않고 이 표에서만 답한다.

규칙
- 키는 엔티티 ID (data/config/entity_catalog_v1.json). 부모에 적으면 아래 버전이 물려받고,
  버전에 적은 값이 부모 값을 덮는다 (spec_for). 사양이 다른 버전(M6 TTL, Summilux 50 ASPH II 등)만 따로 적는다.
- 부모가 없거나 부모가 다른데 바탕이 같은 모델(M10-R ← M10, ASPH 한정판 ← ASPH)은 BASED_ON으로 이어 준다.
- 물려받으면 안 되는 값은 None으로 지운다 (예: M6 TTL은 M6 무게가 아님).
- 확실하지 않은 숫자는 적지 않는다(빈칸이 틀린 값보다 낫다). 라이카 사용자는 틀린 사양에 민감하다.
- checked: 출처(라이카 공식 사양서·제품 페이지 등)로 확인했으면 출처를 적는다. 비어 있으면 "확인 전"이라
  화면에 내보내지 않는다 (CHECKED_ONLY). v1은 모두 Claude 지식으로 채운 확인 전 값.

항목 (없는 항목은 빼고 적는다)
  공통: years "1954–1967" / "2023–", mount M·LTM·L·R·고정, note 한 줄
  바디: kind(필름 RF, 디지털 RF, 미러리스, 컴팩트, 필름 SLR), sensor_mp, sensor(풀프레임·APS-H·APS-C·포서드),
        mono(흑백 전용), finder(배율·EVF 화소), framelines, meter, shutter, top_speed, flash_ttl, ibis, video, weight_g
  렌즈: focal, aperture, min_focus_m, elements("8/5" = 8매 5군), filter, weight_g
"""
from __future__ import annotations

B = "leica:body:"
L = "leica:lens:"
CHECKED_ONLY = True  # 화면에는 checked(출처) 있는 값만

SPECS: dict[str, dict] = {
    # ───────────── M 필름 바디 ─────────────
    B + "m3": dict(years="1954–1967", kind="필름 RF", mount="M", finder="0.91x", framelines="50·90·135",
                   meter="없음", shutter="기계식 천 셔터", top_speed="1/1000", weight_g=580),
    B + "m3:double-stroke": dict(note="필름을 두 번 나눠 감는 초기형 (1954–1958)"),
    B + "m3:single-stroke": dict(note="필름을 한 번에 감는 후기형 (1958–)"),
    B + "m2": dict(years="1957–1968", kind="필름 RF", mount="M", finder="0.72x", framelines="35·50·90",
                   meter="없음", shutter="기계식 천 셔터", top_speed="1/1000", weight_g=560),
    B + "m4": dict(years="1967–1975", kind="필름 RF", mount="M", finder="0.72x", framelines="35·50·90·135",
                   meter="없음", shutter="기계식 천 셔터", top_speed="1/1000", weight_g=560, note="빠른 필름 장전, 크랭크 되감기"),
    B + "m5": dict(years="1971–1975", kind="필름 RF", mount="M", finder="0.72x", framelines="35·50·90·135",
                   meter="TTL (스윙 암)", shutter="기계식 천 셔터", top_speed="1/1000"),
    B + "m6": dict(years="1984–1998", kind="필름 RF", mount="M", finder="0.72x", framelines="28·35·50·75·90·135",
                   meter="TTL (LED)", shutter="기계식 천 셔터", top_speed="1/1000", flash_ttl=False),  # 무게: 출처마다 560·585로 달라 비움 (2026-11-30)
    B + "m6:ttl": dict(years="1998–2002", finder="0.58x·0.72x·0.85x", flash_ttl=True,
                       weight_g=None, note="TTL 플래시 측광, 셔터 다이얼이 크고 노출계 표시와 같은 방향, 윗판 2mm 높음"),
    B + "m6:reissue": dict(years="2022–", finder="0.72x", flash_ttl=False, weight_g="575 (배터리 제외)", note="2022년 복각판, 노출계 표시·배터리 표시 개선"),
    B + "m7": dict(years="2002–2018", kind="필름 RF", mount="M", finder="0.58x·0.72x·0.85x", framelines="28·35·50·75·90·135",
                   meter="TTL (LED)", shutter="전자식 (조리개 우선 자동)", top_speed="1/1000", flash_ttl=True, weight_g=610,
                   note="배터리가 없으면 1/60·1/125만 기계식으로 작동"),
    B + "mp-film": dict(years="2003–", kind="필름 RF", mount="M", finder="0.72x (0.58x·0.85x 주문)",
                        framelines="28·35·50·75·90·135", meter="TTL (LED)", shutter="기계식 천 셔터", top_speed="1/1000",
                        flash_ttl=False, weight_g=585),

    # ───────────── M 디지털 바디 ─────────────
    B + "m8": dict(years="2006–2009", kind="디지털 RF", mount="M", sensor_mp=10.3, sensor="APS-H (1.33배 크롭)",
                   finder="0.68x", framelines="24·35 / 28·90 / 50·75", top_speed="1/8000", video="없음", weight_g=591),
    B + "m9": dict(years="2009–", kind="디지털 RF", mount="M", sensor_mp=18, sensor="풀프레임 CCD", finder="0.68x",
                   framelines="28·90 / 35·135 / 50·75", top_speed="1/4000", video="없음", weight_g=585),
    B + "m240": dict(years="2013–", kind="디지털 RF", mount="M", sensor_mp=24, sensor="풀프레임 CMOS", finder="0.68x",
                     framelines="28·90 / 35·135 / 50·75", top_speed="1/4000", video="1080p", weight_g=680,
                     note="M 디지털 첫 라이브 뷰·동영상"),
    B + "m-p240": dict(note="M 240에 버퍼 2GB·사파이어 액정, 빨간 로고 없음"),
    B + "m10": dict(years="2017–", kind="디지털 RF", mount="M", sensor_mp=24, sensor="풀프레임 CMOS", finder="0.73x",
                    framelines="28·90 / 35·135 / 50·75", top_speed="1/4000", video="없음", weight_g=660,
                    note="필름 M만큼 얇아진 첫 디지털 M"),
    B + "m10-p": dict(years="2018–", weight_g=675, note="M10에 조용한 셔터·터치 액정, 빨간 로고 없음"),
    B + "m10-r": dict(years="2020–", sensor_mp=40),
    B + "m10-monochrom": dict(years="2020–", sensor_mp=40, mono=True),
    B + "m11": dict(years="2022–", kind="디지털 RF", mount="M", sensor_mp=60, sensor="풀프레임 BSI CMOS (60·36·18MP 선택)",
                    finder="0.73x", framelines="28·90 / 35·135 / 50·75", top_speed="1/4000 (전자 1/16000)", video="없음",
                    weight_g="530 (블랙) · 640 (실버)", note="밑판 없이 아래에서 배터리 교체"),
    B + "m11-p": dict(years="2023–", note="M11에 콘텐츠 인증(CAI)·내장 256GB·사파이어 액정, 빨간 로고 없음"),

    # ───────────── SL · CL · Q · 컴팩트 ─────────────
    B + "sl601": dict(years="2015–2019", kind="미러리스", mount="L", sensor_mp=24, sensor="풀프레임 CMOS",
                      finder="EVF 440만 화소", ibis=False, video="4K", weight_g=847),
    B + "sl2": dict(years="2019–", kind="미러리스", mount="L", sensor_mp=47, sensor="풀프레임 CMOS", weight_g=825,
                    finder="EVF 576만 화소", ibis=True, video="5K"),
    B + "sl2-s": dict(years="2020–", kind="미러리스", mount="L", sensor_mp=24, sensor="풀프레임 BSI CMOS",
                      finder="EVF 576만 화소", ibis=True, video="4K 10bit", note="SL2 몸체에 동영상·고감도 쪽 24MP 센서"),
    B + "sl3": dict(years="2024–", kind="미러리스", mount="L", sensor_mp=60, sensor="풀프레임 BSI CMOS",
                    finder="EVF 576만 화소", ibis=True, video="8K", note="틸트 액정"),
    B + "sl3-s": dict(years="2025–", kind="미러리스", mount="L", sensor_mp=24, sensor="풀프레임 BSI CMOS", ibis=True,
                      video="6K", weight_g="768 (배터리·SD 카드 제외)"),
    B + "cl-digital": dict(years="2017–", kind="미러리스", mount="L (TL 렌즈)", sensor_mp=24, sensor="APS-C",
                           finder="EVF 236만 화소", video="4K", weight_g=403),
    B + "q": dict(years="2015–2019", kind="컴팩트", mount="고정 Summilux 28mm f/1.7", sensor_mp=24, sensor="풀프레임 CMOS",
                  finder="EVF 368만 화소", video="1080p", weight_g=640, note="렌즈 광학식 손떨림 보정"),
    B + "q2": dict(years="2019–2023", kind="컴팩트", mount="고정 Summilux 28mm f/1.7", sensor_mp=47, sensor="풀프레임 CMOS",
                   finder="EVF 368만 화소", video="4K", note="방진·방적 IP52"),
    B + "q2-monochrom": dict(years="2020–", sensor_mp=47, mono=True),
    B + "q3": dict(years="2023–", kind="컴팩트", mount="고정 Summilux 28mm f/1.7", sensor_mp=60, sensor="풀프레임 BSI CMOS",
                   finder="EVF 576만 화소", video="8K", weight_g=743, note="틸트 액정"),
    B + "q3-43": dict(years="2024–", kind="컴팩트", mount="고정 APO-Summicron 43mm f/2", sensor_mp=60,
                      sensor="풀프레임 BSI CMOS", finder="EVF 576만 화소", note="틸트 액정", weight_g=772),
    B + "d-lux-7": dict(years="2018–", kind="컴팩트", mount="고정 24–75mm 환산 f/1.7–2.8", sensor_mp=17, sensor="포서드"),
    B + "d-lux-8": dict(years="2024–", kind="컴팩트", mount="고정 24–75mm 환산 f/1.7–2.8", sensor_mp=17, sensor="포서드"),

    # ───────────── 바르낙 (스크루 마운트) · R ─────────────
    B + "i": dict(years="1925–", kind="필름 RF", mount="LTM", finder="거리계 없음", top_speed="1/500"),
    B + "ii": dict(years="1932–1948", kind="필름 RF", mount="LTM", finder="연동 거리계", top_speed="1/500"),
    B + "iii": dict(years="1933–1939", kind="필름 RF", mount="LTM", finder="연동 거리계", top_speed="1/500", note="저속 셔터 추가"),
    B + "iiia": dict(years="1935–1940", kind="필름 RF", mount="LTM", finder="연동 거리계", top_speed="1/1000"),
    B + "iiic": dict(years="1940–1951", kind="필름 RF", mount="LTM", finder="연동 거리계", top_speed="1/1000",
                     note="다이캐스트 몸체로 길이가 늘어남"),
    B + "iiif": dict(years="1950–1956", kind="필름 RF", mount="LTM", finder="연동 거리계", top_speed="1/1000",
                     note="플래시 싱크 다이얼"),
    B + "iiig": dict(years="1957–1960", kind="필름 RF", mount="LTM", finder="밝은 프레임 50·90", top_speed="1/1000",
                     note="마지막 바르낙"),
    B + "r4": dict(years="1980–1986", kind="필름 SLR", mount="R", shutter="전자식", note="P·A·S·M 노출 모드"),

    # ───────────── M 렌즈 ─────────────
    L + "summicron-m:50:current": dict(years="1979–", focal=50, aperture="f/2", mount="M", min_focus_m=0.7,
                                       elements="6/4", filter="E39"),
    L + "apo-summicron-m:50": dict(years="2012–", focal=50, aperture="f/2", mount="M", min_focus_m=0.7,
                                   elements="8/5", filter="E39"),
    L + "summilux-m:50": dict(focal=50, aperture="f/1.4", mount="M"),
    L + "summilux-m:50:v1": dict(min_focus_m=1.0),
    L + "summilux-m:50:v2": dict(min_focus_m=1.0),
    L + "summilux-m:50:v3": dict(min_focus_m=1.0),
    L + "summilux-m:50:v4": dict(min_focus_m=1.0),
    L + "summilux-m:50:asph": dict(years="2004–2023", min_focus_m=0.7, elements="8/5", filter="E46"),
    L + "summilux-m:50:asph:asph-ii": dict(years="2023–", min_focus_m=0.45, note="최단 45cm 근접"),
    L + "summicron-m:35:asph": dict(years="1997–", focal=35, aperture="f/2", mount="M", min_focus_m=0.7,
                                    elements="7/5", filter="E39"),
    L + "summilux-m:35": dict(focal=35, aperture="f/1.4", mount="M"),
    L + "summilux-m:35:asph-1994": dict(years="1994–2011", min_focus_m=0.7, filter="E46", note="블랙 11874 1994–2011, 실버 11883 1994–2004"),
    L + "summilux-m:35:asph-fle": dict(years="2010–2022", min_focus_m=0.7, elements="9/5", filter="E46",
                                       note="FLE = 초점 거리에 따라 움직이는 뒷 렌즈 묶음"),
    L + "summilux-m:35:asph-fle2": dict(years="2022–", min_focus_m=0.4, note="최단 40cm 근접"),
    L + "noctilux-m:50": dict(focal=50, mount="M"),
    L + "noctilux-m:50:f0.95": dict(years="2008–", aperture="f/0.95", min_focus_m=1.0, elements="8/5", filter="E60"),
    L + "noctilux-m:50:f1.2-asph": dict(years="2021–", aperture="f/1.2", min_focus_m=1.0, note="1966년 Noctilux 복각"),
    L + "apo-summicron-m:90": dict(years="1998–", focal=90, aperture="f/2", mount="M", min_focus_m=1.0,
                                   elements="5/5", filter="E55"),
    L + "summicron-m:90": dict(focal=90, aperture="f/2", mount="M", min_focus_m=1.0),
    L + "apo-summicron-m:75": dict(years="2005–", focal=75, aperture="f/2", mount="M", min_focus_m=0.7, filter="E49"),
    L + "summilux-m:75": dict(years="1980–2007", focal=75, aperture="f/1.4", mount="M", min_focus_m=0.75,
                              elements="7/5", filter="E60"),
    L + "elmarit-m:28:asph": dict(years="2006–", focal=28, aperture="f/2.8", mount="M", min_focus_m=0.7,
                                  elements="8/6", filter="E46"),
    L + "elmarit-m:90": dict(focal=90, aperture="f/2.8", mount="M", min_focus_m=1.0),
    L + "tele-elmarit-m:90": dict(focal=90, aperture="f/2.8", mount="M", min_focus_m=1.0),
    L + "elmarit-m:135": dict(focal=135, aperture="f/2.8", mount="M", min_focus_m=1.5, note="거리계용 안경(고글) 달림"),
    L + "summaron:35:f3.5": dict(focal=35, aperture="f/3.5", min_focus_m=1.0),
    L + "hektor:135": dict(focal=135, aperture="f/4.5", min_focus_m=1.5),

    # ───────────── SL 렌즈 ─────────────
    L + "vario-elmarit-sl:24-90": dict(years="2015–", focal="24–90", aperture="f/2.8–4", mount="L"),
    L + "vario-elmarit-sl:24-70": dict(years="2020–", focal="24–70", aperture="f/2.8", mount="L"),
}

# 바탕 모델 → 이 키의 사양을 물려받고 자기 값으로 덮음 (부모보다 먼저 따라감)
BASED_ON: dict[str, str] = {
    B + "m-p240": B + "m240",
    B + "m10-p": B + "m10",
    B + "m10-r": B + "m10",
    B + "m10-monochrom": B + "m10",
    B + "m11-p": B + "m11",
    B + "q2-monochrom": B + "q2",
    L + "summilux-m:50:asph:asph-ii": L + "summilux-m:50:asph",
    B + "m6:ttl-millennium": B + "m6:ttl",
    B + "m6:ttl-titan": B + "m6:ttl",
    B + "m6:ttl-black-paint": B + "m6:ttl",
    L + "summilux-m:50:asph-lhsa": L + "summilux-m:50:asph",
    L + "summilux-m:50:asph-kravitz": L + "summilux-m:50:asph",
    L + "summilux-m:50:asph-safari": L + "summilux-m:50:asph",
    L + "summilux-m:50:asph-black-paint": L + "summilux-m:50:asph",
}

_OFF = "https://leica-camera.com/en-int/photography/cameras/"
_WIKI = "https://en.wikipedia.org/wiki/"
CHECKED: dict[str, str] = {  # 엔티티 ID → 출처 (확인한 것만)
    # 2026-11-23 밤샘: 라이카 공식 technical-specification 페이지
    B + "m11": _OFF + "m/m11-black/technical-specification",
    B + "m11-p": _OFF + "m/m11-p-black/technical-specification",
    B + "m11-monochrom": _OFF + "m/m11-monochrom/technical-specification",
    B + "sl3": _OFF + "sl/sl3-black/technical-specification",
    B + "sl3-s": _OFF + "sl/sl3-s-black/technical-specification",
    B + "q3": _OFF + "q/q3-black/technical-specification",
    B + "m6:reissue": _OFF + "m/m6/technical-specification",
    B + "mp-film": _OFF + "m/mp-black-lacquered/technical-specification",
    B + "m-a": _OFF + "m/m-a-typ-127-hammertone/technical-specification",
    B + "m-ev1": _OFF + "m/m-ev1-black/technical-specification",
    # 단종 모델: 공식 페이지가 없어 Wikipedia 사양표 (공식 값과 다르면 공식 우선)
    B + "m9": _WIKI + "Leica_M9",
    B + "m9-p": _WIKI + "Leica_M9",
    B + "m7": _WIKI + "Leica_M7",
    B + "sl2": _WIKI + "Leica_SL2",
    B + "sl601": _WIKI + "Leica_SL_(Typ_601)",
    # 2026-11-30 밤샘: Wikipedia 사양표·본문 (단종 모델)
    B + "m3": _WIKI + "Leica_M3",
    B + "m2": _WIKI + "Leica_M2",
    B + "m4": _WIKI + "Leica_M4",
    B + "m6": _WIKI + "Leica_M6",
    B + "m8": _WIKI + "Leica_M8",
    B + "m240": _WIKI + "Leica_M_(Typ_240)",
    B + "m-p240": _WIKI + "Leica_M_(Typ_240)",
    B + "m10": _WIKI + "Leica_M10",
    B + "m10-r": _WIKI + "Leica_M10#Leica_M10-R",
    B + "m10-monochrom": _WIKI + "Leica_M10_Monochrom",
    B + "m10-d": _WIKI + "Leica_M10-D",
    B + "q": _WIKI + "Leica_Q",
    B + "q2": _WIKI + "Leica_Q2",
    # 2026-12-01 밤샘: 위키백과 (바르낙은 Leica II·III 표, R4·R6·R7은 Leica R4–R7, 라이카플렉스는 Leicaflex)
    B + "ii": _WIKI + "Leica_II",
    B + "iif": _WIKI + "Leica_II",
    B + "iii": _WIKI + "Leica_III",
    B + "iiia": _WIKI + "Leica_III",
    B + "iiic": _WIKI + "Leica_III",
    B + "iiif": _WIKI + "Leica_III",
    B + "iiig": _WIKI + "Leica_III",
    B + "m5": _WIKI + "Leica_M5",
    B + "r4": _WIKI + "Leica_R4%E2%80%93R7#R4",
    B + "r6": _WIKI + "Leica_R4%E2%80%93R7#R6",
    B + "r7": _WIKI + "Leica_R4%E2%80%93R7",
    B + "leicaflex": _WIKI + "Leicaflex",
    B + "leicaflex-sl": _WIKI + "Leicaflex#Leicaflex_SL",
    B + "d-lux-7": _WIKI + "Panasonic_Lumix_DMC-LX100#Leica_D-Lux_7",
    B + "q3-43": _WIKI + "Leica_Q3_43",
}


def spec_for(entity_id: str, parents: dict[str, str | None]) -> dict:
    """부모 → 자기 순서로 겹쳐 쓴 사양. parents: 엔티티 ID → 부모 ID."""
    chain, cur = [], entity_id
    while cur and cur not in chain:
        chain.append(cur)
        cur = BASED_ON.get(cur) or parents.get(cur)
    out: dict = {}
    for key in reversed(chain):
        out.update(SPECS.get(key, {}))
    return {k: v for k, v in out.items() if v is not None}


# ═════════════ v1-2 (2026-11-16): 나머지 분류 모델 전부 — 확실한 값(연도·종류·마운트·초점거리·조리개)만 ═════════════
def _b(kind: str, mount: str, years: str | None = None, **kw) -> dict:
    return dict(kind=kind, mount=mount, years=years, **kw)


def _l(focal, aperture: str, mount: str, years: str | None = None, **kw) -> dict:
    return dict(focal=focal, aperture=aperture, mount=mount, years=years, **kw)


FILM_RF, DIGI_RF, MIRRORLESS, COMPACT, FILM_COMPACT, SLR, MEDIUM = (
    "필름 RF", "디지털 RF", "미러리스", "컴팩트", "필름 컴팩트", "필름 SLR", "중형 디지털")
NO_RF = "필름 (거리계 없음)"

SPECS.update({
    # 바르낙·초기 스크루 마운트
    B + "standard": _b(NO_RF, "LTM", "1932–", finder="거리계 없음"),
    B + "i-compur": _b(NO_RF, "고정 Elmar 50mm f/3.5", "1926–", shutter="콤푸어 렌즈 셔터"),
    B + "ic": _b(NO_RF, "LTM", "1949–1952", finder="거리계·파인더 없음"),
    B + "if": _b(NO_RF, "LTM", "1952–1957", finder="거리계 없음", note="플래시 싱크"),
    B + "ig": _b(NO_RF, "LTM", "1957–1960", finder="거리계 없음"),
    B + "iic": _b(FILM_RF, "LTM", "1948–1951", finder="연동 거리계", top_speed="1/500"),
    B + "iif": _b(FILM_RF, "LTM", "1951–1956", finder="연동 거리계", note="플래시 싱크"),
    B + "iia": _b(FILM_RF, "LTM", finder="연동 거리계"),
    B + "iiib": _b(FILM_RF, "LTM", "1938–1946", finder="연동 거리계", top_speed="1/1000", note="거리계·파인더 창이 붙음"),
    B + "iiid": _b(FILM_RF, "LTM", finder="연동 거리계", top_speed="1/1000", note="셀프타이머 달린 IIIc"),
    B + "250": _b(FILM_RF, "LTM", "1934–", finder="연동 거리계", note="필름 10m, 250장 촬영"),
    B + "72": _b(FILM_RF, "LTM", "1954–1957", finder="연동 거리계", note="하프 프레임 18×24mm"),
    B + "0-series-2004": _b(NO_RF, "고정 50mm", note="1923년 0-시리즈 복각"),
    B + "x-ray": _b(NO_RF, "LTM"),
    B + "mifilmca": _b(NO_RF, "LTM", note="현미경 촬영용"),
    # M 필름
    B + "m1": _b(NO_RF, "M", "1959–1964", finder="파인더 35·50 (거리계 없음)", meter="없음", shutter="기계식 천 셔터", top_speed="1/1000"),
    B + "md": _b(NO_RF, "M", "1964–1966", finder="없음", meter="없음", shutter="기계식 천 셔터", top_speed="1/1000"),
    B + "md-post": _b(NO_RF, "M", finder="없음", note="우체국용 24×27mm"),
    B + "m2-r": dict(years="1969–1970", note="M4식 빠른 필름 장전을 단 M2"),
    B + "m3j": dict(years="1994", note="M3 40주년 복각 한정판"),
    B + "m4-2": _b(FILM_RF, "M", "1977–1980", finder="0.72x", framelines="35·50·90·135", meter="없음",
                   shutter="기계식 천 셔터", top_speed="1/1000", note="셀프타이머 없앰, 모터 장착 가능"),
    B + "m4-p": _b(FILM_RF, "M", "1981–1986", finder="0.72x", framelines="28·35·50·75·90·135", meter="없음",
                   shutter="기계식 천 셔터", top_speed="1/1000", note="M4-2에 28·75 프레임라인 추가"),
    B + "m4-mot": dict(note="모터 드라이브용 M4"),
    B + "m-a": _b(FILM_RF, "M", "2014–", finder="0.72x", framelines="28·35·50·75·90·135", meter="없음", weight_g=578,
                  shutter="기계식 천 셔터", top_speed="1/1000", note="배터리 없이 작동하는 완전 기계식"),
    B + "mp6": _b(FILM_RF, "M"),
    B + "cl-film": _b(FILM_RF, "M", "1973–1976", framelines="40·50·90", meter="TTL (스윙 암)",
                      top_speed="1/1000", note="미놀타와 함께 만든 작은 M 마운트 바디"),
    # M 디지털
    B + "m8-2": dict(years="2008–", top_speed="1/4000", note="M8에 조용한 셔터·사파이어 액정"),
    B + "m9-p": dict(years="2011–", weight_g=600, note="M9에 사파이어 액정, 빨간 로고 없음 (배터리 포함 600g)"),
    B + "m-e": dict(years="2012–", note="M9 바탕 보급형 (Typ 220)"),
    B + "m-monochrom-ccd": dict(years="2012–", sensor_mp=18, sensor="풀프레임 CCD", mono=True),
    B + "m-monochrom-246": dict(years="2015–", sensor_mp=24, sensor="풀프레임 CMOS", mono=True),
    B + "m262": dict(years="2015–", video="없음", note="M 240에서 라이브 뷰 동영상을 뺀 보급형"),
    B + "m-d262": dict(years="2016–", video="없음", note="뒷면 액정 없음"),
    B + "m-e240": dict(years="2019–"),
    B + "m10-d": dict(years="2018–", note="뒷면 액정 없음"),
    B + "m10-e": dict(),
    B + "m11-monochrom": dict(years="2023–", mono=True, weight_g=542),
    B + "m11-d": dict(years="2024–", note="뒷면 액정 없음"),
    B + "m-ev1": _b(MIRRORLESS, "M", "2025–", finder="EVF 576만 화소 (0.76x)", sensor_mp=60, sensor="풀프레임 BSI CMOS",
                    top_speed="1/4000 (전자 1/16000)", weight_g=495, note="거리계 대신 전자식 파인더를 단 M (배터리 포함 495g)"),
    # SL·TL·X·Q·S
    B + "t701": _b(MIRRORLESS, "TL", "2014–", sensor_mp=16, sensor="APS-C", note="터치 화면 위주 조작"),
    B + "tl": _b(MIRRORLESS, "TL", "2016–", sensor_mp=16, sensor="APS-C"),
    B + "tl2": _b(MIRRORLESS, "TL", "2017–", sensor_mp=24, sensor="APS-C", video="4K"),
    B + "x1": _b(COMPACT, "고정 Elmarit 24mm f/2.8", "2009–", sensor_mp=12, sensor="APS-C"),
    B + "x2": _b(COMPACT, "고정 Elmarit 24mm f/2.8", "2012–", sensor_mp=16, sensor="APS-C"),
    B + "x-e": _b(COMPACT, "고정 Elmarit 24mm f/2.8", "2014–", sensor_mp=16, sensor="APS-C"),
    B + "x113": _b(COMPACT, "고정 Summilux 23mm f/1.7", "2014–", sensor_mp=16, sensor="APS-C"),
    B + "x-u": _b(COMPACT, "고정 Summilux 23mm f/1.7", "2016–", sensor_mp=16, sensor="APS-C", note="수중·방진 컴팩트"),
    B + "x-vario": _b(COMPACT, "고정 Vario-Elmar 18–46mm", "2013–", sensor_mp=16, sensor="APS-C"),
    B + "q-p": dict(years="2018–", note="Q(Typ 116)에 빨간 로고 없음"),
    B + "q3-monochrom": dict(years="2025–", mono=True),
    B + "s2": _b(MEDIUM, "S", "2008–", sensor_mp=37.5, sensor="중형 45×30mm"),
    B + "s006": _b(MEDIUM, "S", "2012–", sensor_mp=37.5, sensor="중형 45×30mm"),
    B + "s007": _b(MEDIUM, "S", "2018–", sensor_mp=37.5, sensor="중형 45×30mm", video="4K"),
    B + "s3": _b(MEDIUM, "S", "2020–", sensor_mp=64, sensor="중형 45×30mm"),
    B + "s1": _b("스캐너 카메라", "고정", note="스튜디오용 스캔 방식 디지털 카메라"),
    # 컴팩트·즉석
    B + "d-lux": _b(COMPACT, "고정 줌"),
    B + "d-lux-109": dict(years="2014–", sensor="포서드"),
    B + "digilux": _b(COMPACT, "고정"),
    B + "c-lux": _b(COMPACT, "고정 줌", "2018–", sensor="1인치"),
    B + "c-lux-old": _b(COMPACT, "고정 줌"),
    B + "v-lux": _b("브리지 컴팩트", "고정 줌"),
    B + "c-series": _b(FILM_COMPACT, "고정"),
    B + "c2-zoom": _b(FILM_COMPACT, "고정 줌", "1991–"),
    B + "cm": _b(FILM_COMPACT, "고정 Summarit 40mm f/2.4", "2003–"),
    B + "cm-zoom": _b(FILM_COMPACT, "고정 줌"),
    B + "minilux": _b(FILM_COMPACT, "고정 Summarit 40mm f/2.4", "1995–"),
    B + "minilux-zoom": _b(FILM_COMPACT, "고정 줌"),
    B + "mini": _b(FILM_COMPACT, "고정"),
    B + "z2x": _b(FILM_COMPACT, "고정 줌"),
    B + "af-c1": _b(FILM_COMPACT, "고정", "1989–"),
    B + "sofort": _b("즉석 카메라", "고정", "2016–", note="인스탁스 미니 필름"),
    B + "sofort-2": _b("즉석 카메라", "고정", "2019–", note="디지털로 찍고 골라서 인화"),
    # R·Leicaflex
    B + "leicaflex": _b(SLR, "R", "1964–1968", meter="외부 노출계", top_speed="1/2000"),
    B + "leicaflex-sl": _b(SLR, "R", "1968–1974", meter="TTL (5% 선택 측광)", weight_g=770),
    B + "leicaflex-sl2": _b(SLR, "R", "1974–1976", meter="TTL"),
    B + "r3": _b(SLR, "R", "1976–1980", shutter="전자식", note="조리개 우선 자동, 미놀타와 협업"),
    B + "r4s": _b(SLR, "R", "1983–", shutter="전자식", note="R4 보급형"),
    B + "r5": _b(SLR, "R", "1987–", shutter="전자식"),
    B + "r6": _b(SLR, "R", "1988–1992", shutter="기계식", note="배터리 없이 셔터 작동"),
    B + "r6-2": _b(SLR, "R", "1992–2002", shutter="기계식", top_speed="1/2000"),
    B + "r7": _b(SLR, "R", "1992–1997", shutter="전자식"),
    B + "r-e": _b(SLR, "R", "1990–", shutter="전자식"),
    B + "r8": _b(SLR, "R", "1996–2002", shutter="전자식"),
    B + "r9": _b(SLR, "R", "2002–2009", shutter="전자식"),
    B + "nasa": dict(note="우주 사용용 특수 바디"),

    # ───── 렌즈: M ─────
    L + "summicron:50": dict(focal=50, aperture="f/2"),
    L + "summicron:50:collapsible": dict(years="1953–1960", min_focus_m=1.0, note="접이식 경통"),
    L + "summicron:50:rigid": dict(years="1956–1968", min_focus_m=1.0, mount="M"),
    L + "summicron:50:dr": dict(years="1956–1968", min_focus_m=0.48, mount="M", note="듀얼 레인지, 근접은 안경(고글) 달고 48cm"),
    L + "summicron:50:v3": dict(years="1969–1979", min_focus_m=0.7, mount="M"),
    L + "summicron-m:35": dict(focal=35, aperture="f/2", mount="M"),
    L + "summicron-m:35:asph:v1": dict(years="1997–2016", note="플라스틱 걸쇠식 후드"),
    L + "summicron-m:35:asph:v2": dict(years="2016–", note="조리개 날 11장, 나사식 금속 후드"),
    L + "summicron-m:35:v1-8element": dict(years="1958–1969", min_focus_m=0.7, elements="8/6", note="8매 렌즈"),
    L + "summicron-m:35:v1-eyes": dict(years="1958–1969", elements="8/6", note="8매 렌즈, M3용 안경(고글) 달림"),
    L + "summicron-m:35:v2": dict(years="1969–1971", min_focus_m=0.7, elements="6", note="6매 렌즈, 독일 생산"),
    L + "summicron-m:35:v3": dict(years="1971–1979", min_focus_m=0.7, elements="6", note="6매 렌즈, 캐나다 생산"),
    L + "summicron-m:35:v4": dict(years="1979–1997", min_focus_m=0.7, elements="7/5", note="7매 렌즈, '보케 킹'으로 불림"),
    L + "summicron-m:28:asph": dict(focal=28, aperture="f/2", mount="M"),
    L + "summicron-m:28:asph:v1": dict(years="2000–2016", min_focus_m=0.7),
    L + "summicron-m:28:asph:v2": dict(years="2016–2023", min_focus_m=0.7),
    L + "summicron-m:28:asph:v3": dict(years="2023–", min_focus_m=0.4, note="최단 40cm 근접, 접이식 후드 내장"),
    L + "elmarit-m:28": dict(focal=28, aperture="f/2.8", mount="M"),
    L + "elmarit-m:21": _l(21, "f/2.8", "M", "1980–1997"),
    L + "elmarit-m:21:asph": _l(21, "f/2.8", "M", "1997–"),
    L + "elmarit-m:24:asph": _l(24, "f/2.8", "M", "1996–"),
    L + "elmar:24:asph": _l(24, "f/3.8", "M", "2008–"),
    L + "summilux-m:21": _l(21, "f/1.4", "M", "2008–"),
    L + "summilux-m:24": _l(24, "f/1.4", "M", "2008–"),
    L + "summilux-m:28": _l(28, "f/1.4", "M", "2014–"),
    L + "summilux-m:90": _l(90, "f/1.5", "M", "2019–"),
    L + "noctilux-m:50:f1.0": dict(years="1976–2008", aperture="f/1.0", min_focus_m=1.0),
    L + "noctilux:50:f1.2-original": _l(50, "f/1.2", "M", "1966–1975", min_focus_m=1.0, note="양면 비구면 원조 Noctilux"),
    L + "noctilux-m:75": _l(75, "f/1.25", "M", "2018–"),
    L + "noctilux-m:35": dict(focal=35, mount="M"),
    L + "summarit-m:35": dict(focal=35, mount="M"),
    L + "summarit-m:50": dict(focal=50, mount="M"),
    L + "summarit-m:75": dict(focal=75, mount="M"),
    L + "summarit-m:90": dict(focal=90, mount="M"),
    L + "summarit-m:35:f2.5": dict(years="2007–2014", aperture="f/2.5"),
    L + "summarit-m:50:f2.5": dict(years="2007–2014", aperture="f/2.5"),
    L + "summarit-m:75:f2.5": dict(years="2007–2014", aperture="f/2.5"),
    L + "summarit-m:90:f2.5": dict(years="2007–2014", aperture="f/2.5"),
    L + "summarit-m:35:f2.4": dict(years="2014–", aperture="f/2.4"),
    L + "summarit-m:50:f2.4": dict(years="2014–", aperture="f/2.4"),
    L + "summarit-m:75:f2.4": dict(years="2014–", aperture="f/2.4"),
    L + "summarit-m:90:f2.4": dict(years="2014–", aperture="f/2.4"),
    L + "elmar-m:50:f2.8": dict(focal=50, aperture="f/2.8", note="접이식 경통"),
    L + "elmar-m:50:f2.8:v1": dict(years="1957–1974", mount="M"),
    L + "elmar-m:50:f2.8:elmar-m": dict(years="1994–2007", mount="M"),
    L + "super-angulon:21": dict(focal=21, mount="M"),
    L + "super-angulon:21:f4": dict(aperture="f/4", years="1958–"),
    L + "super-angulon:21:f3.4": dict(aperture="f/3.4", years="1963–"),
    L + "super-elmar-m:18": _l(18, "f/3.8", "M", "2009–"),
    L + "super-elmar-m:21": _l(21, "f/3.4", "M", "2011–"),
    L + "tri-elmar-m:16-18-21": _l("16·18·21", "f/4", "M", "2002–"),
    L + "tri-elmar-m:28-35-50": _l("28·35·50", "f/4", "M", "1998–"),
    L + "tri-elmar-m:28-35-50:e49": dict(note="1세대, 필터 E49"),
    L + "tri-elmar-m:28-35-50:e46": dict(note="2세대, 필터 E46"),
    L + "macro-elmar-m:90": _l(90, "f/4", "M", "2003–", note="접이식 경통"),
    L + "tele-elmar-m:135": _l(135, "f/4", "M"),
    L + "apo-telyt-m:135": _l(135, "f/3.4", "M", "1998–", min_focus_m=1.5),
    L + "hologon:15": _l(15, "f/8", "M", "1972–"),
    L + "summicron-c:40": _l(40, "f/2", "M", "1973–", note="CL(필름)용"),
    L + "elmar-c:90": _l(90, "f/4", "M", "1973–", note="CL(필름)용"),
    L + "summaron-m:28:f5.6": dict(focal=28, aperture="f/5.6", min_focus_m=1.0),
    L + "summaron-m:28:f5.6:original": dict(years="1955–1963", mount="LTM"),
    L + "summaron-m:28:f5.6:reissue": dict(years="2016–", mount="M", note="1955년 Summaron 28 복각"),
    L + "summaron:35": dict(focal=35),
    L + "summaron:35:f2.8": dict(aperture="f/2.8", mount="M", years="1958–1974"),
    L + "summicron-r:50": dict(mount="R"),
    L + "summaron:35:f3.5-eyes": dict(aperture="f/3.5", mount="M", note="M3용 안경(고글) 달림"),
    L + "summaron:35:f2.8-eyes": dict(aperture="f/2.8", mount="M", note="M3용 안경(고글) 달림"),
    L + "thambar:90": _l(90, "f/2.2", None, note="소프트 포커스 렌즈"),
    L + "thambar:90:original": dict(years="1935–", mount="LTM"),
    L + "thambar:90:reissue": dict(years="2017–", mount="M"),
    # 스크루 마운트 옛 렌즈
    L + "summitar:50": _l(50, "f/2", "LTM", "1939–1953", min_focus_m=1.0, note="접이식 경통"),
    L + "summar:50": _l(50, "f/2", "LTM", "1933–", note="접이식 경통"),
    L + "summarit:50:f1.5": _l(50, "f/1.5", "LTM", "1949–"),
    L + "xenon:50": _l(50, "f/1.5", "LTM", "1936–"),
    L + "summarex:85": _l(85, "f/1.5", "LTM", "1943–"),
    L + "summicron-l:90": _l(90, "f/2", "LTM", "1957–"),
    L + "summicron-l:35": _l(35, "f/2", "LTM", "1958–1963", elements="8", note="8매 렌즈, 1세대 스크루 마운트"),
    L + "summicron:35:ltm-asph": _l(35, "f/2", "LTM", note="스크루 마운트 한정판"),
    L + "elmar:50:f3.5": _l(50, "f/3.5", "LTM", note="접이식 경통"),
    L + "elmar:50:f3.5:m-mount": dict(mount="M"),
    L + "elmar:35": _l(35, "f/3.5", "LTM"),
    L + "elmar:90": _l(90, "f/4", None),
    L + "elmar:105": _l(105, "f/6.3", "LTM", note="'마운틴 엘마'"),
    L + "elmar:135": _l(135, "f/4", "M"),
    L + "hektor:28": _l(28, "f/6.3", "LTM"),
    L + "hektor:50": _l(50, "f/2.5", "LTM"),
    L + "hektor:73": _l(73, "f/1.9", "LTM"),
    L + "hektor:125": _l(125, "f/2.5", "비소플렉스"),
    L + "elmar:65": _l(65, "f/3.5", "비소플렉스"),
    L + "telyt:visoflex": dict(mount="비소플렉스"),
    L + "telyt:visoflex:200": dict(focal=200, aperture="f/4"),
    L + "telyt:visoflex:280": dict(focal=280, aperture="f/4.8"),
    L + "telyt:visoflex:400-f5": dict(focal=400, aperture="f/5"),
    L + "telyt:visoflex:400-f68": dict(focal=400, aperture="f/6.8"),
    L + "telyt:visoflex:560": dict(focal=560),
    L + "macro-elmar:100:bellows": _l(100, "f/4", "비소플렉스·벨로즈"),
    # ───── 렌즈: R ─────
    L + "summilux-r:50": _l(50, "f/1.4", "R"),
    L + "summilux-r:35": _l(35, "f/1.4", "R"),
    L + "summilux-r:80": _l(80, "f/1.4", "R"),
    L + "summicron-r:35": _l(35, "f/2", "R"),
    L + "summicron-r:90": _l(90, "f/2", "R"),
    L + "apo-summicron-r:90": _l(90, "f/2", "R", "2002–"),
    L + "apo-summicron-r:180": _l(180, "f/2", "R"),
    L + "elmarit-r:19": _l(19, "f/2.8", "R"),
    L + "elmarit-r:24": _l(24, "f/2.8", "R"),
    L + "elmarit-r:28": _l(28, "f/2.8", "R"),
    L + "elmarit-r:35": _l(35, "f/2.8", "R"),
    L + "elmarit-r:90": _l(90, "f/2.8", "R"),
    L + "elmarit-r:100": dict(focal=100, mount="R"),
    L + "elmarit-r:135": _l(135, "f/2.8", "R"),
    L + "elmarit-r:180": _l(180, "f/2.8", "R"),
    L + "apo-elmarit-r:180": _l(180, "f/2.8", "R"),
    L + "elmar-r:180": _l(180, "f/4", "R"),
    L + "fisheye-elmarit-r:16": _l(16, "f/2.8", "R", note="어안"),
    L + "super-elmar-r:15": _l(15, "f/3.5", "R"),
    L + "super-angulon-r:21": dict(focal=21, mount="R"),
    L + "super-angulon-r:28": dict(focal=28, mount="R"),
    L + "pa-curtagon-r:35": _l(35, "f/4", "R", note="시프트 렌즈"),
    L + "macro-elmarit-r:60": _l(60, "f/2.8", "R", note="매크로"),
    L + "apo-macro-elmarit-r:100": _l(100, "f/2.8", "R", note="매크로"),
    L + "apo-telyt-r:180": _l(180, "f/3.4", "R"),
    L + "apo-telyt-r:280": _l(280, "f/4", "R"),
    L + "mr-telyt-r:500": _l(500, "f/8", "R", note="반사 망원"),
    L + "telyt-r:long": dict(mount="R"),
    L + "telyt-r:long:250": dict(focal=250),
    L + "telyt-r:long:350": dict(focal=350),
    L + "telyt-r:long:400": dict(focal=400),
    L + "telyt-r:long:560": dict(focal=560),
    L + "telyt-r:long:800": dict(focal=800),
    L + "vario-elmar-r:21-35": _l("21–35", "f/3.5–4", "R"),
    L + "vario-elmar-r:28-70": _l("28–70", "f/3.5–4.5", "R"),
    L + "vario-elmar-r:35-70": dict(focal="35–70", mount="R"),
    L + "vario-elmar-r:70-210": _l("70–210", "f/4", "R"),
    L + "vario-elmar-r:75-200": dict(focal="75–200", mount="R"),
    L + "vario-elmar-r:80-200": dict(focal="80–200", mount="R"),
    L + "vario-elmar-r:105-280": _l("105–280", "f/4.2", "R"),
    L + "vario-elmarit-r:28-90": _l("28–90", "f/2.8–4.5", "R"),
    L + "vario-elmarit-r:35-70": _l("35–70", "f/2.8", "R"),
    L + "apo-vario-elmarit-r:70-180": _l("70–180", "f/2.8", "R"),
    # ───── 렌즈: SL·TL·S ─────
    L + "apo-summicron-sl:21": _l(21, "f/2", "L"),
    L + "apo-summicron-sl:28": _l(28, "f/2", "L"),
    L + "apo-summicron-sl:35": _l(35, "f/2", "L"),
    L + "apo-summicron-sl:50": _l(50, "f/2", "L"),
    L + "apo-summicron-sl:75": _l(75, "f/2", "L"),
    L + "apo-summicron-sl:90": _l(90, "f/2", "L"),
    L + "summicron-sl:28": _l(28, "f/2", "L"),
    L + "summicron-sl:35": _l(35, "f/2", "L"),
    L + "summicron-sl:50": _l(50, "f/2", "L"),
    L + "summilux-sl:50": _l(50, "f/1.4", "L", "2016–"),
    L + "super-vario-elmar-sl:16-35": _l("16–35", "f/3.5–4.5", "L"),
    L + "super-vario-elmarit-sl:14-24": _l("14–24", "f/2.8", "L"),
    L + "vario-elmarit-sl:28-70": _l("28–70", "f/2.8–4", "L"),
    L + "vario-elmarit-sl:70-200": _l("70–200", "f/2.8", "L"),
    L + "apo-vario-elmarit-sl:90-280": _l("90–280", "f/2.8–4", "L"),
    L + "vario-elmar-sl:100-400": _l("100–400", "f/5–6.3", "L"),
    L + "summicron-tl:23": _l(23, "f/2", "TL"),
    L + "summilux-tl:35": _l(35, "f/1.4", "TL"),
    L + "elmarit-tl:18": _l(18, "f/2.8", "TL"),
    L + "apo-macro-elmarit-tl:60": _l(60, "f/2.8", "TL", note="매크로"),
    L + "vario-elmar-tl:18-56": _l("18–56", "f/3.5–5.6", "TL"),
    L + "super-vario-elmar-tl:11-23": _l("11–23", "f/3.5–4.5", "TL"),
    L + "apo-vario-elmar-tl:55-135": _l("55–135", "f/3.5–4.5", "TL"),
    L + "elmarit-s:30": _l(30, "f/2.8", "S"),
    L + "elmarit-s:45": _l(45, "f/2.8", "S"),
    L + "summarit-s:35": _l(35, "f/2.5", "S"),
    L + "summarit-s:70": _l(70, "f/2.5", "S"),
    L + "summicron-s:100": _l(100, "f/2", "S"),
    L + "apo-macro-summarit-s:120": _l(120, "f/2.5", "S", note="매크로"),
    L + "apo-elmar-s:180": _l(180, "f/3.5", "S"),
    L + "ts-apo-elmar-s:120": _l(120, "f/5.6", "S", note="틸트·시프트"),
    L + "super-elmar-s:24": _l(24, "f/3.5", "S"),
    L + "vario-elmar-s:30-90": _l("30–90", "f/3.5–5.6", "S"),
})

BASED_ON.update({
    B + "barnack-military": B + "iiic",
    B + "iii-black-paint": B + "iii",
    B + "iiia-monte-en-sarre": B + "iiia",
    B + "iiig-swedish": B + "iiig",
    B + "iiid": B + "iiic",
    B + "ke-7a": B + "m4",
    B + "m2-r": B + "m2",
    B + "m3j": B + "m3",
    B + "m4-mot": B + "m4",
    B + "mp3": B + "mp-film",
    B + "cl-film-50-jahre": B + "cl-film",
    B + "m8-2": B + "m8",
    B + "m9-p": B + "m9",
    B + "m-e": B + "m9",
    B + "m-monochrom-ccd": B + "m9",
    B + "m-monochrom-246": B + "m240",
    B + "m262": B + "m240",
    B + "m-d262": B + "m262",
    B + "m-e240": B + "m240",
    B + "m10-d": B + "m10",
    B + "m10-e": B + "m10",
    B + "m11-monochrom": B + "m11",
    B + "m11-d": B + "m11",
    B + "q-p": B + "q",
    B + "q3-monochrom": B + "q3",
    B + "r4s": B + "r4",
    L + "apo-summicron-m:90:black-paint": L + "apo-summicron-m:90",
    L + "apo-summicron-m:90:safari": L + "apo-summicron-m:90",
    L + "apo-summicron-m:90:titan": L + "apo-summicron-m:90",
    L + "summicron-m:90:black-paint": L + "summicron-m:90",
    L + "hektor:135:military": L + "hektor:135",
    L + "summar:50:tropen": L + "summar:50",
    L + "summicron:50:compur": L + "summicron:50:collapsible",
    L + "summaron:35:f3.5-eyes": L + "summaron:35:f3.5",
    L + "summaron:35:f2.8-eyes": L + "summaron:35:f2.8",
    L + "summicron-m:35:asph-black-paint": L + "summicron-m:35:asph",
    L + "summicron-m:35:asph-50-jahre": L + "summicron-m:35:asph",
    L + "summicron-m:35:asph-lhsa": L + "summicron-m:35:asph",
    L + "summicron-m:35:asph-korea-60": L + "summicron-m:35:asph",
    L + "summicron-m:35:asph-black-chrome": L + "summicron-m:35:asph",
    L + "summicron:50:rigid-early": L + "summicron:50:rigid",
    L + "summicron:50:rigid-late": L + "summicron:50:rigid",
    L + "summicron:50:rigid-black-paint": L + "summicron:50:rigid",
    L + "noctilux-m:50:f1.0:v2-e58": L + "noctilux-m:50:f1.0",
    L + "noctilux-m:50:f1.0:v3-e60": L + "noctilux-m:50:f1.0",
    L + "noctilux-m:50:f1.0:v4-builtin-hood": L + "noctilux-m:50:f1.0",
    L + "noctilux-m:50:f1.0:last-100": L + "noctilux-m:50:f1.0",
    L + "noctilux-m:50:f1.0:unspecified": L + "noctilux-m:50:f1.0",
    L + "noctilux-m:50:f0.95-korea-70": L + "noctilux-m:50:f0.95",
    L + "apo-summicron-m:50:lhsa": L + "apo-summicron-m:50",
    L + "apo-summicron-m:50:black-chrome": L + "apo-summicron-m:50",
    L + "apo-summicron-m:50:red": L + "apo-summicron-m:50",
    L + "apo-summicron-m:50:titan": L + "apo-summicron-m:50",
})


# ═════════════ 배터리 (2026-11-16 사장님 예시 '배터리가 필요한 바디') ═════════════
# 셔터·노출계 방식에서 나오는 값. 필름 바디는 직접 나눔, 디지털·필름 컴팩트는 종류로 '필수'.
BAT_NONE, BAT_METER, BAT_SHUTTER, BAT_ALWAYS = "필요 없음 (완전 기계식)", "노출계에만 (없어도 셔터 작동)", "필수 (전자식 셔터)", "필수"
_BATTERY = {
    BAT_NONE: ["standard", "ic", "if", "ig", "i", "ii", "iia", "iic", "iif", "iii", "iii-black-paint", "iiia", "iiia-monte-en-sarre",
               "iiib", "iiic", "iiid", "iiif", "iiig", "iiig-swedish", "250", "72", "barnack-military", "0-series-2004", "x-ray",
               "i-compur", "md", "md-post", "m1", "m2", "m2-r", "m3", "m3j", "m4", "m4-2", "m4-p", "m4-mot", "m-a", "ke-7a"],
    BAT_METER: ["m5", "m6", "mp-film", "mp3", "mp6", "cl-film", "cl-film-50-jahre", "leicaflex", "leicaflex-sl", "leicaflex-sl2", "r6", "r6-2"],
    BAT_SHUTTER: ["m7", "r-e", "r3", "r4", "r4s", "r5", "r7", "r8", "r9"],
}
for _value, _ids in _BATTERY.items():
    for _id in _ids:
        SPECS.setdefault(B + _id, {})["battery"] = _value
for _key, _spec in SPECS.items():
    if _key.startswith(B) and "battery" not in _spec and _spec.get("kind") in (DIGI_RF, MIRRORLESS, COMPACT, FILM_COMPACT, MEDIUM, "즉석 카메라", "브리지 컴팩트"):
        _spec["battery"] = BAT_ALWAYS


# ═════════════ 2026-12-02 밤샘: 현행 M 렌즈 — 라이카 공식 technical-specification 페이지 ═════════════
# 공식 값으로 확인·채움. 같은 엔티티에 옛 버전이 섞인 렌즈(Elmarit-M 28 ASPH·Summicron-M 35 ASPH)는 옛 값을 두고 note에 개정판 차이.
_LENS_OFF = "https://leica-camera.com/en-int/photography/lenses/m/"
for _id, _upd in {
    "summicron-m:50:current": dict(weight_g=240),
    "apo-summicron-m:50": dict(weight_g=300),
    "apo-summicron-m:90": dict(weight_g=500),
    "apo-summicron-m:75": dict(elements="7/5", weight_g=430),
    "apo-summicron-m:35": dict(years="2021–", focal=35, aperture="f/2", mount="M", min_focus_m=0.3, elements="10/5", filter="E39",
                               weight_g=320, note="최단 30cm 근접"),
    "summicron-m:35:asph": dict(note="2016년 개정판은 나사식 금속 후드 안에 Series VII 필터"),
    "elmarit-m:28:asph": dict(note="2016년 개정판(현행)은 필터 E39, 약 175g"),
    "summilux-m:28": dict(min_focus_m=0.7, elements="10/7", weight_g=440),
    "summilux-m:21": dict(min_focus_m=0.7, elements="10/8", filter="Series VII (후드 안)", weight_g=580),
    "noctilux-m:50:f0.95": dict(weight_g=700),
    "super-elmar-m:21": dict(min_focus_m=0.7, elements="8/7", filter="E46", weight_g=298),
    "tri-elmar-m:16-18-21": dict(min_focus_m=0.5, elements="10/7", filter="E67", weight_g=335),
}.items():
    SPECS.setdefault(L + _id, {}).update(_upd)
CHECKED.update({
    L + "summicron-m:50:current": _LENS_OFF + "summicron-m-50mm-f2-black/technical-specification",
    L + "apo-summicron-m:50": _LENS_OFF + "apo-summicron-m-50mm-f2-asph-black/technical-specification",
    L + "apo-summicron-m:90": _LENS_OFF + "apo-summicron-m-90mm-f2-asph-black/technical-specification",
    L + "apo-summicron-m:75": _LENS_OFF + "apo-summicron-m-75mm-f2-asph-black/technical-specification",
    L + "apo-summicron-m:35": _LENS_OFF + "apo-summicron-m-35-f2-asph-black-anodized-finish/technical-specification",
    L + "summicron-m:35:asph": _LENS_OFF + "summicron-m-35mm-f2-asph-black/technical-specification",
    L + "elmarit-m:28:asph": _LENS_OFF + "elmarit-m-28mm-f2-8-asph-black/technical-specification",
    L + "summilux-m:28": _LENS_OFF + "summilux-m-28mm-f1-4-asph-black/technical-specification",
    L + "summilux-m:21": _LENS_OFF + "summilux-m-21mm-f1-4-asph-black/technical-specification",
    L + "noctilux-m:50:f0.95": _LENS_OFF + "noctilux-m-50mm-f0-95-asph-black/technical-specification",
    L + "super-elmar-m:21": _LENS_OFF + "super-elmar-m-21mm-f3-4-asph-black/technical-specification",
    L + "tri-elmar-m:16-18-21": _LENS_OFF + "tri-elmar-m-16-18-21mm-f4-asph-black/technical-specification",
})

# 2026-12-05 밤샘: 라이카 공식 사양 페이지로 확인한 현행 M 렌즈 8개
_LENS_OFF2 = "https://leica-camera.com/en-int/photography/lenses/m/"
for _id, _upd in {
    "summilux-m:50:asph:asph-ii": dict(focal=50, aperture="f/1.4", mount="M", min_focus_m=0.45, elements="8/5", filter="E46", weight_g=377),
    "summilux-m:35:asph-fle2": dict(focal=35, aperture="f/1.4", mount="M", min_focus_m=0.4, elements="9/5", filter="E46", weight_g=338),
    "summicron-m:28:asph:v3": dict(focal=28, aperture="f/2", mount="M", min_focus_m=0.4, elements="9/6", filter="E46", weight_g=275),
    "noctilux-m:75": dict(min_focus_m=0.85, elements="9/6", filter="E67", weight_g=1055),
    "noctilux-m:35": dict(aperture="f/1.2", min_focus_m=0.5, elements="10/5", filter="E49", weight_g=416),
    "macro-elmar-m:90": dict(min_focus_m=0.8, elements="4/4", filter="E39", weight_g=230, note="접이식 경통, 매크로 어댑터를 끼면 최대 1:2 (무게 약 350g)"),
    "apo-telyt-m:135": dict(elements="5/4", filter="E49", weight_g=450),
    "summaron-m:28:f5.6:reissue": dict(min_focus_m=1.0, elements="6/4", filter="E34", weight_g=165),
}.items():
    SPECS.setdefault(L + _id, {}).update(_upd)
CHECKED.update({
    L + "summilux-m:50:asph:asph-ii": _LENS_OFF2 + "leica-summilux-m-50-f14-asph-black/technical-specification",
    L + "summilux-m:35:asph-fle2": _LENS_OFF2 + "summilux-m-35mm-f1-4-asph-black/technical-specification",
    L + "summicron-m:28:asph:v3": _LENS_OFF2 + "summicron-m-28-f2-asph-black/technical-specification",
    L + "noctilux-m:75": _LENS_OFF2 + "noctilux-m-75-f1-25-asph/technical-specification",
    L + "noctilux-m:35": _LENS_OFF2 + "noctilux-m-35mm-f1-2-asph-black/technical-specification",
    L + "macro-elmar-m:90": _LENS_OFF2 + "macro-elmar-m-90mm-f4-black/technical-specification",
    L + "apo-telyt-m:135": _LENS_OFF2 + "apo-telyt-m-135mm-f3-4-black/technical-specification",
    L + "summaron-m:28:f5.6:reissue": _LENS_OFF2 + "summaron-m-28mm-f5-6-silver/technical-specification",
})

# 2026-12-06 밤샘: 라이카 공식 technical-specification 페이지 (SL 줌 3개 — 최단거리·구성·필터·무게 채움)
_SL_OFF = "https://leica-camera.com/en-int/photography/lenses/sl/"
SPECS.update({
    L + "super-vario-elmar-sl:16-35": _l("16–35", "f/3.5–4.5", "L", min_focus_m=0.25, elements="18/12", filter="E82", weight_g=990),
    L + "vario-elmarit-sl:24-90": _l("24–90", "f/2.8–4", "L", "2015–", min_focus_m="0.3 (24mm) · 0.45 (90mm)", elements="18/15", filter="E82", weight_g=1140),
    L + "apo-vario-elmarit-sl:90-280": _l("90–280", "f/2.8–4", "L", min_focus_m="0.6 (90mm) · 1.4 (280mm)", elements="23/17", filter="E82", weight_g=1710),
})
CHECKED.update({
    L + "super-vario-elmar-sl:16-35": _SL_OFF + "super-vario-elmar-sl-16-35mm-f3-5-4-5-asph-black/technical-specification",
    L + "vario-elmarit-sl:24-90": _SL_OFF + "vario-elmarit-sl-24-90mm-f2-8-4-asph-black/technical-specification",
    L + "apo-vario-elmarit-sl:90-280": _SL_OFF + "apo-vario-elmarit-sl-90-280mm-f2-8-4-black/technical-specification",
})

# 2026-12-11 밤샘: 라이카 공식 사양 페이지·라이카 위키로 6개 모델 확인 (값이 출처마다 다른 칸은 비움)
SPECS.setdefault(L + "vario-elmarit-sl:24-70", {}).update(
    min_focus_m="0.18 (24mm) · 0.38 (70mm)", elements="19/15", filter="E82", weight_g="856 (후드 제외)")
SPECS.setdefault(L + "noctilux-m:50:f1.2-asph", {}).update(elements="6/4")
SPECS.setdefault(L + "summarit-m:75:f2.4", {}).update(focal=75, mount="M", min_focus_m=0.7, elements="6/4", filter="E46", weight_g="325 (후드 제외)")
SPECS.setdefault(L + "summarit-m:50:f2.4", {}).update(focal=50, mount="M", min_focus_m=0.8, filter="E46")
SPECS.setdefault(L + "summarit-m:90:f2.4", {}).update(focal=90, mount="M", filter="E46", weight_g=346)
SPECS.setdefault(B + "q2-monochrom", {}).update(sensor_mp=47.3, finder="EVF 368만 화소 OLED")
CHECKED.update({
    L + "vario-elmarit-sl:24-70": _SL_OFF + "vario-elmarit-sl-24-70-f2-8-asph-black-finish/technical-specification",
    L + "noctilux-m:50:f1.2-asph": "https://leica-camera.com/en-int/photography/lenses/m/noctilux-m-50-f1-2-asph-black-finish/technical-specification",
    L + "summarit-m:75:f2.4": "https://leica-camera.com/en-PT/photography/lenses/m/summarit-m-75mm-f2-4-silver/technical-specification",
    L + "summarit-m:50:f2.4": "https://leica-camera.com/en-AU/photography/lenses/m/summarit-m-50mm-f2-4-silver/technical-specification",
    L + "summarit-m:90:f2.4": "https://wiki.l-camera-forum.com/leica-wiki.en/index.php/90mm_f/2.4_Summarit-M",
    B + "q2-monochrom": "https://leica-camera.com/en-US/node/4259",
})

# 2026-12-17 밤샘: 라이카 공식 사양서로 2개 모델 확인 (무게는 출처마다 337·377 g, 320·338 g로 달라 비움)
CHECKED.update({
    L + "summilux-m:50:asph": "https://leica-camera.com/sites/default/files/pm-107144-EN_Datenblatt-Summilux-M-50---Classic.pdf",
    L + "summilux-m:35:asph-fle": "https://leica-camera.com/en-US/photography/lenses/m/summilux-m-35mm-f1-4-asph-black/technical-specification",
})
