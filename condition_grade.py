"""컨디션 공통 등급 — 사이트마다 다른 표기를 한 기준으로.

등급표 원본: '카메라브릿지 컨디션 등급표' 문서 (2026-10-04 초안).
  N 신품·미사용 · S 최상(99%↑) · A 상(97~98%) · B 중상(94~96%, 기준) · C 중(90~93%) · D 하(89%↓) · X 고장·부품용
반환: (등급 또는 None, 근거)  근거 = label(매장 등급 표기) | title(제목) | text(설명 글) | image(사진 평가)
"""
from __future__ import annotations

import html as _html
import re

GRADES = ["N", "S", "A", "B", "C", "D", "X"]

_BROKEN = re.compile(r"고장|부품용|작동\s?불량|ジャンク|\bjunk\b|for parts|^\s*parts?\s*[-–:]|spares|as-?is\b|not working", re.I)  # 'Parts - Leica M6 Classic'($612) 시세에서 빼기 (2026-11-19)
_NEW = re.compile(r"신품|미사용|未使用|新品|\bbrand new\b|\bunused\b|(?<!asph )(?<!asph\. )(?<!bit )\bnew\b(?! ?(old|york|elmar|summicron|summilux|version|ver|type|\(\d{4}))", re.I)

# 일본 매장 (기타무라·나니와 등)
# 나니와는 AB+·AB-·B+도 씀. 사진 평가(표기 가리고 23점, 사진 3장씩, 2026-10-14): 사진이 이 대응보다 평균 0.9등급 후함
# (기존 매장 0.8과 비슷) → 공통 대응 그대로. AB+는 A, AB-는 B, B+는 사진이 B와 차이 없어 C.
# 이 대응 기준 정확 일치 4/23 · 한 등급 이내 15/23.
_JP = {"AA": "S", "A": "A", "AB+": "A", "AB": "B", "AB-": "B", "B+": "C", "B": "C", "C": "D"}
# 영국 Ffordes
_FFORDES = {"NEW": "N", "MINT": "N", "MINT-": "S", "E++": "A", "E+": "B", "E": "C", "VG": "D", "G": "D", "F": "X"}
# 영어권 설명·표기 (긴 표현 먼저)
_EN = [
    (r"like[\s-]?new|(?<!near\s)(?<!near-)\bmint\b(?!-)", "S"),
    (r"near[\s-]?mint|exc(?:ellent)?\s?\+{5}", "A"),
    (r"exc(?:ellent)?\s?\+{3,4}|excellent\s?\+|excellent plus", "B"),
    (r"\bexcellent\b|very good|\bvg\b", "C"),
    (r"\bgood\b|\bfair\b|\buser\b|heavy wear|well[\s-]used", "D"),
]


# 설명 글(Kamerastore·Miami)의 말투: 'good condition'은 보통 사용감이라 등급 표기의 Good(D)보다 후하게
_DESC = [
    (r"like[\s-]?new|(?<!near\s)(?<!near-)\bmint\b|as new", "S"),
    (r"near[\s-]?mint|\bexcellent\b|minimal (signs of )?(use|wear)", "B"),
    (r"very good|\bgood\b|minor (cosmetic )?wear|light wear", "C"),
    (r"\bfair\b|heavy wear|well[\s-]used|signs of heavy|brassing", "D"),
]
DESC_PREFIX = "설명: "


def from_percent(value: int) -> str:
    if value >= 99:
        return "S"
    if value >= 97:
        return "A"
    if value >= 94:
        return "B"
    if value >= 90:
        return "C"
    return "D"


def grade_of(site: str | None, condition: str | None, title: str | None = "") -> tuple[str | None, str | None]:
    cond = (condition or "").strip()
    title = title or ""
    if _BROKEN.search(title) or _BROKEN.search(cond):
        return "X", "title" if _BROKEN.search(title) else "label"
    if _NEW.search(title):
        return "N", "title"
    pct = re.fullmatch(r"(\d{2,3})\s?%", cond)
    if pct and int(pct.group(1)) <= 100:  # '400%'는 컨디션이 아니라 상품 크기 (BE@RBRICK 400%, 2026-11-02 등급 점검에서 발견)
        return from_percent(int(pct.group(1))), "label"
    if pct:
        return None, None
    up = cond.upper()
    if site and ("기타무라" in site or "일본" in site) and up in _JP:
        return _JP[up], "label"
    if site and "ffordes" in site.lower() and up in _FFORDES:
        return _FFORDES[up], "label"
    if site == "CameraOccasion (네덜란드)" and cond.startswith("CameraOccasion: "):
        state = cond.removeprefix("CameraOccasion: ").strip().lower()
        # 목록 별 아이콘 대신 상세 상태 문구. 20개 사진 표본으로 보수적으로 대응.
        mapped = {"nieuwstaat": "A", "vrijwel nieuwstaat": "A", "zo goed als nieuw": "A",
                  "gebruikt maar in zeer nette staat": "B"}
        return (mapped[state], "label") if state in mapped else (None, None)
    # Soper Photographic (영국): 상품 설명의 'Cosmetic: Excellent/Very good/Good overall…'. 2026-11-19 밤샘 사진 12개(카메라·렌즈 판매 중 전부) × 1장:
    # 정확히 일치 9/12, 한 등급 이내 12/12 (Excellent 2개는 사진도 A, Very good 중 3개가 A와 B 경계).
    if site == "Soper Photographic (영국)" and cond.startswith("Soper: "):
        value = cond.removeprefix("Soper: ").strip().lower()
        for pattern, grade in [(r"^(?:excellent|like new|mint)", "A"), (r"^very good", "B"), (r"^good", "C"), (r"^(?:fair|poor)", "D")]:
            if re.search(pattern, value):
                return grade, "text"
        return None, None

    # Lensrentals (미국): 구매 페이지 매물마다 종합(Overall) 등급 New·Like new·Excellent·Very good·Good·Fair·Meh·Parts only.
    # 매물별 사진이 없어(대표 사진만) 사진 평가를 못 함 → 매장 등급 설명(외관 Very Good = '긁힘·가벼운 찍힘·가벼운 브라싱',
    # Passed = '찍힘 많음·깊은 찍힘·심한 도장 벗겨짐')과 다른 미국 매장 대응에 맞춰 정함 (2026-11-30 밤샘, 확인 필요)
    if site == "Lensrentals (미국)" and cond.startswith("Lensrentals: "):
        return {"new": "N", "like new": "A", "excellent": "A", "very good": "B", "good": "C", "fair": "D",
                "meh": "D", "parts only": "X"}.get(cond.removeprefix("Lensrentals: ").strip().lower()), "label"
    # Andreella (이탈리아): 별점 5단계 Come nuovo·Ottimo('pochissimi segni d'uso, vicino al nuovo')·Buono('lievi segni')·
    # Discreto('segni d'uso visibili')·Vintage('evidenti segni, garanzia limitata'). 매장 등급표 글로 정함 (2026-12-01 밤샘, 매물 1개라 사진 평가 못 함)
    if site == "Andreella (이탈리아)" and cond.startswith("Andreella: "):
        return {"come nuovo": "S", "ottimo": "A", "buono": "B", "discreto": "C", "vintage": "D"}.get(
            cond.removeprefix("Andreella: ").strip().lower()), "label"
    # Photo40 (이탈리아): 요약 첫머리 'Condizioni B+' (A+·A·A-·B+·B·B-·C). 2026-12-01 밤샘 사진 11개(렌즈 8·바디 3, 매장 B+ 9·A- 1·B 1):
    # 렌즈는 대체로 A, 바디는 B로 보여 매장 B+ ≈ 공통 B. 정확히 일치 5/11 · 한 등급 이내 11/11
    if site == "Photo40 (이탈리아)" and cond.startswith("Photo40: "):
        return {"A+": "S", "A": "A", "A-": "A", "B+": "B", "B": "C", "B-": "C", "C+": "D", "C": "D"}.get(
            cond.removeprefix("Photo40: ").strip().upper()), "label"
    # Cambrian Photography (영국): 태그 Excellent/Good, 없으면 설명 'Condition: Used … light signs of use'. 2026-11-19 밤샘 사진 4개(렌즈·악세사리 전부): 4/4 일치.
    if site == "Cambrian Photography (영국)" and cond.startswith("Cambrian: "):
        return {"excellent": "A", "good": "B", "used": "B"}.get(cond.removeprefix("Cambrian: ").strip().lower()), "text"
    # UNIT Camera Shop (태국): 설명 'Condition:' 목록(영어·태국어)의 상태 말을 minor/moderate/heavy로. 2026-11-19 밤샘 사진 9개(판매 중 라이카 전부, 표기 가림):
    # 정확히 일치 6/9, 한 등급 이내 9/9. 'minor scratches' 3개는 사진도 B, 금 간 가죽·광학 흐림은 C.
    if site == "UNIT Camera Shop (태국)" and cond.startswith("UNIT: "):
        return {"minor": "B", "moderate": "C", "heavy": "D"}.get(cond.removeprefix("UNIT: ").strip().lower()), "text"
    if cond == "Grainlab: hervorragend":
        return "B", "text"
    # Cape Town 20개 × 3장: 정확 12/20, 한 등급 이내 20/20. 일반 영문 대응보다 한 칸 후한 매장.
    if site == "Leica Boutique Cape Town (남아공)" and cond.startswith("설명: "):
        value = cond[4:].lower()
        for pattern, grade in [(r"like new", "S"), (r"mint|excellent|minimal signs", "A"), (r"very good", "B"), (r"brassing", "C")]:
            if re.search(pattern, value):
                return grade, "text"
    if cond.startswith("LeicaBoutique: "):
        return {"LNIB": "S", "MINT": "A", "MINT-": "A"}.get(cond[15:].strip().upper()), "label"
    if cond.startswith(KS_PREFIX):
        return _KS_GRADE.get(cond[len(KS_PREFIX):]), "text"
    if cond.startswith(REALCAMERA_PREFIX):
        return realcamera_grade(cond[len(REALCAMERA_PREFIX):]), "label"
    if cond.startswith(SCANPHOTO_PREFIX):
        return _SCANPHOTO.get(cond[len(SCANPHOTO_PREFIX):].strip().lower()), "label"
    if cond.startswith(MEDIAJOY_PREFIX):
        return _MEDIAJOY.get(cond[len(MEDIAJOY_PREFIX):].strip()), "label"
    if cond.startswith(KATSUMIDO_PREFIX):
        return _KATSUMIDO.get(cond[len(KATSUMIDO_PREFIX):].strip().upper()), "label"
    if cond.startswith(ADOPHOTO_PREFIX):
        return _ADOPHOTO.get(cond[len(ADOPHOTO_PREFIX):].strip().upper()), "label"
    if cond.startswith(PCH_PREFIX):
        return _PCH.get(cond[len(PCH_PREFIX):].strip().upper()), "label"
    if cond.startswith(FOTOMUNDUS_PREFIX):
        return _FOTOMUNDUS.get(cond[len(FOTOMUNDUS_PREFIX):].strip().lower()), "label"
    if cond.startswith(JBV_PREFIX):
        return _JBV.get(cond[len(JBV_PREFIX):].strip().upper()), "label"
    if cond.startswith(FOTOK_PREFIX):
        return _FOTOK.get(cond[len(FOTOK_PREFIX):].strip()), "label"
    if cond.startswith(LBPN_PREFIX):
        return _LBPN.get(cond[len(LBPN_PREFIX):].strip().lower()), "label"
    if cond.startswith(F64_PREFIX):
        return _F64.get(cond[len(F64_PREFIX):].strip().lower().replace("ă", "a")), "label"
    if cond.startswith(KAMERADOKTORN_PREFIX):
        return _KAMERADOKTORN.get(cond[len(KAMERADOKTORN_PREFIX):].strip().lower()), "label"
    if cond.startswith(GOECKER_PREFIX):
        return _GOECKER.get(cond[len(GOECKER_PREFIX):].strip()), "label"
    if cond.startswith(RECYCLED_PREFIX):
        return _RECYCLED.get(cond[len(RECYCLED_PREFIX):].strip().lower()), "label"
    if cond.startswith(PORTSSAR_PREFIX):
        return _nebo(cond[len(PORTSSAR_PREFIX):].strip().split("/")[0]), "label"
    if cond.startswith(KAMERAHAUS_PREFIX):
        return _nebo(cond[len(KAMERAHAUS_PREFIX):].strip().split("/")[0]), "label"
    if cond.startswith(VICTORY_PREFIX):
        return _VICTORY.get(cond[len(VICTORY_PREFIX):].strip().upper()), "label"
    if cond.startswith(CAMERAMALL_PREFIX):
        return _CAMERAMALL.get(cond[len(CAMERAMALL_PREFIX):].strip().lower()), "label"
    if cond.startswith(NEBO_PREFIX):
        return _nebo(cond[len(NEBO_PREFIX):].strip().split("/")[0]), "label"
    if cond.startswith(FOTOERHARDT_PREFIX):
        return _FOTOERHARDT.get(cond[len(FOTOERHARDT_PREFIX):].strip().upper()), "label"
    if cond.startswith(KAMERAKLINIKUM_PREFIX):
        return _KAMERAKLINIKUM.get(cond[len(KAMERAKLINIKUM_PREFIX):].strip().lower()), "label"
    if cond.startswith(FOTOC_PREFIX):
        return _FOTOC.get(cond[len(FOTOC_PREFIX):].strip().upper()), "label"
    if cond.startswith(DIGITALSTORE_PREFIX):
        return _DIGITALSTORE.get(cond[len(DIGITALSTORE_PREFIX):].strip().upper()), "label"
    if cond.startswith(HEBENSTREIT_PREFIX):
        return _HEBENSTREIT.get(cond[len(HEBENSTREIT_PREFIX):].strip().upper()), "label"
    if cond.startswith(AUDIOPHIL_PREFIX):
        return _AUDIOPHIL.get(cond[len(AUDIOPHIL_PREFIX):].strip().upper()), "label"
    if cond.startswith(CAMERA31_PREFIX):
        return _CAMERA31.get(cond[len(CAMERA31_PREFIX):].strip().upper()), "label"
    if cond.startswith(PHOTORUSER_PREFIX):
        return _PHOTORUSER.get(cond[len(PHOTORUSER_PREFIX):].strip().upper()), "label"
    if cond.startswith(FUJII_PREFIX):
        return _FUJII.get(cond[len(FUJII_PREFIX):].strip()), "label"
    if cond.startswith(KUECHER_PREFIX):
        return _KUECHER.get(cond[len(KUECHER_PREFIX):].strip().upper()), "label"
    if cond.startswith(DCGRAZ_PREFIX):
        return _DCGRAZ.get(cond[len(DCGRAZ_PREFIX):].strip().upper()), "label"
    if cond.startswith(PACIFICRIM_PREFIX):
        return _PACIFICRIM.get(cond[len(PACIFICRIM_PREFIX):].strip().upper()), "label"
    if cond.startswith(CAMERACOLLECTION_PREFIX):
        return _CAMERACOLLECTION.get(cond[len(CAMERACOLLECTION_PREFIX):].strip().upper()), "label"
    if cond.startswith(SUNRISE_PREFIX):
        return _SUNRISE.get(cond[len(SUNRISE_PREFIX):].strip().upper()), "label"
    if cond.startswith(MORITZ_PREFIX):
        return _MORITZ.get(cond[len(MORITZ_PREFIX):].strip()), "label"
    if cond.startswith(FOTOMEYER_PREFIX):
        return _FOTOMEYER.get(cond[len(FOTOMEYER_PREFIX):].strip().lower()), "label"
    if cond.startswith(PANAJOU_PREFIX):
        return _PANAJOU.get(cond[len(PANAJOU_PREFIX):].strip().lower()), "label"
    if cond.startswith(FOTOGOERLITZ_PREFIX):
        return _FOTOGOERLITZ.get(cond[len(FOTOGOERLITZ_PREFIX):].strip().upper()), "label"
    if cond.startswith(FOTONO_PREFIX):
        return _FOTONO.get(cond[len(FOTONO_PREFIX):].strip()), "label"
    if cond.startswith(FCT_PREFIX):
        return _FCT.get(cond[len(FCT_PREFIX):].strip().upper()), "label"
    if cond.startswith(ARTCAMERA_PREFIX):
        return _ARTCAMERA.get(cond[len(ARTCAMERA_PREFIX):].strip().upper()), "label"
    if cond.startswith(ABC_PREFIX):
        return _ABC.get(cond[len(ABC_PREFIX):].strip().upper()), "label"
    if cond.startswith(ITSCAMERA_PREFIX):
        return _ITSCAMERA.get(cond[len(ITSCAMERA_PREFIX):].strip().upper()), "label"
    if cond.startswith(LCF_PREFIX):
        letter = cond[len(LCF_PREFIX):].strip()[:1].upper()
        return (_LCF[letter], "label") if letter in _LCF else (None, None)
    if cond.startswith(NOC_PREFIX):
        return _NOC.get(cond[len(NOC_PREFIX):].strip().upper().replace(" ", "")), "label"
    if cond.startswith(CAMTEC_PREFIX):
        return _CAMTEC.get(cond[len(CAMTEC_PREFIX):].strip().upper()), "label"
    if cond.startswith(HARRISON_PREFIX):
        return _HARRISON.get(cond[len(HARRISON_PREFIX):].strip()), "label"
    if cond.startswith(WEX_PREFIX):
        return _WEX.get(re.sub(r"\s*\(.*\)\s*$", "", cond[len(WEX_PREFIX):]).strip().lower()), "label"
    if cond.startswith(CALUMET_PREFIX):
        return _CALUMET.get(cond[len(CALUMET_PREFIX):].strip()), "label"
    if cond.startswith(CAMERAWEST_PREFIX):
        return _CAMERAWEST.get(cond[len(CAMERAWEST_PREFIX):].strip()), "label"
    if cond.startswith(PETERLOY_PREFIX):
        cosmetic, _, working = cond[len(PETERLOY_PREFIX):].strip().partition("/")
        if working == "J":
            return "X", "label"
        grade = _PETERLOY.get(cosmetic)
        if grade and working in ("G", "H") and GRADES.index(grade) < GRADES.index("D"):
            grade = "D"  # 결함 있음·미확인은 외관과 상관없이 D
        return grade, "label"
    if cond.startswith(AKASAKA_PREFIX):
        return _AKASAKA.get(cond[len(AKASAKA_PREFIX):].strip()), "label"
    if cond.startswith(FOTOPIA_PREFIX):
        return _FOTOPIA.get(cond[len(FOTOPIA_PREFIX):].split(" / ")[0].strip().upper()), "label"
    if cond.startswith(SCHOUTEN_PREFIX):
        return _SCHOUTEN.get(cond[len(SCHOUTEN_PREFIX):].strip().lower()), "text"
    if cond.startswith(GLAZERS_PREFIX):
        return _GLAZERS.get(cond[len(GLAZERS_PREFIX):].strip().upper()), "label"
    if cond.startswith(AGF_PREFIX):
        return _AGF.get(cond[len(AGF_PREFIX):].strip().upper()), "label"
    if cond.startswith(TAMARKIN_PREFIX):
        return _TAMARKIN.get(cond[len(TAMARKIN_PREFIX):].strip().upper()), "label"
    if cond.startswith(LEICA_CLASSIC_PREFIX):
        return _LEICA_CLASSIC.get(cond[len(LEICA_CLASSIC_PREFIX):].strip().upper()), "label"
    if cond.startswith(FOTOHANDEL_PREFIX):
        return _FOTOHANDEL.get(cond[len(FOTOHANDEL_PREFIX):].replace(" ", "").upper()), "label"
    if cond.startswith(SANPOU_PREFIX):
        return _SANPOU.get(cond[len(SANPOU_PREFIX):].strip().upper()), "label"
    if cond.startswith(KIKUYA_PREFIX):
        return _KIKUYA.get(cond[len(KIKUYA_PREFIX):].strip().upper()), "label"
    if cond.startswith(SABATINI_PREFIX):
        return _SABATINI.get(cond[len(SABATINI_PREFIX):].strip().upper()), "label"
    if cond.startswith(GBK_PREFIX):
        return _GBK.get(cond[len(GBK_PREFIX):].strip().upper()), "label"
    if cond.startswith(MPEX_PREFIX):
        return _MPEX.get(cond[len(MPEX_PREFIX):].strip()), "label"
    if cond.startswith(SC_PREFIX):
        return _SC.get(cond[len(SC_PREFIX):].strip().upper()), "label"
    if cond.startswith(HS_PREFIX):
        return _HS.get(cond[len(HS_PREFIX):].strip().upper()), "label"
    if cond.startswith(TIMS_PREFIX):
        return tims_grade(cond[len(TIMS_PREFIX):]), "text"
    if cond.startswith(KM_PREFIX):
        return _km_grade(cond[len(KM_PREFIX):].strip().upper()), "label"
    if cond.startswith(CBG_PREFIX):
        return _CBG.get(cond[len(CBG_PREFIX):].strip()), "label"
    if cond.startswith(KOMEHYO_PREFIX):
        return _KOMEHYO.get(cond[len(KOMEHYO_PREFIX):].strip()), "label"
    if cond.startswith(FUJIKOSHI_PREFIX):
        return _FUJIKOSHI.get(cond[len(FUJIKOSHI_PREFIX):].strip()), "label"
    if cond.startswith(OTSUKA_PREFIX):
        return _OTSUKA.get(cond[len(OTSUKA_PREFIX):].strip()), "label"
    if cond.startswith(OHBAYASHI_PREFIX):
        return _OHBAYASHI.get(cond[len(OHBAYASHI_PREFIX):].strip()), "label"
    if cond.startswith(JCAMERA_PREFIX):
        return jcamera_grade(cond[len(JCAMERA_PREFIX):].strip()), "label"
    if cond.startswith(HEIDELBERG_PREFIX):
        return _HEIDELBERG.get(cond[len(HEIDELBERG_PREFIX):].strip()), "label"
    if cond.startswith(MFCAMERA_PREFIX):
        return _MFCAMERA.get(cond[len(MFCAMERA_PREFIX):].strip().title()), "label"
    if cond.startswith(CLASSICCONNECTION_PREFIX):
        return _CLASSICCONNECTION.get(cond[len(CLASSICCONNECTION_PREFIX):].strip().upper()), "label"
    if cond.startswith(CLASSICCAMERA_PREFIX):
        return _CLASSICCAMERA.get(cond[len(CLASSICCAMERA_PREFIX):].strip()), "label"
    if cond.startswith(JCH_PREFIX):
        return _JCH.get(cond[len(JCH_PREFIX):].strip().lower()), "label"
    if cond.startswith(ROTERPUNKT_PREFIX):
        return _ROTERPUNKT.get(cond[len(ROTERPUNKT_PREFIX):].strip().upper()), "label"
    if cond.startswith(PHOTOGRAFICA_PREFIX):
        return _PHOTOGRAFICA.get(cond[len(PHOTOGRAFICA_PREFIX):].strip().lower()), "text"
    if cond.startswith(SUFFREN_PREFIX):
        return _SUFFREN.get(cond[len(SUFFREN_PREFIX):].strip()), "label"
    if cond.startswith(RANGEFINDER_PREFIX):
        value = cond[len(RANGEFINDER_PREFIX):].strip()
        if value.upper() == "NEW":
            return "N", "label"
        return (rangefinder_grade(int(value)), "label") if value.isdigit() else (None, None)
    if cond.startswith(LECUIT_PREFIX):
        return _LECUIT.get(cond[len(LECUIT_PREFIX):].strip().upper()), "label"
    if cond.startswith(OHNUKI_PREFIX):
        return _OHNUKI.get(cond[len(OHNUKI_PREFIX):].strip().upper()), "label"
    if cond.startswith(VIBE_PREFIX):
        return _VIBE.get(cond[len(VIBE_PREFIX):].strip().upper()), "label"
    if cond.startswith(KOESTER_PREFIX):
        return _KOESTER.get(cond[len(KOESTER_PREFIX):].strip()), "text"
    if cond.startswith(CE_PREFIX):
        phrase = cond[len(CE_PREFIX):]
        return next((g for pat, g in _CE if re.search(pat, phrase, re.I)), None), "text"
    if cond.startswith(LUCKY_PREFIX):
        return _LUCKY.get(cond[len(LUCKY_PREFIX):].strip().upper()), "label"
    if cond.startswith(APERTURE_PREFIX):
        return _APERTURE.get(cond[len(APERTURE_PREFIX):].strip()), "label"
    if cond.startswith(MK_PREFIX):
        if "not working" in cond:
            return "X", "label"
        for pattern, grade in _MK:
            if re.search(pattern, cond, re.I):
                return grade, "text"
        return None, None
    if cond.startswith(CARDINAL_PREFIX):
        return _cardinal_grade(cond[len(CARDINAL_PREFIX):].strip()), "text"
    if cond.startswith(FIVESTAR_PREFIX):
        return _FIVESTAR.get(cond[len(FIVESTAR_PREFIX):].strip()), "text"
    if cond.startswith(LSA_PREFIX):
        return _LSA.get(cond[len(LSA_PREFIX):].strip()), "text"
    if cond.startswith(MS_PREFIX):
        return _MS.get(cond[len(MS_PREFIX):].strip().upper()), "label"
    if cond.startswith(LEICASTOREPL_PREFIX):
        return _LEICASTOREPL.get(cond[len(LEICASTOREPL_PREFIX):].strip()), "text"
    if cond.startswith(KONSTANZ_PREFIX):
        return _KONSTANZ.get(cond[len(KONSTANZ_PREFIX):].strip()), "text"
    if cond.startswith(IT_PREFIX):
        return it_grade(cond[len(IT_PREFIX):]), "text"
    if cond.startswith(SH_PREFIX):
        return _SH.get(cond[len(SH_PREFIX):].strip().upper()), "label"
    if cond.startswith(DE_PREFIX):
        return de_grade(cond[len(DE_PREFIX):]), "text"
    if cond.startswith(DESC_PREFIX):
        for pattern, grade in _DESC:
            if re.search(pattern, cond[len(DESC_PREFIX):], re.I):
                return grade, "text"
        return None, None
    if cond and cond.lower() not in ("정보없음", "used", "new", ""):
        for pattern, grade in _EN:
            if re.search(pattern, cond, re.I):
                return grade, "text"
    if up == "NEW":
        return "N", "label"
    return None, None


# 이탈리아 Foto Dotti·Foto Ottica Cavour: 등급 표기 없이 설명 글 말투 ('IN OTTIME CONDIZIONI ESTETICHE E FUNZIONALI',
# 'In eccellenti condizioni estetiche ed ottiche'). 말뜻대로 맞춤 — 사진 확인 전 (2026-11-02, 일요일 등급 점검에서 볼 것)
IT_PREFIX = "IT: "
_IT = [
    (r"mai (?:stato )?(?:aperto|usato)|ancora (?:sigillat|imballat)|nuovo di (?:negozio|fabbrica)", "S"),
    (r"(?:pari|come) (?:al )?nuovo|perfette condizioni|condizioni perfette|stato perfetto|perfetto stato", "S"),
    (r"eccellenti condizioni|condizioni eccellenti|eccellente stato|stato eccellente|bellissim[oa]", "A"),
    (r"ottime condizioni|condizioni ottime|ottimo stato|stato ottimo|lievi segni d.uso|\bbell[oa]\b|molto buon[oa]", "B"),  # 'molto buono' Foto Prisma (2026-11-30)
    (r"buone condizioni|condizioni buone|buono stato|discrete condizioni|normali segni d.uso|segni d.uso", "C"),
    (r"evidenti segni d.uso|forti segni|molto usat|da revisionare|difettos", "D"),
]


def it_grade(phrase: str) -> str | None:
    for pattern, grade in _IT:
        if re.search(pattern, phrase or "", re.I):
            return grade
    return None


def it_condition(text: str) -> str | None:
    """이탈리아어 설명 글에서 컨디션 말투를 뽑아 'IT: ottime condizioni' 꼴로 (없으면 None)"""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    for pattern, _ in _IT:
        m = re.search(pattern, t, re.I)
        if m:
            return IT_PREFIX + m.group(0).lower()
    return None


# 독일 SHphoto: 상세 화면 'Zustand: AB, voll funktionsfähiger guter Zustand, mit leichten Gebrauchsspuren'.
# A 새것 같음 · AB 가벼운 사용감 · B 중간 사용감 · C 뚜렷한 사용감 (말뜻대로, 사진 확인 전 2026-11-02)
SH_PREFIX = "SH: "
_SH = {"A": "S", "A-": "A", "AB": "A", "B": "B", "BC": "C", "C": "C", "D": "D"}


# 독일 used-photo.de: 등급 표기 없이 설명 글 말투 ('äußerst gepflegten Zustand (Near Mint)', 'leichte Gebrauchsspuren').
# 말뜻대로 맞추고 사진 평가로 확인 (2026-11-03). 위에서부터 먼저 맞는 것
DE_PREFIX = "DE: "
_DE = [
    (r"neuwertig|wie neu|unbenutzt|neuzustand", "S"),
    (r"near ?mint|praktisch (?:keine|nicht)|kaum (?:sichtbare )?gebrauchsspuren|minimale[n]? (?:\w+[, ]+){0,3}gebrauchsspuren", "A"),
    (r"leichte[n]? (?:\w+[, ]+){0,3}gebrauchsspuren|sehr (?:gut|schön)|gepflegt", "B"),  # 'äußerst gepflegt'도 사진으로는 B~C
    (r"deutliche[n]? (?:\w+[, ]+){0,3}gebrauchsspuren|starke[n]? (?:\w+[, ]+){0,3}gebrauchsspuren|defekt|bastler", "D"),
    (r"normale[n]? (?:\w+[, ]+){0,3}gebrauchsspuren|gebrauchsspuren|guter? zustand", "C"),
]


def de_grade(phrase: str) -> str | None:
    for pattern, grade in _DE:
        if re.search(pattern, phrase or "", re.I):
            return grade
    return None


def de_condition(text: str) -> str | None:
    """독일어 설명 글에서 컨디션 말투를 뽑아 'DE: near mint' 꼴로 (없으면 None). 설명 앞쪽(상태 요약)에 먼저 나온 말을 씀 —
    뒤쪽 구성품·다른 물건 이야기의 'neuwertig'가 잡히지 않게 (사진 평가 2026-11-03)"""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    hits = [m for m in (re.search(pattern, t, re.I) for pattern, _ in _DE) if m]
    return DE_PREFIX + min(hits, key=lambda m: m.start()).group(0).lower() if hits else None


def describe_text(text: str) -> str | None:
    """설명 글에서 컨디션 표현을 뽑아 '컨디션' 칸에 넣을 말로 ('설명: Good condition' 꼴)."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    for pattern, _ in _DESC:
        m = re.search(rf"({pattern})(?: condition)?", t, re.I)
        if m:
            return DESC_PREFIX + m.group(0).strip()
    return None


# 홍콩 M & K Kamera: 설명 첫 문장이 정해진 몇 가지 말투 (2026-10-06 판매 중 815점 기준)
# 사진 평가(표기 가리고 28점, 사진 3장씩)로 맞춤: 'slightly used'와 'only minor signs of use'는 사진으로 갈리지 않아(각각 사진 A·B 중심)
# 둘 다 B. 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 감안했다.
MK_PREFIX = "M&K: "
_MK = [
    (r"brand new", "N"),
    (r"excellent condition", "A"),
    (r"excellent appearance|used preciously|only minor signs of use|slightly used", "B"),
    (r"normal signs of wear", "C"),
    (r"heavy (signs of )?(use|wear)|obvious signs", "D"),
]


def mk_condition(html: str) -> str | None:
    """M & K Kamera 상품 설명에서 컨디션 말투를 뽑아 'M&K: only minor signs of use' 꼴로."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or ""))
    if re.search(r"not working|for parts|as-?is", t, re.I):
        return MK_PREFIX + "not working"
    for pattern, _ in _MK:
        m = re.search(pattern, t, re.I)
        if m:
            return MK_PREFIX + m.group(0).lower()
    return None


# 핀란드 Kamerastore: 직원 메모(상품 설명) 말투로. 등급 표기가 없고, 사이트의 Restored·Certified·Rescue는 작동 상태 구분이라 외관 등급이 아님.
# 사진 평가(말투 가리고 30점, 사진 3장씩, 2026-10-06)로 맞춤 — 사진이 표기보다 한 등급쯤 후한 것을 감안.
KS_PREFIX = "Kamerastore: "
NEG = r"(won'?t|will not|do(es)? not|doesn'?t|don'?t|without) (significantly )?affect"
_KS = [  # (이름, 패턴) 위에서부터 먼저 걸리는 것
    ("issue", r"fungus|(moderate|major|heavy|some) haze|sticky|not working|doesn'?t work|does not work|broken|separation|inaccurate|needs? (a )?(repair|service)|light leak|(affects?|affecting) (the )?image|lower (the )?(overall )?image quality|a lot of (haze|scratch|coating|fungus)|de-?silver|very hazy|haze layers|not accurate|in ?accurate|pinholes"),
    ("heavy", r"quite worn|heavily worn|heavy (signs of )?(wear|use)|well[\s-]used|significant wear|brassing|very worn|lots of wear|a lot of (external )?wear|corrosion|paint is coming off"),
    ("some", r"some (general |light )?(wear|marks|signs)|a bit worn|moderate(ly)? (wear|worn)|noticeable wear|signs of (wear|use)|shows wear|has wear|\bworn\b|\bdents?\b|general scratches|moderate cosmetic"),
    ("minor", r"minor (external |cosmetic )?(wear|marks|scratch)|light (wear|marks)|small (marks|scratch)|slight(ly)? (wear|worn)|tiny (marks|scratch)"),
    ("great", r"great (working )?(shape|condition)|excellent|like new|very good (working )?condition|very clean|clean and|mint"),
    ("working", r"working well|works well|works (perfectly|great)|good working condition|in working condition|in (a )?good condition|cleaned, lubricated|tested working"),
]
_KS_GRADE = {"issue": "D", "heavy": "D", "some": "C", "minor": "B", "great": "B", "working": "B"}


def ks_condition(html: str) -> str | None:
    """Kamerastore 상품 설명(직원 메모)에서 말투 단계를 뽑아 'Kamerastore: minor' 꼴로."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or ""))
    for name, pattern in _KS:
        for m in re.finditer(pattern, t, re.I):
            if name == "issue" and re.search(NEG, t[max(0, m.start() - 60):m.end() + 40], re.I):
                continue
            return KS_PREFIX + name
    return None


# 라이카 프랑스 공식 중고 몰: 'A : Excellent'·'B : Very good'·'C : Good'·'D : Operational'·'E : Not fully operational'
LCF_PREFIX = "LCF: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-06): 사진이 표기보다 평균 0.6등급 후함 → 기존 매장(0.8)과 비슷해 글자 그대로.
# 정확 일치 8/24 · 한 등급 이내 21/24. D(Operational)는 사진은 깨끗해도 작동 문제를 뜻해 D로 둠.
_LCF = {"A": "A", "B": "B", "C": "C", "D": "D", "E": "X"}


# 이탈리아 Newoldcamera: A-·AB·BA·B+·B+/B·B/B+·B·BC·C (A-가 가장 좋음)
NOC_PREFIX = "NOC: "
# 사진 평가(표기 가리고 23점, 사진 3장씩, 2026-10-08): 사진이 표기보다 평균 0.6등급 후함 → 기존 매장(0.6~0.8)과 비슷해 그대로.
# 정확 일치 11/23 · 한 등급 이내 22/23. A-·AB는 상자까지 있는 새것 같은 매물이 많지만 사진 후함을 빼고 A.
_NOC = {"A-": "A", "AB": "A", "BA": "B", "B+": "B", "B+/B": "C", "B/B+": "C", "B": "C", "BC": "D", "C": "D"}


# 캐나다 Camtec Photo: 제목 끝 '*A+*'·'*A*'·'*A-*'·'Open Box' (Open Box는 미사용 데모·반품, 사진도 신품 견본)
CAMTEC_PREFIX = "Camtec: "
# 사진 평가(표기 가리고 20점, 사진 3장씩, 2026-10-11): 표기를 한 칸 위로 옮긴 등급과 사진이 거의 같음(평균 차이 0) →
# 기존 매장은 사진이 표기보다 0.8등급 후했으니 Camtec 표기가 그만큼 후한 것. 한 칸 내려 A+→A, A→B, A-→C.
# 내린 대응 기준 정확 일치 3/17 · 한 등급 이내 15/17 (Open Box 3점 제외, 사진이 평균 0.9등급 후함 — 기존 매장과 같음).
_CAMTEC = {"OPEN BOX": "N", "A+": "A", "A": "B", "A-": "C", "B+": "C", "B": "D", "B-": "D", "C": "D"}


# 영국 Aperture: 설명 첫 줄 'Mint'·'Mint-'·'Exc+++'·'Exc++'·'Exc+'·'Exc'·'User' (+ 'Brand New'은 New)
APERTURE_PREFIX = "Aperture: "
# 사진 평가(표기 가리고 26점, 사진 3장씩, 2026-10-13): 사진 평균 Mint S~A · Mint-·Exc+++·Exc++ A · Exc+·Exc B · User C~D.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 Mint A, Mint-·Exc+++·Exc++ B, Exc+·Exc C, User D.
# 이 대응 기준 정확 일치 4/26 · 한 등급 이내 20/26 (사진이 평균 1.1등급 후함 — Camtec 0.9·기존 0.8과 비슷).
# Mint-와 Exc++의 사진 차이가 없어 같은 B로 둔다 (Ffordes는 같은 글자를 더 후하게 쓰지만 이 매장 사진 기준).
_APERTURE = {"New": "N", "Mint": "A", "Mint-": "B", "Exc+++": "B", "Exc++": "B", "Exc+": "C", "Exc": "C", "User": "D"}
APERTURE_LABELS = set(_APERTURE)


# 영국 Harrison Cameras: 설명 끝 'Condition: Used - Very Good' (사이트 등급표 Mint·Excellent·Very Good·Good·Fairly Well Used)
HARRISON_PREFIX = "Harrison: "
# 사진 평가(표기 가리고 26점, 사진 3장씩, 2026-10-13): 사진 평균 Mint A · Excellent A · Very Good A~B · Good B.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 Mint A, Excellent B, Very Good B, Good C, Fairly Well Used D.
# 이 대응 기준 정확 일치 8/26 · 한 등급 이내 25/26 (사진이 평균 0.7등급 후함 — 기존 0.8과 비슷).
# Excellent와 Very Good의 사진 차이가 작아 같은 B로 둔다.
_HARRISON = {"Mint": "A", "Excellent": "B", "Very Good": "B", "Good": "C", "Fairly Well Used": "D"}


def harrison_condition(body_html: str) -> str | None:
    """Harrison 설명에서 등급 글자. 'Condition: Used - Very good'·'Condition Very Good …'·'Used - Excellent' 모두."""
    import html as _html
    text = _html.unescape(re.sub(r"<[^>]+>", "\n", body_html or ""))
    m = re.search(r"(?im)^\s*(?:condition\s*:?\s*)?(?:used\s*-\s*)?(mint|excellent|very good|good|fairly well used)\b", text)
    if not m:
        return None
    return {"mint": "Mint", "excellent": "Excellent", "very good": "Very Good",
            "good": "Good", "fairly well used": "Fairly Well Used"}[re.sub(r"\s+", " ", m.group(1).lower())]
# 영국 Wex Photo Video: 'Condition' 칸 'As new (10)'·'Mint (9+)'·'Excellent (9)'·'Very good (9-)'·'Good (8)' (괄호 숫자는 매장 점수)
WEX_PREFIX = "Wex: "
# 사진 평가(표기 가리고 26점, 사진 2~3장씩, 2026-10-13): 사진 평균 As new S~A · Mint A · Excellent A · Very good A · Good A~B.
# 사진이 표기보다 후한 만큼(기존 0.8등급) 빼면 As new S, Mint A, Excellent B, Very good B, Good C.
# 이 대응 기준 정확 일치 9/26 · 한 등급 이내 23/26 (사진이 평균 0.6등급 후함). Excellent·Very good은 사진 차이가 없어 같은 B.
# 표본에 없던 아래 등급(Well used 등)은 Wex 등급표 순서대로 D.
_WEX = {"as new": "S", "mint": "A", "excellent": "B", "very good": "B", "good": "C",
        "well used": "D", "heavily used": "D", "poor": "D"}
# 독일 Calumet: 등급 선택지 'Wie neu (A)'·'Sehr gut (AB)'·'Gut (B)'·'Akzeptabel (BC)'·'Stark gebraucht (C)'
CALUMET_PREFIX = "Calumet: "
# 사진 평가(표기 가리고 25점, 사진 3장씩, 2026-10-14): 사진 평균 Wie neu A · Sehr gut A · Gut B · Akzeptabel A~B · Stark gebraucht B~C.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 Wie neu A, Sehr gut B, Gut C, Akzeptabel C, Stark gebraucht D.
# 이 대응 기준 정확 일치 8/25 · 한 등급 이내 21/25 (사진이 평균 0.84등급 후함 — 기존 0.8과 같음).
_CALUMET = {"Wie neu": "A", "Sehr gut": "B", "Gut": "C", "Akzeptabel": "C", "Stark gebraucht": "D"}
# 미국 Camera West (+ Leica Store SF): 설명의 'I rate it cosmetically a (9+)' 점수 10-·9+·9·8+·8·7+
CAMERAWEST_PREFIX = "CameraWest: "
# 사진 평가(표기 가리고 25점, 사진 3장씩, 2026-10-14): 사진 평균 10- A · 9+ A~B · 9 B · 8+ B · 8 B · 7+ C.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 10- A, 9+ B, 9 B, 8+ C, 8 C, 7+ D.
# 이 대응 기준 정확 일치 7/25 · 한 등급 이내 23/25 (사진이 평균 0.72등급 후함 — 기존 0.8과 비슷). 표본 없는 10은 A, 7 이하는 D.
_CAMERAWEST = {"10": "A", "10-": "A", "9+": "B", "9": "B", "9-": "B", "8+": "C", "8": "C", "8-": "C",
               "7+": "D", "7": "D", "7-": "D", "6+": "D", "6": "D", "5": "D"}
# 영국 Peter Loy: 설명의 'Condition 4-5/E' — 외관 1(새것)·3(near mint)·4(Exc+)·5(Exc)·6(많이 씀), 작동 C·D·E(정상)·G(결함)·H(미확인)·J(사용 불가)
PETERLOY_PREFIX = "PeterLoy: "
# 사진 평가(표기 가리고 25점, 사진 1장씩 — 매장 사진이 대부분 1장, 2026-10-14): 사진 평균 3 A · 3-4 A~B · 4 A~B · 4-5 A~B · 5 B · 5-6 B.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 3 A, 3-4·4 B, 4-5·5 C, 5-6·6 D.
# 이 대응 기준 정확 일치 10/25 · 한 등급 이내 20/25 (사진이 평균 0.8등급 후함 — 기존과 같음).
_PETERLOY = {"1": "S", "1-2": "S", "2": "S", "2-3": "A", "3": "A", "3-4": "B", "4": "B", "4-5": "C", "5": "C",
             "5-6": "D", "6": "D", "6-7": "D", "7": "D"}
# 일본 Lucky Camera: 상세 '程度' AAA(미사용·극상)·AA(꽤 좋음)·AB(꽤 좋지만 흠 1~2곳)·A(보통 중고)·B(외관 많이 씀)·N(새것)
LUCKY_PREFIX = "Lucky: "
# 사진 평가(표기 가리고 25점, 사진 3장씩, 2026-10-14): 사진 평균 AA A · AB A~B · A B · B B~C.
# 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 AAA S, AA A, AB B, A C, B D.
# 이 대응 기준 정확 일치 10/25 · 한 등급 이내 20/25 (사진이 평균 0.84등급 후함 — 기존 0.8과 같음).
# 같은 글자라도 기타무라·나니와(A=상)보다 이 매장의 A가 '보통 중고'라 한 칸 낮음.
_LUCKY = {"N": "N", "AAA": "S", "AA": "A", "AB": "B", "A": "C", "B": "D"}
# 일본 Akasaka Camera: 목록 카드의 '程度' 新同品(새것 같음)·美品·良品·中(보통 중고). 극미품·並品은 표본 없어 순서대로.
AKASAKA_PREFIX = "Akasaka: "
# 사진 평가(표기 가리고 25점, 사진 3장씩, 2026-10-15): 美品 A 5 · 良品 A 6·B 3 · 中 A 4·B 1·C 5 · 新同品 S 1.
# 美品과 良品은 사진으로 차이가 거의 없어 둘 다 B, 中은 빈티지(니켈 엘마·헥토르·주마리트)는 C·나머지는 A로 갈려 C.
# 이 대응 기준 정확 일치 9/25 · 한 등급 이내 21/25 (사진이 평균 0.8등급 후함 — 기존 0.8과 같음).
_AKASAKA = {"新品": "N", "新同品": "S", "極美品": "A", "美品": "B", "良品": "B", "中": "C", "並品": "D", "並": "D"}
# 미국 Glazer's Camera: 제목 괄호 (M) Mint · (EX) Excellent · (VG) Very Good · (G)/(Good) · (Fair)
# 홍콩 Fotopia: 외관 등급 Brand New·New In Box·Mint -Like New(~99%)·Mint(~97-98%)·Mint-(~94-96%)·A+(~91-93%)·A·A/B·B+·B·C+·C·AS IS
# (매장 등급표, 2026-11-15). 퍼센트 대응(from_percent)과 같은 줄로 시작하고 사진 평가로 확인 (PR 본문)
FOTOPIA_PREFIX = "Fotopia: "
_FOTOPIA = {"BRAND NEW": "N", "NEW IN BOX": "N", "MINT -LIKE NEW": "S", "MINT": "S", "MINT-": "A", "A+": "A", "A": "B",
            "A/B": "B", "B+": "C", "B": "C", "C+": "D", "C": "D", "AS IS": "X"}
# 네덜란드 Schouten Select: 등급 표기 없이 설명 첫 문장에 상태 말 ('Very nice in almost like new condition …',
# 'Basically in like new condition, but rated a bit less …', 'New unused …'). 거의 모든 설명이 'like new'라
# '거의·가까운·조금 덜'을 한 칸 내림 (2026-11-15 밤샘, 사진 평가는 PR 본문)
SCHOUTEN_PREFIX = "Schouten: "
_SCHOUTEN = {"new unused": "N", "never used": "N", "like new": "S", "mint": "S", "almost like new": "A",
             "near mint": "A", "excellent": "A", "very nice": "A", "signs of use": "B", "good": "B", "used": "C", "fair": "C"}
_SCHOUTEN_ORDER = [("new unused", r"\bnew,? unused\b|\bunused\b"), ("never used", r"\bnever (?:been )?used\b"),
                   ("almost like new", r"(?:almost|close to|nearly|basically)[^.]{0,20}like new|like new[^.]{0,40}(?:rated a bit less|but rated)"),
                   ("near mint", r"\bnear mint\b|\bmint-\b"), ("like new", r"\blike new\b"), ("mint", r"\bmint\b"),
                   ("excellent", r"\bexcellent\b"), ("very nice", r"\bvery nice\b"),
                   ("signs of use", r"(?:clear|normal|visible|some) signs of use|\bwear\b"), ("good", r"\bgood (?:condition|working)"),
                   ("fair", r"\bfair\b|\bwell used\b|\bheavily used\b")]


def schouten_condition(body_html: str) -> str | None:
    """Schouten Select 설명 앞 두 문장에서 상태 말을 찾아 'Schouten: almost like new' 꼴로."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body_html or "")).strip()
    head = " ".join(re.split(r"(?<=[.!?])\s+", text)[:2]).lower()
    for label, pattern in _SCHOUTEN_ORDER:
        if re.search(pattern, head, re.I):
            return SCHOUTEN_PREFIX + label
    return None


GLAZERS_PREFIX = "Glazers: "
# 사진 평가(표기 가리고 25점, 사진 최대 3장, 2026-10-15): EX A 5·S 2 · VG A 7·B 1 · G A 3·B 2·C 1 · Fair B 3 · M A 1.
# Fair는 모두 렌즈 안 흐림·접합 분리(Haze·Cement separation)라 사진엔 안 보여도 D.
# 이 대응 기준 정확 일치 7/25 · 한 등급 이내 19/25 (사진이 평균 0.88등급 후함 — 기존 0.8과 비슷).
_GLAZERS = {"M": "S", "EX": "A", "VG": "B", "G": "C", "GOOD": "C", "FAIR": "D", "POOR": "D"}
# 홍콩 AGF Camera: 제목 별표 표기 *NEW OLD STOCK*·*BRAND NEW*·*UNUSED* 새것, *MINT* 새것 같음, *MINT-* 거의 새것, *EX+* 좋음, *EX* 보통
# (사진 평가는 아직 안 함 — 다른 매장의 MINT·EX 대응과 같게 둠)
AGF_PREFIX = "AGF: "
_AGF = {"NEW OLD STOCK": "N", "BRAND NEW": "N", "NEW": "N", "UNUSED": "N", "DISPLAY UNIT": "S", "MINT": "S", "MINT-": "A", "EX+": "B", "EX": "C"}
# 미국 Tamarkin Camera: 상세 가격 아래 'Nr. 258xxxx, Ex++'. 매장 등급표: Mint(새것 같음)·Near Mint(흠 1~2곳)·
# Ex++(아주 작은 흔적)·Ex+(평균보다 나음)·Ex(보통 사용감)·VG(많이 씀, 작동 정상)
TAMARKIN_PREFIX = "Tamarkin: "
# 사진 평가(표기 가리고 26점, 사진 3장씩, 2026-10-15): Mint S 1·A 1 · Near Mint A 4 · Ex++ A 6·B 2 · Ex+ A 4·B 4 ·
# Ex A 2 · VG A 1·B 1. Ex++와 Ex+는 사진으로 차이가 거의 없어 둘 다 B, VG는 매장 설명('많이 씀')대로 D.
# 이 대응 기준 정확 일치 10/26 · 한 등급 이내 22/26 (사진이 평균 0.7등급 후함 — 기존 0.8과 비슷).
_TAMARKIN = {"MINT": "S", "NEAR MINT": "A", "EX++": "B", "EX+": "B", "EX": "C", "VG": "D"}
# Leica Classic (라이카 매장 통합 중고 몰): 상세 'Condition' A·A-·A/B·B/A·B+·B·B-·B/C·C+·C·C/B·C-
LEICA_CLASSIC_PREFIX = "Leica Classic: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-15): A S 2 · A- S 1·A 2·B 1 · A/B S 1·A 2 · B/A A 2·B 1·C 1 ·
# B+ A 1·B 1·C 2 · B A 3·B 1 · B- A 2 · B/C A 1. A/B·B/A·B+는 사진으로 갈리지 않아 셋 다 B.
# 이 대응 기준 정확 일치 6/24 · 한 등급 이내 17/24 (사진이 평균 0.75등급 후함 — 기존 0.8과 비슷).
_LEICA_CLASSIC = {"A+": "S", "A": "S", "A-": "A", "A/B": "B", "B/A": "B", "B+": "B", "B": "C", "B-": "C",
                  "B/C": "D", "C/B": "D", "C+": "D", "C": "D", "C-": "D"}
# 호주 Camera Electronic: 등급 표기 없이 제목·설명 글의 말투 ('Boxed As New'·'Mint in Box'·'excellent condition'·'well-used')
CE_PREFIX = "CE: "
# 사진 평가(표기 가리고 16점, 2026-10-15): 공용 설명 대응(_DESC)으로는 사진과 평균 -0.06등급 — 다른 매장(사진이 0.8 후함)보다
# 이 매장 말투가 한 칸 후해서 한 칸씩 내림. 이 대응 기준 사진이 평균 0.5등급 후함, 한 등급 이내 13/16.
_CE = [
    (r"like[\s-]?new|as new", "S"),
    (r"\bmint\b", "A"),
    (r"excellent", "C"),
    (r"very good|\bgood\b|minor (?:signs of )?(?:use|wear)|light wear|minimal signs", "D"),
    (r"\bfair\b|well[\s-]used|heavy (?:signs of )?(?:use|wear)", "D"),
]


def ce_condition(text: str) -> str | None:
    """Camera Electronic 제목+설명에서 첫 말투를 뽑아 'CE: Mint' 꼴로."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    for pat, _ in _CE:
        m = re.search(pat, t, re.I)
        if m:
            return CE_PREFIX + m.group(0)
    return None
# 독일 fotohandel.de: 카드·상세의 'Zustandsbeschreibung' A·A-·A-B·B·B-·B-C (A-B는 A와 B 사이)
FOTOHANDEL_PREFIX = "fotohandel: "
# 사진 평가(표기 가리고 27점, 사진 3장씩, 2026-10-18): A S 6·A 2 · A- A 5·B 1·C 1 · A-B A 3·B 2·C 1 · B B 1·C 2 ·
# B- B 1 · B-C B 2. 기존 매장처럼 사진이 표기보다 한 등급쯤 후한 것을 빼면 A A, A-·A-B B, B·B- C, B-C D.
# 이 대응 기준 정확 일치 7/27 · 한 등급 이내 25/27 (사진이 평균 0.67등급 후함 — 기존 0.8과 비슷).
# A-와 A-B는 사진으로 갈리지 않아 둘 다 B. 표본 없는 A+는 S, C는 D.
_FOTOHANDEL = {"A+": "S", "A": "A", "A-": "B", "A-B": "B", "B+": "C", "B": "C", "B-": "C", "B-C": "D", "C": "D"}
# 일본 三宝カメラ (Sanpou): 제목 끝 【AB】·【B】 (라이카는 거의 B, 가끔 AB). 기타무라 등과 같은 글자지만 이 매장 B는 폭이 넓은 '보통 중고'
SANPOU_PREFIX = "Sanpou: "
# 사진 평가(표기 가리고 25점, 사진 2장씩 — 매장 사진이 흰 배경 2장, 2026-10-18): AB S 2·A 5 · B A 8·B 8·C 2.
# 일본 공통 대응(AB B·B C)이면 사진이 평균 1.32등급 후해 기존(0.8)보다 크게 벗어나 한 칸 올림: AB A, B B.
# 이 대응 기준 정확 일치 13/25 · 한 등급 이내 25/25 (사진이 평균 0.32등급 후함). 표본 없는 AA·A는 S·A, C는 D.
_SANPOU = {"AAA": "S", "AA": "S", "A": "A", "AB": "A", "B": "B", "BC": "C", "C": "D"}
# 일본 喜久屋カメラ (Kikuya): 목록 설명 끝 AB·A-·B ('現状・保証無'·'整備済 3ヶ月保証' 뒤)
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-24): AB A 7·B 2·C 3 · A- A 8·B 3 · B B 1.
# 이 매장은 A-가 AB보다 위(일본 관례). 사진이 한 등급쯤 후한 것을 빼면 A-·AB B, B C.
# 이 대응 기준 정확 일치 5/24 · 한 등급 이내 24/24 (사진이 평균 0.54등급 후함 — 기존 0.8과 비슷). 표본 없는 AA·A+는 S, A는 A, C는 D.
KIKUYA_PREFIX = "Kikuya: "
_KIKUYA = {"AA": "S", "A+": "S", "A": "A", "A-": "B", "AB": "B", "B": "C", "BC": "D", "C": "D"}

# 독일 Leica Store Heidelberg: 설명의 'Bewertet … mit der Schulnote 1-2' (독일 학교 점수, 1 가장 좋음 ~ 3), 매장 진열품은 'Demo'
HEIDELBERG_PREFIX = "Heidelberg: "
# 사진 평가(표기 가리고 26점, 사진 3장씩 — 여백 잘라서, 2026-10-18): 1 S 3 · 1- S 3·A 3 · 1-2 S 1·A 5 · 2+ S 1·A 2 ·
# 2 S 1·A 1·B 2 · 2- S 1·A 1 · 2-3 C 1 · 3 S 1. 매장 사진이 밝은 흰 배경이라 대부분 S~A로 보여 점수와 사진 차이가 작음.
# 기존 매장처럼 사진이 한 등급쯤 후한 것을 빼면 1·1-·1-2 A, 2+·2·2- B, 2-3 C, 3 D.
# 이 대응 기준 정확 일치 11/26 · 한 등급 이내 22/26 (사진이 평균 0.81등급 후함 — 기존 0.8과 같음). Demo(진열품)는 S.
_HEIDELBERG = {"1+": "S", "1": "A", "1-": "A", "1-2": "A", "2+": "B", "2": "B", "2-": "B", "2-3": "C", "3+": "C", "3": "D",
               "3-": "D", "3-4": "D", "4": "D", "Demo": "S"}

# 폴란드 Vibe.pl: 설명의 'Stan zużycia: 4' — NOWY(신품)·DEMO(진열품)·5(흔적 거의 없음)·4(작은 흔적)·3(보통 흔적)·2(많이 씀)·1
VIBE_PREFIX = "Vibe: "
# 사진 평가(표기 가리고 29점 — 판매 끝난 것 포함, 사진 3장씩, 2026-10-18): 5 S 3·A 4·B 1 · 4 S 2·A 14·B 3 · 3 B 1·C 1.
# 기존 매장처럼 사진이 한 등급쯤 후한 것을 빼면 5 A, 4 B, 3 C, 2·1 D.
# 이 대응 기준 정확 일치 8/29 · 한 등급 이내 27/29 (사진이 평균 0.72등급 후함 — 기존 0.8과 비슷). DEMO는 S.
_VIBE = {"DEMO": "S", "5": "A", "4": "B", "3": "C", "2": "D", "1": "D"}

# 룩셈부르크 Lecuit: 상품 화면 'Etat' 칸 A++(전시품)·A+(새것, 흔적 없음)·A(새것에 가까움, 아주 작은 흔적)·B(아주 좋음, 흔적 조금)·
# C(전체로 좋음, 흔적 많음)·D(많이 씀). 전시품('• Ex-Display')은 S.
LECUIT_PREFIX = "Lecuit: "
# 사진 평가(표기 가리고 22점, 사진 3장씩, 2026-10-22): 글자 그대로 A A·B B·C C·D D면 정확 일치 7/22 · 한 등급 이내 17/22,
# 사진이 평균 0.59등급 후함 (기존 0.8과 비슷해 그대로). 한 칸씩 올리면 사진이 0.41등급 박해져 매장보다 후하게 봄.
_LECUIT = {"EX-DISPLAY": "S", "A++": "S", "A+": "S", "A": "A", "B": "B", "C": "C", "D": "D"}

# 일본 カメラの大貫: 설명 표 '● ランク C+' (B~E와 +·-). 매장이 엄격해 판매 중 대부분이 C(보통 중고), 작동 문제는 D·E
OHNUKI_PREFIX = "Ohnuki: "
# 사진 평가(표기 가리고 25점, 사진 2~3장씩, 2026-10-22): 일본 공통처럼 글자 그대로(C C)면 사진이 1.24등급 후해 한 칸 올림.
# B A·C+ B·C B·C- C·D C 기준 정확 일치 11/25 · 한 등급 이내 23/25, 사진이 평균 0.44등급 후함. D는 외관보다 작동 문제
# (노출계 불량 등)가 많아 C, E는 고장·부품용으로 X. 지금은 없는 A·AB는 S·A로.
_OHNUKI = {"A": "S", "AB": "A", "B+": "A", "B": "A", "B-": "A", "C+": "B", "C": "B", "C-": "C", "D+": "C", "D": "C",
           "D-": "D", "E": "X"}

# 독일 Foto Köster: 등급표 없이 상세 설명 글의 말투 — 'sehr guten Zustand mit kaum erkennbaren Abnutzungen'·'wie neu'·'Top-Zustand'
# (sehr gut) · 'guten Zustand mit normalen/minimalen kosmetischen Abnutzungen' (gut) · 'Nebel'·'defekt'·'Kratzer auf der Frontlinse' (defekt)
KOESTER_PREFIX = "Koester: "
# 사진 평가(표기 가리고 27점, 사진 3장씩, 2026-10-18): sehr gut S 3·A 3 · gut A 7·B 8·C 2 · defekt A 1·B 1·C 2.
# 기존 매장처럼 사진이 한 등급쯤 후한 것을 빼면 sehr gut A, gut B, defekt D (렌즈 안 흐림은 사진에 잘 안 보여도 D).
# 이 대응 기준 정확 일치 11/27 · 한 등급 이내 25/27 (사진이 평균 0.56등급 후함).
_KOESTER = {"sehr gut": "A", "gut": "B", "defekt": "D"}

# 미국 MF Camera: 제목 끝 '– Excellent Plus' 또는 설명의 'Condition: Excellent' (미국 중고점 말투)
MFCAMERA_PREFIX = "MFCamera: "
# 사진 평가(표기 가리고 24점 중 실물 사진 23점, 사진 3장씩, 2026-10-19): 아래 대응 기준 정확 일치 5/23 · 한 등급 이내 16/23,
# 사진이 평균 0.91등급 후함 (기존 0.8과 비슷해 그대로). Excellent는 사진상 A~B, Excellent Plus는 S~A로 보임
_MFCAMERA = {"Like New": "S", "Open Box": "S", "Mint": "S", "Like New Minus": "A", "Excellent Plus": "B", "Excellent": "C",
             "Very Good": "D", "Good": "D"}

# 미국 Classic Connection: 제목 끝 'Ex++'·'Mint-'·'Ex+/++' (범위면 낮은 쪽), LN = Like New
CLASSICCONNECTION_PREFIX = "ClassicConnection: "
# 사진 평가(표기 가리고 24점 중 실물 사진이 있는 18점, 사진 3장씩, 2026-10-19 — 6점은 제조사 견본 사진이라 뺌): 아래 대응
# 기준 정확 일치 6/18 · 한 등급 이내 18/18, 사진이 평균 0.56등급 후함 (기존 0.8과 비슷해 그대로)
_CLASSICCONNECTION = {"LN": "S", "MINT": "S", "MINT-": "A", "NEAR MINT": "A", "EX++": "B", "EX+": "C", "EX": "C", "EX-": "D",
                      "VG": "D", "G": "D"}

# 영국 The Classic Camera: 설명의 'Condition EXC + +'·'Mint-'·'Near Mint' (Ffordes와 비슷한 영국식 표기)
CLASSICCAMERA_PREFIX = "ClassicCamera: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-19): Mint S·Mint- A·EXC+++ A·EXC++ B·EXC C로 두면 사진과 평균 0.04등급
# 차이뿐(기존 매장은 사진이 0.8 후함) — 매장 표기가 후한 편이라 한 칸 내림. 이 대응 기준 정확 일치 5/24 · 한 등급 이내
# 19/24 (사진이 평균 0.96등급 후함). 개봉·데모품 'As New'는 S.
_CLASSICCAMERA = {"As New": "S", "Mint": "A", "Mint-": "B", "Near Mint": "B", "EXC+++": "B", "EXC++": "C", "EXC+": "C",
                  "EXC": "D", "Good": "D"}

# 일본 Japan Camera Hunter: 설명 첫 문장 'Mint minus condition.' / 'Excellent plus condition.' (영어권 수출점 말투)
JCH_PREFIX = "JCH: "
# 사진 평가(표기 가리고 28점, 사진 3장씩, 2026-10-19): 아래 대응 기준 정확 일치 14/28 · 한 등급 이내 24/28, 사진이 평균 0.36등급
# 후함 (기존 0.8보다 덜 후함 — 한 칸 내리면 사진이 1.36등급 후해져 더 벌어져 그대로 둠). Mint minus는 사진상 A~S, Excellent plus는 A~B.
_JCH = {"like new": "S", "mint": "S", "near mint": "A", "mint minus": "A", "excellent plus": "B", "excellent": "C",
        "very good": "C", "good": "D", "clean user": "D", "good user": "D", "user": "D"}

# 홍콩 Rangefinder: 설명의 'Cosmetic Condition: ~92-93% new' (범위면 낮은 쪽 숫자), 개봉품은 'New condition'
RANGEFINDER_PREFIX = "Rangefinder: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-19): 국내 % 대응(from_percent) 그대로면 정확 일치 9/24 · 한 등급 이내 14/24,
# 사진이 평균 1.17등급 후함 (기존 0.8과 비슷 — 한 칸 올리면 0.33으로 너무 후해져 그대로 둠). 90% 안팎은 설명에 사용감·브래싱을
# 적은 것이라 매장 사진(흰 배경, 작은 크기)으로는 잘 안 보임.


def rangefinder_grade(value: int) -> str:
    return from_percent(value)

# 독일 Roter Punkt: 설명의 'Qualität: A++ (private Einschätzung)' — A+++(새것 같음)·A++·A+·A·A-B, 새 액세서리는 Neuware·Demoware
ROTERPUNKT_PREFIX = "RoterPunkt: "
# 사진 평가(표기 가리고 26점, 사진 3장씩, 2026-10-24): A+++ S 6 · A++ S 6·B 1 · A+ S 3·A 2·B 1 · A A 4·B 2 · A-B S 1.
# 기존 매장처럼 사진이 한 등급쯤 후한 것을 빼면 A+++ S, A++ A, A+ B, A·A-B B (A와 A+는 사진으로 갈리지 않아 같은 B).
# 이 대응 기준 정확 일치 9/26 · 한 등급 이내 22/26 (사진이 평균 0.73등급 후함 — 기존 0.8과 비슷). 표본 없는 B·C는 C·D.
_ROTERPUNKT = {"NEUWARE": "N", "DEMOWARE": "S", "A+++": "S", "A++": "A", "A+": "B", "A": "B", "A-B": "B", "B": "C", "C": "D"}

# 덴마크 Photografica: 설명 첫 문장 'The lens is in very good condition' (mint·near mint·excellent·very good·good·decent·fair),
# 새 상품은 'This is a new item'·'Nyt i original indpakning' (new)
PHOTOGRAFICA_PREFIX = "Photografica: "
# 사진 평가(표기 가리고 29점, 사진 3장씩, 2026-10-24): mint S 1 · near mint S 1 · excellent S 3·A 1 · very good A 6 ·
# good S 1·A 5·B 2 · decent B 2·C 2 · fair A 2·B 2·C 1. fair·decent는 외관보다 렌즈 속 흐림(haze)을 적은 것이 많아 사진엔 덜 보임.
# 기존 매장처럼 사진이 한 등급쯤 후한 것을 빼면 mint S, near mint·excellent A, very good·good B, decent·fair C.
# 이 대응 기준 정확 일치 7/29 · 한 등급 이내 26/29 (사진이 평균 0.86등급 후함 — 기존 0.8과 비슷).
_PHOTOGRAFICA = {"new": "N", "mint": "S", "near mint": "A", "excellent": "A", "very good": "B", "good": "B", "decent": "C",
                 "fair": "C"}


# 프랑스 Photo Suffren: 설명 끝 'Etat 8/10' (10점 만점, 9,5도 씀). 등급 없는 것은 새 상품이라 수집하지 않음
SUFFREN_PREFIX = "Suffren: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-26): 10 S 3·A 1 · 9.5 S 1 · 9 S 2·A 2·B 1 · 8 A 6·B 3 · 7 A 2·B 2·C 1.
# 아래 대응 기준 정확 일치 9/24 · 한 등급 이내 22/24 (사진이 평균 0.54등급 후함 — 기존 0.8보다 조금 덜해 그대로).
_SUFFREN = {"10": "S", "9.5": "A", "9": "A", "8.5": "B", "8": "B", "7.5": "C", "7": "C", "6.5": "D", "6": "D", "5": "D"}


# 미국 Cardinal Camera Used: 등급 표기 없이 설명 첫 문장 'Lens is in very good condition' 꼴
# (absolutely excellent·excellent·very good(very nice·beautiful)·good(nice)·worn(fair·bargain)), 고장·부품용은 'sold as is'.
# 곰팡이·분리·부식·셔터 부정확·CLA 필요 같은 문제를 적은 것은 '… / issue'로 한 등급 내림.
CARDINAL_PREFIX = "Cardinal: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-27): absolutely excellent S 1·A 1·B 1 · excellent A 5·B 1·C 1 ·
# very good B 4·C 1·D 1 · good B 2·C 2·D 2 · very good / issue B 1 · good / issue B 1.
# 아래 대응 기준 정확 일치 5/24 · 한 등급 이내 22/24 (사진이 평균 0.46등급 후함 — good을 D로 하면 0.71이지만 한 등급 이내가 20/24로 줄어 C).
_CARDINAL = {"absolutely excellent": "A", "excellent": "B", "very good": "C", "good": "C", "worn": "D"}
_CARDINAL_ASIS = r"\bas[\s-]?is\b|for parts|does not (work|function)|doesn'?t work|not working|jammed|won'?t power"
_CARDINAL_ISSUE = r"fungus|separation|corrosion|not accurate|inaccurate|needs? (a )?cla|cracked|\bcrack\b"
_CARDINAL_WORDS = [("absolutely excellent", r"absolutely excellent|essentially no use|almost no use|like new|\bmint\b"),
                   ("excellent", r"\bexcellent\b"),
                   ("very good", r"very good|very nice|beautiful|great (shape|condition)|really nice"),
                   ("good", r"\b(nice|good)\b"),
                   ("worn", r"\bworn\b|\bfair\b|bargain|bagain|good bit of wear|(lot|good amount) of brassing")]


def cardinal_condition(html: str) -> str | None:
    """Cardinal 상품 설명에서 'Cardinal: very good' · 'Cardinal: good / issue' · 'Cardinal: as is' 꼴로."""
    t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", html or ""))).strip()
    if re.search(_CARDINAL_ASIS, t, re.I):
        return CARDINAL_PREFIX + "as is"
    first = re.split(r"(?<=[.!])\s", t, maxsplit=1)[0]
    level = (next((n for n, p in _CARDINAL_WORDS if re.search(p, first, re.I)), None)
             or next((n for n, p in _CARDINAL_WORDS if re.search(p, t, re.I)), None))
    if not level:
        return None
    # 'no fungus or haze'처럼 없다고 적은 것은 문제 아님
    issues = [m for m in re.finditer(_CARDINAL_ISSUE, t, re.I) if not re.search(r"\bno\b[^.]{0,25}$", t[max(0, m.start() - 30):m.start()], re.I)]
    return CARDINAL_PREFIX + level + (" / issue" if issues else "")


def _cardinal_grade(value: str) -> str | None:
    if value == "as is":
        return "X"
    level, _, issue = value.partition(" / ")
    grade = _CARDINAL.get(level)
    return GRADES[min(GRADES.index(grade) + 1, GRADES.index("D"))] if grade and issue else grade


# 일본 Five Star Camera (수출 중고점, USD): 등급 표기 없이 설명 【Appearance】 문장 — 'one of the best used models'(best) ·
# 'relatively good condition'(good) · 'average condition, typical'(average) · 녹·도장 크게 벗겨짐·가죽 상함(worn), 고장은 as is
FIVESTAR_PREFIX = "FiveStar: "
# 사진 평가(표기 가리고 24점, 사진 3장씩, 2026-10-27): best S 3·A 3 · good S 2·A 3·B 1 · average A 5·B 1 · worn A 4·C 1·D 1.
# 매장 사진(회색 배경, 크게 다듬은 사진)이 모두 깔끔해 말투만큼 갈리지 않음. 아래 대응 기준 정확 일치 6/24 · 한 등급 이내 18/24
# (사진이 평균 0.92등급 후함 — 기존 0.8과 비슷).
_FIVESTAR = {"best": "A", "good": "B", "average": "B", "worn": "C", "as is": "X"}
_FIVESTAR_WORDS = [("best", r"one of the best|almost no signs of use|very good condition|like new|unused"),
                   ("good", r"relatively good"),
                   ("worn", r"significant|noticeable|\brust|deteriorat|\btears?\b|distortion|missing lettering|faded|shrunk|"
                            r"traces of (paint )?repair|dents"),
                   ("average", r"average|typical"),
                   ("good", r"slight signs of use|few scratches|minimal scratches|minor")]


def fivestar_condition(html: str) -> str | None:
    """Five Star Camera 상품 설명의 【Appearance】 문장에서 'FiveStar: good' 꼴로."""
    t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", html or "")))
    if re.search(r"not work|does not function|\bjunk\b|for parts|as[\s-]is\b", t, re.I):
        return FIVESTAR_PREFIX + "as is"
    m = re.search(r"【Appearance】(.*?)(?:【|$)", t)
    if not m:
        return None
    return FIVESTAR_PREFIX + next((n for n, p in _FIVESTAR_WORDS if re.search(p, m.group(1), re.I)), "average")


# 네덜란드 Leica Store Amsterdam (라이카 공인 중고 CPO): 등급 표기 없이 상품 화면 설명 문장
# ('This lens is in a nice condition, shows minimal traces of use', 'Condition: Some traces of use') → mint·minimal·small·some·well used
LSA_PREFIX = "LeicaStoreAmsterdam: "
# 사진 평가(표기 가리고 24점, 2026-10-28): 매장 사진이 흰 배경 누끼 사진이라 사용감이 거의 안 보여 24점 모두 A로 보임 —
# 사진으로 대응을 정할 수 없어 설명 단계를 다른 매장 설명 말투(Photografica excellent A·very good B 등)에 맞춰 둠.
_LSA = {"mint": "S", "minimal": "A", "small": "B", "some": "C", "well used": "D"}
_LSA_WORDS = [("mint", r"\bmint\b|like new|as new"),
              ("well used", r"well used|heavy|damage|signs of wear"),
              ("minimal", r"minimal|amazing|great|beautiful|very good|excellent"),
              ("small", r"small (traces|signs)|\bnice\b"),
              ("some", r"traces of use|signs of use|good condition|used condition")]


def lsa_condition(html: str) -> str | None:
    """Leica Store Amsterdam 상품 설명에서 상태를 적은 문장만 골라 'LeicaStoreAmsterdam: minimal' 꼴로
    (렌즈 소개 문구 'among the best lenses'에 걸리지 않게)."""
    t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", html or "")))
    s = " ".join(x for x in re.split(r"(?<=[.!])\s", t) if re.search(r"condition|traces|signs of|used\b|mint", x, re.I))
    level = next((n for n, p in _LSA_WORDS if re.search(p, s, re.I)), None)
    return LSA_PREFIX + level if level else None


# 이탈리아 Sabatini Fotografia: 상품 속성 'Condizioni' — A(새것)·AB(새것 같음, 거의 안 씀)·BA(새것 같음, 사용 흔적 없음)·
# B+(아주 좋음, 흔적 거의 안 보임)·B+/B(가벼운 흔적)·B(좋음, 흔적 여럿)
SABATINI_PREFIX = "Sabatini: "
# 사진 평가(표기 가리고 24점, 사진 2~3장씩, 2026-10-29): BA A 4·B 2 · B+ A 4·B 3 · B+/B A 1·B 4·D 1 · B B 2·C 3.
# 말 그대로(AB S·BA A·B+ A·B+/B B·B C)면 사진이 오히려 0.17등급 엄하게 보여(기존 매장은 0.8 후함) 매장 표기가 후함 →
# AB·BA A, B+ B, B+/B·B C로 낮춤. 이 대응 기준 정확 일치 10/24 · 한 등급 이내 23/24 (사진이 평균 0.38등급 후함). A(새것)는 N.
_SABATINI = {"A": "N", "AB": "A", "BA": "A", "B+": "B", "B+/B": "C", "B": "C"}


# 일본 KOMEHYO (중고 명품·카메라 체인): 카드 'ランク：中古品A' — 新品·未使用品·中古品SA·A·B·C (카메라는 A·B·C가 대부분)
# 독일 gebrauchtkameras.de: 설명의 'Zustand: A-' (매장 등급 A 신품 같음 · A/B 아주 좋음 · B 사용감 조금 · C 많이 사용). 사진 평가 22점(2026-11-04)에서 B 표기도 사진은 A로 보여 매장이 엄한 편 →
# A/B는 A, B는 B로 맞춤 (정확히 15/22, 한 등급 이내 22/22, 상품마다 사진 한 장뿐이라 구분력 낮음)
GBK_PREFIX = "GBK: "
_GBK = {"A+": "A", "A": "A", "A-": "A", "A/B": "A", "B/A": "B", "B+": "B", "B": "B", "B-": "C", "B/C": "C", "C/B": "C", "C+": "D", "C": "D", "C-": "D"}


# 미국 Midwest Photo: 설명 첫 단어 등급. 'GOOD = 원래 상태의 70~79%, 가벼운 사용감·작은 흠 여러 개' (매장 설명). 사진 평가 전 말뜻대로 (2026-11-04)
MPEX_PREFIX = "MPEX: "
_MPEX = {"like new": "A", "excellent+": "B", "excellent +": "B", "excellent": "B", "good": "C", "fair": "D", "poor": "D"}


# 한국 신성카메라: 제목 끝 '(S)'·'(A+)'·'(A)' (국내 매장 표기 — 국내 매장은 사진보다 엄한 편이라 그대로 맞춤, 2026-11-04)
SC_PREFIX = "SC: "
_SC = {"S": "S", "A+": "A", "A": "A", "A-": "B", "B+": "B", "B": "B", "B-": "C", "C+": "C", "C": "C"}


# 한국 효성카메라(남대문): 목록 카드 '등급 : A+/A/A-/B+' + '미사용 [전시품]'. 사진 평가(표기 가리고 22점, 사진 최대 10장, 2026-12-12):
# A+ 3점은 모두 A, A 10점은 A 6·B 4(옛 나사식 렌즈·개조품이 B), A- 8점은 A 4·B 4, B+ 1점은 B → 신성카메라와 같이 A-부터 B로 맞춤.
# 정확히 일치 14/22 · 한 등급 이내 22/22 (사진이 매장 표기와 거의 같거나 조금 엄함)
HS_PREFIX = "HS: "
_HS = {"NEW": "S", "S": "S", "A+": "A", "A": "A", "A-": "B", "B+": "B", "B": "B", "B-": "C", "C+": "C", "C": "C"}


KOMEHYO_PREFIX = "Komehyo: "
# 사진 평가(표기 가리고 25점, 사진 3장씩, 2026-10-29): 中古品A A 8 · 中古品B A 8·B 1 · 中古品C B 5·C 3.
# 글자 그대로(A A·B B·C C) 두면 정확 일치 12/25 · 한 등급 이내 25/25 (사진이 평균 0.52등급 후함). C를 D로 낮추면 0.84지만
# 한 등급 이내가 20/25로 줄어 그대로 둠.
_KOMEHYO = {"新品": "N", "未使用品": "N", "中古品SA": "S", "中古品A": "A", "中古品B": "B", "中古品C": "C"}

# 일본 J-カメラ (중고점 모음): 매장마다 '程度' 말이 다름 — 말로 쓰는 곳(中古美品·中古良上品·中古良品·中古並品…)과
# 글자로 쓰는 곳(A·AB·B, 기존 일본 매장 _JP 대응)
# 일본 富士越カメラ: 상세 화면 '■程度 極上品' (新品＞新同品＞極上品＞美品＞上程度＞中程度＞ジャンク)
FUJIKOSHI_PREFIX = "Fujikoshi: "
_FUJIKOSHI = {"新品": "N", "新同品": "S", "極上品": "A", "美品": "B", "上程度": "C", "中程度": "D", "ジャンク": "X"}

# 일본 大塚商会(나고야): 목록 카드의 상태 표시. 이 가게 단계는 新同品>美品>良品>中古並>ジャンク — 極上品이 없어 美品이 맨 위 (2026-12-06, 사진 대응은 사진 등급으로 다시 봄)
OTSUKA_PREFIX = "Otsuka: "
_OTSUKA = {"新品": "N", "新同品": "S", "美品": "A", "良品": "B", "中古並": "C", "中古": "C", "ジャンク": "X"}

# 일본 カメラの大林: 상세 표 '程度' — A 사용 적고 외관 깨끗 · AB 보통 사용, 양호 · B 외관 안 깨끗하나 사용 문제없음 · C 일부 불량
OHBAYASHI_PREFIX = "Ohbayashi: "
_OHBAYASHI = {"A": "A", "AB": "B", "B": "C", "C": "D"}

JCAMERA_PREFIX = "JCamera: "
_JCAMERA = {"新品": "N", "新品同様": "S", "未使用品": "S", "極上品": "S", "中古美品": "A", "中古良上品": "B", "中古良品": "B",
            "中古並品": "C", "並品": "C", "難あり": "D", "ジャンク": "X",
            # 매장 안 다른 표기 (2026-11-02, 미니룩스 '美品'이 그래프에 안 나와서) — 위 말뜻 그대로 맞춤, 사진 확인 전
            "新同品": "S", "極上美品": "S", "美品": "A", "上程度": "B", "良品": "B", "中程度": "C", "普通": "C", "中古並": "C",
            "現状品": "D", "カビ有": "D"}
# 사진 평가(표기 가리고 30점, 사진 1장씩, 2026-11-02): 정확 일치 10/30 · 한 등급 이내 29/30 (사진이 평균 0.3등급 후함)
_JCAMERA_RANK = {"S": "S", "A": "A", "A-": "B", "AB": "B", "AB-": "B", "B": "C", "C": "D"}


def jcamera_grade(word: str) -> str | None:
    """'中古美品'·'A'·'美品Aランク'·'94%'·'程度はAB-です。' → 공통 등급"""
    word = word.replace("＋", "+").replace("－", "-")
    if word in _JCAMERA:
        return _JCAMERA[word]
    if word in _JCAMERA_RANK:  # 'A-' 등 순위만 쓴 것
        return _JCAMERA_RANK[word]
    m = re.search(r"(AB-|AB|A-|S|A|B|C)\s?ランク|程度は\s?(AB\+|AB-|AB|AA|A|B\+|B|C)", word)
    if m:
        return _JCAMERA_RANK.get(m.group(1)) if m.group(1) else _JP.get(m.group(2))
    pct = re.fullmatch(r"(\d{2})\s?%", word)
    if pct:
        return from_percent(int(pct.group(1)))
    return _JP.get(word.upper())


# 독일 Leica Store Konstanz: 목록 카드 아래 한 줄 설명 'gebraucht – sehr guter Zustand'·'Vorführware – Neuware – OVP!'
# → Neuware·Vorführware(진열품)·neuwertig·sehr gut·gut·gebraucht(상태 말 없음)·defekt
KONSTANZ_PREFIX = "Konstanz: "
# 사진 평가(표기 가리고 23점, 사진 3장씩 — 사진 없는 견본 그림 4점 뺌, 2026-10-29): neuwertig S 3·A 2 · sehr gut A 4·B 2 ·
# gut A 3·B 3 · gebraucht B 4·C 1 · Vorführware A 1. 말 그대로(neuwertig S·sehr gut A·gut B·gebraucht C) 두면 사진과 차이가
# 0.09등급뿐이라(기존 매장 0.8) 매장 말투가 후함 → neuwertig A, sehr gut·gut B, gebraucht C로 한 칸씩 낮춤.
# 이 대응 기준 정확 일치 8/23 · 한 등급 이내 23/23 (사진이 평균 0.57등급 후함). 진열품(Vorführware)은 S, 새것(Neuware)은 N.
_KONSTANZ = {"Neuware": "N", "Vorführware": "S", "neuwertig": "A", "sehr gut": "B", "gut": "B", "gebraucht": "C", "defekt": "D"}
_KONSTANZ_WORDS = [("defekt", r"defekt|Pilz|Nebel|Fungus"),
                   ("Vorführware", r"Vorführ|Rückläufer|Ausstellung"),
                   ("Neuware", r"Neuware|unbenutzt"),
                   ("neuwertig", r"neuwertig|wie neu|Top-?Zustand"),
                   ("sehr gut", r"sehr gut"),
                   ("gut", r"\bgut"),
                   ("gebraucht", r"gebraucht|Gebrauchsspuren")]


def konstanz_condition(text: str) -> str | None:
    """Leica Store Konstanz 카드 설명 한 줄을 'Konstanz: sehr gut' 꼴로 (진열품의 'Neuware'보다 'Vorführware'를 먼저)."""
    t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", text or "")))
    level = next((n for n, p in _KONSTANZ_WORDS if re.search(p, t, re.I)), None)
    return KONSTANZ_PREFIX + level if level else None


# 이탈리아 M&S Materiale Fotografico (로마): 카드 'Condizioni: B+' — A-·B+·B·B-·C (팔린 것은 'venduto')
MS_PREFIX = "M&S: "
# 사진 평가(표기 가리고 26점, 사진 1~3장씩, 2026-10-29): A- S 5·A 2 · B+ S 1·A 5·B 1 · B A 5·B 2 · B- A 4·B 1.
# 글자 그대로(A- A·B+ B·B B·B- C)면 사진이 1.0등급 후해(기존 매장 0.8, 최근 매장 0.4~0.6) 매장이 엄한 편 →
# B+ A, B- B로 한 칸 올림. 이 대응 기준 정확 일치 10/26 · 한 등급 이내 26/26 (사진이 평균 0.54등급 후함). C는 표본 없어 글자대로.
_MS = {"A+": "S", "A": "A", "A-": "A", "B+": "A", "B": "B", "B-": "B", "C+": "C", "C": "C", "C-": "D", "D": "D"}
# 폴란드 Leica Store Poland (바르샤바 공식 매장): 등급 칸 없이 제목·설명 첫머리의 'Stan Bardzo Dobry'·'w stanie dobrym' 꼴
# (설명 뒤쪽은 긴 홍보 글이라 'idealny wybór'·'Nowy Rozdział' 같은 말이 섞여 보지 않음) → idealny·bardzo dobry·dobry·dostateczny
LEICASTOREPL_PREFIX = "LeicaStorePL: "
# 사진 평가(표기 가리고 22점, 사진 1~3장씩 — 흰 배경 누끼 사진이라 작은 흠은 잘 안 보임, 2026-10-29): idealny A 3 · bardzo dobry A 5 ·
# dobry A 9·B 5. idealny A·bardzo dobry A·dobry B로 두면 정확 일치 13/22 · 한 등급 이내 22/22 (사진이 평균 0.41등급 후함).
_LEICASTOREPL = {"idealny": "A", "bardzo dobry": "A", "dobry": "B", "dostateczny": "C", "uszkodzony": "D"}
_LEICASTOREPL_STATE = re.compile(r"stan\w*\s+(idealn|bardzo dobr|dobr|dostateczn|kolekcjonersk)", re.I)


def leicastorepl_condition(text: str) -> str | None:
    """Leica Store Poland 제목+설명 첫 250자에서 'stan …' 상태 말을 'LeicaStorePL: bardzo dobry' 꼴로. 'Używany'(중고)뿐이면 없음."""
    t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", text or "")))[:250]
    if re.search(r"(?<!bez )(?<!nie)uszkodzon|niesprawn|do naprawy", t, re.I):
        return LEICASTOREPL_PREFIX + "uszkodzony"
    m = _LEICASTOREPL_STATE.search(t)
    if not m:
        return None
    word = m.group(1).lower()
    level = {"idealn": "idealny", "kolekcjonersk": "idealny", "bardzo dobr": "bardzo dobry", "dobr": "dobry",
             "dostateczn": "dostateczny"}[word]
    return LEICASTOREPL_PREFIX + level


# 스웨덴 Scandinavian Photo: 카드 문구 'A-skick'·'B-skick'·'C-skick' (중고), 'Tidigare demoprodukt' (전시품), 제목 '(uppackad)' (개봉품).
# 매장 사진이 모두 새 상품 사진('Bilden visar en ny produkt')이라 사진 평가는 못 함 (2026-11-05) → 글자대로 A·B·C, 전시품·개봉품 S.
SCANPHOTO_PREFIX = "ScandinavianPhoto: "
_SCANPHOTO = {"a-skick": "A", "b-skick": "B", "c-skick": "C", "d-skick": "D", "demo": "S", "uppackad": "S"}

# 한국 잇츠카메라: 제목 속 'AAA급' (라이카 30여 점 중 1점뿐, 2026-11-05) — 표본이 없어 사진 평가 없이 한국 매장 말투대로
# AAA·S 'A', AA·A 'B', B 'C' (국내 매장의 'A급'은 보통 사용감 조금 있는 중고)
ITSCAMERA_PREFIX = "ItsCamera: "
_ITSCAMERA = {"S": "A", "AAA": "A", "AA": "B", "A": "B", "B": "C"}

# 한국 ABC카메라: 제목 속 'SS급'·'AA급'·'A급' (라이카 5점뿐, 2026-11-27) — 표본이 없어 사진 평가 없이 잇츠카메라와 같은 한국 매장 말투대로
# SS·S 'A', AA·AAA 'B'(잇츠카메라 AA와 같음), A·B는 한 칸씩 아래, 새제품 미개봉 'S'
# 한국 아트카메라: 제목 끝 '(A)'·'(A+)' (라이카 9점뿐, 2026-12-14) — 표본이 적어 사진 평가 없이 ABC카메라와 같은 한국 매장 말투대로 한 칸씩 아래
ARTCAMERA_PREFIX = "아트카메라: "
_ARTCAMERA = {"S": "A", "A+": "A", "A": "B", "B+": "B", "B": "C", "C": "D"}

ABC_PREFIX = "ABC: "
_ABC = {"NEW": "S", "SS": "A", "S": "A", "AAA": "A", "AA": "B", "A": "B", "B": "C"}

# 일본 Film Camera Tokyo: 설명 'Product status: A/Beautiful' (S/Brand New·A/Beautiful·B/Good·C/Normal·D).
# 사진 평가(표기 가리고 26점, 사진 3장씩, 2026-11-05): S A 2 · A A 3 · B A 12·B 1 · C A 2·B 3·C 2 · D B 1.
# 사진이 평균 0.9등급 후함(기존 매장 0.8과 비슷) → 매장이 엄격한 편이라 글자 그대로. 정확 6/26 · 한 등급 이내 23/26
FCT_PREFIX = "FCT: "
_FCT = {"S": "S", "A": "A", "B": "B", "C": "C", "D": "D"}

# 노르웨이 Foto.no: 중고 제목 'Tilstand: 2' (숫자 1~5, 클수록 사용감). 사진 평가(표기 가리고 22점 — 라이카가 8점뿐이라 다른 브랜드 중고 섞음,
# 상품마다 사진 한 장뿐, 2026-11-05): 2 → A 7·B 3 · 3 → A 5·B 1·C 1 · 4 → B·C · 5 → B 2. 사진이 평소처럼 한 등급쯤 후하다고 보고
# 2 B · 3 C · 4 C · 5 D, 1(거의 새것)은 A. 사진 한 장이라 구분력 낮음 — 등급 점검 때 다시 볼 것
FOTONO_PREFIX = "FotoNo: "
_FOTONO = {"1": "A", "2": "B", "3": "C", "4": "C", "5": "D"}

# 독일 Foto Görlitz: 'Demoartikel' 분류(매장 진열·시연품)만 붙임 (2026-11-05 사장님) — 표기가 없고 모두 데모품이라 S
FOTOGOERLITZ_PREFIX = "FotoGoerlitz: "
_FOTOGOERLITZ = {"DEMO": "S"}

# 일본 メディアジョイカメラ: 상품 화면 'グレード：★★ 並品' — 별 개수(★5 새것 같음 … ★2 並品 … ★1 난 있음)
# 사진 평가(표기 가리고 판매 중 11점 전부, 사진 1장씩, 2026-11-07): ★4 A 1 · ★3 A 4·B 1 · ★2 B 4·C 1.
# 정확 일치 3/11 · 한 등급 이내 11/11 (사진이 평균 0.73등급 후함, 기존 매장 0.8과 비슷 → 별 개수 그대로)
MEDIAJOY_PREFIX = "MediaJoy: "
_MEDIAJOY = {"5": "S", "4": "A", "3": "B", "2": "C", "1": "D"}

# 일본 銀座カツミ堂: 목록 '商品状態:AB' — A(미품)·AB(보통 중고, 양호)·B(사용감)
# 사진 평가(표기 가리고 판매 중 18점 전부, 사진 1장씩, 2026-11-07): A A 2 · AB A 11·B 1 · B A 3·B 1.
# B를 C로 두면 사진이 평균 1.0등급 후해(기존 매장 0.8) 매장이 엄한 편 → B를 B로 한 칸 올림. 정확 일치 4/18 · 한 등급 이내 18/18 (0.78등급)
KATSUMIDO_PREFIX = "Katsumido: "
_KATSUMIDO = {"S": "S", "A": "A", "AB": "B", "B": "B", "BC": "C", "C": "D"}

# 그리스 AdoPhoto: 중고 목록에 등급 표기가 없음 — 제목의 'Δείγμα'(시연품)만 S, 나머지는 등급 없이 사진 등급 대기열로
ADOPHOTO_PREFIX = "AdoPhoto: "
_ADOPHOTO = {"DEMO": "S"}

# 벨기에 PCH Pro Shop: 중고 목록에 등급 표기가 없음 — 제목의 'DEMO'·'comme neuf'(새것 같음)만 S, 나머지는 등급 없이 사진 등급 대기열로
PCH_PREFIX = "PCH: "
_PCH = {"DEMO": "S"}

# 오스트리아 Digital Camera Graz: 등급 표기 없음 — 이름의 Demogerät·Ausstellungsstück·Vitrinenstück(진열·시연품)만 S, 나머지는 사진 등급 대기열로
DCGRAZ_PREFIX = "DCGraz: "
_DCGRAZ = {"DEMO": "S"}

# 독일 Foto Mundus: 중고 제목 속 상태 말 — 'Messeware'·'Ausstellungsstück'(전시품) · 'Neuzustand'·'wie neu'·'Retoure'(반품) · 'Topzustand' ·
# 'sehr gut' · 'guter Zustand'. 사진 평가(표기 가리고 라이카 바디·렌즈 20여 점, 목록 사진 1장씩, 2026-11-09 밤샘): wie neu·Retoure·Neuzustand 모두 A,
# Topzustand A, guter Zustand A 1·B 1 — 사진이 후한 기존 경향(0.8)을 따라 Topzustand B · guter Zustand C
FOTOMUNDUS_PREFIX = "FotoMundus: "
_FOTOMUNDUS = {"messeware": "S", "ausstellungsstück": "S", "neuzustand": "A", "wie neu": "A", "retoure": "A",
               "topzustand": "B", "sehr gut": "B", "guter zustand": "C"}

# 독일 JBV Foto: 제목 끝 상태 말 — 'NOS MINT'·'NOS'·'BNIB'(쓰지 않은 재고) · 'MINT' · 'near MINT' · 'EXC' · 'HAZE'·'FUNGUS'(렌즈 흐림·곰팡이) ·
# 'NOTTESTED'(시험 안 함) · 'DEFECTIVE'(고장, _BROKEN이 먼저 X). 대부분은 말이 없어 사진 등급 대기열로.
# 다른 매장의 MINT·near MINT 대응(Tamarkin·Classic Connection)에 맞춤 — 표본이 적어 사진 평가는 다음 등급 점검 때
JBV_PREFIX = "JBV: "
_JBV = {"NOS MINT": "N", "NOS": "N", "BNIB": "N", "MINT": "S", "MINT-": "A", "NEAR MINT": "A", "EXC": "B", "EXC+": "B", "EXC++": "B",
        "HAZE": "D", "FUNGUS": "D", "NOTTESTED": "D", "DEFECTIVE": "X"}

# 스페인 Foto K: 중고 이름 끝 별 개수 '2ª Mano ***' — 중고 135개 중 별 3개 98 · 4개 33 · 5개 2 · 2개 1 (2026-11-09)
# 사진 대부분이 제조사 카탈로그 그림(한 상품은 다른 렌즈 사진)이라 사진 평가를 못 함 → 별 3개(대부분)를 보통 중고 B로, 한 개씩 위아래
FOTOK_PREFIX = "FotoK: "
_FOTOK = {"5": "S", "4": "A", "3": "B", "2": "C", "1": "D"}

# 프랑스 LBPN (La Boutique Photo Nikon): 설명의 'Très bon état'·'Bon état'·'Etat moyen' — Panajou(PANAJOU_PREFIX)와 같은 말
# 사진 평가(표기 가리고 판매 중 라이카 렌즈 4점, 사진 2장씩, 2026-11-09 밤샘): bon A 2·B 1 · moyen B 1 → 정확 일치 2/4 · 한 등급 이내 4/4
LBPN_PREFIX = "LBPN: "
_LBPN = {"comme neuf": "S", "excellent etat": "A", "tres bon etat": "A", "bon etat": "B", "etat moyen": "C", "etat d'usage": "C", "etat d’usage": "C"}

# 루마니아 F64 (위탁 중고): 사양 'Descriptive text SH' 문장 'Stare excelenta'(아주 좋음) · 'foarte buna'(매우 좋음) · 'buna'(좋음)
# 사진 평가(표기 가리고 판매 중 라이카 3점 전부, 사진 3장씩, 2026-11-09 밤샘): excelenta A 1 · buna A 1·B 1 → 정확 일치 2/3 · 한 등급 이내 3/3
F64_PREFIX = "F64: "
_F64 = {"excelenta": "A", "excelentă": "A", "foarte buna": "B", "buna": "B", "acceptabila": "C", "satisfacatoare": "C", "uzata": "D"}

# 스웨덴 Kameradoktorn (스톡홀름): 상세 'Skick & information' — OPTISKT / MEKANISKT · KOSMETISKT 각각
# Nyskick·Mycket fint skick·Fint skick·Gott skick·Bra skick·Normalt skick·Slitet skick·Defekt. 둘 중 나쁜 쪽을 씀.
# 사진 평가(판매 중 라이카 12점 전부, 사진 3장씩, 2026-11-12 밤샘 — 표기를 먼저 봐 완전히 가린 평가는 아님): 외관 Mycket fint A 7 ·
# Fint A 3·C 1(칠 벗겨진 M4 블랙 페인트) · Gott B 1. 사진이 후한 기존 경향과 같음 → 글자대로
KAMERADOKTORN_PREFIX = "Kameradoktorn: "
_KAMERADOKTORN = {"nyskick": "S", "nytt": "S", "mycket fint skick": "A", "fint skick": "B", "mycket gott skick": "B", "gott skick": "C",
                  "bra skick": "C", "normalt skick": "C", "brukskick": "D", "slitet skick": "D", "sliten": "D", "defekt": "X"}

# 덴마크 Goecker (코펜하겐·오르후스): 이름 끝 '(1) USED' / '(2) DEMO' — 매장 안내 Stand 1 새것에 가장 가까움 · 2 작은 사용 흔적 ·
# 3 보통 사용 흔적 · 4 많이 쓴 상태(작동함). 사진 평가(표기 가리고 판매 중 라이카 20점 전부, 흰 배경 사진 2장씩, 2026-11-12 밤샘):
# 1 A 8 · 2 A 10 · 3 A 2 — 스튜디오 사진이라 흠이 안 보임(기존 경향과 같음) → 숫자대로: 정확 일치 8/20 · 한 등급 이내 18/20
GOECKER_PREFIX = "Goecker: "
_GOECKER = {"1": "A", "2": "B", "3": "C", "4": "D"}

# 네덜란드 NEBO: 상세 설명 '… occasion (8/10)' · 'goede staat (7.5/10)' 10점 만점 점수
# 사진 평가(판매 중 라이카 3점 전부, 사진 1장씩, 2026-11-12 밤샘 — 점수를 먼저 봄): 7.5 A · 8 A 2 → 사진이 후한 기존 경향과 같아 점수대로
# 9.5~10 S · 8.5~9 A · 7.5~8 B · 6.5~7 C · 그 아래 D: 정확 일치 0/3 · 한 등급 이내 3/3
NEBO_PREFIX = "NEBO: "

# 미국 CameraMall: 설명 'CONDITION: Excellent condition.' — Excellent · Good · Fair
# 사진 평가(사진이 있는 7점, 2026-11-21 밤샘 — 표기를 먼저 봄; 2점은 '촬영 중' 안내 이미지라 제외): Excellent 사진 A·B·B · Good B·B · Fair B(설명에 큰 닳음이 적혔으나 사진은 깨끗)
# → 정확 일치 3/7 · 한 등급 이내 6/7. 표본이 작아 표기대로 (Excellent B · Good C · Fair D)
CAMERAMALL_PREFIX = "CameraMall: "
_CAMERAMALL = {"excellent": "B", "good": "C", "fair": "D"}


# 미국 Victory Camera: 제목 끝 '[EXC+]' — MINT · MINT- · EXC+ · EXC · EXC- · GOOD · BGN · BAR (BGN·BAR는 많이 닳은 '저가' 등급)
# 사진 평가(등급별 2점씩 13점, 사진 2장씩, 2026-11-21 밤샘 — 표기를 먼저 봄): MINT 사진 A 2 · MINT- A 2 · EXC+ A·B · EXC B·C · EXC- B 2 · GOOD C·D(황동 드러난 Summar) · BGN C
# → 정확 일치 5/13 · 한 등급 이내 13/13. 사진이 표기보다 후한 기존 경향과 같아 표기대로
VICTORY_PREFIX = "Victory: "
_VICTORY = {"MINT": "S", "MINT-": "A", "EXC+": "B", "EXC": "B", "EXC-": "C", "GOOD": "D", "BGN": "D", "BAR": "D"}


# 미국 KameraHaus: 설명 '9.5/10 Condition'(10점 만점, 6~10) — NEBO와 같은 환산(9.5↑ S · 8.5~9 A · 7.5~8 B · 6.5~7 C · 그 아래 D)
# 사진 평가(점수별 2점씩 18점, 사진 2장씩, 2026-11-21 밤샘 — 점수를 먼저 봄): 정확 일치 8/18 · 한 등급 이내 18/18. 흰 배경 스튜디오 사진이라 9.5·10도 사진은 A,
# 6~7.5는 닳은 흔적이 보임(M4 블랙페인트·크롬 렌즈) — 사진이 후한 기존 경향과 같아 점수대로 (S가 많아지는 것은 점수 10·9.5가 전체의 22%라서)
KAMERAHAUS_PREFIX = "KameraHaus: "


# 브라질 Loja Portssar: 설명 첫머리 'Nota 9'(10점 만점, 8·9·10) — NEBO와 같은 환산(9.5↑ S · 8.5~9 A · 7.5~8 B · 6.5~7 C)
# 사진 평가(판매 중 라이카 12점, 사진 2장씩, 2026-11-21 밤샘 — 점수를 먼저 봄): 정확 일치 8/12 · 한 등급 이내 12/12
# (Nota 8: 사진 B 4·C 1(Meter M, 닳음) · Nota 9: 사진 A 5·B 2 · Nota 10: A) → 점수대로
PORTSSAR_PREFIX = "Portssar: "


# 미국 Recycled Photo: 설명 첫머리 'Excellent++ Condition'·'Mint- Condition'(영국식 +·- 표기)
# 사진 평가(바디·렌즈 12점, 사진 2장씩, 2026-11-21 밤샘 — 표기를 먼저 봄): 정확 일치 9/12 · 한 등급 이내 12/12 (Digilux 2·Leica I는 표기와 한 칸 차) → 표기대로
RECYCLED_PREFIX = "Recycled: "
_RECYCLED = {"mint": "S", "mint-": "A", "excellent+++": "A", "excellent++": "B", "excellent+": "B", "excellent": "C", "good": "D"}


def _nebo(score: str) -> str | None:
    try:
        v = float(score.replace(",", "."))
    except ValueError:
        return None
    return "S" if v >= 9.5 else "A" if v >= 8.5 else "B" if v >= 7.5 else "C" if v >= 6.5 else "D"

# 독일 Foto Erhardt: 상세 'Der Zustand dieses Produktes: B (NORMAL, leichte Gebrauchsspuren)' — A+ (WIE NEU, ohne OVP) · A · A- · B · C (GEBRAUCHT,
# stärkere Gebrauchsspuren) · D. 사진 평가(표기 가리고 사진 있는 라이카 7점, 사진 1~3장, 2026-11-12 밤샘): A+ A 1 · B A 3 · C B 1·A 2.
# 사진이 후한 기존 경향과 같음 → 글자대로: 정확 일치 0/7 · 한 등급 이내 5/7
FOTOERHARDT_PREFIX = "FotoErhardt: "
_FOTOERHARDT = {"A+": "S", "A": "A", "A-": "A", "B+": "B", "B": "B", "B-": "C", "C+": "C", "C": "C", "C-": "D", "D": "D"}

# 독일 Kamera Klinikum (뉘른베르크 수리점): 등급 표기 없이 제목에 'geprüft stark gebraucht'(점검함, 많이 씀) · 'DEFEKT'(고장, 부품용)만
# 적힘 (2026-11-12 밤샘, 라이카 3점). 그 말이 있을 때만 등급, 나머지는 등급 없음 (사진 등급 대기열)
KAMERAKLINIKUM_PREFIX = "KameraKlinikum: "
_KAMERAKLINIKUM = {"stark gebraucht": "D", "defekt": "X"}

# 덴마크 FOTO/C: 설명 끝 'Kategori B+' / 'Stand A' — 매장 안내 Ny(새것 같음)·A(흔적 아주 적음)·B(보통)·C(흔적 많지만 잘 작동)·Vintage, +·- 붙음
# 사진 평가(표기 가리고 판매 중 라이카 6점 전부, 작은 사진 1장씩, 2026-11-09 밤샘): A A 1 · B+ A 3 · B- B 1 · C+ B 1.
# 사진이 후한 기존 경향(0.8) → 글자대로, '-'는 한 칸 아래: 정확 일치 1/6 · 한 등급 이내 6/6. Vintage는 상태가 아니라 연식이라 등급 없음
FOTOC_PREFIX = "FotoC: "
_FOTOC = {"NY": "S", "A": "A", "B+": "B", "B": "B", "B-": "C", "C+": "C", "C": "D", "C-": "D", "DEFEKT": "X"}

# 오스트리아 Digitalstore (빈): 상세 'ZUSTAND: A neuwertiger Zustand'(흔적 없거나 아주 적음) · 'B guter Zustand'(적은 흔적) · C
# 사진 평가(표기 가리고 판매 중 라이카 7점 전부, 사진 2장씩, 2026-11-09 밤샘): A A 4 · B A 3 — 사진이 후한 기존 경향과 같음 →
# 글자대로: 정확 일치 4/7 · 한 등급 이내 7/7
DIGITALSTORE_PREFIX = "Digitalstore: "
_DIGITALSTORE = {"A": "A", "B": "B", "C": "C", "D": "D"}

# 오스트리아 Foto Hebenstreit: 설명 'Zustand A‑B: …' (A·A-B·B·B-C·C)
# 사진 평가(표기 가리고 판매 중 등급 있는 라이카 11점 전부, 사진 2장씩, 2026-11-09 밤샘): A A 1·B 1 · A-B A 1 · B A 3·B 2 ·
# B-C A 1 · C B 2. 사진이 평균 0.8등급 후함(기존 매장과 같음) → 글자 앞쪽대로: 정확 일치 3/11 · 한 등급 이내 10/11
HEBENSTREIT_PREFIX = "Hebenstreit: "
_HEBENSTREIT = {"A": "A", "A-B": "B", "B": "B", "B-C": "C", "C": "C", "C-D": "D", "D": "D"}

# 독일 audiophil-foto: 중고 제목 끝 'Zustand: A, V'·'AB'·'B'·'BC'·'C' (V = 원래 상자 있음). 글자 앞쪽대로 (Hebenstreit와 같은 대응).
# 사진 평가는 다음 등급 점검 때 (판매 중 라이카 40점쯤이라 표본이 적음, 2026-12-05 밤샘)
AUDIOPHIL_PREFIX = "audiophil: "
_AUDIOPHIL = {"A": "A", "AB": "B", "B": "B", "BC": "C", "C": "C", "CD": "D", "D": "D"}
# 오스트리아 camera31: 설명 속 괄호 등급 '(A)'·'(A-)'·'(A/B)'·'(B+)'·'(B)'·'(C)' (수집가용 점검 등급, mint·near mint·good shape와 함께).
# 'A'는 거의 새것(mint)이라 A, 'A-'·'B/A'·'A/B'는 B, 'B+'·'B'는 B, 'B-'·'C'는 C. 사진 평가는 다음 등급 점검 때 (표본이 적음, 2026-12-05 밤샘)
CAMERA31_PREFIX = "camera31: "
_CAMERA31 = {"A": "A", "A-": "A", "A/B": "B", "B/A": "B", "B+": "B", "B": "B", "B-": "C", "B/C": "C", "C+": "C", "C": "C", "C-": "D"}
# 독일 Kamerashop Ruser: 상세 설명 'Zustand: BC'·'Zustand: BC / DEFEKT*' (A·AB·B·BC·C, DEFEKT = 고장). audiophil-foto와 같은 글자 대응.
# 사진 평가는 다음 등급 점검 때 (판매 중 라이카 10점 안팎이라 표본이 적음, 2026-12-05 밤샘)
PHOTORUSER_PREFIX = "Ruser: "
_PHOTORUSER = {"A": "A", "AB": "B", "B": "B", "BC": "C", "C": "C", "CD": "D", "D": "D", "DEFEKT": "X"}
# 일본 藤井商店·フジイカメラ: 상세 '程度' — 新同(98점 이상) · 極上(95점쯤) · A(90점쯤) · B · C. 점수가 적혀 있어 사진 평가 전에 점수대로:
# 新同 S · 極上 A · A B · B C · C D (일본 매장의 95~98점대 표기와 같은 줄). 사진 평가는 다음 등급 점검 때 (표본 40점쯤, 2026-12-05 밤샘)
FUJII_PREFIX = "Fujii: "
_FUJII = {"新同": "S", "極上": "A", "A": "B", "B": "C", "C": "D"}

# 오스트리아 Kücher: 상세 설명 'Zustand: A' (A+·A·A-·B+·B·B-·C·D). 판매 중 라이카 22점 중 15점은 사진이 매장 로고뿐이라
# 표기를 가린 채 상세 설명 글(흠·먼지·곰팡이·기름·셔터)로 평가 (2026-11-09 밤샘): A+ S 1 · A S 1·A 5·C 1(R6 셔터 늦음) · A- A 2 ·
# B B 2·C 1 · B- C 3 · C D 5 · D D 1. 이 대응 기준 정확 일치 19/22 · 한 등급 이내 21/22 — C는 '광학계 긁힘 심함·곰팡이·조리개 기름'이라 D
KUECHER_PREFIX = "Kuecher: "
_KUECHER = {"A+": "S", "A": "A", "A-": "A", "B+": "B", "B": "B", "B-": "C", "C": "D", "D": "D", "E": "X"}

# 미국 Pacific Rim Camera: 설명 끝 Shutterbug 등급 (Mint＞Mint-＞EX++＞EX+＞EX＞EX-＞VG+＞VG＞G) — 같은 등급을 쓰는 Tamarkin 대응에 맞춤
# 사진 평가(표기 가리고 20점 — 바디·렌즈가 3점뿐이라 액세서리 섞음, 사진 1장씩, 2026-11-07): MINT A 1 · MINT- A 1·B 1 ·
# EX+ A 4·B 1 · EX A 1·B 4 · EX- B 3·C 2 · VG+ C 1 · VG C 1. 이 대응 기준 정확 일치 4/20 · 한 등급 이내 19/20
# (사진이 평균 0.65등급 후함, 기존 매장 0.8과 비슷 → Tamarkin과 같은 대응 그대로)
PACIFICRIM_PREFIX = "PacificRim: "
_PACIFICRIM = {"MINT": "S", "MINT-": "A", "EX++": "A", "EX+": "B", "EX": "C", "EX-": "C", "VG+": "D", "VG": "D", "G": "D"}

# 일본 カメラコレクション (삿포로): 재고 표 '程度' AAA·AA~AAA·AA·A~AA·A·AB·B·C (A가 많을수록 좋음)
# 사진 평가(표기 가리고 24점 — 등급마다 최대 6점, 사진 1장씩, 2026-11-07): AA~AAA A 5·S 1 · AA A 5·S 1 · A~AA A 5·B 1 ·
# A A 1·B 2 · AB A 1·B 1 · C A 1(렌즈 안경 금 — 사진에 안 보임). 이 대응 기준 정확 일치 13/24 · 한 등급 이내 22/24
# (사진이 평균 0.58등급 후함, 기존 매장 0.8과 비슷 → 글자 순서대로)
CAMERACOLLECTION_PREFIX = "CameraCollection: "
_CAMERACOLLECTION = {"AAA": "S", "AA~AAA": "A", "AA": "A", "A~AA": "B", "A": "B", "AB": "C", "B": "C", "C": "D"}

# 일본 サンライズカメラ: 목록 설명 '【コンディションランク】' S 미사용·A+ 새것 같음·A 미품·B+ 양품(위)·B 양품·C 병품·D 사연 있음(訳あり)
# 사진 평가(표기 가리고 판매 중 19점 전부, 목록 사진 1장씩 — 흰 배경 스튜디오 사진, 2026-11-07): S S 1 · A+ S 1 · A A 5·B 1 ·
# B+ A 4 · B A 4·B 1 · C B 1 · D A 1(訳あり — 흠이 사진에 안 보임). 글자 그대로 두면 정확 일치 8/19 · 한 등급 이내 18/19
# (사진이 평균 0.58등급 후함, 기존 매장 0.8과 비슷 → 글자대로, B+는 B)
SUNRISE_PREFIX = "Sunrise: "
_SUNRISE = {"S": "S", "A+": "S", "A": "A", "B+": "B", "B": "B", "C": "C", "D": "D"}

# 일본 モリッツ (신주쿠 클래식 카메라점): 설명 끝 '外観極上'·'外観美品'·'外観良上品'·'外観良品'·'外観並上' (극상＞미품＞양상＞양품＞병상)
# 사진 평가(표기 가리고 10점 — 판매 중 라이카 전부, 사진 1장씩, 2026-11-07): 美品 A 1 · 良上 A 5·B 1 · 良品 A 2·B 2(바디 1·렌즈 1).
# 美品 A·良上 B·良品 B로 두면 정확 일치 4/10 · 한 등급 이내 10/10 (사진이 평균 0.6등급 후함, 기존 매장 0.8과 비슷 → 그대로)
MORITZ_PREFIX = "Moritz: "
_MORITZ = {"極上": "A", "美品": "A", "良上品": "B", "良上": "B", "良品": "B", "並上": "C", "並品": "C", "並": "D"}



# 독일 Foto Meyer (베를린): 중고 상품 화면 속성 'Zustand' (2026-11-08 밤샘).
# 사진 평가(표기 가리고 20점): 'sehr leichte' 5점 모두 사진 A, 'leichte' A5·B2, 'Gebrauchsspuren' B3·A2, 'starke' D2·A1
# → 사진이 0.8등급 후한 것을 감안해 아래처럼 (정확히 12/20, 한 등급 이내 19/20)
FOTOMEYER_PREFIX = "FotoMeyer: "
_FOTOMEYER = {"neuwertig": "S", "sehr leichte gebrauchsspuren": "A", "leichte gebrauchsspuren": "B",
              "gebrauchsspuren": "B", "deutliche gebrauchsspuren": "C", "starke gebrauchsspuren": "D"}


# 프랑스 Panajou (보르도·4개 매장): 중고 제목 끝 '… d'Occasion Bon État Garantie 12 Mois' 꼴의 상태 말 (2026-11-08 밤샘).
# 'Comme Neuf'(새것 같음)·'Très bon état'·'Bon état' 세 가지, 상태 말이 없는 'Occasion Garantie 12 Mois'는 등급 없이 사진 등급 대기열로.
# 사진 평가(표기 가리고 8점): 'Bon état' 6점 중 5점이 사진으로 흠이 안 보임(A) — 매장 표기가 엄한 편이라
# 다른 매장의 '사진이 0.8등급 후함'을 감안해도 한 칸 올림: Comme neuf·Très bon état → A, Bon état → B (8점 모두 한 등급 이내).
PANAJOU_PREFIX = "Panajou: "
_PANAJOU = {"comme neuf": "A", "très bon état": "A", "tres bon etat": "A", "bon état": "B", "bon etat": "B"}


# 캐나다 Tim's Photo: 제목 말(BNIB·LNIB·Unused·Mint·Near Mint·NMIB) 또는 설명 첫 문장('shows some normal usage signs').
# 사진 평가(표기 가리고 20점, 사진 1장씩, 2026-11-12 밤)에서 사진이 표기보다 한 등급쯤 후해(기존 매장과 같음)
# Unused·LNIB → S, Mint → A, Near Mint·NMIB·작은 사용감 → B, 보통 사용감 → C (정확히 6/20 · 한 등급 이내 15/20)
TIMS_PREFIX = "Tim's: "
_TIMS = [
    (r"bnib|unused|lnib|like new|brand new|sealed", "S"),
    (r"(?<!near )(?<!near-)\bmint\b", "A"),
    (r"nmib|near[\s-]?mint|almost no|very small|\bsmall\b|minor|light", "B"),
    (r"normal|obvious", "C"),
    (r"heavy|well[\s-]?used", "D"),
]


def tims_grade(phrase: str) -> str | None:
    return next((g for pat, g in _TIMS if re.search(pat, phrase or "", re.I)), None)


# 미국 K&M Camera: 제목 끝 자체 점수 'U9'·'U8'·'U9+' (10점 만점). 사진 평가(표기 가리고 16점, 2026-11-12 밤)에서 U9는 사진 B가 6/8,
# U8은 B 4·A 2·C 1 — 사진이 한 등급쯤 후해 U10·U9+ → A, U9 → B, U8·U7 → C, 그 아래 D (정확히 7/16 · 한 등급 이내 16/16)
KM_PREFIX = "K&M: "


def _km_grade(score: str) -> str | None:
    m = re.fullmatch(r"U(\d{1,2})(\+?)", score)
    if not m:
        return None
    value = int(m.group(1))
    if value >= 10 or (value == 9 and m.group(2)):
        return "A"
    if value == 9:
        return "B"
    if value >= 7:
        return "C"
    return "D"


# 오스트리아 Camera Boutique Graz: 매장 등급 Wie Neu·Sehr Gut·Gut·Akzeptabel·Stark Gebraucht (제목 끝). 사진 평가 18점(2026-11-03)에서
# 사진이 표기보다 한 등급쯤 후해 wie neu→A, sehr gut→B, gut→C로 맞춤 (정확히 8/17, 한 등급 이내 17/17)
CBG_PREFIX = "CBG: "
_CBG = {"neu": "N", "wie neu": "A", "sehr gut": "B", "gut": "C", "akzeptabel": "D", "stark gebraucht": "D"}

# 영국 The Real Camera Company: 설명 'CONDITION Cosmetic – 9.5 · Mechanical – 10 · Optical – 9.5' 중 외관(Cosmetic) 점수 (10점 만점)
REALCAMERA_PREFIX = "RealCamera: "


def realcamera_grade(score: str) -> str | None:
    try:
        s = float(score)
    except ValueError:
        return None
    if s >= 9.9:
        return "S"
    if s >= 9.5:
        return "A"
    if s >= 8.5:
        return "B"
    if s >= 7.5:
        return "C"
    return "D"


def unit_condition(text: str) -> str | None:
    """UNIT Camera Shop 설명의 'Condition:' 목록에서 상태 수준을 뽑아 'UNIT: minor' 꼴로 (minor→B · moderate→C · heavy→D)."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    m = re.search(r"Condition:(.*)", t)
    if not m:
        return None
    body = re.split(r"[\u0e00-\u0e7f]", m.group(1))[0]  # 영어 목록까지 (뒤따르는 태국어 번역은 버림)
    if re.search(r"(?<!no )fungus(?! ,)|not working|corros|heavy|severe|dent", re.sub(r"no fungus", "", body, flags=re.I), re.I):
        return "UNIT: heavy"
    if re.search(r"moderate|cracked|not functioning|noticeable|significant", body, re.I):
        return "UNIT: moderate"
    if re.search(r"minor|light|slight|clean|like new", body, re.I):
        return "UNIT: minor"
    return None
