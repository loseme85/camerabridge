"""라이카 렌즈 엔티티 (계열 · 세대 · 에디션).

build_entity_catalog.py의 기존 렌즈(ID 유지)에 더해, 빠진 세대·모델을 채운다.
  - group(): 계열 부모 + 세대/에디션 자식 + "세대 미표기" 자식
  - lens():  세대 구분이 없는 단일 모델
  - EXTEND_PARENTS: 기존 부모(예: Summilux-M 35)에 새 자식 추가
  - TIGHTEN: 기존 자식이 새 자식의 매물을 가져가지 않도록 제외 규칙 추가
"확인 필요" 주석은 연도·이름을 공식 자료로 다시 확인해야 하는 항목.
"""
from __future__ import annotations

MODELS: dict[str, dict] = {}
PARENTS: dict[str, tuple] = {}
ALIASES: dict[str, list[str]] = {}
NAME_KO: dict[str, str] = {}
EXTEND_PARENTS: dict[str, list[str]] = {}
TIGHTEN: dict[str, list[str]] = {}
OVERRIDE_MUST: dict[str, list[str]] = {}

ACC = [r"^(?!.*\b(with|w/)\s.*\bhood).*\bhood\b", r"후드", r"\bcap\b", r"캡", r"^(?!.*\b(with|w/)\s.*case).*case", r"케이스", r"부속품", r"filter\b", r"필터", r"adapter", r"어댑터",
       r"finder", r"파인더", r"box only", r"박스만", r"manual", r"설명서",
       # 2026-11-02 섞임 점검: 조리개 링 부품(이탈리아어)·접사 장치·포커싱 마운트·렌즈 헤드만·상자만·삼각대
       r"ghiera|diaframma", r"close[- ]?(?:focus|up) device|\bSOOKY\b|\bADVOO\b", r"^(?:leica\s+|leitz\s+)?focus(?:ing)? mount",
       r"^box\b|\bbox rossa\b", r"treppiede|tripod|三脚",
       # 2026-11-22 앞고리(Frontringe) — 제목에 렌즈 이름이 들어 있어 Summilux 35 AA에 섞임
       r"front[- ]?rings?|frontringe?"]


def f(n: str) -> str:
    """초점거리: 35mm, 35/1.4, 'M 35 ' 등. 135의 35·에디션 번호(33/50) 오인 방지."""
    return rf"(?<![\d./\-–]){n}(?!\s?/\s?\d{{3}})(?![\-–]\d)(?:\s?mm|/|\b)"


FAM = {  # 계열 → (제목 패턴, 별칭 이름들)
    "summilux": (r"(summilux|\blux\b)", ["summilux", "lux", "주미룩스", "룩스"]),
    "summicron": (r"(summicron|\bcron\b)", ["summicron", "cron", "주미크론", "크론"]),
    "apo-summicron": (r"apo.{0,3}summicron|summicron.{0,12}\bapo\b", ["apo summicron", "apo cron", "아포 주미크론"]),
    "elmarit": (r"elmarit", ["elmarit", "엘마리트"]),
    "elmar": (r"\belmar\b(?!it)|elmar-[mc]\b", ["elmar", "엘마"]),
    "summarit": (r"summarit", ["summarit", "즈마릿", "주마릿"]),
    "summaron": (r"summaron", ["summaron", "즈마론", "주마론"]),
    "summitar": (r"summitar", ["summitar", "즈미타", "주미타"]),
    "summar": (r"\bsummar\b", ["summar", "주마"]),
    "summarex": (r"summarex", ["summarex", "주마렉스"]),
    "xenon": (r"xenon", ["xenon", "제논"]),
    "hektor": (r"hektor", ["hektor", "헥토르"]),
    "thambar": (r"thambar", ["thambar", "탐바"]),
    "hologon": (r"hologon", ["hologon", "홀로곤"]),
    "super-angulon": (r"super.?angulon", ["super angulon", "슈퍼앵귤론"]),
    "super-elmar": (r"super.?elmar\b", ["super elmar", "수퍼엘마", "슈퍼엘마"]),
    "tri-elmar": (r"tri.?elmar|\bMATE\b", ["tri elmar", "트라이엘마"]),
    "macro-elmar": (r"macro.?elmar\b", ["macro elmar", "매크로 엘마"]),
    "tele-elmarit": (r"tele.?elmarit", ["tele elmarit", "텔레엘마리트"]),
    "tele-elmar": (r"tele.?elmar\b", ["tele elmar", "텔레엘마"]),
    "apo-telyt": (r"apo.?telyt", ["apo telyt", "아포 텔리트"]),
    "telyt": (r"telyt", ["telyt", "텔리트"]),
    "apo-macro-elmarit": (r"apo.?macro.?elmarit", ["apo macro elmarit", "아포 매크로 엘마리트"]),
    "macro-elmarit": (r"macro.?elmarit", ["macro elmarit", "매크로 엘마리트"]),
    "apo-elmarit": (r"apo.?elmarit", ["apo elmarit", "아포 엘마리트"]),
    "vario-elmarit": (r"vario.?elmarit", ["vario elmarit", "바리오 엘마리트"]),
    "vario-elmar": (r"vario.?elmar\b", ["vario elmar", "바리오 엘마"]),
    "super-vario-elmar": (r"super.?vario.?elmar\b", ["super vario elmar"]),
    "super-vario-elmarit": (r"super.?vario.?elmarit", ["super vario elmarit"]),
    "apo-vario-elmarit": (r"(apo.?vario|vario.?apo).?elmarit", ["apo vario elmarit"]),
    "apo-vario-elmar": (r"apo.?vario.?elmar\b", ["apo vario elmar"]),
    "fisheye-elmarit": (r"fish.?eye", ["fisheye elmarit", "fisheye", "어안"]),
    "apo-macro-summarit": (r"apo.?macro.?summarit", ["apo macro summarit"]),
    "apo-elmar": (r"apo.?(tele.?)?elmar\b", ["apo elmar", "apo tele elmar"]),  # APO-Tele-Elmar-S 180 (라이카 프랑스 표기)
    "summicron-c": (r"summicron.?c\b", ["summicron c", "주미크론 c"]),
    "elmar-c": (r"elmar.?c\b", ["elmar c", "엘마 c"]),
}
MOUNT_NOT = {  # M 렌즈에서 다른 마운트 제외
    "M": [r"\bSL\b|-SL\b", r"\bTL\b|-TL?\b", r"-R\b|\bR ?\d{2}|\bR\b ?\d", r"-S\b", r"\bL ?\d{2}/|LTM|M39|screw"],
    "SL": [r"\bTL\b|-TL\b", r"-R\b", r"-M\b"], "TL": [r"\bSL\b|-SL\b", r"-M\b", r"-R\b"], "R": [r"-M\b", r"\bSL\b|-SL\b", r"\bTL\b"],
    "S": [r"\bSL\b", r"-M\b", r"-R\b"], None: [],
}
MOUNT_WORD = {"M": "", "SL": "sl", "TL": "tl", "R": "r", "S": "s", None: ""}


def aliases(fam, focal, suffixes=("",), mount=None):
    names = FAM[fam][1]
    mw = MOUNT_WORD.get(mount, "")
    out = set()
    for n in names:
        for sfx in suffixes:
            sfx = f" {sfx}" if sfx else ""
            if mw:
                out |= {f"{n} {mw} {focal}{sfx}", f"{mw} {focal} {n}{sfx}", f"{n}-{mw} {focal}{sfx}"}
            else:
                out |= {f"{n} {focal}{sfx}", f"{focal} {n}{sfx}"}
    return sorted(a.strip().lower() for a in out)


COMPOUND_ELMAR = r"vario.?elmar|tri.?elmar|super.?elmar|tele.?elmar|macro.?elmar|apo.?elmar|elmar.?c\b"
MOUNT_EVIDENCE = {"R": r"-R\b|\bR\s?\d|\bR\b|\bROM\b", "SL": r"-SL\b|\bSL\b", "TL": r"-TL?\b|\bTL\b|\bleica t\b",  # 2016 전 T 시스템 이름 (Summicron-T 23)
    "S": r"-S\b|\bS\s?\d|\bS\b"}


def _add(key, name, ko, mount, must, must_not, als):
    must = list(must)
    if mount in MOUNT_EVIDENCE:  # R·SL·TL·S 렌즈는 제목에 마운트 표기가 있어야 함 (없으면 M으로 봄)
        must.append(MOUNT_EVIDENCE[mount])
    nots = list(must_not) + MOUNT_NOT.get(mount, []) + ACC
    if any("elmar\\b(?!it)" in m for m in must[:1]):  # 단독 Elmar는 Vario·Tri·Super·Tele·Macro Elmar 제외
        nots.append(COMPOUND_ELMAR)
    MODELS[key] = {"model_key": key, "display_name": name, "category": "Lens", "mount": mount,
                   "title_must": must, "title_must_not": nots}
    ALIASES[key] = sorted(set(a.lower() for a in als))
    if ko:
        NAME_KO[key] = ko


def lens(key, name, ko, mount, fam, focal, extra_must=(), must_not=(), suffixes=("",), extra_aliases=()):
    must = [FAM[fam][0]] + ([f(focal)] if focal and "-" not in focal else ([focal.replace("-", r"\s?-\s?")] if focal else [])) + list(extra_must)
    _add(key, name, ko, mount, must, must_not, aliases(fam, focal, suffixes, mount) + list(extra_aliases))


def group(key, name, ko, mount, fam, focal, children, extra_must=(), must_not=(), unspecified=True, parent_aliases=(), existing=()):
    """children: (slug, 이름, 한국어, 표시 패턴, 추가 제외, 별칭 접미어)"""
    base = [FAM[fam][0]] + ([f(focal)] if "-" not in focal else [focal.replace("-", r"\s?-\s?")]) + list(extra_must)
    kids = list(existing)
    markers = []
    for slug, cname, cko, marker, cnot, sfx in children:
        ck = f"{key}:{slug}"
        _add(ck, cname, cko, mount, base + [marker], list(must_not) + list(cnot), aliases(fam, focal, sfx, mount))
        kids.append(ck)
        markers.append(marker)
    if unspecified:
        uk = f"{key}:unspecified"
        _add(uk, f"{name} (generation not stated)", f"{ko} (세대 미표기)" if ko else None, mount, base, list(must_not) + markers, [])
        ALIASES[uk] = [f"{a} 세대 미표기" for a in aliases(fam, focal, ("",), mount)[:2]]
        kids.append(uk)
    PARENTS[key] = (f"{name} (all)", "Lens", mount, kids, aliases(fam, focal, ("",), mount) + list(parent_aliases), f"{ko} (전체)" if ko else None)
    return markers


def c(slug, name, ko, marker, cnot=(), sfx=("",)):
    return (slug, name, ko, marker, list(cnot), list(sfx))


# Kamerastore 등은 '(Type I)'~'(Type IV)', 영국 매장은 'Version II', 일본 매장은 'Ver.2'·'第2世代'로 세대를 적음
def _gen(n, words, roman):
    # '(II)'처럼 괄호 속 로마 숫자만 적는 매장도 있음 (One Of Many 'Summilux (II) 11868', 2026-12-09)
    return rf"{words}|{n}세대|\bv\.?{n}\b|\b(type|ver\.?|version) ?{roman}\b|\({roman}\)|\bver(sion)?\.? ?{n}\b|第{n}世代"
GEN1, GEN2, GEN3, GEN4 = (_gen(1, r"\b1st\b|\b1th\b|first", "i"), _gen(2, r"\b2nd\b|second", "ii"),
                          _gen(3, r"\b3rd\b|\b3th\b|third", "iii"), _gen(4, r"\b4th\b|fourth", "iv"))
# 주미룩스 35 스틸림 복각(2022, 11301): 복각 표기가 없어도 오리지널 근거(M3·11869·11870·고글·1960년대 등) 없이 'Summilux-M … steel rim'이면 복각
SR_ORIGINAL = r"\bM3\b|1186[89]|11870|goggle|고글|안경|\beyes?\b|original|오리지널|\b1st\b|\bv\.?1\b|first|196\d|ollux|black ?paint|re-?paint"
# 복각 은색 11301은 2022년 말 발표·2023년 판매, 블랙 아노다이즈 200개 한정(11300)은 2024 (overgaard.dk 2026-12-12) → 2021–2024 연도도 복각
SR_REISSUE = (r"re-?issue|복각|리이슈|202[1-4]|1130[01]"
              rf"|^(?!.*({SR_ORIGINAL})).*(summilux-m\b.*(steel ?rim|스틸 ?림)|(steel ?rim|스틸 ?림).*summilux-m\b)")

# ───────────── M: Summilux 35 (기존 부모에 세대·에디션 추가) ─────────────
SL35 = "leica:lens:summilux-m:35"
# 인피니티 락(무한대 잠금) — 'no infinity lock'·ストッパー無(스토퍼 없음)은 제외. ストッパー付 = 스토퍼(잠금) 있음
INF_LOCK = r"(?<!no )(?<!without )(?<!w/o )infinity ?lock|ストッパー付|無限遠ロック|무한대 ?(?:잠금|락)"
EDITION_35LUX = [r"titan|티탄", r"leitz ?wetzlar", r"10 ?jahre", r"independence|광복", r"LHSA", r"classic|클래식"]
for slug, name, ko, marker, extra_not, sfx in [
    # '1st·V1'만 쓴 매물은 따로 두지 않음 (2026-11-02): 국내는 스틸림, 일본 Ver.1은 그 뒤 구형 값이라 섞여서 → 구형(세대 미표기)에 두고 가격으로 스틸림을 가림
    ("v1-steel-rim", "Summilux 35mm f/1.4 1st Steel Rim (original)", "주미룩스 35 1세대 스틸림 (오리지널)", r"steel ?rim|스틸 ?림|early ?chrome", [SR_REISSUE], ["steel rim", "스틸림", "1st steel rim", "1st", "1세대"]),
    ("v2", "Summilux 35mm f/1.4 2nd (pre-ASPH)", "주미룩스 35 2세대", GEN2 + r"|pre-?aspx", [], ["2nd", "2세대", "pre asph"]),
    # 국내 표기: 1세대 스틸림·1st, 2세대 pre-ASPH, 3세대 Aspherical(AA, 비구면 2매), 4세대 ASPH(1994), 그 뒤 FLE·FLE II
    ("aa", "Summilux-M 35mm f/1.4 Aspherical (AA, 3rd gen, 1990)", "주미룩스 35 3세대 AA (Aspherical, 비구면 2매)", r"aspherical|\bAA\b|double ?a\b|더블 ?어스|3세대|\b3rd\b|2매", [r"4세대|\b4th\b", r"11874|11883|non-?fle"], ["aa", "aspherical", "double aspherical", "3세대", "3rd", "3세대 aa", "2매"]),
    ("asph-1994", "Summilux-M 35mm f/1.4 ASPH (4th gen, 1994, pre-FLE)", "주미룩스 35 4세대 ASPH (1994, FLE 이전)", r"4세대|\b4th\b|non-?fle|11874|11883", [r"(?<!non-)(?<!non)FLE", r"3세대|\b3rd\b"], ["asph 1994", "4세대", "4th", "asph 4세대", "asph non fle"]),
    ("asph-unspecified", "Summilux-M 35mm f/1.4 ASPH (version not stated)", "주미룩스 35 ASPH (버전 미표기)", r"ASPH|\bASH\b", [r"FLE", r"aspherical|\bAA\b", r"4세대|4th|non-?fle", r"\bnew\b"], ["asph"]),
    ("pre-asph-unspecified", "Summilux 35mm f/1.4 pre-ASPH (generation not stated)", "주미룩스 35 구형 (세대 미표기)", r"^(?!.*(ASPH|\bASH\b|aspherical|\bAA\b|FLE|2nd|3rd|4th|2세대|3세대|4세대|2매|steel|스틸|early ?chrome|goggles?|眼鏡|メガネ|고글|double ?a\b|edition ?60|복각|reissue|titan|티탄|classic|클래식)).*$", [], ["pre asph"]),
    ("infinity-lock", "Summilux-M 35mm f/1.4 Infinity Lock (pre-ASPH, 2nd with lock)", "주미룩스 35 인피니티 락 (구형, 무한대 잠금)", INF_LOCK,
     [r"FLE|aspherical|\bAA\b|4th|4세대|11874|11883"], ["infinity lock", "인피니티 락", "무한대 잠금"]),  # 사장님 2026-11-21: 일반 V2와 따로 (시리얼·잠금 소재·구조는 값이 달라 더 나눌 여지)
    ("titan", "Summilux-M 35mm f/1.4 Titan", "주미룩스 35 티탄", r"titan|티탄", [], ["titan", "티탄"]),
    ("classic", "Summilux-M 35mm f/1.4 'Classic'", "주미룩스 35 클래식", r"classic|클래식", [], ["classic", "클래식"]),  # 확인 필요
    ("leitz-wetzlar", "Summilux-M 35mm f/1.4 ASPH 'Leitz Wetzlar'", "주미룩스 35 라이츠 베츨라", r"leitz ?wetzlar", [], ["leitz wetzlar"]),
    ("10-jahre", "Summilux-M 35mm f/1.4 ASPH '10 Jahre' Limited", "주미룩스 35 10주년 한정", r"10 ?jahre", [], ["10 jahre"]),  # 확인 필요
    ("korea-70", "Summilux-M 35mm f/1.4 ASPH 70th Independence Anniversary (Korea)", "주미룩스 35 광복 70주년", r"independence|광복", [], ["광복 70주년"]),
]:
    key = f"{SL35}:{slug}"
    nots = list(extra_not) + ([m for m in EDITION_35LUX if m != marker] if slug not in ("titan", "leitz-wetzlar", "10-jahre", "korea-70", "classic") else [])
    _add(key, name, ko, "M", [FAM["summilux"][0], f("35"), marker], nots, aliases("summilux", "35", sfx, "M"))
    EXTEND_PARENTS.setdefault(SL35, []).append(key)
# 스틸림 오리지널은 M3용 아이(고글) 버전과 아이 없는 버전의 값이 달라 나눔 (2026-11-02 사장님). 'no goggle'·'without goggles'는 아이 없는 쪽
SR_GOGGLE = (r"^(?!.*(non-?|no |without |w/o |remov(?:e|ed|ing) )goggles?|.*ohne brille).*(goggles?|brille|lunettes|고글|안경|眼鏡|メガネ|\beyes?\b|(?<![가-힣])아이(?![가-힣])|아이 ?버전"
             r"|\bM3\b|for ?M3|M3 ?용)")
_add(f"{SL35}:v1-steel-rim-goggles", "Summilux 35mm f/1.4 1st Steel Rim with Goggles (M3, original)", "주미룩스 35 1세대 스틸림 아이 버전 (M3용 고글)", "M",
     [FAM["summilux"][0], f("35"), r"steel ?rim|스틸 ?림|early ?chrome|goggles?|brille|眼鏡|メガネ|고글", SR_GOGGLE], [SR_REISSUE, GEN2] + EDITION_35LUX,  # 2세대 표기가 있으면 2세대로 ('2nd 眼鏡付 Black' 2026-11-21)
     aliases("summilux", "35", ["steel rim eye", "steel rim goggles", "스틸림 아이", "스틸림 고글", "steel rim m3"], "M"))
EXTEND_PARENTS.setdefault(SL35, []).append(f"{SL35}:v1-steel-rim-goggles")
TIGHTEN[f"{SL35}:v1-steel-rim"] = [SR_GOGGLE]
for _slug in ("v2", "asph-unspecified", "pre-asph-unspecified"):  # 인피니티 락은 따로 (v2·구형 미표기·'Pre-ASPH'라 적었다가 ASPH 칸에 들어간 매물)
    TIGHTEN[f"{SL35}:{_slug}"] = TIGHTEN.get(f"{SL35}:{_slug}", []) + [INF_LOCK]
MODELS[f"{SL35}:v1-steel-rim"]["display_name"] = "Summilux 35mm f/1.4 1st Steel Rim (original, no goggles or not stated)"
NAME_KO[f"{SL35}:v1-steel-rim"] = "주미룩스 35 1세대 스틸림 (오리지널, 아이 없음·표기 없음)"
for existing in ("asph-fle", "asph-fle2", "steel-rim-reissue"):
    TIGHTEN[f"{SL35}:{existing}"] = EDITION_35LUX + [r"aspherical|\bAA\b"]
OVERRIDE_MUST[f"{SL35}:asph-fle2"] = [FAM["summilux"][0], f("35"), r"FLE ?(II|2)\b|ASPH.{0,30}\bnew\b|\bnew\b.{0,30}ASPH"]
TIGHTEN[f"{SL35}:asph-fle"] = EDITION_35LUX + [r"aspherical|\bAA\b", r"\bnew\b", r"non-?fle|11874|11883"]  # 4세대(FLE 이전) 표기·품번 (2026-11-28 Pre-FLE 4건)

# ───────────── M: Summilux 50 (새 부모) ─────────────
group("leica:lens:summilux-m:50", "Summilux-M 50mm f/1.4", "주미룩스 50", "M", "summilux", "50", [
    c("v1", "Summilux 50mm f/1.4 1st", "주미룩스 50 1세대", GEN1, [], ["1st", "1세대"]),
    c("v2", "Summilux 50mm f/1.4 2nd", "주미룩스 50 2세대", GEN2, [], ["2nd", "2세대"]),
    c("v3", "Summilux-M 50mm f/1.4 3rd", "주미룩스 50 3세대", GEN3, [], ["3rd", "3세대"]),
    c("v4", "Summilux-M 50mm f/1.4 4th (E46, built-in hood)", "주미룩스 50 4세대", GEN4 + r"|E46|11868|11856", [], ["4th", "4세대", "e46"]),
    # 2025 Leica Classic Line 복각 (1959 1세대 모양·2세대 광학, E46, 떼는 원형 후드). 은색 11714 — 라이카 공식 확인 2026-12-09
    c("classic", "Summilux-M 50mm f/1.4 'Classic' (2025)", "주미룩스 50 클래식", r"classic|클래식|11714|\b2025\b ?ver(sion)?", [], ["classic", "클래식"]),
    c("titan", "Summilux-M 50mm f/1.4 Titan", "주미룩스 50 티탄", r"titan|티탄|チタン", [], ["titan"]),
    c("millennium", "Summilux-M 50mm f/1.4 Millennium (Black Paint)", "주미룩스 50 밀레니엄", r"millenn?ium|밀레니엄", [], ["millennium", "밀레니엄"]),
    c("asph-lhsa", "Summilux-M 50mm f/1.4 ASPH LHSA", "주미룩스 50 ASPH LHSA", r"LHSA", [], ["asph lhsa", "lhsa"]),
    c("asph-kravitz", "Summilux-M 50mm f/1.4 ASPH Lenny Kravitz", "주미룩스 50 ASPH 레니 크라비츠", r"kravitz|lenny", [], ["lenny kravitz", "kravitz"]),
    c("korea-70", "Summilux-M 50mm f/1.4 70th Independence Anniversary (Korea)", "주미룩스 50 광복 70주년", r"independence|광복", [], ["광복 70주년"]),
], must_not=[r"\bSL\b", r"\bTL\b"], existing=["leica:lens:summilux-m:50:asph"],
   parent_aliases=["summilux 50 pre asph", "50 lux pre asph", "주미룩스 50 pre asph", "주미룩스 50 구형", "50 룩스 pre asph", "50 룩스 구형"])
TIGHTEN["leica:lens:summilux-m:50:asph"] = [r"LHSA", r"kravitz|lenny", r"titan|티탄", r"independence|광복", r"\bSL\b|-SL\b", r"\bTL\b|-TL\b", r"-R\b"]
# 세대 미표기 = ASPH도 세대도 없는 구형
MODELS["leica:lens:summilux-m:50:unspecified"]["title_must_not"] += [r"ASPH", r"\b5th\b|5세대"]
# 해외 'Type III'는 E46 후드 내장(11868·11856)이라 한국 셈법으로 4세대 (2026-10-30)
TIGHTEN["leica:lens:summilux-m:50:v3"] = [r"E46|11868|11856"]
# 4세대 표지(E46·11868·11856)가 있어도 2025 복각(11714·2025 Version)이거나 매장이 1·2세대라고 적었으면 4세대가 아님 (2026-12-09)
TIGHTEN["leica:lens:summilux-m:50:v4"] = [r"11714|\b2025\b ?ver(sion)?", GEN1, GEN2]
TIGHTEN["leica:lens:summilux-m:35:pre-asph-unspecified"] = TIGHTEN.get("leica:lens:summilux-m:35:pre-asph-unspecified", []) + [r"11874|11883"]  # 1994 ASPH 품번
# 티탄·클래식(2세대 복각)·밀레니엄은 세대 모델이 아니라 에디션으로만 (2026-11-02: '4th Titan'이 4세대·티탄 둘 다에 붙음)
for _gen in ("v1", "v2", "v3", "v4", "unspecified"):
    TIGHTEN[f"leica:lens:summilux-m:50:{_gen}"] = TIGHTEN.get(f"leica:lens:summilux-m:50:{_gen}", []) + [r"titan|티탄|チタン", r"classic|클래식|reissue|복각", r"millenn?ium|밀레니엄"]
# 한국 매장의 '5th'·'5세대'는 ASPH (ASPH 표기가 없어도)
OVERRIDE_MUST["leica:lens:summilux-m:50:asph"] = [FAM["summilux"][0], f("50"), r"ASPH|\b5th\b|5세대"]

# ───────────── M: Summicron 35 (기존 부모에 추가) ─────────────
SC35 = "leica:lens:summicron-m:35"
for slug, name, ko, marker, extra_not, sfx in [
    ("v1-eyes", "Summicron 35mm f/2 1st (8 elements) with eyes (M3)", "주미크론 35 8매 안경(고글)", r"\beyes?\b|고글|goggle|안경|眼鏡|メガネ", [], ["eye", "고글", "8 element eye"]),
    ("v2", "Summicron 35mm f/2 2nd", "주미크론 35 2세대", GEN2, [r"ASPH"], ["2nd", "2세대"]),
    ("v3", "Summicron 35mm f/2 3rd (6 elements, Canada)", "주미크론 35 3세대 (6매·캐나다)", GEN3, [r"ASPH"], ["3rd", "3세대"]),
    ("millennium", "Summicron-M 35mm f/2 Millennium (Black Paint)", "주미크론 35 밀레니엄", r"millenn?ium|밀레니엄", [], ["millennium"]),
    ("ara-guler", "Summicron-M 35mm f/2 ASPH Ara Güler", "주미크론 35 아라 귈러", r"ara ?g[uü]ler", [], ["ara guler"]),
    ("your-mark", "Summicron-M 35mm f/2 'Your Mark'", "주미크론 35 유어마크", r"your ?mark", [], ["your mark"]),  # 확인 필요
    ("titan", "Summicron-M 35mm f/2 ASPH Titan", "주미크론 35 티탄", r"titan|티탄", [], ["titan"]),
    ("unspecified", "Summicron 35mm f/2 pre-ASPH (generation not stated)", "주미크론 35 구형 (세대 미표기)",
     r"^(?!.*(ASPH|APO|\bv\.? ?[1-5]\b|\bver(sion)?\.? ?([1-5]|i{1,3}|iv|v)\b|第[1-5]世代|1st|2nd|3rd|3th|4th|1세대|2세대|3세대|4세대|5세대|8 ?el|8매|8枚|7 ?el|7매|7枚|eye|고글|goggle|안경|眼鏡|メガネ|현행|millenn|titan|ara ?g|your ?mark)).*$", [], [""]),
]:
    key = f"{SC35}:{slug}"
    _add(key, name, ko, "M", [FAM["summicron"][0], f("35"), marker], [r"\bAPO\b"] + list(extra_not), aliases("summicron", "35", sfx, "M"))
    EXTEND_PARENTS.setdefault(SC35, []).append(key)
TIGHTEN[f"{SC35}:v1-8element"] = [r"\beyes?\b|고글|goggle|안경|眼鏡|メガネ"]
# 렌즈 매수: 1세대 8매, 2·3세대 6매(둘 다 11309), 4세대 7매(11310·11311, 1979–1997 'King of Bokeh').
# 출처: overgaard.dk Summicron 35 글·렌즈 목록, 라이카 공식 중고 몰 11310 매물 (2026-12-11 확인).
# 2026-10-30에 7매를 3세대로 적었던 것은 반대였음 — 장씨카메라·M&K의 '4th 7 element'가 맞음. 매수가 세대 숫자보다 먼저
TIGHTEN[f"{SC35}:v4"] = [r"6 ?el|6매|6枚", GEN2]
TIGHTEN[f"{SC35}:v2"] = TIGHTEN.get(f"{SC35}:v2", []) + [r"7 ?el|7매|7枚"]
TIGHTEN[f"{SC35}:v3"] = TIGHTEN.get(f"{SC35}:v3", []) + [r"7 ?el|7매|7枚"]
OVERRIDE_MUST[f"{SC35}:v1-8element"] = [FAM["summicron"][0], f("35"), r"(8 ?el|8매|8枚|eight|1st|1세대|\bv\.? ?1\b)|" + GEN1]
OVERRIDE_MUST[f"{SC35}:v4"] = [FAM["summicron"][0], f("35"), r"(4th|v4|4세대|7 ?el|7매|7枚|IV\b|king ?of ?bokeh|bokeh ?king|\bKOB\b)|" + GEN4]
TIGHTEN[f"{SC35}:asph"] = [r"millenn?ium|밀레니엄", r"ara ?g[uü]ler", r"your ?mark", r"titan|티탄", r"\bSL\b|-SL\b", r"\bTL\b"]
OVERRIDE_MUST[f"{SC35}:asph"] = [FAM["summicron"][0], f("35"), r"ASPH|5세대|현행"]

# ───────────── M: Summicron 50 (기존 부모에 추가) ─────────────
SC50 = "leica:lens:summicron:50"
for slug, name, ko, marker, mount, extra_not, sfx in [
    ("collapsible", "Summicron 50mm f/2 Collapsible (L · M)", "주미크론 50 침동", r"collaps|침동|토륨|thorium|radioactive|\bL39\b|\bLTM\b|\bM39\b", None, [r"rigid|리짓|리지드|limited|한정"], ["collapsible", "침동", "토륨"]),
    ("rigid-early", "Summicron 50mm f/2 Rigid 1st (early)", "주미크론 50 리짓 전기형", r"(rigid|리짓|리지드).{0,20}(전기|early|1st)|(전기|early).{0,20}(rigid|리짓)", None, [], ["rigid early", "리짓 전기형"]),
    ("rigid-late", "Summicron 50mm f/2 Rigid 2nd (late)", "주미크론 50 리짓 후기형", r"(rigid|리짓|리지드).{0,20}(후기|late|2nd)|(후기|late).{0,20}(rigid|리짓)", None, [], ["rigid late", "리짓 후기형"]),
    ("v3", "Summicron-M 50mm f/2 3rd", "주미크론 50 3세대", GEN3, "M", [], ["3rd", "3세대"]),
    ("50-jahre", "Summicron-M 50mm f/2 '50 Jahre'", "주미크론 50 50주년", r"50 ?jahre|50 ?years|50주년|50th anniv", "M", [], ["50 jahre", "50주년"]),
]:
    key = f"{SC50}:{slug}"
    _add(key, name, ko, mount, [FAM["summicron"][0], f("50"), marker], [r"\bAPO\b", r"\bSL\b|-SL\b", r"-R\b|\bR ?50"] + list(extra_not), aliases("summicron", "50", sfx, None))
    EXTEND_PARENTS.setdefault(SC50, []).append(key)
TIGHTEN["leica:lens:summicron:50:rigid"] = [r"전기|early|후기|late|1st|2nd"]
# 한국·일본 매장의 2nd는 1969년형(서양 3세대), 서양의 2nd는 리지드라 셈법이 달라 '1·2세대 표기'는 따로 받음 (2026-10-23, PR #67)
GEN12_SC50 = r"\b(?:1st|2nd)\b|[12]세대|\bv\.?[12]\b|\bfirst\b|\bsecond\b|[12]代目|第[12]世代|\b(type|ver\.?|version) ?i{1,2}\b|\bver(sion)?\.? ?[12]\b"
TIGHTEN["leica:lens:summicron-m:50:current"] = [GEN3, GEN12_SC50, r"50 ?jahre|50 ?years", r"토륨|thorium|radioactive|collaps|침동", r"compur"]
_add(f"{SC50}:gen12-unspecified", "Summicron 50mm f/2 '1st·2nd' (generation count differs by shop)",
     "주미크론 50 1·2세대 표기 (매장마다 셈법이 달라 구분 안 함)", "M", [FAM["summicron"][0], f("50"), GEN12_SC50],
     [r"\bAPO\b", r"rigid|리짓", r"\bDR\b|dual ?range", r"collaps|침동", r"\bR\b ?50|-R\b", r"\bSL\b", r"\bL ?50|LTM|M39"],
     ["summicron 50 2nd", "summicron 50 1st", "주미크론 50 2세대", "주미크론 50 1세대"])
EXTEND_PARENTS.setdefault(SC50, []).append(f"{SC50}:gen12-unspecified")
TIGHTEN[f"{SC50}:gen12-unspecified"] = [GEN3, r"50 ?jahre", r"토륨|thorium", r"safari|사파리|サファリ", r"bl(?:ac|ca)k ?paint|블랙 ?페인트|블페|ブラックペイント",
                                     r"50주년|50th anniv", r"collaps|침동|토륨|thorium|\bL39\b|\bLTM\b|\bM39\b", r"rigid|리짓|리지드|고정",
                                     r"v\.?2\s?/\s?v\.?3|transition"]

# ───────────── M: Elmarit 28 (새 부모, 기존 ASPH 포함) ─────────────
group("leica:lens:elmarit-m:28", "Elmarit-M 28mm f/2.8", "엘마리트 28", "M", "elmarit", "28", [
    c("v1", "Elmarit 28mm f/2.8 1st (Canada, 1965)", "엘마리트 28 1세대", GEN1 + r"|9 ?el|9매|9枚", [], ["1st", "1세대", "v1", "9 element", "9매"]),
    c("v2", "Elmarit-M 28mm f/2.8 2nd", "엘마리트 28 2세대", GEN2, [], ["2nd", "2세대"]),
    c("v3", "Elmarit-M 28mm f/2.8 3rd", "엘마리트 28 3세대", GEN3, [], ["3rd", "3세대"]),
    c("v4", "Elmarit-M 28mm f/2.8 4th", "엘마리트 28 4세대", GEN4, [], ["4th", "4세대"]),
], must_not=[r"\bR\b|-R\b", r"ASPH|ASAPH"], existing=["leica:lens:elmarit-m:28:asph"])
# ───────────── M: 90mm f/2.8 ─────────────
# 비조플렉스용 렌즈 헤드(16464K·OTZFO 포커싱 마운트에 낀 것)는 M마운트 렌즈가 아님 — 값이 훨씬 낮아 따로 (사장님 2026-11-22)
EL90_VISO = r"visoflex|visofex|16464|otzfo|lens head|ヘッドノミ|ヘッドのみ"
group("leica:lens:elmarit-m:90", "Elmarit-M 90mm f/2.8", "엘마리트 90", "M", "elmarit", "90", [
    c("v1", "Elmarit 90mm f/2.8 1st", "엘마리트 90 1세대", GEN1, [EL90_VISO], ["1st"]),
    c("v2", "Elmarit-M 90mm f/2.8 2nd", "엘마리트 90 2세대", GEN2, [EL90_VISO], ["2nd"]),
    c("visoflex-head", "Elmarit 90mm f/2.8 lens head for Visoflex (16464K mount)", "엘마리트 90 비조플렉스용 헤드 (16464K)", EL90_VISO, [], ["visoflex", "lens head"]),
], must_not=[r"tele", r"\bR\b|-R\b", r"APO", r"macro"])
# 'mit OTZFO/16464K Adapter'처럼 포커싱 마운트를 adapter라 부르는 제목도 이 헤드 구성 (렌즈에 공통인 adapter 제외를 이 갈래만 푼다)
MODELS["leica:lens:elmarit-m:90:visoflex-head"]["title_must_not"] = [n for n in MODELS["leica:lens:elmarit-m:90:visoflex-head"]["title_must_not"] if n != "adapter"]
group("leica:lens:tele-elmarit-m:90", "Tele-Elmarit 90mm f/2.8", "텔레엘마리트 90", "M", "tele-elmarit", "90", [
    c("fat", "Tele-Elmarit 90mm f/2.8 (fat, 1964)", "텔레엘마리트 90 팻", r"\bfat\b|팻|뚱|\b(1st|ver\.? ?I|type ?I)\b", [], ["fat"]),
    c("thin", "Tele-Elmarit-M 90mm f/2.8 (thin, 1974)", "텔레엘마리트 90 씬", r"\bthin\b|\bslim\b|씬|슬림|\b(2nd|ver\.? ?II|type ?II)\b", [], ["thin"]),
])
# ───────────── M: 그 밖 (단일 모델) ─────────────
lens("leica:lens:elmarit-m:21", "Elmarit-M 21mm f/2.8 (pre-ASPH)", "엘마리트 21", "M", "elmarit", "21", must_not=[r"ASPH"])
lens("leica:lens:elmarit-m:21:asph", "Elmarit-M 21mm f/2.8 ASPH", "엘마리트 21 ASPH", "M", "elmarit", "21", [r"ASPH"], suffixes=("asph",))
lens("leica:lens:elmarit-m:24:asph", "Elmarit-M 24mm f/2.8 ASPH", "엘마리트 24", "M", "elmarit", "24")
lens("leica:lens:elmarit-m:135", "Elmarit-M 135mm f/2.8 (with eyes)", "엘마리트 135", "M", "elmarit", "135")
lens("leica:lens:summilux-m:21", "Summilux-M 21mm f/1.4 ASPH", "주미룩스 21", "M", "summilux", "21")
lens("leica:lens:summilux-m:24", "Summilux-M 24mm f/1.4 ASPH", "주미룩스 24", "M", "summilux", "24")
lens("leica:lens:summilux-m:28", "Summilux-M 28mm f/1.4 ASPH", "주미룩스 28", "M", "summilux", "28")
lens("leica:lens:summilux-m:90", "Summilux-M 90mm f/1.5 ASPH", "주미룩스 90", "M", "summilux", "90")
lens("leica:lens:apo-summicron-m:75", "APO-Summicron-M 75mm f/2 ASPH", "아포 주미크론 75", "M", "summicron", "75", [r"\bAPO\b|apo-"], suffixes=("apo",),
     extra_aliases=["apo summicron 75", "apo 75 cron", "75 cron", "아포 주미크론 75"])
lens("leica:lens:apo-summicron-m:90", "APO-Summicron-M 90mm f/2 ASPH", "아포 주미크론 90", "M", "summicron", "90", [r"\bAPO\b|apo-"], suffixes=("apo",),
     extra_aliases=["apo summicron 90", "apo 90 cron", "아포 주미크론 90"])
TIGHTEN["leica:lens:summicron-m:90"] = [r"\bAPO\b|apo-"]
for focal in ("35", "50", "75", "90"):
    group(f"leica:lens:summarit-m:{focal}", f"Summarit-M {focal}mm", f"즈마릿 {focal}", "M", "summarit", focal, [
        c("f2.5", f"Summarit-M {focal}mm f/2.5", f"즈마릿 {focal} f/2.5", r"2\.5", [], ["2.5"]),
        c("f2.4", f"Summarit-M {focal}mm f/2.4", f"즈마릿 {focal} f/2.4", r"2\.4", [], ["2.4"]),
    ], must_not=[r"1\.5"] if focal == "50" else [])
lens("leica:lens:summarit:50:f1.5", "Summarit 50mm f/1.5 (screw mount, 1949)", "즈마릿 50 f/1.5", None, "summarit", "50", [r"1\.5"], suffixes=("1.5",))
group("leica:lens:summaron-m:28:f5.6", "Summaron 28mm f/5.6", "즈마론 28", None, "summaron", "28", [
    c("original", "Summaron 28mm f/5.6 (original, L)", "즈마론 28 오리지널", r"오리지널|original|\bL ?28|LTM|M39|screw", [], ["original"]),
    c("reissue", "Summaron-M 28mm f/5.6 (2016 reissue)", "즈마론 28 복각", r"복각|re-?issue|summaron-m|\bM ?28|6 ?bit|신품", [], ["reissue", "복각"]),
], unspecified=True)
group("leica:lens:summaron:35", "Summaron 35mm", "즈마론 35", None, "summaron", "35", [
    c("f3.5", "Summaron 35mm f/3.5", "즈마론 35 f/3.5 (고글 없음·표기 없음)", r"3\.5", [r"\beyes?\b|고글"], ["3.5"]),
    c("f3.5-eyes", "Summaron 35mm f/3.5 with eyes (M3)", "즈마론 35 f/3.5 고글", r"3\.5.{0,40}(\beyes?\b|고글)|(\beyes?\b|고글).{0,40}3\.5", [], ["3.5 eye"]),
    c("f2.8", "Summaron 35mm f/2.8", "즈마론 35 f/2.8 (고글 없음·표기 없음)", r"2\.8", [r"\beyes?\b|고글"], ["2.8"]),
    c("f2.8-eyes", "Summaron 35mm f/2.8 with eyes (M3)", "즈마론 35 f/2.8 고글", r"2\.8.{0,40}(\beyes?\b|고글)|(\beyes?\b|고글).{0,40}2\.8", [], ["2.8 eye"]),
])
lens("leica:lens:super-elmar-m:18", "Super-Elmar-M 18mm f/3.8 ASPH", "수퍼엘마 18", "M", "super-elmar", "18")
group("leica:lens:tri-elmar-m:28-35-50", "Tri-Elmar-M 28-35-50mm f/4 (MATE)", "트라이엘마 28-35-50", "M", "tri-elmar", "28-35-50", [
    # 1세대 1998–2000 E55 (11890·11894), 2세대 2000– E49 (11625). 둘 다 ASPH — 예전엔 'ASPH'만 보고 2세대로 보냄 (2026-12-09 바로잡음).
    # 주소(엔티티 ID) e49·e46은 이미 공개된 페이지라 그대로 둠: e49 = 1세대, e46 = 2세대
    c("e49", "Tri-Elmar-M 28-35-50 ASPH 1st (E55)", "트라이엘마 28-35-50 1세대 (E55)", r"E55|\b1st\b|1세대|구형|11890|11894|\(type ?i\)|\bver\.? ?1\b|\bv\.?1\b", [r"E49", r"11625"], ["e55", "1st"]),
    c("e46", "Tri-Elmar-M 28-35-50 ASPH 2nd (E49)", "트라이엘마 28-35-50 2세대 (E49)", r"E49|\b2nd\b|2세대|신형|11625|\(type ?ii\)|\bver\.? ?2\b|\bv\.?2\b", [r"E55", r"11890|11894"], ["e49", "2nd"]),
], parent_aliases=["mate", "메이트"])
group("leica:lens:super-angulon:21", "Super-Angulon 21mm", "슈퍼앵귤론 21", "M", "super-angulon", "21", [
    c("f4", "Super-Angulon 21mm f/4", "슈퍼앵귤론 21 f/4", r"(?<![\d.])4\b|f/?4\b", [r"3\.4"], ["f4"]),
    c("f3.4", "Super-Angulon-M 21mm f/3.4", "슈퍼앵귤론 21 f/3.4", r"3\.4", [], ["3.4"]),
], must_not=[r"\bR\b|-R\b"])
lens("leica:lens:elmar:24:asph", "Elmar-M 24mm f/3.8 ASPH", "엘마 24", "M", "elmar", "24")
group("leica:lens:elmar:50:f3.5", "Elmar 50mm f/3.5", "엘마 50 f/3.5", None, "elmar", "50", [
    c("nickel", "Elmar 50mm f/3.5 Nickel", "엘마 50 니켈", r"nickel|니켈", [], ["nickel", "니켈"]),
    c("red-scale", "Elmar 50mm f/3.5 Red Scale", "엘마 50 레드스케일", r"red|레드", [], ["red scale"]),
    c("m-mount", "Elmar 50mm f/3.5 (M mount)", "엘마 50 f/3.5 M", r"\bM ?50|elmar-?m|\bM\b ?마운트", [], ["m"]),
], extra_must=[r"3\.5"], must_not=[r"2\.8", r"\b65\b"])
# Elmar 50 f/2.8: 1957년 옛 모델(스크류·M, 라이츠)과 1994년 Elmar-M이 한 모델에 섞여 시세가 흐려짐 (영국 딜러 화면에서 발견, 2026-10-27)
# 장씨카메라 'sn.1~2xxx'는 제조번호 1~2백만대(1957~70년대), 'sn.3~4xxx'는 3~4백만대(1994~).
# 'MP + 50mmF2.8 ELMAR-M sn.2939'처럼 바디 번호일 수 있어 Elmar-M 표기가 있으면 번호는 안 봄
EL28_V1 = (r"screw|스크류|\bLTM\b|\bL ?39\b|\bM39\b|elmar l\b|\bL ?elmar|\bL ?5 ?cm|5 ?cm|leitz|라이츠|\bold\b|old ?型|旧|"
           r"ver\.?\s?i\b(?!i)|\bv\.?1\b|1세대|最短\s?1\s?m|\b1 ?m\b|^(?!.*elmar-m).*sn\.?\s?[12]\d{3}\b|\b19[5-7]\d\b|\bELMO[OM]\b|1[15]112|11512")
EL28_V2 = (r"elmar-m|11831|11823|6 ?bit|最短\s?0\.7|0\.7 ?m|\bE39\b|modern|ver\.?\s?ii\b|\bv\.?2\b|\b(199\d|200\d)\b|"
           r"sn\.?\s?[34]\d{3}\b|black|블랙|ブラック")
group("leica:lens:elmar-m:50:f2.8", "Elmar 50mm f/2.8", "엘마 50 f/2.8", None, "elmar", "50", [
    c("v1", "Elmar 50mm f/2.8 (1957, screw/M)", "엘마 50 f/2.8 옛 모델 (1957)", EL28_V1, [], ["old", "1957", "ltm", "스크류"]),
    c("elmar-m", "Elmar-M 50mm f/2.8 (1994)", "엘마-M 50 f/2.8 (1994)", EL28_V2, [EL28_V1], ["elmar-m", "1994"]),
], extra_must=[r"2\.8"], must_not=[r"elmarit", r"3\.5"])
# 'elmar 50'·'엘마 50'은 Elmar 50 f/3.5 쪽 별칭이라 2.8이 들어간 것만
_EL28 = "leica:lens:elmar-m:50:f2.8"
PARENTS[_EL28] = PARENTS[_EL28][:4] + (["elmar-m 50 2.8", "elmar 50 2.8", "50 elmar 2.8", "엘마 50 2.8"],) + PARENTS[_EL28][5:]
ALIASES[_EL28 + ":unspecified"] = ["elmar 50 2.8 세대 미표기", "엘마 50 2.8 세대 미표기"]
ALIASES[_EL28 + ":v1"] = ["elmar 50 2.8 old", "elmar 50 2.8 ltm", "엘마 50 2.8 옛", "엘마 50 2.8 스크류", "5cm elmar 2.8"]
ALIASES[_EL28 + ":elmar-m"] = ["elmar-m 50 2.8 1994", "엘마-m 50 2.8", "엘마 m 50 2.8"]
lens("leica:lens:elmar:35", "Elmar 35mm f/3.5", "엘마 35", None, "elmar", "35", must_not=[r"\bAPO\b"])
group("leica:lens:elmar:90", "Elmar 90mm f/4", "엘마 90", None, "elmar", "90", [
    c("collapsible", "Elmar 90mm f/4 Collapsible", "엘마 90 침동", r"collaps|침동", [], ["collapsible", "침동"]),
    c("3-element", "Elmar 90mm f/4 3-element (rigid)", "엘마 90 3매", r"3 ?el|3매|triplet|tri-?プレット|トリプレット|3-?elemen|3 ?linser", [], ["3 element"]),
], must_not=[r"macro|tele|elmarit|-C\b|elmar ?c\b"])
lens("leica:lens:elmar:65", "Elmar 65mm f/3.5 (Visoflex)", "엘마 65", None, "elmar", "65")
# 2026-12-11 밤샘: 1930년대 Elmar 13.5cm f/4.5(니켈·M39)와 1960년 Elmar 135mm f/4가 한 모델에 섞여 시세가 어긋남 (Camera Boutique Graz €699 vs 일본 ¥20,800)
group("leica:lens:elmar:135", "Elmar 135mm f/4", "엘마 135", None, "elmar", "135", [
    c("f4.5", "Elmar 13.5cm f/4.5 (1930s, nickel/M39)", "엘마 135 f/4.5 (1930년대 니켈)", r"4[.,]5|13[.,]5 ?cm", [], ["f4.5", "13.5cm", "nickel"]),
], must_not=[r"tele", r"hektor"])
lens("leica:lens:macro-elmar-m:90", "Macro-Elmar-M 90mm f/4", "매크로 엘마 90", "M", "macro-elmar", "90")
lens("leica:lens:apo-telyt-m:135", "APO-Telyt-M 135mm f/3.4", "아포 텔리트 135", "M", "apo-telyt", "135")
lens("leica:lens:tele-elmar-m:135", "Tele-Elmar-M 135mm f/4", "텔레엘마 135", "M", "tele-elmar", "135")


def telyt_long(key, name, ko, mount, focals, must_not, parent_aliases):
    """장망원 텔리트: 초점거리마다 값이 몇 배씩 달라 따로 본다 (예전 키는 묶음으로 남김)"""
    kids = []
    for slug, cname, cko, marker, cnot in focals:
        n = slug.split("-")[0]
        als = [f"telyt {n}", f"{n} telyt", f"텔리트 {n}"] if mount is None else [f"telyt-r {n}", f"telyt r {n}", f"r {n} telyt", f"텔리트 r {n}"]
        _add(f"{key}:{slug}", cname, cko, mount, [FAM["telyt"][0], marker], list(must_not) + list(cnot), als)
        kids.append(f"{key}:{slug}")
    PARENTS[key] = (f"{name} (all)", "Lens", mount, kids, list(parent_aliases), f"{ko} (전체)")


TELYT_400_F5 = r"40 ?cm|\b(f/?|1:) ?5([.,]0)?\b(?![.,]\d)"
telyt_long("leica:lens:telyt:visoflex", "Telyt (Visoflex) 200 · 280 · 400 · 560", "텔리트 (비조플렉스)", None, [
    ("200", "Telyt 200mm f/4 · 20cm f/4.5 (Visoflex)", "텔리트 200 (비조플렉스)", r"\b200(?:\s?mm)?\b|\b20 ?cm\b", []),
    ("280", "Telyt 280mm f/4.8 (Visoflex)", "텔리트 280 (비조플렉스)", r"\b280(?:\s?mm)?\b", []),
    ("400-f5", "Telyt 40cm f/5 (Visoflex, 1937–)", "텔리트 40cm f/5 (비조플렉스)", rf"\b40 ?cm\b|\b400(?:\s?mm)?\b.*({TELYT_400_F5})", [r"6[.,]8"]),
    ("400-f68", "Telyt 400mm f/6.8 (Visoflex)", "텔리트 400 f/6.8 (비조플렉스)", r"\b400(?:\s?mm)?\b", [TELYT_400_F5]),
    ("560", "Telyt 560mm f/5.6 · f/6.8 (Visoflex)", "텔리트 560 (비조플렉스)", r"\b560(?:\s?mm)?\b", []),
], [r"apo|-R\b|\bR\b"], ["telyt visoflex", "visoflex telyt", "텔리트 비조플렉스"])
lens("leica:lens:summitar:50", "Summitar 50mm f/2", "즈미타 50", None, "summitar", "50")
lens("leica:lens:summar:50", "Summar 50mm f/2", "주마 50", None, "summar", "50")
lens("leica:lens:summarex:85", "Summarex 85mm f/1.5", "주마렉스 85", None, "summarex", "85")
lens("leica:lens:xenon:50", "Xenon 50mm f/1.5", "제논 50", None, "xenon", "50")
for focal, ap in (("28", "6.3"), ("50", "2.5"), ("73", "1.9"), ("125", "2.5"), ("135", "4.5")):
    lens(f"leica:lens:hektor:{focal}", f"Hektor {focal}mm f/{ap}", f"헥토르 {focal}", None, "hektor", focal)
group("leica:lens:thambar:90", "Thambar 90mm f/2.2", "탐바 90", None, "thambar", "90", [
    c("original", "Thambar 90mm f/2.2 (original, 1935)", "탐바 90 오리지널", r"오리지널|original|1935|\bL\b|LTM", [r"복각|re-?issue|thambar-m"], ["original"]),
    c("reissue", "Thambar-M 90mm f/2.2 (2017 reissue)", "탐바 90 복각", r"복각|re-?issue|thambar-m|신품|2017", [], ["reissue", "복각"]),
])
lens("leica:lens:hologon:15", "Hologon 15mm f/8", "홀로곤 15", "M", "hologon", "15")
lens("leica:lens:summicron-c:40", "Summicron-C 40mm f/2 (CL)", "주미크론 C 40", None, "summicron", "40", must_not=[r"\bSL\b", r"\bR\b"],
     extra_aliases=["summicron c 40", "40 cron", "주미크론 40"])
lens("leica:lens:elmar-c:90", "Elmar-C 90mm f/4 (CL)", "엘마 C 90", None, "elmar-c", "90")

# ───────────── SL ─────────────
lens("leica:lens:vario-elmarit-sl:24-70", "Vario-Elmarit-SL 24-70mm f/2.8 ASPH", "SL 24-70", "SL", "vario-elmarit", "24-70", extra_aliases=["sl 24-70", "24-70 sl"])
lens("leica:lens:apo-vario-elmarit-sl:90-280", "APO-Vario-Elmarit-SL 90-280mm f/2.8-4", "SL 90-280", "SL", "vario-elmarit", "90-280", extra_aliases=["sl 90-280", "90-280"])
lens("leica:lens:super-vario-elmar-sl:16-35", "Super-Vario-Elmar-SL 16-35mm f/3.5-4.5 ASPH", "SL 16-35", "SL", "vario-elmar", "16-35", extra_aliases=["sl 16-35", "16-35 sl"])
lens("leica:lens:super-vario-elmarit-sl:14-24", "Super-Vario-Elmarit-SL 14-24mm f/2.8 ASPH", "SL 14-24", "SL", "vario-elmarit", "14-24", extra_aliases=["sl 14-24"])
lens("leica:lens:vario-elmar-sl:100-400", "Vario-Elmar-SL 100-400mm f/5-6.3", "SL 100-400", "SL", "vario-elmar", "100-400", extra_aliases=["sl 100-400"])
for focal in ("21", "28", "50", "75", "90"):
    lens(f"leica:lens:apo-summicron-sl:{focal}", f"APO-Summicron-SL {focal}mm f/2 ASPH", f"아포 주미크론 SL {focal}", "SL", "summicron", focal, [r"\bAPO\b|apo-"], suffixes=("apo",),
         extra_aliases=[f"apo summicron sl {focal}", f"sl {focal} apo", f"아포 주미크론 sl {focal}"])
lens("leica:lens:summilux-sl:50", "Summilux-SL 50mm f/1.4 ASPH", "주미룩스 SL 50", "SL", "summilux", "50")
for focal in ("28", "35", "50"):
    lens(f"leica:lens:summicron-sl:{focal}", f"Summicron-SL {focal}mm f/2 ASPH (2024)", f"주미크론 SL {focal}", "SL", "summicron", focal, must_not=[r"\bAPO\b|apo-"])
TIGHTEN["leica:lens:apo-summicron-sl:35"] = []
# ───────────── TL ─────────────
lens("leica:lens:summilux-tl:35", "Summilux-TL 35mm f/1.4 ASPH", "주미룩스 TL 35", "TL", "summilux", "35")
lens("leica:lens:summicron-tl:23", "Summicron-TL 23mm f/2 ASPH", "주미크론 TL 23", "TL", "summicron", "23")
lens("leica:lens:elmarit-tl:18", "Elmarit-TL 18mm f/2.8 ASPH", "엘마리트 TL 18", "TL", "elmarit", "18")
lens("leica:lens:apo-macro-elmarit-tl:60", "APO-Macro-Elmarit-TL 60mm f/2.8 ASPH", "TL 60 매크로", "TL", "macro-elmarit", "60")
lens("leica:lens:super-vario-elmar-tl:11-23", "Super-Vario-Elmar-TL 11-23mm f/3.5-4.5 ASPH", "TL 11-23", "TL", "vario-elmar", "11-23", extra_aliases=["tl 11-23"])
lens("leica:lens:vario-elmar-tl:18-56", "Vario-Elmar-TL 18-56mm f/3.5-5.6 ASPH", "TL 18-56", "TL", "vario-elmar", "18-56", extra_aliases=["tl 18-56"])
lens("leica:lens:apo-vario-elmar-tl:55-135", "APO-Vario-Elmar-TL 55-135mm f/3.5-4.5", "TL 55-135", "TL", "vario-elmar", "55-135", extra_aliases=["tl 55-135"])
# ───────────── R ─────────────
lens("leica:lens:summilux-r:35", "Summilux-R 35mm f/1.4", "주미룩스 R 35", "R", "summilux", "35")
# 국내 표기: 1세대 = Type I (1970–1997, E55·초기 E48, 3캠/R캠, 11875·11876·11776·11777), 2세대 = Type II (1998–2009, E60 후드 내장, R 전용, 11344).
# 해외 딜러는 1세대 안의 전기·후기를 'Ver.I·Ver.II', 'Type I v1·v2'로 적음 → 'V2'만 보고 2세대로 보면 안 됨.
# 시리얼: 2세대는 379만대부터(E60 sn.3798·3820·3821), 376만대 이하는 1세대. 그 사이는 세대 미표기.
_SN = r"(?:sn|s/n|no|#)\.?\s?#?"
SXR50_V1 = rf"E55|E48|1세대|\b1st\b|\btype ?(I|1)\b|\bver\.? ?(I|II)\b|\b[23][ -]?cam|\b3rd ?cam|1187[56]|1177[67]|{_SN}(2[,.]?\d{{3}}|3[,.]?[0-6]\d{{2}}|3[,.]?7[0-6]\d)\b"
SXR50_V2 = rf"E60|2세대|\b2nd\b|\btype ?(II|2)\b|11344|{_SN}3[,.]?(79|[89]\d)\d\b"
group("leica:lens:summilux-r:50", "Summilux-R 50mm f/1.4", "주미룩스 R 50", "R", "summilux", "50", [
    c("v1", "Summilux-R 50mm f/1.4 1st (Type I, E55, 1970–1997)", "주미룩스 R 50 1세대 (E55)", SXR50_V1, [SXR50_V2], ["1st", "1세대", "e55", "type 1"]),
    c("v2", "Summilux-R 50mm f/1.4 2nd (Type II, E60, 1998–2009)", "주미룩스 R 50 2세대 (E60)", SXR50_V2, [SXR50_V1], ["2nd", "2세대", "e60", "type 2"]),
])
lens("leica:lens:summicron-r:35", "Summicron-R 35mm f/2", "주미크론 R 35", "R", "summicron", "35")
lens("leica:lens:summicron-r:90", "Summicron-R 90mm f/2", "주미크론 R 90", "R", "summicron", "90", must_not=[r"APO"])
lens("leica:lens:apo-summicron-r:90", "APO-Summicron-R 90mm f/2 ASPH", "아포 주미크론 R 90", "R", "summicron", "90", [r"\bAPO\b|apo-"])
for focal in ("19", "24", "28", "35", "90", "135", "180"):
    lens(f"leica:lens:elmarit-r:{focal}", f"Elmarit-R {focal}mm", f"엘마리트 R {focal}", "R", "elmarit", focal, must_not=[r"apo|macro|vario|fish|tele"])
lens("leica:lens:macro-elmarit-r:60", "Macro-Elmarit-R 60mm f/2.8", "매크로 엘마리트 R 60", "R", "macro-elmarit", "60", must_not=[r"\bapo\b"])
lens("leica:lens:apo-macro-elmarit-r:100", "APO-Macro-Elmarit-R 100mm f/2.8", "아포 매크로 엘마리트 R 100", "R", "apo-macro-elmarit", "100")
lens("leica:lens:elmarit-r:100", "Macro-Elmar-R 100mm f/4 · Elmar-R 100", "매크로 엘마 R 100", "R", "macro-elmar", "100", extra_aliases=["elmar r 100", "elmar-r 100", "엘마 r 100"])
# 벨로즈(Bellows-R·Visoflex)용 렌즈 헤드: 초점 링 없이 벨로즈에 다는 것이라 R 렌즈보다 싸다 (2026-10-26 Fotohandel Delfshaven 매물 3점)
lens("leica:lens:macro-elmar:100:bellows", "Macro-Elmar 100mm f/4 lens head for bellows", "매크로 엘마 100 벨로즈용 헤드", None, "macro-elmar", "100",
     [r"bellows|balgen|벨로즈|lens ?head|objektivkopf"], extra_aliases=["macro elmar 100 bellows", "매크로 엘마 100 벨로즈"])
TIGHTEN["leica:lens:elmarit-r:100"] = TIGHTEN.get("leica:lens:elmarit-r:100", []) + [r"bellows|balgen|벨로즈|lens ?head|objektivkopf"]
lens("leica:lens:apo-summicron-r:180", "APO-Summicron-R 180mm f/2", "아포 주미크론 R 180", "R", "summicron", "180", [r"\bAPO\b|apo-"])
lens("leica:lens:apo-elmarit-r:180", "APO-Elmarit-R 180mm f/2.8", "아포 엘마리트 R 180", "R", "apo-elmarit", "180")
lens("leica:lens:apo-telyt-r:280", "APO-Telyt-R 280mm f/4 · f/2.8", "아포 텔리트 R 280", "R", "apo-telyt", "280")
telyt_long("leica:lens:telyt-r:long", "Telyt-R 250 · 350 · 400 · 560 · 800", "텔리트 R 장망원", "R", [
    (n, f"Telyt-R {n}mm", f"텔리트 R {n}", rf"\b{n}(?:\s?mm)?\b", []) for n in ("250", "350", "400", "560", "800")
], [r"\bapo\b", r"\bMR\b|mirror"], ["telyt-r", "telyt r", "텔리트 r"])
lens("leica:lens:mr-telyt-r:500", "MR-Telyt-R 500mm f/8 (mirror)", "MR 텔리트 R 500 (반사)", "R", "telyt", "500", [r"\bMR\b|mirror|reflex|반사"], extra_aliases=["mr telyt 500", "mr-telyt-r 500"])
_add("leica:lens:pa-curtagon-r:35", "PA-Curtagon-R 35mm f/4 (shift)", "PA 쿠르타곤 R 35 (시프트)", "R", [r"curtagon", f("35")], [],
     ["pa-curtagon-r 35", "pa curtagon 35", "curtagon 35", "쿠르타곤 35"])
for zoom in ("21-35", "28-70", "35-70", "70-210", "75-200", "80-200", "105-280"):
    lens(f"leica:lens:vario-elmar-r:{zoom}", f"Vario-Elmar-R {zoom}mm", f"바리오 엘마 R {zoom}", "R", "vario-elmar", zoom, extra_aliases=[f"r {zoom}", f"{zoom} r"])
for zoom in ("28-90", "35-70"):
    lens(f"leica:lens:vario-elmarit-r:{zoom}", f"Vario-Elmarit-R {zoom}mm", f"바리오 엘마리트 R {zoom}", "R", "vario-elmarit", zoom, must_not=[r"\bapo\b"], extra_aliases=[f"r {zoom} elmarit"])
lens("leica:lens:apo-vario-elmarit-r:70-180", "APO-Vario-Elmarit-R 70-180mm f/2.8", "아포 바리오 엘마리트 R 70-180", "R", "apo-vario-elmarit", "70-180", extra_aliases=["r 70-180"])
lens("leica:lens:super-elmar-r:15", "Super-Elmar-R 15mm f/3.5", "수퍼엘마 R 15", "R", "super-elmar", "15")
lens("leica:lens:elmar-r:180", "Elmar-R 180mm f/4", "엘마 R 180", "R", "elmar", "180", must_not=[r"elmarit|apo|vario|macro|super|telyt"])
lens("leica:lens:super-angulon-r:21", "Super-Angulon-R 21mm", "슈퍼앵귤론 R 21", "R", "super-angulon", "21")
lens("leica:lens:super-angulon-r:28", "PC-Super-Angulon-R 28mm f/2.8", "PC 슈퍼앵귤론 R 28", "R", "super-angulon", "28")
lens("leica:lens:fisheye-elmarit-r:16", "Fisheye-Elmarit-R 16mm f/2.8", "어안 엘마리트 R 16", "R", "fisheye-elmarit", "16")
# ───────────── S (중형) ─────────────
for key, name, fam, focal in (("summarit-s:35", "Summarit-S 35mm f/2.5", "summarit", "35"), ("summarit-s:70", "Summarit-S 70mm f/2.5", "summarit", "70"),
                              ("elmarit-s:30", "Elmarit-S 30mm f/2.8", "elmarit", "30"), ("elmarit-s:45", "Elmarit-S 45mm f/2.8", "elmarit", "45"),
                              ("summicron-s:100", "Summicron-S 100mm f/2", "summicron", "100"), ("apo-macro-summarit-s:120", "APO-Macro-Summarit-S 120mm f/2.5", "apo-macro-summarit", "120"),
                              ("apo-elmar-s:180", "APO-Elmar-S 180mm f/3.5", "apo-elmar", "180"), ("super-elmar-s:24", "Super-Elmar-S 24mm f/3.5", "super-elmar", "24"),
                              ("vario-elmar-s:30-90", "Vario-Elmar-S 30-90mm f/3.5-5.6", "vario-elmar", "30-90"),
                              ("ts-apo-elmar-s:120", "TS-APO-Elmar-S 120mm f/5.6 ASPH", "apo-elmar", "120")):
    lens(f"leica:lens:{key}", name, None, "S", fam, focal)

# 35/1.4 '복각'은 스틸림 복각 하나뿐 (제목에 스틸림이 없어도)
OVERRIDE_MUST["leica:lens:summilux-m:35:steel-rim-reissue"] = [FAM["summilux"][0], f("35"), SR_REISSUE]
TIGHTEN["leica:lens:summilux-m:35:steel-rim-reissue"] = [r"ASPH|FLE"]
# Noctilux 0.95 광복 70주년 (한국 기념판)
_add("leica:lens:noctilux-m:50:f0.95-korea-70", "Noctilux-M 50mm f/0.95 70th Independence Anniversary (Korea)", "녹티룩스 0.95 광복 70주년", "M",
     [r"nocti", r"0\.95", r"independence|광복"], [], ["noctilux 0.95 광복 70주년", "녹티룩스 0.95 광복"])
EXTEND_PARENTS.setdefault("leica:lens:noctilux-m:50", []).append("leica:lens:noctilux-m:50:f0.95-korea-70")
TIGHTEN["leica:lens:noctilux-m:50:f0.95"] = [r"independence|광복"]

# ───────────── M: Noctilux 50 f/1.0 (세대 부모) ─────────────
# 국내 표기: 1세대 = f/1.2 오리지널(1966), 2세대 = f/1.0 E58(1976–), 3세대 = f/1.0 E60 분리 후드(1982–), 4세대 = f/1.0 E60 후드 내장(1993–2008, 말기 6bit).
# 시리얼(sn.xxxx = 앞 네 자리): E58은 ~2,92만대까지, 후드 내장은 ~3,60만대부터 → 경계 구간(300만~370만)은 세대 미표기로 둔다.
NX10 = "leica:lens:noctilux-m:50:f1.0"
NX10_BASE = [r"nocti", r"((?<![\d.])1\.0\b|/1\b(?!\.\d)|f/?1\b(?!\.[1-9])|E60|E58)"]
NX10_NOT = [r"0\.95", r"1\.2", r"1\.25", r"\b75\b", f("35")]
SN = r"(?:sn|s/n|no|#)\.?\s?#?"
NX10_GEN = {
    "v2-e58": ("Noctilux 50mm f/1.0 E58 (2nd gen, 1976)", "녹티룩스 50 f/1.0 2세대 (E58)",
               rf"E58|2세대|\b(1st|v\.?1|version ?1|ver\.? ?I|type ?I)\b|{SN}2[,.]?\d{{3}}\b", ["e58", "2세대", "2nd gen", "v1", "1st"]),
    "v3-e60": ("Noctilux-M 50mm f/1.0 E60 separate hood (3rd gen, 1982)", "녹티룩스 50 f/1.0 3세대 (E60 분리 후드)",
               r"3세대|\b(E60 ?(II|III)|ver\.? ?(II|III)|type ?(II|III)|v\.?[23])\b", ["3세대", "3rd gen", "e60 3세대", "e60 분리 후드"]),
    "v4-builtin-hood": ("Noctilux-M 50mm f/1.0 E60 built-in hood (4th gen, 1993–2008)", "녹티룩스 50 f/1.0 4세대 (후드 내장)",
                        rf"4세대|6 ?[bp]it|\b(v\.?4|ver\.? ?IV|type ?IV)\b|{SN}3[,.]?[7-9]\d{{2}}\b", ["4세대", "4th gen", "6bit", "후드 내장", "built in hood", "e60 4세대", "e60 후드 내장"]),
}
_nx_kids = []
for slug, (name, ko, marker, sfx) in NX10_GEN.items():
    others = [m for s2, (_, _, m, _) in NX10_GEN.items() if s2 != slug]
    key = f"{NX10}:{slug}"
    als = [f"{n} {s}" for n in ("noctilux 1.0", "nocti 1.0", "녹티룩스 1.0", "녹티 1.0") for s in sfx]
    _add(key, name, ko, "M", NX10_BASE + [marker], NX10_NOT + others, als)
    _nx_kids.append(key)
_add(f"{NX10}:unspecified", "Noctilux-M 50mm f/1.0 (generation not stated)", "녹티룩스 50 f/1.0 (세대 미표기)", "M",
     NX10_BASE, NX10_NOT + [m for (_, _, m, _) in NX10_GEN.values()], ["noctilux 1.0 세대 미표기", "녹티룩스 1.0 세대 미표기"])
PARENTS[NX10] = ("Noctilux-M 50mm f/1.0 (all)", "Lens", "M", _nx_kids + [f"{NX10}:unspecified"],
                 ["noctilux-m 50 1.0", "noctilux 1.0", "nocti 1.0", "nocti e60", "noctilux e60", "녹티 e60", "noctilux 50 1.0", "녹티룩스 1.0", "녹티 1.0", "녹티룩스 50 1.0"],
                 "녹티룩스 50 f/1.0 (전체)")

# ───────────── 자식 순서: 세대순 → 미표기 → 에디션 (검색창 후보가 이 순서로 뜸) ─────────────
CHILD_ORDER = {
    SL35: ["v1-steel-rim", "v1-steel-rim-goggles", "v2", "aa", "asph-1994", "asph-fle", "asph-fle2", "asph-unspecified", "pre-asph-unspecified",
           "steel-rim-reissue", "titan", "classic", "leitz-wetzlar", "10-jahre", "korea-70", "safari"],
    SC35: ["v1-8element", "v1-eyes", "v2", "v3", "v4", "asph", "leica:lens:apo-summicron-m:35", "unspecified", "millennium", "ara-guler", "your-mark", "titan"],
    "leica:lens:summilux-m:50": ["v1", "v2", "v3", "v4", "asph", "unspecified", "classic", "titan", "millennium", "asph-lhsa", "asph-kravitz", "korea-70"],
}


# ───────────── 2026-10-04 기타무라 매물에서 찾은 빠진 모델 ─────────────
lens("leica:lens:elmar:105", "Elmar 105mm f/6.3 'Mountain Elmar' (1932)", "엘마 105 (마운틴 엘마)", None, "elmar", "105",
     extra_aliases=["mountain elmar", "마운틴 엘마", "elmar 105 6.3"])
lens("leica:lens:summicron-l:90", "Summicron 90mm f/2 (screw mount, 1957)", "주미크론 90 스크류(L)", None, "summicron", "90",
     [r"\bL\b|-L\b|LTM|L39|M39|screw|스크류"], [r"\bAPO\b|apo-", r"-R\b|\bR ?90", r"\bSL\b"], suffixes=("l", "ltm"))
TIGHTEN["leica:lens:summicron-m:90"] = TIGHTEN.get("leica:lens:summicron-m:90", []) + [r"\bL\b(?!\s?\d{2,3}mm)|LTM|L39|M39|screw|스크류"]
_add("leica:lens:summicron:50:ltm-limited", "Summicron 50mm f/2 screw mount (L) Limited", "주미크론 50 스크류(L) 한정판", None,  # 확인 필요
     [FAM["summicron"][0], f("50"), r"\bL\b|-L\b|LTM|L39|screw|스크류", r"limited|限定|한정"], [r"collaps|침동"], ["summicron 50 l limited", "주미크론 50 l 한정"])
EXTEND_PARENTS.setdefault("leica:lens:summicron:50", []).append("leica:lens:summicron:50:ltm-limited")
# 주미크론 35 1세대 스크루 마운트(L39) 8매, 11008 (1958–1963, overgaard.dk 2026-12-11 확인)
lens("leica:lens:summicron-l:35", "Summicron 35mm f/2 1st (8 elements) screw mount (L)", "주미크론 35 8매 스크류(L)", None, "summicron", "35",
     [r"\bL\b|-L\b|LTM|L39|M39|screw|스크류|11008"], [r"ASPH", r"\bAPO\b|apo-", r"-R\b", r"\bSL\b"], suffixes=("l", "ltm"),
     extra_aliases=["summicron 35 l39", "summicron 35 8 element ltm", "주미크론 35 8매 l39"])
for _k in ("v1-8element", "v1-eyes", "v2", "v3", "v4", "unspecified"):
    TIGHTEN[f"{SC35}:{_k}"] = TIGHTEN.get(f"{SC35}:{_k}", []) + [r"-L\b|LTM|L39|M39|screw|스크류|11008"]
lens("leica:lens:summicron:35:ltm-asph", "Summicron 35mm f/2 ASPH screw mount (L)", "주미크론 35 ASPH 스크류(L)", None, "summicron", "35",
     [r"ASPH", r"LTM|L39|M39|screw|스크류|11608"], [r"collaps|침동"], suffixes=(),
     extra_aliases=["summicron 35 asph l", "summicron 35 asph ltm", "주미크론 35 asph 스크류", "주미크론 35 l39"])
lens("leica:lens:vario-elmarit-sl:28-70", "Vario-Elmarit-SL 28-70mm f/2.8 ASPH", "SL 28-70", "SL", "vario-elmarit", "28-70",
     extra_aliases=["sl 28-70", "28-70 sl"])
lens("leica:lens:vario-elmarit-sl:70-200", "Vario-Elmarit-SL 70-200mm f/2.8 ASPH", "SL 70-200", "SL", "vario-elmarit", "70-200",
     extra_aliases=["sl 70-200", "70-200 sl"])


# ───────────── 2026-10-04 시세가 다른 버전 (블랙 페인트·사파리·LHSA·기념판) ─────────────
BP_L = r"bl(?:ac|ca)k ?paint|블랙 ?페인트|블페|ブラックペイント"
SAFARI = r"safari|사파리|サファリ"
LHSA = r"LHSA"
KOREA_60 = r"광복 ?60|60th jubilee|60th.{0,20}independence"
REPAINT_L = r"re-?paint|리페인트|재도색"
LUX, CRON = FAM["summilux"][0], FAM["summicron"][0]

# Summilux 50: ASPH 사파리(11736) · ASPH 블랙페인트 · 구형 블랙페인트
SL50 = "leica:lens:summilux-m:50"
for slug, name, ko, must, nots, als in [
    ("asph-safari", "Summilux-M 50mm f/1.4 ASPH Safari", "주미룩스 50 ASPH 사파리", [SAFARI], [], ["safari", "사파리"]),
    ("asph-black-paint", "Summilux-M 50mm f/1.4 ASPH Black Paint", "주미룩스 50 ASPH 블랙페인트", [r"ASPH", BP_L], [LHSA, r"kravitz|lenny", REPAINT_L], ["asph black paint", "asph 블랙페인트"]),
    ("black-paint", "Summilux 50mm f/1.4 Black Paint original (pre-ASPH, 1960s)", "주미룩스 50 블랙페인트 (구형)", [BP_L], [r"ASPH", r"classic|클래식", r"millenn?ium|밀레니엄", r"titan|티탄", REPAINT_L], ["black paint", "블랙페인트"]),
]:
    key = f"{SL50}:{slug}"
    _add(key, name, ko, "M", [LUX, f("50")] + must, [r"\bSL\b", r"\bTL\b"] + nots, aliases("summilux", "50", als, "M"))
    EXTEND_PARENTS.setdefault(SL50, []).append(key)
# 2021 복각판(11713): 1960년대 원판 블랙페인트와 값이 완전히 달라 따로 (JSON에만 있던 것을 코드로 옮김, 2026-11-23)
REISSUE_50 = r"11713|re-?issue|re-?edition|2021|glossy|グロッシー|グロツシー|복각"
TIGHTEN[f"{SL50}:black-paint"] = [REISSUE_50]
_add(f"{SL50}:black-paint-reissue", "Summilux 50mm f/1.4 Black Paint reissue (11713, 2021)", "주미룩스 50 블랙 페인트 복각 (11713, 2021)", "M",
     [LUX, f("50"), BP_L, REISSUE_50 + r"|신품|brand new|\bnew\b"], [r"\bSL\b", r"\bTL\b", r"ASPH", r"classic|클래식", r"millenn?ium|밀레니엄", r"titan|티탄", REPAINT_L],
     aliases("summilux", "50", ["black paint", "블랙페인트"], "M") + ["summilux 50 black paint reissue", "11713", "주미룩스 50 블페 복각"])
EXTEND_PARENTS.setdefault(SL50, []).append(f"{SL50}:black-paint-reissue")
for k in ("asph", "unspecified", "v1", "v2", "v3", "v4", "classic"):
    TIGHTEN[f"{SL50}:{k}"] = TIGHTEN.get(f"{SL50}:{k}", []) + [SAFARI] + ([BP_L] if k != "classic" else [])

# Summilux 35: 사파리 (FLE, 2015)
_add(f"{SL35}:safari", "Summilux-M 35mm f/1.4 ASPH Safari", "주미룩스 35 사파리", "M", [LUX, f("35"), SAFARI], [], aliases("summilux", "35", ["safari", "사파리"], "M"))
EXTEND_PARENTS.setdefault(SL35, []).append(f"{SL35}:safari")
for k in ("asph-fle", "asph-fle2", "asph-unspecified", "pre-asph-unspecified", "steel-rim-reissue"):
    TIGHTEN[f"{SL35}:{k}"] = TIGHTEN.get(f"{SL35}:{k}", []) + [SAFARI]
TIGHTEN[f"{SL35}:asph-unspecified"] += [r"11874|11883", r"\btype ?ii\b"]
TIGHTEN[f"{SL35}:pre-asph-unspecified"] += [r"\btype ?(ii|iii|iv)\b", GEN2, r"11301"]  # '1st·V1'만 쓴 것은 여기 (가격 쌍으로 스틸림을 가림)
for k in ("v1", "v2", "v3", "v4"):  # Summilux 50 구형 세대에 'ASPH (Type I)' 같은 신형 표기가 걸리지 않게
    TIGHTEN[f"{SL50}:{k}"] = TIGHTEN.get(f"{SL50}:{k}", []) + [r"ASPH"]
for k in ("v2",):  # 구형 세대에 'ASPH (Type II)' 같은 신형 표기가 걸리지 않게
    TIGHTEN[f"{SL35}:{k}"] = TIGHTEN.get(f"{SL35}:{k}", []) + [r"ASPH"]

# Summicron 35: ASPH 블랙페인트 · ASPH LHSA · ASPH 광복 60주년 · 구형 블랙페인트
for slug, name, ko, must, nots, als in [
    ("asph-black-paint", "Summicron-M 35mm f/2 ASPH Black Paint", "주미크론 35 ASPH 블랙페인트", [r"ASPH", BP_L], [LHSA, r"millenn?ium|밀레니엄", r"your ?mark", r"ara ?g[uü]ler", r"titan|티탄", KOREA_60, REPAINT_L], ["asph black paint", "asph 블랙페인트"]),
    ("asph-50-jahre", "Summicron-M 35mm f/2 ASPH 50th Anniversary", "주미크론 35 ASPH 50주년", [r"ASPH", r"50th anniv|50 ?jahre|50주년"], [], ["asph 50 jahre", "asph 50주년"]),  # 확인 필요
    ("asph-lhsa", "Summicron-M 35mm f/2 ASPH LHSA (1968–2003)", "주미크론 35 ASPH LHSA", [LHSA], [], ["lhsa"]),
    ("asph-korea-60", "Summicron-M 35mm f/2 ASPH 60th Independence Anniversary (Korea, 2005)", "주미크론 35 ASPH 광복 60주년", [KOREA_60], [], ["광복 60주년"]),  # 확인 필요
    ("black-paint", "Summicron 35mm f/2 Black Paint (pre-ASPH)", "주미크론 35 블랙페인트 (구형)", [BP_L], [r"ASPH", r"millenn?ium|밀레니엄", r"your ?mark", REPAINT_L], ["black paint", "블랙페인트"]),
]:
    key = f"{SC35}:{slug}"
    _add(key, name, ko, "M", [CRON, f("35")] + must, [r"\bAPO\b"] + nots, aliases("summicron", "35", als, "M"))
    EXTEND_PARENTS.setdefault(SC35, []).append(key)
TIGHTEN[f"{SC35}:asph"] = TIGHTEN.get(f"{SC35}:asph", []) + [BP_L, LHSA, KOREA_60, r"jubilee", r"50th anniv|50 ?jahre|50주년"]
TIGHTEN[f"{SC35}:unspecified"] = TIGHTEN.get(f"{SC35}:unspecified", []) + [BP_L, r"\btype ?i{1,3}v?\b"]
TIGHTEN[f"{SC35}:unspecified"] += [r"king ?of ?bokeh|bokeh ?king|\bKOB\b"]  # 4세대 별명
TIGHTEN[f"{SC35}:v1-eyes"] = TIGHTEN.get(f"{SC35}:v1-eyes", []) + [BP_L]

# Summicron 50: 사파리 · 블랙페인트(현행·MP 클래식) · 리짓 블랙페인트, APO 50 LHSA
for slug, name, ko, must, nots, als in [
    ("safari", "Summicron-M 50mm f/2 Safari", "주미크론 50 사파리", [SAFARI], [], ["safari", "사파리"]),
    ("black-paint", "Summicron-M 50mm f/2 Black Paint (MP Classic etc.)", "주미크론 50 블랙페인트", [BP_L], [r"rigid|리짓|리지드|\bDR\b|dual|collaps|침동", REPAINT_L], ["black paint", "블랙페인트", "mp classic"]),
    ("rigid-black-paint", "Summicron 50mm f/2 Rigid Black Paint", "주미크론 50 리짓 블랙페인트", [r"rigid|리짓|리지드", BP_L], [REPAINT_L], ["rigid black paint", "리짓 블랙페인트"]),
]:
    key = f"{SC50}:{slug}"
    _add(key, name, ko, "M", [CRON, f("50")] + must, [r"\bAPO\b", r"\bSL\b|-SL\b", r"-R\b|\bR ?50"] + nots, aliases("summicron", "50", als, None))
    EXTEND_PARENTS.setdefault(SC50, []).append(key)
TIGHTEN["leica:lens:summicron-m:50:current"] = TIGHTEN.get("leica:lens:summicron-m:50:current", []) + [SAFARI, BP_L, r"50주년|50th anniv"]
for k in ("leica:lens:summicron:50:rigid", "leica:lens:summicron:50:rigid-early", "leica:lens:summicron:50:rigid-late"):
    TIGHTEN[k] = TIGHTEN.get(k, []) + [BP_L]
_add("leica:lens:apo-summicron-m:50:lhsa", "APO-Summicron-M 50mm f/2 ASPH LHSA Edition", "아포 주미크론 50 LHSA", "M",
     [r"APO", CRON, f("50"), LHSA], [r"\bSL\b"], ["apo summicron 50 lhsa", "아포 주미크론 50 lhsa"])
EXTEND_PARENTS.setdefault(SC50, []).append("leica:lens:apo-summicron-m:50:lhsa")
TIGHTEN["leica:lens:apo-summicron-m:50"] = TIGHTEN.get("leica:lens:apo-summicron-m:50", []) + [LHSA]
# APO-Summicron-M 50 한정 마감: 블랙크롬·레드·티탄 (기본형의 2~7배, 2026-11-01 사장님 확인 요청) → 기념·한정판 칸
APO50 = "leica:lens:apo-summicron-m:50"
for slug, name, ko, marker, als in [
    ("black-chrome", "APO-Summicron-M 50mm f/2 ASPH Black Chrome Edition", "아포 주미크론 50 블랙크롬", r"black[- ]?chrome|블랙 ?크롬|ブラッククローム", ["black chrome", "블랙크롬"]),
    ("red", "APO-Summicron-M 50mm f/2 ASPH Red (anodized)", "아포 주미크론 50 레드", r"\bred\b|레드|レッド|赤", ["red", "레드"]),
    ("titan", "APO-Summicron-M 50mm f/2 ASPH Titan", "아포 주미크론 50 티탄", r"titan|티탄|チタン", ["titan", "티탄"]),
]:
    key = f"{APO50}:{slug}"
    _add(key, name, ko, "M", [r"APO", CRON, f("50"), marker], [r"\bSL\b", LHSA], [f"apo summicron 50 {a}" for a in als] + [f"아포 주미크론 50 {a}" for a in als])
    MODELS[key]["edition"] = True
    EXTEND_PARENTS.setdefault(SC50, []).append(key)
    TIGHTEN[APO50] = TIGHTEN.get(APO50, []) + [marker]

# Summilux-M 50 ASPH 마감·세대 (2026-11-02 사장님: '실버·크롬·크롬 피니시가 다 다른 것 같다') — 판매 중 중간값:
# 블랙 아노다이즈 442만 · 실버 크롬(11892, 황동) 498만 · 블랙 크롬 한정판(11688) 581만 · ASPH II(2023~ 근접, 11728·11729) 600만대
LUX50A = "leica:lens:summilux-m:50:asph"
LUX50A_II = r"ASPH\.? ?II\b|ASPH\.? ?2\b|\(type ii\)|close ?focus|근접|\b1172[89]\b"
LUX50A_BC = r"black[- ]?chrome|블랙 ?크롬|ブラッククローム|\b11688\b"
LUX50A_SC = r"silver ?chrome|silber ?verchromt|verchromt|\bchrome\b|크롬|クローム|\b11892\b|\bsilver\b|실버|シルバ|silbern"
for slug, name, ko, marker, nots, als, edition in [
    ("black-chrome", "Summilux-M 50mm f/1.4 ASPH Black Chrome", "주미룩스 50 ASPH 블랙크롬", LUX50A_BC, [LUX50A_II], ["black chrome", "블랙크롬"], True),
    ("asph-ii", "Summilux-M 50mm f/1.4 ASPH II (2023, close focus)", "주미룩스 50 ASPH II (2023 근접)", LUX50A_II, [], ["asph ii", "close focus", "근접"], False),
    ("silver-chrome", "Summilux-M 50mm f/1.4 ASPH Silver Chrome (11892)", "주미룩스 50 ASPH 실버 크롬", LUX50A_SC, [LUX50A_BC, LUX50A_II], ["silver chrome", "실버 크롬", "chrome"], False),
]:
    key = f"{LUX50A}:{slug}"
    _add(key, name, ko, "M", [FAM["summilux"][0], f("50"), r"ASPH|aspherical|\b5th\b|5세대", marker],  # 한국 매장 '5th' = ASPH
         nots + [r"LHSA", r"kravitz|lenny", r"titan|티탄|チタン", r"independence|광복", r"\bSL\b|-SL\b", r"\bTL\b|-TL\b", r"-R\b", BP_L],
         [f"summilux 50 asph {a}" for a in als] + [f"주미룩스 50 asph {a}" for a in als] + [f"50 룩스 {a}" for a in als])
    if edition:
        MODELS[key]["edition"] = True
    EXTEND_PARENTS.setdefault("leica:lens:summilux-m:50", []).append(key)
    TIGHTEN[LUX50A] = TIGHTEN.get(LUX50A, []) + [marker]  # 기본 ASPH = 블랙 아노다이즈 1세대

# Summicron 28 ASPH 사파리, Summicron 90 블랙페인트
_add("leica:lens:summicron-m:28:safari", "Summicron-M 28mm f/2 ASPH Safari", "주미크론 28 사파리", "M", [CRON, f("28"), SAFARI], [r"\bAPO\b"],
     ["summicron 28 safari", "주미크론 28 사파리", "28 cron safari"])

# ───────────── M: Summicron 28 ASPH (세대 부모, 사파리 포함) ─────────────
# 1세대 2000–2016 (걸쇠식 후드, 11604 블랙·11661 실버), 2세대 2016–2023 (외관 변경·나사식 금속 후드, 11672),
# 3세대 2023– (최단 0.4m 근접, 접이식 후드 내장, 11618). 국내 매장은 2세대를 'NEW·II·New Type'으로 적음.
# 시리얼: 1세대는 475만대 이하(sn.3900~4698). 2016년 전후 경계는 세대 미표기로 둔다.
SC28 = "leica:lens:summicron-m:28:asph"
SC28_V3 = r"close ?focus|근접|0\.4 ?m\b|11618|3세대|\b(3rd|v\.? ?3|ver\.? ?III)\b|\b202[3-9]\b"
SC28_V2 = r"\b(II|2nd|v\.? ?2|ver\.? ?II|type ?II|new ?type|(?<!brand )new)\b|2세대|신형|11672|\b2016\s?-"
SC28_V1 = rf"\b(1st|v\.? ?1|ver\.? ?I|type ?I)\b|1세대|구형|11604|11661|\b200\d\b|yr\.? ?20(0\d|1[0-5])\b|{_SN}(3[,.]?9\d{{2}}|4[,.]?[0-6]\d{{2}}|4[,.]?7[0-5]\d)\b"
group(SC28, "Summicron-M 28mm f/2 ASPH", "주미크론 28 ASPH", "M", "summicron", "28", [
    c("v1", "Summicron-M 28mm f/2 ASPH 1st (2000–2016, clip-on hood)", "주미크론 28 ASPH 1세대 (구형)", SC28_V1, [SC28_V2, SC28_V3],
      ["1st", "1세대", "구형", "v1", "asph 1st", "asph 구형", "asph v1"]),
    c("v2", "Summicron-M 28mm f/2 ASPH 2nd (2016–2023, screw-on hood)", "주미크론 28 ASPH 2세대 (2016 신형)", SC28_V2, [SC28_V3],
      ["2nd", "2세대", "신형", "new", "ii", "2016", "asph 2nd", "asph new", "asph ii", "asph 신형", "asph 2016"]),
    c("v3", "Summicron-M 28mm f/2 ASPH 3rd Close Focus (2023–, 0.4m)", "주미크론 28 ASPH 3세대 (근접 0.4m)", SC28_V3, [],
      ["3rd", "3세대", "close focus", "근접", "2023", "2024", "asph 3rd", "asph close focus", "asph 근접"]),
], must_not=[r"\bAPO\b", r"\bSL\b", SAFARI],
   parent_aliases=["summicron-m 28 asph", "summicron 28 asph", "28 cron", "주미크론 28", "주미크론 28 asph"],
   existing=["leica:lens:summicron-m:28:safari"])
CHILD_ORDER[SC28] = ["v1", "v2", "v3", "unspecified", "leica:lens:summicron-m:28:safari"]
_add("leica:lens:summicron-m:90:black-paint", "Summicron-M 90mm f/2 Black Paint", "주미크론 90 블랙페인트", "M", [CRON, f("90"), BP_L], [r"\bAPO\b", REPAINT_L],
     ["summicron 90 black paint", "주미크론 90 블랙페인트"])
TIGHTEN["leica:lens:summicron-m:90"] = TIGHTEN.get("leica:lens:summicron-m:90", []) + [BP_L]

# APO-Summicron 90: 블랙페인트 · 사파리
for slug, name, ko, marker, als in [
    ("black-paint", "APO-Summicron-M 90mm f/2 ASPH Black Paint", "아포 주미크론 90 블랙페인트", BP_L, ["apo summicron 90 black paint", "아포 주미크론 90 블랙페인트"]),
    ("safari", "APO-Summicron-M 90mm f/2 ASPH Safari", "아포 주미크론 90 사파리", SAFARI, ["apo summicron 90 safari", "아포 주미크론 90 사파리"]),
    # 2026-10-14 Camera West 'Leica 90mm f2 Asph Titanium' (M6 티탄 짝 렌즈)
    ("titan", "APO-Summicron-M 90mm f/2 ASPH Titanium", "아포 주미크론 90 티탄", r"titan|티탄|チタン", ["apo summicron 90 titanium", "아포 주미크론 90 티탄"]),
]:
    _add(f"leica:lens:apo-summicron-m:90:{slug}", name, ko, "M", [r"\bAPO\b|apo-", CRON, f("90"), marker], [REPAINT_L], als)
TIGHTEN["leica:lens:apo-summicron-m:90"] = TIGHTEN.get("leica:lens:apo-summicron-m:90", []) + [BP_L, SAFARI, r"titan|티탄|チタン"]


# ── 2026-11-02 섞임 점검 2차: 군용·트로펜·한정판 ──
MIL_LENS = r"bundeseigentum|eigentum|\bheer\b|luftwaffe|kriegsmarine|\bmilitary\b|militaire|milit[äa]r|\bolive\b|군용|軍"
for base, slug, name, ko, marker, als in [
    ("leica:lens:hektor:135", "military", "Hektor 135mm f/4.5 Military (Bundeseigentum · olive)", "헥토르 135 군용", MIL_LENS, ["hektor 135 military", "헥토르 135 군용"]),
    ("leica:lens:summar:50", "tropen", "Summar 50mm f/2 'Tropen' (tropical)", "주마 50 트로펜", r"tropen|tropical|트로펜", ["summar tropen", "주마 트로펜"]),
]:
    key = f"{base}:{slug}"
    _add(key, name, ko, MODELS[base]["mount"], [m for m in MODELS[base]["title_must"] if m != MOUNT_EVIDENCE.get(MODELS[base]["mount"])] + [marker],
         MODELS[base]["title_must_not"], als)
    MODELS[key]["edition"] = True
    TIGHTEN[base] = TIGHTEN.get(base, []) + [marker]
_add("leica:lens:summicron:50:compur", "Compur-Summicron 5cm f/2", "콤푸어 주미크론 50", None, [FAM["summicron"][0], f("50"), r"compur"], [], ["compur summicron", "콤푸어 주미크론"])
MODELS["leica:lens:summicron:50:compur"]["edition"] = True
# Summicron-M 35 ASPH 블랙크롬(11689), Noctilux f/1 'The last 100'
SC35_BC = r"black[- ]?chrome|블랙 ?크롬|ブラッククローム|\b11689\b"
_add(f"{SC35}:asph-black-chrome", "Summicron-M 35mm f/2 ASPH Black Chrome", "주미크론 35 ASPH 블랙크롬", "M", [FAM["summicron"][0], f("35"), r"ASPH", SC35_BC],
     [r"\bAPO\b", BP_L], ["summicron 35 asph black chrome", "주미크론 35 asph 블랙크롬"])
MODELS[f"{SC35}:asph-black-chrome"]["edition"] = True
EXTEND_PARENTS.setdefault(SC35, []).append(f"{SC35}:asph-black-chrome")
TIGHTEN[f"{SC35}:asph"] = TIGHTEN.get(f"{SC35}:asph", []) + [SC35_BC]
_add(f"{NX10}:last-100", "Noctilux-M 50mm f/1.0 'The last 100'", "녹티룩스 50 f/1.0 마지막 100개", "M", [r"nocti", f("50"), r"last ?100|letzten ?100"], [], ["noctilux last 100"])
MODELS[f"{NX10}:last-100"]["edition"] = True
EXTEND_PARENTS.setdefault(NX10, []).append(f"{NX10}:last-100")
for _k in [k for k in MODELS if k.startswith(NX10 + ":") and not k.endswith("last-100")]:
    TIGHTEN[_k] = TIGHTEN.get(_k, []) + [r"last ?100|letzten ?100"]


# ── JSON에만 있던 보정을 코드로 옮김 (2026-11-23, 분류 설계: 원본은 코드 하나) ──
_m = MODELS["leica:lens:elmar:105"]  # 'with/w/ ... hood' 예외에 'inc.'도
_m["title_must_not"] = [x.replace(r"(with|w/)", r"(with|w/|inc\.)") if "hood" in x else x for x in _m["title_must_not"]]
MODELS["leica:lens:elmar:50:f3.5:unspecified"]["title_must_not"].append(r"[ac]型|sucherkamera|\bcamera\b|\bI ?[ac]\b|\bIII ?b")  # 바디 이름이 붙은 매물
_m = MODELS["leica:lens:elmar:90:unspecified"]  # 3매(triplet) 단서를 3-element 갈래와 같은 것으로 따로 뺌
_m["title_must_not"] = [y for x in _m["title_must_not"] for y in (
    (r"3 ?el|3매", r"triplet|tri-?プレット|トリプレット|3-?elemen|3 ?linser") if x.startswith("3 ?el|3매|triplet") else (x,))]


# ───────────── M: Summicron 35 ASPH 1·2세대 (2026-12-11 사장님 요청) ─────────────
# 1세대 1997–2016: 11879 블랙·11882 실버, 플라스틱 걸쇠식 후드. 2세대 2016–: 11673 블랙·11674 실버(포르투갈 11708·11709),
# 같은 광학에 조리개 날 11장·코팅 개선·나사식 금속 후드. 라이카 공식 중고 몰은 'ASPH V1'·'ASPH V2'로 적음.
# 시리얼: 라이카 공식 중고 몰 매물 주소(번호SH-시리얼)로 보면 1세대 11879가 2014년에도 422만대(4225390), 2세대 11673이
# 2016년 461만대(4617757)부터 있음. 2015 M-P 사파리 세트 렌즈가 493만대라 번호가 연도 순서대로만 붙지는 않음
# → 420만 미만만 1세대로 보고, 2세대는 시리얼로 정하지 않음 (주미크론 28의 475만 경계는 여기 안 맞음).
# 'new'만 적힌 것은 새 상품 상태일 수 있어 세대로 보지 않음 ('new type'·'신형'만 2세대)
SC35A = f"{SC35}:asph"
SC35A_V2 = (r"\b(II|2nd|v\.? ?2|ver\.? ?II|type ?II|new ?(type|version))\b|2세대|第2世代|신형|1167[34]|1170[89]|\b20(1[6-9]|2\d)\b"
            r"|11 ?blades?|(metal|screw[- ]?(on|in)) ?hood|금속 ?후드")
SC35A_V1 = (r"\b(1st|v\.? ?1|ver\.? ?I|type ?I)\b|1세대|第1世代|구형|11879|11882|\b(199[6-9]|200\d|201[0-5])\b"
            r"|(plastic|clip[- ]?on) ?hood|플라스틱 ?후드"
            rf"|{_SN}(3[,.]?[7-9]\d{{2}}|4[,.]?[01]\d{{2}})(?:[,.]?\d{{3}})?\b")
_SC35A_NOT = TIGHTEN.pop(SC35A)
OVERRIDE_MUST.pop(SC35A)
group(SC35A, "Summicron-M 35mm f/2 ASPH", "주미크론 35 ASPH", "M", "summicron", "35", [
    c("v1", "Summicron-M 35mm f/2 ASPH 1st (1997–2016, clip-on hood)", "주미크론 35 ASPH 1세대 (구형)", SC35A_V1, [SC35A_V2],
      ["1st", "1세대", "구형", "v1", "asph 1st", "asph 구형", "asph v1"]),
    c("v2", "Summicron-M 35mm f/2 ASPH 2nd (2016–, metal hood)", "주미크론 35 ASPH 2세대 (2016 신형)", SC35A_V2, [SC35A_V1],
      ["2nd", "2세대", "신형", "ii", "2016", "asph 2nd", "asph ii", "asph v2", "asph 신형", "asph 2016"]),
], extra_must=[r"ASPH|5세대|현행"], must_not=[r"\bAPO\b"] + _SC35A_NOT,
   parent_aliases=["summicron-m 35 asph", "summicron 35 asph", "35 cron asph", "주미크론 35 asph", "35 크론 asph"])
CHILD_ORDER[SC35A] = ["v1", "v2", "unspecified"]

# Noctilux-M 50 f/1.2 ASPH 2021 복각: 일반 블랙 아노다이즈(11686, 중고 약 600~900만 원)와 글로시 블랙페인트(11731, 약 1,000~1,300만 원)는 값이 달라 따로 (2026-12-22)
NX12 = "leica:lens:noctilux-m:50:f1.2-asph"
NX12_GLOSSY = r"11731|glossy|グロッシー|グロツシー|글로시|black ?paint|블랙 ?페인트|ブラックペイント|黒ペイント"
_add(f"{NX12}:glossy-black-paint", "Noctilux-M 50mm f/1.2 ASPH Glossy Black Paint (11731, 2021)", "녹티룩스 50 f/1.2 ASPH 글로시 블랙페인트 (11731)", "M",
     [r"nocti", r"1\.2\b", NX12_GLOSSY], [r"오리지널|original|double ?aspherical|\bAA\b|re-?paint|repainted|리페인트", r"\b75\b", f("35"), r"/35\b|11635"],
     ["noctilux 1.2 glossy black paint", "noctilux 1.2 11731", "11731", "녹티룩스 1.2 글로시", "녹티룩스 1.2 블랙페인트", "녹티 1.2 블페"])
EXTEND_PARENTS.setdefault("leica:lens:noctilux-m:50", []).append(f"{NX12}:glossy-black-paint")
TIGHTEN[NX12] = TIGHTEN.get(NX12, []) + [NX12_GLOSSY]
