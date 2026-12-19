"""라이카 바디 엔티티 (계열 · 기본형 · 기념판/콜라보).

fam()으로 한 계열을 정의한다.
  - 기념판·콜라보·파생형(variants)이 있으면: 부모(계열 전체) + 자식(기본형 + 각 변형)
  - 없으면: 단일 엔티티
기본형은 변형의 구분 단어가 있는 매물은 받지 않는다 (예: M7 기본형 ← "M7 Titan" 제외).
오리지널 블랙페인트 같은 공장 변형은 엔티티, 비공식 리페인트는 제외한다.
"확인 필요" 주석이 붙은 항목은 공식 자료로 연도·이름을 다시 확인해야 한다.
"""
from __future__ import annotations

MODELS: dict[str, dict] = {}
PARENTS: dict[str, tuple] = {}
ALIASES: dict[str, list[str]] = {}
NAME_KO: dict[str, str] = {}

REPAINT = r"re-?paint|리페인트|재도색|custom|커스텀"
# 군납·특수 모델: 같은 모델이라도 값이 몇 배라 따로 본다
MILITARY = r"luftwaffe|\bheer\b|wehrmacht|kriegsmarine|eigentum|\bW\.?\s?H\.?(?=\s|$)|\bFl\.?\s?\d{5}|military|militaire|milit[äa]r|군용|군납|III ?c-?\s?K\b|III ?c\b.*(?:grey|gray|グレー|그레이)"
SWEDISH = r"swed|sweden|three ?crowns?|tre ?kronor|스웨덴|military|군용|군납"
OLIVE_MILITARY = r"olive|military|\barmy\b|bundeswehr|올리브|군용|군납"
BLACK_PAINT = (r"bl(?:ac|ca)k ?paint|black ?lacquer(?:ed)?|schwarz ?lackiert|블랙 ?페인트|블페|ブラックペイント", [REPAINT])


def _short(name: str) -> str:
    return name.replace("Leica ", "").strip()


def _auto_aliases(short: str, extra=()) -> list[str]:
    s = short.lower()
    base = {s, f"leica {s}", f"라이카 {s}"}
    compact = s.replace(" ", "").replace("-", "")
    if compact != s:
        base.add(compact)
    return sorted(base | {a.lower() for a in extra})


def fam(key, name, ko, mount, must, must_not=(), aliases=(), variants=(), standard_name=None):
    """variants: (slug, 이름, 한국어 이름, [추가로 꼭 있어야 할 말], [추가 제외], [별칭])"""
    short = _short(name)
    if not variants:
        MODELS[key] = {"model_key": key, "display_name": name, "category": "Body", "mount": mount,
                       "title_must": list(must), "title_must_not": list(must_not)}
        ALIASES[key] = _auto_aliases(short, aliases)
        if ko:
            NAME_KO[key] = ko
        return
    children = []
    variant_markers = [v[3][0] for v in variants]
    std = f"{key}:standard"
    MODELS[std] = {"model_key": std, "display_name": standard_name or f"{name} (standard)", "category": "Body", "mount": mount,
                   "title_must": list(must), "title_must_not": list(must_not) + variant_markers}
    ALIASES[std] = [f"{short.lower()} standard", f"{short.lower()} 기본"]
    NAME_KO[std] = f"{ko or name} 기본형"
    children.append(std)
    for slug, vname, vko, vmust, vnot, valiases in variants:
        vk = f"{key}:{slug}"
        MODELS[vk] = {"model_key": vk, "display_name": vname, "category": "Body", "mount": mount,
                      "title_must": list(must) + list(vmust), "title_must_not": list(must_not) + list(vnot)}
        ALIASES[vk] = _auto_aliases(_short(vname), valiases)
        if vko:
            NAME_KO[vk] = vko
        children.append(vk)
    PARENTS[key] = (f"{name} (all)", "Body", mount, children, _auto_aliases(short, aliases), f"{ko or name} (전체)")


def v(slug, name, ko, marker, aliases=(), extra_not=()):
    return (slug, name, ko, [marker], list(extra_not), list(aliases))


BP = lambda base: v("black-paint", f"{base} Black Paint", f"{base} 블랙페인트", BLACK_PAINT[0], [f"{base.lower()} black paint", f"{base.lower()} 블랙페인트"], BLACK_PAINT[1])  # noqa: E731

# ── M 필름 바디 ──
# M4에 M3 파인더를 단 매물, 보바 펫 개조품은 M3 바디가 아님 (2026-11-19)
M3_NOT_M3_BODY = r"\bM ?4\b.{0,40}\bM ?3\b|boba ?fett"
fam("leica:body:m3", "Leica M3", "라이카 M3", "M", [r"\bM ?3\b"], [r"M3 ?J", r"MP ?3", M3_NOT_M3_BODY], ["엠3"], [
    v("double-stroke", "Leica M3 Double Stroke", "M3 더블스트로크", r"double ?stroke|더블 ?스트로크|\bDS\b", ["m3 ds", "m3 더블"]),
    v("single-stroke", "Leica M3 Single Stroke", "M3 싱글스트로크", r"single ?stroke|싱글 ?스트로크|\bSS\b", ["m3 ss", "m3 싱글", "m3 싱글스트로크", "m3 싱글 스트로크", "싱글스트로크"]),
    v("black-paint", "Leica M3 Black Paint", "M3 블랙페인트", BLACK_PAINT[0] + r"|^(?!.*(?:re-?paint|리페인트|재도색|custom|커스텀)).*(?:\bblack\b(?!\s*(?:chrome|leather|case|grip))|ブラック(?!クローム)|블랙(?!\s*크롬))",
      ["m3 black paint", "m3 블랙페인트"], BLACK_PAINT[1] + [r"black ?chrome|블랙 ?크롬"]),  # M3는 블랙 크롬이 없어 '블랙' = 블랙페인트 (2026-11-02)
    v("olive", "Leica M3 Olive", "M3 올리브", r"olive|올리브|オリーブ", ["m3 olive"], [REPAINT]),
    # 첫 생산분(1954년 첫 1,000대)과 그 밖의 초기형은 값 차이가 커서 나눔 (2026-11-02)
    v("first-batch", "Leica M3 First Batch (700001–701000)", "M3 첫 생산분 (700001~701000)", r"\b700\d{3}\b|\b701000\b|first ?batch|첫 ?생산", ["m3 first batch", "m3 700001", "m3 첫 생산분"], [REPAINT]),
    v("early", "Leica M3 Early (stepped · very early)", "M3 초기형 (단차)", r"段付き|段付|very early|初期", ["m3 early", "m3 단차"], [REPAINT, r"\b700\d{3}\b|\b701000\b|first ?batch|첫 ?생산"]),
])
fam("leica:body:m3j", "Leica M3J", "라이카 M3J", "M", [r"M3 ?J\b"])
fam("leica:body:m2", "Leica M2", "라이카 M2", "M", [r"\bM ?2\b"], [r"M2-?R", r"\bM ?24\d", r"M ?2 ?\d{2}"], ["엠2"], [
    BP("M2"),
    v("button-rewind", "Leica M2 Button Rewind", "M2 버튼 리와인드", r"button|버튼", ["m2 button rewind"]),
    v("military", "Leica M2 Military (Olive · Grey)", "M2 군용 (올리브·그레이)", OLIVE_MILITARY, ["m2 military", "m2 olive", "m2 군용"], [REPAINT]),
])
fam("leica:body:m2-r", "Leica M2-R", "라이카 M2-R", "M", [r"M2-?R\b"])
fam("leica:body:m1", "Leica M1", "라이카 M1", "M", [r"\bM1\b(?![\d.:])"], [r"M1[0-9]"], [], [
    v("military", "Leica M1 Military (Olive Green)", "M1 군용 (올리브 그린)", OLIVE_MILITARY, ["m1 military", "m1 olive", "m1 군용"], [REPAINT]),
])
fam("leica:body:md", "Leica MD · MDa · MD-2", "라이카 MD", "M", [r"\bMD(a|-?2)?\b"], [r"M-D", r"\bpost", r"\bNASA\b"], ["mda", "md-2", "md2"])
fam("leica:body:md-post", "Leica Post MD · MDa (24×27, Post Office)", "라이카 포스트 MD", "M", [r"\bMDa?\b|postkamera", r"\bpost|24 ?x ?27"], [], ["post md", "post mda", "postkamera", "포스트 md"])
fam("leica:body:nasa", "Leica NASA (MDa · Leicaflex SL MOT for space use)", "라이카 NASA", None, [r"\bNASA\b"], [], ["nasa", "leica nasa", "나사"])
fam("leica:body:ke-7a", "Leica KE-7A (US Army M4)", "라이카 KE-7A (미군 M4)", "M", [r"KE-? ?7A?\b"], [], ["ke7a", "ke-7a", "ke 7a", "leica ke-7a"])
fam("leica:body:m4", "Leica M4", "라이카 M4", "M", [r"\bM ?4\b(?!-)"], [r"KE-? ?7A?\b"], ["엠4"], [
    BP("M4"),
    v("50-jahre", "Leica M4 50 Jahre (Black Chrome)", "M4 50주년", r"50 ?jahre|50 ?years|50th|anniversary|50 ?周年|50 ?주년", ["m4 50 jahre", "m4 50th anniversary"]),  # M4 블랙은 원래 블랙 크롬이라 'black chrome'은 50주년 근거가 아님 (2026-11-02)
    v("olive", "Leica M4 Olive", "M4 올리브", r"olive|올리브", [], [REPAINT]),
])
fam("leica:body:m4-2", "Leica M4-2", "라이카 M4-2", "M", [r"\bM ?4-2\b"], [], ["m42"], [
    v("gold", "Leica M4-2 Gold (Oskar Barnack 100 Jahre)", "M4-2 골드", r"gold|골드", ["m4-2 gold"]),  # 확인 필요
])
fam("leica:body:m4-mot", "Leica M4-MOT (M4-M)", "라이카 M4-MOT", "M", [r"\bM ?4-?MOT\b|\bM ?4-M\b"], [], ["m4-m", "m4 mot", "m4mot"], [])
fam("leica:body:m4-p", "Leica M4-P", "라이카 M4-P", "M", [r"\bM ?4-?P\b"], [], ["m4p"], [
    v("70-jahre", "Leica M4-P 70 Jahre (1913–1983)", "M4-P 70주년", r"70 ?jahre|1913|70th|70 ?years|anniversary|70주년|70周年|70年", ["m4-p 70 jahre"]),
    v("everest", "Leica M4-P Everest '82", "M4-P 에베레스트", r"everest|에베레스트", ["m4-p everest"]),
])
fam("leica:body:m5", "Leica M5", "라이카 M5", "M", [r"\bM ?5\b"], [], ["엠5"], [
    v("50-jahre", "Leica M5 50 Jahre", "M5 50주년", r"50 ?jahre|50 ?주년|50th anniv|50 ?周年", ["m5 50 jahre", "m5 50주년"]),
])
fam("leica:body:cl-film", "Leica CL (1973, film)", "라이카 CL (필름)", "M",
    [r"\bCL\b", r"(leitz|minolta|50 ?jahre|summicron-?c|rokkor|40\s?mm|film|필름|1973)"], [r"\bTL\b|\bSL\b", r"50 ?jahre|50주년"], ["leitz cl", "minolta cl", "cl film", "cl 필름"])
fam("leica:body:cl-film-50-jahre", "Leica CL 50 Jahre (1975)", "라이카 CL 50주년", "M", [r"\bCL\b", r"50 ?jahre|50주년"], [r"\bTL\b|\bSL\b"], ["cl 50 jahre", "cl 50주년"])
# M6: 클래식·TTL·리이슈 + 기념·한정판 (모두 M6 부모의 자식)
# 2026-10-30 기념판 목록 정리: Wikipedia 'Leica M6' 특별판 표 + adaminsights.com 'History of the Leica M6 Models and Special Editions'
# (공식 목록이 아니라 수량은 출처마다 조금씩 다름. 한 대뿐인 유니크 바디·단면 모형은 넣지 않음)
TTL = r"(?<!non )(?<!non-)(?<!non)TTL"
PLATINUM = r"platin|プラチナ|플래티넘|플라티늄|150 ?(jahre|years|주년|周年)"
M6 = r"\bM ?6\b"
# (slug, 이름, 한국어 이름, 꼭 있어야 할 말(마지막이 그 판의 표시), 별칭)
M6_EDITIONS = [
    # ── 클래식 (1984–1998) ──
    ("gold-logo", "Leica M6 G (Gold Logo, 1987)", "M6 골드 로고 (1987)", [M6, r"gold ?logo|골드 ?로고|M6 ?G\b"], ["m6 gold logo", "m6g"]),
    ("platinum", "Leica M6 Platinum (150 Jahre Photographie, 1989)", "M6 플래티넘 (150주년)", [M6, PLATINUM], ["m6 platinum", "m6 플라티늄", "m6 150 jahre"]),
    ("siber-hegner", "Leica M6 Siber Hegner 125 Jahre (1990)", "M6 시버헤그너 125주년", [M6, r"siber|hegner|125 ?(th|jahre|周年|주년)"],
     ["m6 siber hegner", "m6 125th", "m6 시버헤그너"]),
    ("columbus", "Leica M6 Colombo '92 (1492–1992)", "M6 콜롬보 92", [M6, r"colomb|columb|콜럼버스|콜롬보|コロンブス"],
     ["m6 columbus", "m6 colombo", "m6 콜럼버스", "m6 콜롬보"]),
    ("brunei", "Leica M6 Sultan of Brunei (Gold · Platinum)", "M6 브루나이 술탄", [M6, r"brunei|브루나이|sultan|술탄"], ["m6 brunei", "m6 sultan"]),
    ("titan", "Leica M6 Titan", "M6 티탄", [M6, r"titan|티탄|チタン|チタニウム"], ["m6 titan", "m6 티탄"]),
    ("lhsa", "Leica M6 LHSA", "M6 LHSA", [M6, r"LHSA"], ["m6 lhsa"]),
    ("royal-foto", "Leica M6 Royal-Foto Austria (1968–1993)", "M6 로열 포토 오스트리아", [M6, r"royal.?(foto|photo)\b(?!graphic)|austria|오스트리아"],
     ["m6 royal foto", "m6 royal photo austria"]),
    ("m6j", "Leica M6J (40 Jahre Leica M, 1994)", "M6J", [r"M6 ?J\b"], ["m6j", "m6 j"]),
    ("royal", "Leica M6 Royal Photographic Society Centenary (1994)", "M6 영국왕립사진협회 100주년", [M6, r"royal|로얄|로열|\bRPS\b"],
     ["m6 royal", "m6 rps", "m6 royal centenary"]),
    ("photo-ganz", "Leica M6 Photo Ganz Zürich", "M6 포토 간츠 취리히", [M6, r"photo ?ganz|z(ü|ue|u)rich|취리히"], ["m6 photo ganz", "m6 zurich"]),
    ("traveller", "Leica M6 Traveller Set (1994)", "M6 트래블러 세트", [M6, r"travell?er|트래블러"], ["m6 traveller", "m6 traveler"]),
    ("historica", "Leica M6 Historica (1975–1995)", "M6 히스토리카", [M6, r"historica|히스토리카"], ["m6 historica"]),
    ("gold-dragon", "Leica M6 Gold Dragon (1995)", "M6 골드 드래곤", [M6, r"dragon|드래곤|ドラゴン|龍"], ["m6 gold dragon", "m6 dragon", "m6 드래곤"]),
    ("royal-wedding", "Leica M6 Danish Royal Wedding (1995)", "M6 덴마크 왕실 결혼", [M6, r"wedding|웨딩|결혼|danish|denmark|d(ä|ae)nemark|덴마크"],
     ["m6 royal wedding", "m6 danish royal wedding"]),
    ("thailand", "Leica M6 Thai Jubilee (King Bhumibol 50 Years, 1996)", "M6 태국 국왕 즉위 50주년", [M6, r"thai|태국|bhumibol|타이 ?국왕|タイ(国|王国)|タイ国王"],
     ["m6 thai", "m6 thailand", "m6 king of thailand", "m6 태국"]),
    ("schmidt", "Leica M6 Schmidt Centenary", "M6 슈미트 100주년", [M6, r"schmidt|슈미트"], ["m6 schmidt"]),
    ("bruckner", "Leica M6 Anton Bruckner (1824–1896)", "M6 안톤 브루크너", [M6, r"bruckner|브루크너"], ["m6 bruckner", "m6 anton bruckner"]),
    ("partners", "Leica M6 Partners", "M6 파트너스", [M6, r"partners|파트너스"], ["m6 partners"]),
    ("benelux", "Leica M6 Demo Benelux '96", "M6 베네룩스 데모", [M6, r"benelux|베네룩스"], ["m6 benelux"]),
    ("polyphoto", "Leica M6 Polyphoto Demo", "M6 폴리포토 데모", [M6, r"polyphoto|폴리포토"], ["m6 polyphoto"]),
    ("ein-stueck", "Leica M6 'Ein Stück Leica'", "M6 아인 슈튁 라이카", [M6, r"ein ?st(ü|ue|u)ck|アインシュ[トテ]ック|アイン ?シュトゥ?ック"], ["m6 ein stuck leica", "m6 ein stück leica"]),
    ("canada", "Leica M6 Canada", "M6 캐나다", [M6, r"canada|캐나다"], ["m6 canada", "canada"]),
    ("rooster", "Leica M6 Year of the Rooster", "M6 닭띠", [M6, r"rooster|닭|酉"], ["m6 rooster", "m6 year of the rooster"]),
    # ── TTL (1998–2002) ──
    ("jaguar", "Leica M6 TTL Jaguar XK 50 (1948–1998)", "M6 재규어 XK50", [M6, r"jaguar|재규어"], ["m6 jaguar", "m6 재규어"]),
    ("ttl-millennium", "Leica M6 TTL Millennium (Black Paint, 2000)", "M6 TTL 밀레니엄", [M6, r"millenn?ium|밀레니엄|ミレニアム"],
     ["m6 ttl millennium", "m6 millennium", "m6 밀레니엄"]),
    ("ttl-dragon", "Leica M6 TTL Dragon 2000 (Black Paint, China)", "M6 TTL 드래곤 2000", [M6, TTL, r"dragon|드래곤|ドラゴン|龍"], ["m6 ttl dragon", "m6 dragon 2000"]),
    ("ttl-green", "Leica M6 TTL Safari Green", "M6 TTL 사파리 그린", [M6, r"safari|사파리|サファリ|green ?paint|그린 ?페인트|グリーン"],
     ["m6 ttl safari", "m6 safari green", "m6 그린페인트", "m6 사파리"]),
    ("ttl-nsh", "Leica M6 TTL NSH (Black Paint, Japan)", "M6 TTL NSH", [M6, r"\bNSH\b"], ["m6 nsh", "m6 ttl nsh"]),
    ("ttl-kanto", "Leica M6 TTL Kanto Camera", "M6 TTL 관동 카메라", [M6, r"kanto|関東|관동"], ["m6 kanto"]),
    ("ttl-test-the-best", "Leica M6 TTL 'Test the Best' (Swiss demo)", "M6 TTL 테스트 더 베스트", [M6, r"test ?the ?best"], ["m6 test the best"]),
    ("ttl-ics", "Leica M6 ICS (Black Paint)", "M6 ICS", [M6, r"\bICS\b"], ["m6 ics"]),
    ("ttl-oresund", "Leica M6 TTL Øresundsbron (2000)", "M6 TTL 외레순 다리", [M6, r"[øo0]resund|외레순"], ["m6 oresund", "m6 øresund", "m6 외레순"]),
    # 일본 시장 한정 0.58 (사장님 2026-11-22): 일반 일본 내수 M6 TTL과 구분. '0.58'만 쓴 매물은 진짜 한정판인지 제목으로 알 수 없어 넣지 않음
    ("ttl-japan-limited", "Leica M6 TTL Japan Limited (0.58)", "M6 TTL 재팬 리미티드 (0.58)", [M6, TTL, r"japan ?limited|ジャパン ?リミテッド|日本限定|재팬 ?리미티드"],
     ["m6 ttl japan limited", "m6 japan limited", "m6 ttl 재팬 리미티드", "m6 재팬 리미티드"]),
    ("ttl-hansa", "Leica M6 TTL Hansa", "M6 TTL 한자", [M6, r"\bhansa\b|한자"], ["m6 hansa"]),
    ("ttl-al-thani", "Leica M6 TTL Sheikh Saud Al-Thani", "M6 TTL 알타니", [M6, r"al.?thani|알타니|sheikh"], ["m6 al thani"]),
    ("ttl-titan", "Leica M6 TTL Titan", "M6 TTL 티탄", [M6, TTL, r"titan|티탄"], ["m6 ttl titan", "m6 ttl 티탄"]),
    ("ttl-black-paint", "Leica M6 TTL Black Paint", "M6 TTL 블랙페인트", [M6, TTL, BLACK_PAINT[0]], ["m6 ttl black paint", "m6 ttl 블랙페인트"]),
    ("last-999", "Leica M6 TTL 'Die letzten 999' (1984–2002)", "M6 마지막 999대 (1984–2002)", [M6, r"1984.?2002|letzte[n]? ?999|(last|final) ?999|마지막 ?999"],
     ["m6 last 999", "m6 1984-2002", "m6 letzten 999"]),
    # 독일 판매점 한정 ('nur 500 Stück' — 매장 설명), 2026-11-12 밤 M6 클래식에 섞여 있던 것
    ("partner-aktion", "Leica M6 Partner-Aktion Deutschland", "M6 파트너 악치온 (독일)", [M6, r"partner.?aktion"], ["m6 partner aktion", "m6 partner-aktion"]),
]
# 기본 생산분이지만 시세가 달라 따로 (기념판 칸이 아니라 기본 모델 칸에)
M6_VARIANTS = [
    ("leitz-wetzlar", "Leica M6 Leitz Wetzlar (early engraving)", "M6 라이츠 베츨라 각인 (초기)", [M6, r"leitz.{0,3}wetzlar|wetzlar|베츨라|ウェッツラー"],
     ["m6 leitz wetzlar", "m6 wetzlar", "m6 베츨라"]),
    ("panda", "Leica M6 Panda (chrome with black controls)", "M6 판다", [M6, r"panda|판다|パンダ"], ["m6 panda", "m6 판다"]),
]
EDITION_MARKS = [e[3][-1] for e in M6_EDITIONS + M6_VARIANTS if e[0] not in ("ttl-black-paint", "ttl-green")]
# 개인 도색(커스텀) 사파리·그린은 한정판이 아니라 원래 바디 그대로
EDITION_MARKS.append(r"^(?!.*(re-?paint|리페인트|재도색|custom|커스텀)).*(safari|사파리|サファリ|green ?paint|그린 ?페인트|グリーン)")
MODELS["leica:body:m6:classic"] = {"model_key": "leica:body:m6:classic", "display_name": "Leica M6 (Classic)", "category": "Body", "mount": "M",
                                   "title_must": [M6], "title_must_not": [TTL, r"re-?issue|리이슈|복각|2022|\b10557\b", r"\bMP\b"] + EDITION_MARKS}
ALIASES["leica:body:m6:classic"] = ["leica m6 classic", "m6 classic", "m6 클래식", "라이카 m6 클래식", "엠6 클래식"]
NAME_KO["leica:body:m6:classic"] = "라이카 M6 클래식"
MODELS["leica:body:m6:ttl"] = {"model_key": "leica:body:m6:ttl", "display_name": "Leica M6 TTL", "category": "Body", "mount": "M",
                               "title_must": [M6, r"TTL"], "title_must_not": [r"non.?ttl", BLACK_PAINT[0]] + EDITION_MARKS}
ALIASES["leica:body:m6:ttl"] = ["leica m6 ttl", "m6 ttl", "m6ttl", "라이카 m6 ttl", "엠6 ttl"]
NAME_KO["leica:body:m6:ttl"] = "라이카 M6 TTL"
MODELS["leica:body:m6:reissue"] = {"model_key": "leica:body:m6:reissue", "display_name": "Leica M6 (2022 Reissue)", "category": "Body", "mount": "M",
                                   "title_must": [M6, r"(re-?issue|리이슈|2022|복각|\b10557\b)"], "title_must_not": [r"TTL"]}  # 10557 = 2022 복각판 주문 번호 (catalog/codes.py)
ALIASES["leica:body:m6:reissue"] = ["leica m6 reissue", "m6 reissue", "m6 2022", "m6 리이슈", "m6 복각", "라이카 m6 리이슈"]
NAME_KO["leica:body:m6:reissue"] = "라이카 M6 리이슈 (2022)"
for slug, name, ko, must, aliases in M6_EDITIONS + M6_VARIANTS:
    key = f"leica:body:m6:{slug}"
    MODELS[key] = {"model_key": key, "display_name": name, "category": "Body", "mount": "M", "title_must": must, "title_must_not": [],
                   "edition": (slug, name, ko, must, aliases) in M6_EDITIONS}
    ALIASES[key] = aliases
    NAME_KO[key] = ko
# 판끼리 겹치는 말 정리 (시세가 다름)
NOT = {
    "titan": [TTL],
    "platinum": [r"brunei|브루나이|sultan", r"thai|태국|bhumibol", r"schmidt|슈미트"],  # 브루나이·태국·슈미트판에도 플래티넘 마감이 있음
    "royal": [r"wedding|웨딩|결혼|danish|denmark|덴마크", r"royal.?(foto|photo)\b(?!graphic)|austria|오스트리아"],
    "gold-dragon": [TTL, r"2000|black ?paint|블랙 ?페인트"],
    "panda": [r"siber|hegner|125 ?(th|jahre|周年|주년)", r"royal|\bRPS\b"],  # 시버헤그너·영국왕립사진협회판도 판다 모양
    "ttl-green": [REPAINT],
    "ttl-nsh": [r"millenn?ium|밀레니엄"],  # 'NSH Millenium'은 밀레니엄으로
    "ttl-millennium": [r"dragon|드래곤"],
    "ttl-black-paint": [REPAINT] + EDITION_MARKS,
    "thailand": [r"thai ?baht"],
}
for slug, extra in NOT.items():
    MODELS[f"leica:body:m6:{slug}"]["title_must_not"] = MODELS[f"leica:body:m6:{slug}"]["title_must_not"] + extra
PARENTS["leica:body:m6"] = ("Leica M6 (all)", "Body", "M",
                            ["leica:body:m6:classic", "leica:body:m6:ttl", "leica:body:m6:reissue"] + [f"leica:body:m6:{e[0]}" for e in M6_VARIANTS + M6_EDITIONS],
                            ["leica m6", "m6", "라이카 m6", "엠6"], "라이카 M6 (전체)")
fam("leica:body:m7", "Leica M7", "라이카 M7", "M", [r"\bM ?7\b"], [], ["엠7"], [
    v("titan", "Leica M7 Titan (M-System 50 Jahre)", "M7 티탄", r"titan|티탄", ["m7 titan"]),
    v("hermes", "Leica M7 Hermès", "M7 에르메스", r"herm[eè]s|에르메스", ["m7 hermes", "m7 에르메스"]),
    v("a-la-carte", "Leica M7 à la carte", "M7 알라카르테", r"[aà] ?la ?carte|알라카르트|알라카르테|アラカルト", ["m7 a la carte", "m7 alacarte"]),
])
fam("leica:body:mp-film", "Leica MP (film)", "라이카 MP", "M", [r"\bMP\b"],
    [r"M-?P\b ?(240|typ)", r"M10-?P", r"M11-?P", r"\bMP ?[36]\b", r"\bQ-?P\b", r"M9-?P", r"\b\d{1,2}([.,]\d)?\s?MP\b", r"d-?lux"], ["mp film", "엠피", "mp", "leica mp", "라이카 mp"], [
    v("hermes", "Leica MP Hermès", "MP 에르메스", r"herm[eè]s|에르메스", ["mp hermes", "mp 에르메스"]),
    v("lhsa", "Leica MP LHSA (Grey Hammertone)", "MP LHSA", r"LHSA|hammertone|해머톤", ["mp lhsa", "mp hammertone"]),
    v("a-la-carte", "Leica MP à la carte", "MP 알라카르테", r"[aà] ?la ?carte|알라카르트|알라카르테|アラカルト", ["mp a la carte"]),
    v("oskar-barnack", "Leica MP Oskar Barnack Edition (1879–2004)", "MP 오스카 바르낙", r"oskar|barnack", ["mp oskar barnack"], [r"0-?series|o-?series"]),
    v("terry-oneill", "Leica MP 'Terry O'Neill' Edition", "MP 테리 오닐 에디션", r"terry|테리 ?오닐", ["mp terry oneill", "mp terry o'neill"]),
    v("korea-70", "Leica MP 70th Independence Anniversary (Korea)", "MP 광복 70주년", r"광복|independence", ["mp 광복 70주년", "mp independence"]),
    # 블랙 페인트는 블랙 크롬보다 비싸게 거래됨 → 별도 모델 (알라카르트·LHSA·기념판은 각자)
    v("black-paint", "Leica MP Black Paint", "MP 블랙페인트", BLACK_PAINT[0], ["mp black paint", "mp 블랙페인트", "mp 블페"],
      [REPAINT, r"[aà] ?la ?carte|알라카르트|알라카르테|アラカルト", r"LHSA|hammertone|해머톤", r"herm[eè]s|에르메스", r"광복|independence", r"50(th| ?jahre)|50주년|anthrac", r"terry"]),
    v("50-jahre", "Leica MP 'Leica M 50 Jahre' (Anthracite, 2004)", "MP 50주년 (안트라사이트)", r"50(th| ?jahre)|50주년|anthrac|안트라", ["mp 50 jahre", "mp anthracite", "mp 50주년"]),  # 확인 필요
], standard_name="Leica MP (film, standard)")
fam("leica:body:mp3", "Leica MP3 (LHSA)", "라이카 MP3", "M", [r"\bMP ?3\b"], [], ["mp3 lhsa"])
fam("leica:body:mp6", "Leica MP6", "라이카 MP6", "M", [r"\bMP ?6\b"], [], [])  # 확인 필요
fam("leica:body:m-a", "Leica M-A (Typ 127)", "라이카 M-A", "M", [r"\bM-?A\b"], [], ["ma typ 127", "m-a typ 127", "엠에이"], [
    v("titan", "Leica M-A 'Titan' Set", "M-A 티탄", r"titan|티탄|チタン", ["m-a titan"]),
    # LHSA 해머톤은 MP(mp-film:lhsa)라 여기서 LHSA는 뺌. M-A 해머톤은 매장 한정판(2016 빈 등)
    v("hammertone", "Leica M-A Hammertone", "M-A 해머톤", r"hammertone|해머톤|ハンマートーン", ["m-a hammertone"]),
    # M 시스템 70주년 250세트 한정(사장님 자료 2026-12-02, 발표는 2024-10 라이카 보도자료 70-years-of-leica-m): 플래티넘 도금 M-A + APO-Summicron-M 50 + Leicavit M + 필름 컨테이너 세트
    v("edition-70", "Leica M Edition 70 (M-A platinum set, 250 sets, 2024)", "M 에디션 70 (M-A 플래티넘 세트, 250세트, 2024)",
      r"edition ?70|에디션 ?70|エディション ?70|platinum|플래티넘|プラチナ", ["m edition 70", "m-a edition 70", "m 에디션 70"]),
])

# ── M 디지털 바디 ──
fam("leica:body:m8", "Leica M8", "라이카 M8", "M", [r"\bM ?8\b"], [r"M ?8\.2"], [], [
    v("white", "Leica M8 White Edition", "M8 화이트", r"white|화이트", ["m8 white"]),
    v("hermes", "Leica M8 Hermès", "M8 에르메스", r"herm[eè]s|에르메스", ["m8 hermes"]),  # 확인 필요
])
fam("leica:body:m8-2", "Leica M8.2", "라이카 M8.2", "M", [r"\bM ?8\.2\b"], [], ["m82"], [
    v("safari", "Leica M8.2 Safari", "M8.2 사파리", r"safari|사파리", ["m8.2 safari"]),
])
fam("leica:body:m9", "Leica M9", "라이카 M9", "M", [r"\bM ?9\b"], [r"M9-?P", r"monochrom"], [], [
    v("titanium", "Leica M9 Titanium", "M9 티타늄", r"titan|티탄|티타늄", ["m9 titanium"]),
    v("neiman-marcus", "Leica M9 Neiman Marcus", "M9 니만 마커스", r"neiman", ["m9 neiman marcus"]),  # 확인 필요
])
fam("leica:body:m9-p", "Leica M9-P", "라이카 M9-P", "M", [r"\bM ?9-?P\b"], [], ["m9p"], [
    v("hermes", "Leica M9-P Hermès", "M9-P 에르메스", r"herm[eè]s|에르메스", ["m9-p hermes"]),
    # 렌즈가 포함된 Foto Rahn 한정판. 단순한 'grey' 색상만으로는 판정하지 않는다.
    # 근거: https://fotohennyhoogeveen.com/leica-m9-p-set-grey-foto-rahn
    v("foto-rahn-grey", "Leica M9-P GREY Foto Rahn", "M9-P 그레이 Foto Rahn 한정판", r"\bfoto\s+rahn\b|포토\s?란|フォト\s?ラーン",
      ["m9-p foto rahn", "m9p foto rahn", "m9-p grey foto rahn", "m9-p 그레이 포토란"], [REPAINT]),
    v("black-paint", "Leica M9-P Black Paint", "M9-P 블랙페인트", BLACK_PAINT[0], ["m9-p black paint", "m9-p 블랙페인트"], [REPAINT]),  # 확인 필요
])
for _edition in ("hermes", "foto-rahn-grey"):
    MODELS[f"leica:body:m9-p:{_edition}"]["edition"] = True
fam("leica:body:m-monochrom-ccd", "Leica M Monochrom (2012, CCD)", "라이카 M 모노크롬 (CCD)", "M",
    [r"(\bM\b|M9)[ -]?monochrom"], [r"M ?1[01]", r"246", r"240", r"M-?P"], ["m monochrom ccd", "m9 monochrom", "mm ccd", "m 모노크롬"], [
    # 2013-12 네덜란드 Transcontinenta·라이카 35대 한정 (Steve Huff·Macfilos 2013). 번호(10776)는 판매점 자료뿐이라 번호표에 안 넣음
    v("ralph-gibson", "Leica M Monochrom Ralph Gibson", "M 모노크롬 랄프 깁슨", r"ralph ?gibson|랄프 ?깁슨", ["m monochrom ralph gibson"]),
])
fam("leica:body:m-e", "Leica M-E (Typ 220)", "라이카 M-E (220)", "M", [r"\bM-?E\b|typ ?220"], [r"M10-?E", r"240"], ["m-e 220", "me typ 220"])
fam("leica:body:m-e240", "Leica M-E (Typ 240)", "라이카 M-E (240)", "M", [r"\bM-?E\b", r"240"], [], ["m-e 240", "me typ 240"])
# Edition 60은 제목에 240이 없는 경우가 많아('Leica M Edition 60', 'M60') 그 말로도 이 집안에 넣음 (2026-12-19)
fam("leica:body:m240", "Leica M (Typ 240)", "라이카 M240", "M", [r"(\bM ?240\b|typ ?240|edition ?60|\bM60\b)"], [r"M-?P", r"monochrom", r"\bM-?E\b"], ["m typ 240", "m240", "엠240"], [
    v("edition-60", "Leica M Edition 60", "M 에디션 60", r"edition ?60|에디션 ?60", ["m edition 60"]),
    v("ara-guler", "Leica M (240) Ara Güler", "M240 아라 귈러", r"ara ?g[uü]ler", ["m240 ara guler"]),
    # 2014 라이카 100주년 기념 한정판(사장님 자료 2026-11-22, 500대·실버/블랙). 'M Edition 100'(M-A + 모노크롬 + 렌즈 세트)과 다른 물건이라 그 말은 제외.
    # 자료에 적힌 제품 번호가 일반 M240 번호와 같아 번호로는 연결하지 않음 (확인 필요)
    v("100-years", "Leica M (Typ 240) 100 Years Anniversary Edition (2014)", "M240 100주년 기념판 (2014)",
      r"100 ?jahre|100 ?years|100주년|100周年|100th ?anniv", ["m240 100 years", "m240 100 jahre", "m240 100주년"], [r"edition ?100", r"M-?A\b", r"monochrom"]),
])
fam("leica:body:m-p240", "Leica M-P (Typ 240)", "라이카 M-P 240", "M", [r"\bM-P\b|\bM-?P ?(240|typ ?240)"], [r"M10|M11|M9", r"monochrom", r"\bMP\b(?! ?(240|typ))"], ["m-p 240", "mp 240", "m-p typ 240"], [
    v("correspondent", "Leica M-P Correspondent (Lenny Kravitz)", "M-P 코레스폰던트", r"correspondent|kravitz|크라비츠", ["m-p correspondent", "lenny kravitz m-p"]),
    v("safari", "Leica M-P Safari", "M-P 사파리", r"safari|사파리", ["m-p safari"]),
    v("korea-70", "Leica M-P 70th Independence Anniversary (Korea)", "M-P 광복 70주년", r"광복|independence|70th anniv|70주년|\b\d{1,2}/70\b", ["m-p 광복 70주년"]),
    v("black-paint", "Leica M-P (Typ 240) Black Paint", "M-P 240 블랙페인트", BLACK_PAINT[0], ["m-p black paint", "m-p 블랙페인트"], [REPAINT]),  # 확인 필요
    # 2016 Rolf Sachs 디자인 (라이카 보도자료 Special-edition-Leica-M-P-grip-by-Rolf-Sachs). Ralph Gibson은 M Monochrom(CCD) 한정판
    v("grip", "Leica M-P Grip (Rolf Sachs)", "M-P 그립 (롤프 작스)", r"\bgrip\b|rolf ?sachs", ["m-p grip", "m-p grip rolf sachs"]),
])
fam("leica:body:m-monochrom-246", "Leica M Monochrom (Typ 246)", "라이카 M 모노크롬 246", "M", [r"typ ?246|\bM ?246\b|monochrom.{0,20}\b246\b|\b246\b.{0,20}monochrom|(M ?240|typ ?240).*monochrom|monochrom.*240"], [], ["m246", "mm 246", "m monochrom 246"], [
    v("drifter", "Leica M Monochrom Drifter (Lenny Kravitz)", "M 모노크롬 드리프터", r"drifter|kravitz", ["monochrom drifter"]),
    v("your-mark", "Leica M Monochrom 'Your Mark'", "M 모노크롬 유어마크", r"your ?mark", ["monochrom your mark"]),  # 확인 필요
])
fam("leica:body:m262", "Leica M (Typ 262)", "라이카 M262", "M", [r"\bM ?262\b|typ ?262"], [r"M-?D"], ["m typ 262", "m262"])
fam("leica:body:m-d262", "Leica M-D (Typ 262)", "라이카 M-D", "M", [r"\bM-D\b"], [r"M10-?D|M11-?D"], ["m-d 262", "md 262"])
fam("leica:body:m10", "Leica M10", "라이카 M10", "M", [r"\bM ?10\b"], [r"M ?10-?(P|R|D|E)\b", r"monochrom"], ["엠10"], [
    v("zagato", "Leica M10 Edition Zagato", "M10 자가토", r"zagato|자가토", ["m10 zagato"]),
])
fam("leica:body:m10-p", "Leica M10-P", "라이카 M10-P", "M", [r"\bM ?10-?P\b"], [], ["m10p"], [
    v("white", "Leica M10-P White", "M10-P 화이트", r"white|화이트", ["m10-p white"]),
    v("asc-100", "Leica M10-P ASC 100", "M10-P ASC 100", r"ASC", ["m10-p asc 100"]),
    v("reporter", "Leica M10-P Reporter", "M10-P 리포터", r"reporter|리포터", ["m10-p reporter"]),
    v("ghost", "Leica M10-P Ghost (Hodinkee)", "M10-P 고스트", r"ghost|hodinkee|고스트", ["m10-p ghost"]),
    v("safari", "Leica M10-P Safari", "M10-P 사파리", r"safari|사파리", ["m10-p safari"]),  # 확인 필요
])
fam("leica:body:m10-d", "Leica M10-D", "라이카 M10-D", "M", [r"\bM ?10-?D\b"], [], ["m10d"])
fam("leica:body:m10-r", "Leica M10-R", "라이카 M10-R", "M", [r"\bM ?10-?R\b"], [], ["m10r"], [
    v("black-paint", "Leica M10-R Black Paint", "M10-R 블랙페인트", BLACK_PAINT[0], ["m10-r black paint"], BLACK_PAINT[1]),
])
fam("leica:body:m10-monochrom", "Leica M10 Monochrom", "라이카 M10 모노크롬", "M", [r"\bM ?10\b", r"monochrom"], [r"M10-?P"], ["m10 mono", "m10 모노크롬", "m10 모노"], [
    v("leitz-wetzlar", "Leica M10 Monochrom 'Leitz Wetzlar'", "M10 모노크롬 라이츠 베츨라", r"leitz ?wetzlar", ["m10 monochrom leitz wetzlar"]),
])
fam("leica:body:m10-e", "Leica M10-E", "라이카 M10-E", "M", [r"\bM ?10-?E\b"], [], [])  # 확인 필요
fam("leica:body:m11", "Leica M11", "라이카 M11", "M", [r"\bM ?11\b"], [r"M11-?(P|D|V)\b", r"monochrom"], ["엠11"], [
    v("black-paint", "Leica M11 Black Paint", "M11 블랙페인트", BLACK_PAINT[0] + r"|glossy", ["m11 black paint", "m11 glossy black"], BLACK_PAINT[1]),  # 확인 필요
])
fam("leica:body:m11-p", "Leica M11-P", "라이카 M11-P", "M", [r"\bM ?11-?P\b"], [], ["m11p"], [
    v("safari", "Leica M11-P Safari", "M11-P 사파리", r"safari|사파리", ["m11-p safari"]),  # 확인 필요
    # 뉴욕 Leica Store Meatpacking 전용 특별 사양(2024), 가죽 대신 케블라(아라미드) 커버. 사장님 2026-11-22 자료 기준이며 생산 수량은 6~12대로 자료마다 달라 이름엔 쓰지 않음
    v("kevlar", "Leica M11-P Kevlar Edition (New York Meatpacking Exclusive, 2024)", "M11-P 케블라 에디션 (뉴욕 미트패킹 전용, 2024)",
      r"kevlar|케블라|ケブラー|aramid|아라미드", ["m11-p kevlar", "m11p kevlar", "m11-p 케블라"]),
    # 2026-11 발표 특별판, 제품 번호 20254 (라이카 공식 페이지 m11-p-hammertone). 황동 윗판·밑판에 회색 해머톤 도장
    v("hammertone", "Leica M11-P Hammertone", "M11-P 해머톤",
      r"hammertone|hammerschlag|해머톤|ハンマートーン|finition martel|\b20254\b", ["m11-p hammertone", "m11p hammertone", "m11-p 해머톤"]),
])
fam("leica:body:m11-monochrom", "Leica M11 Monochrom", "라이카 M11 모노크롬", "M", [r"\bM ?11\b", r"monochrom"], [], ["m11 mono", "m11 모노크롬", "m11 모노"])
fam("leica:body:m11-d", "Leica M11-D", "라이카 M11-D", "M", [r"\bM ?11-?D\b"], [], ["m11d"])
fam("leica:body:m-ev1", "Leica M EV1", "라이카 M EV1", "M", [r"\bEV ?1\b"], [], ["m ev1", "ev1"])

# ── Q ──
fam("leica:body:q", "Leica Q (Typ 116)", "라이카 Q", None, [r"\bQ\b(?!-?P)"], [r"\bQ ?[23]\b"], ["q typ 116", "q116", "큐", "q", "leica q", "라이카 q"], [
    v("snow", "Leica Q Snow (Iouri Podladtchikov)", "Q 스노우", r"snow|스노우", ["q snow"]),
    v("safari", "Leica Q Safari", "Q 사파리", r"safari|사파리", ["q safari"]),
    v("khaki", "Leica Q Khaki", "Q 카키", r"khaki|카키", ["q khaki"]),  # 확인 필요
    v("titanium-gray", "Leica Q 'Titanium Gray'", "Q 티타늄 그레이", r"titan|티탄|티타늄", ["q titanium", "q titan"]),
])
fam("leica:body:q-p", "Leica Q-P", "라이카 Q-P", None, [r"\bQ-?P\b"], [], ["qp"])
fam("leica:body:q2", "Leica Q2", "라이카 Q2", None, [r"\bQ ?2\b"], [r"monochrom"], ["큐2"], [
    v("reporter", "Leica Q2 Reporter", "Q2 리포터", r"reporter|리포터", ["q2 reporter"]),
    v("007", "Leica Q2 '007 Edition'", "Q2 007 에디션", r"\b007\b|james ?bond", ["q2 007", "q2 james bond"]),
    v("disney", "Leica Q2 Disney '100 Years of Wonder'", "Q2 디즈니 100주년", r"disney|디즈니", ["q2 disney"]),
    v("daniel-craig", "Leica Q2 Daniel Craig x Greg Williams", "Q2 대니얼 크레이그 x 그렉 윌리엄스", r"daniel ?craig|greg ?williams|크레이그", ["q2 daniel craig", "q2 greg williams"]),
    v("ghost", "Leica Q2 Ghost (Hodinkee)", "Q2 고스트", r"ghost|hodinkee|고스트", ["q2 ghost"]),
    v("dawn", "Leica Q2 'Dawn' by Seal", "Q2 던 바이 씰", r"dawn|seal", ["q2 dawn", "q2 dawn by seal"]),
])
fam("leica:body:q2-monochrom", "Leica Q2 Monochrom", "라이카 Q2 모노크롬", None, [r"\bQ ?2\b", r"monochrom"], [], ["q2 mono", "q2 모노크롬", "큐2 모노"], [
    v("reporter", "Leica Q2 Monochrom Reporter", "Q2 모노크롬 리포터", r"reporter|리포터", ["q2 monochrom reporter"]),  # 확인 필요
])
fam("leica:body:q3", "Leica Q3", "라이카 Q3", None, [r"\bQ ?3\b"], [r"\b43\b", r"43\s?mm", r"monochrom|모노크롬|モノクローム"], ["큐3"])
fam("leica:body:q3-monochrom", "Leica Q3 Monochrom", "라이카 Q3 모노크롬", None, [r"\bQ ?3\b", r"monochrom|모노크롬|モノクローム"], [r"\b43\b"], ["q3 monochrom", "q3 mono", "q3 모노크롬", "큐3 모노크롬"])
fam("leica:body:q3-43", "Leica Q3 43", "라이카 Q3 43", None, [r"\bQ ?3\b", r"\b43(\s?mm)?\b"], [], ["q3 43", "q343", "큐3 43"])

# ── SL · TL · CL · S ──
# 필름 일안반사 Leicaflex (1964~). 'Leica FLEX SL2'처럼 띄어 쓰는 매장이 있어 디지털 SL 바디 제외어로도 씀 (2026-11-12 사장님: SL2에 Leicaflex SL2 섞임)
LEICAFLEX = r"leica ?(?:flex|フレックス)|ライカフレックス|라이카플렉스"
# 바디 규칙은 제목에서 'Leica'를 떼고 보므로(body_view) 디지털 SL 제외어에는 FLEX 단어만 있어도 뺌
NOT_LEICAFLEX = LEICAFLEX + r"|\bflex\b|フレックス"
fam("leica:body:sl601", "Leica SL (Typ 601)", "라이카 SL (601)", "SL", [r"\bSL\b(?! ?\d)|typ ?601"], [r"\b\d{2,3}(-\d{2,3})?\s?(mm|/)", r"\bSL[ -]?[23]\b", NOT_LEICAFLEX], ["sl typ 601", "sl601", "sl 601"])
fam("leica:body:sl2", "Leica SL2", "라이카 SL2", "SL", [r"\bSL[ -]?2\b"], [r"SL[ -]?2-?S\b", NOT_LEICAFLEX], [])
fam("leica:body:sl2-s", "Leica SL2-S", "라이카 SL2-S", "SL", [r"\bSL[ -]?2-?S\b"], [NOT_LEICAFLEX], ["sl2s"], [
    v("reporter", "Leica SL2-S Reporter", "SL2-S 리포터", r"reporter|리포터", ["sl2-s reporter"]),
])
fam("leica:body:sl3", "Leica SL3", "라이카 SL3", "SL", [r"\bSL[ -]?3\b"], [r"SL[ -]?3-?S\b", NOT_LEICAFLEX], [], [
    v("reporter", "Leica SL3 Reporter", "SL3 리포터", r"reporter|리포터", ["sl3 reporter", "sl3 리포터"]),
])
fam("leica:body:sl3-s", "Leica SL3-S", "라이카 SL3-S", "SL", [r"\bSL[ -]?3-?S\b"], [NOT_LEICAFLEX], ["sl3s"])
fam("leica:body:t701", "Leica T (Typ 701)", "라이카 T", "TL", [r"\bT\b ?\(?typ ?701|\bleica T\b(?! ?L)"], [], ["t typ 701", "t701"])
fam("leica:body:tl", "Leica TL", "라이카 TL", "TL", [r"\bTL\b(?! ?2)"], [r"\b\d{2,3}(-\d{2,3})?\s?(mm|/)", r"\d{2}-\d{2}", r"elmar|summi|vario|apo"], [])
fam("leica:body:tl2", "Leica TL2", "라이카 TL2", "TL", [r"\bTL ?2\b"], [], [])
fam("leica:body:cl-digital", "Leica CL (2017)", "라이카 CL (디지털)", "TL", [r"\bCL\b"],
    [r"(leitz|minolta|50 ?jahre|50주년|summicron-?c|rokkor|40\s?mm|film|필름|1973)", r"\b\d{2,3}(-\d{2,3})?\s?(mm|/)"], ["cl 2017", "cl digital", "cl 디지털"], [
    v("paul-smith", "Leica CL Paul Smith", "CL 폴 스미스", r"paul ?smith|폴 ?스미스", ["cl paul smith"]),
    v("bauhaus", "Leica CL '100 Jahre Bauhaus'", "CL 바우하우스", r"bauhaus|바우하우스", ["cl bauhaus"]),
])
fam("leica:body:s2", "Leica S2", "라이카 S2", "S", [r"\bS ?2(-?P)?\b"], [r"SL"], ["s2-p"])
fam("leica:body:s006", "Leica S (Typ 006) · S-E", "라이카 S (006)", "S", [r"\bS\b ?\(?typ ?006|\bS-?E\b"], [], ["s typ 006", "s-e", "s006"])
fam("leica:body:s007", "Leica S (Typ 007)", "라이카 S (007)", "S", [r"\bS\b ?\(?typ ?007"], [], ["s typ 007", "s007"])
fam("leica:body:s3", "Leica S3", "라이카 S3", "S", [r"\bS ?3\b"], [r"SL"], [])

# ── 컴팩트 ──
fam("leica:body:x1", "Leica X1", "라이카 X1", None, [r"\bX ?1\b"], [], [])
fam("leica:body:x2", "Leica X2", "라이카 X2", None, [r"\bX ?2\b"], [], [], [
    v("paul-smith", "Leica X2 Paul Smith", "X2 폴 스미스", r"paul ?smith|폴 ?스미스", ["x2 paul smith"]),
    v("a-la-carte", "Leica X2 à la carte", "X2 알라카르테", r"[aà] ?la ?carte|알라카르테|アラカルト", ["x2 a la carte"]),
])
fam("leica:body:x-vario", "Leica X Vario (Typ 107)", "라이카 X 바리오", None, [r"\bX ?Vario\b"], [], ["x vario"])
fam("leica:body:x113", "Leica X (Typ 113)", "라이카 X (113)", None, [r"\bX\b ?\(?typ ?113|\bleica X\b(?! ?[12]|-|\s?vario)|\bX ?moncler|x-moncler"], [r"X-?U|X-?E\b"], ["x typ 113", "x113"], [
    v("moncler", "Leica X Moncler", "X 몽클레어", r"moncler|몽클레어", ["x moncler"]),
])
fam("leica:body:x-u", "Leica X-U (Typ 113)", "라이카 X-U", None, [r"\bX-?U\b"], [], ["xu"])
fam("leica:body:x-e", "Leica X-E (Typ 102)", "라이카 X-E", None, [r"\bX-E\b"], [], ["xe"])
DLUX_GENS = []
# 'D-Lux-6'처럼 Lux와 번호 사이에 하이픈이 있는 제목도 그 세대로 (2026-11-22, 세대 미표기로 빠지던 'D-Lux-6 New Centennial Edition 100')
for gen in ("1", "2", "3", "4", "5"):
    fam(f"leica:body:d-lux-{gen}", f"Leica D-Lux {gen}", f"라이카 D-Lux {gen}", None, [rf"D-?Lux[ -]?{gen}\b"], [], [f"dlux{gen}", f"d lux {gen}", f"디룩스 {gen}"])
    DLUX_GENS.append(f"leica:body:d-lux-{gen}")
# D-Lux 6 Edition 100 (2014 라이카 100주년). D-Lux 8의 '100 Years of Leica'(2025)와 다른 에디션
fam("leica:body:d-lux-6", "Leica D-Lux 6", "라이카 D-Lux 6", None, [r"D-?Lux[ -]?6\b"], [], ["dlux6", "d lux 6", "디룩스 6"], [
    v("edition-100", "Leica D-Lux 6 Edition 100 (2014 Centennial)", "D-Lux 6 에디션 100 (2014 100주년)", r"edition ?100|centennial", ["d-lux 6 edition 100", "d-lux 6 centennial"]),
])
DLUX_GENS.append("leica:body:d-lux-6")
fam("leica:body:d-lux-109", "Leica D-Lux (Typ 109)", "라이카 D-Lux 109", None, [r"D-?Lux", r"109"], [], ["d-lux 109", "dlux 109", "d-lux typ 109", "디룩스 109"])
fam("leica:body:d-lux-7", "Leica D-Lux 7", "라이카 D-Lux 7", None, [r"D-?Lux[ -]?7\b"], [], ["dlux7", "디룩스 7"], [
    v("bape", "Leica D-Lux 7 'A Bathing Ape × Stash'", "D-Lux 7 베이프", r"bape|bathing ?ape|stash", ["d-lux 7 bape"]),
    v("vans", "Leica D-Lux 7 Vans × Ray Barbee", "D-Lux 7 반스", r"vans|barbee|반스", ["d-lux 7 vans"]),
    v("007", "Leica D-Lux 7 '007 Edition'", "D-Lux 7 007 에디션", r"\b007\b", ["d-lux 7 007"]),  # 확인 필요
])
fam("leica:body:d-lux-8", "Leica D-Lux 8", "라이카 D-Lux 8", None, [r"D-?Lux[ -]?8\b"], [], ["dlux8", "디룩스 8"], [
    v("100-years", "Leica D-Lux 8 '100 Years of Leica'", "D-Lux 8 100주년", r"100 ?years|100주년|100 ?jahre", ["d-lux 8 100 years"]),
])
fam("leica:body:d-lux-unspecified", "Leica D-Lux (generation not stated)", "라이카 D-Lux (세대 미표기)", None, [r"D-?Lux(?![ -]?\d)"], [r"109", r"typ"], [])
PARENTS["leica:body:d-lux"] = ("Leica D-Lux (all)", "Body", None, DLUX_GENS + ["leica:body:d-lux-109", "leica:body:d-lux-7", "leica:body:d-lux-8", "leica:body:d-lux-unspecified"],
                               ["leica d-lux", "d-lux", "dlux", "라이카 d-lux", "디룩스"], "라이카 D-Lux (전체)")
fam("leica:body:c-lux", "Leica C-Lux (2018)", "라이카 C-Lux", None, [r"C-?Lux\b(?! ?[123]\b)"], [], ["clux", "씨룩스"])
fam("leica:body:c-lux-old", "Leica C-Lux 1 · 2 · 3", "라이카 C-Lux 1·2·3", None, [r"C-?Lux ?[123]\b"], [], ["c-lux 1", "c-lux 2", "c-lux 3"])
# V-Lux는 세대마다 값이 크게 다름 (1~3·20·30: 10~30만 원대, 4: 약 40만, Typ 114: 55~70만, 5: 75~110만 — 2026-11-23 데이터). 세대가 안 적힌 것은 따로
VLUX = [("1", "Leica V-Lux 1", r"v-?lux ?1\b"), ("2", "Leica V-Lux 2", r"v-?lux ?2\b"), ("3", "Leica V-Lux 3", r"v-?lux ?3\b"),
        ("4", "Leica V-Lux 4", r"v-?lux ?4\b"), ("5", "Leica V-Lux 5", r"v-?lux ?5\b"), ("20", "Leica V-Lux 20", r"v-?lux ?20\b"),
        ("30", "Leica V-Lux 30", r"v-?lux ?30\b"), ("typ-114", "Leica V-Lux (Typ 114)", r"v-?lux.{0,12}(?:typ|type) ?114|v-?lux ?114\b")]
for slug, name, pat in VLUX:
    num = "Typ 114" if slug == "typ-114" else slug
    fam(f"leica:body:v-lux-{slug}", name, f"라이카 V-Lux {num}", None, [pat], [],
        [f"v-lux {num.lower()}", f"vlux {num.lower()}", f"브이룩스 {num.lower()}"] + (["v-lux 114"] if slug == "typ-114" else []))
fam("leica:body:v-lux-unspecified", "Leica V-Lux (generation not stated)", "라이카 V-Lux (세대 미표기)", None,
    [r"v-?lux(?! ?(1|2|3|4|5|20|30)\b)"], [r"(?:typ|type) ?114"], [])
PARENTS["leica:body:v-lux"] = ("Leica V-Lux (all)", "Body", None, [f"leica:body:v-lux-{s}" for s, _, _ in VLUX] + ["leica:body:v-lux-unspecified"],
                              ["leica v-lux", "v-lux", "vlux", "라이카 v-lux", "브이룩스"], "라이카 V-Lux (전체)")
DIGILUX = [("1", "Leica Digilux 1", r"digilux ?1\b"), ("2", "Leica Digilux 2", r"digilux ?2\b"), ("3", "Leica Digilux 3", r"digilux ?3\b"),
           ("4-3", "Leica Digilux 4.3", r"digilux ?4\.3"), ("zoom", "Leica Digilux Zoom", r"digilux ?zoom")]
for slug, name, pat in DIGILUX:
    fam(f"leica:body:digilux-{slug}", name, f"라이카 디지룩스 {_short(name).split('Digilux ')[1]}", None, [pat], [],
        [_short(name).lower().replace(".", " "), f"디지룩스 {_short(name).split('Digilux ')[1].lower()}"])
fam("leica:body:digilux-unspecified", "Leica Digilux (1998 original / generation not stated)", "라이카 디지룩스 (1998 · 세대 미표기)", None,
    [r"digilux(?! ?(1|2|3|4\.3|zoom)\b)"], [], [])
PARENTS["leica:body:digilux"] = ("Leica Digilux (all)", "Body", None, [f"leica:body:digilux-{s}" for s, _, _ in DIGILUX] + ["leica:body:digilux-unspecified"],
                                ["leica digilux", "digilux", "라이카 디지룩스", "디지룩스"], "라이카 디지룩스 (전체)")
fam("leica:body:s1", "Leica S1 (scanner camera, 1997 · Pro · Alpha · High Speed)", "라이카 S1 (스캐너 카메라)", None,
    [r"\bS1\b", r"leica|alpha|high ?speed|scan"], [r"panasonic|lumix|\bS1[RHM]\b"], ["leica s1", "s1 pro", "s1 alpha", "s1 high speed"])
# 데이터백(18525) 단품은 카메라가 아님 — '카메라 + 데이터백'(with·+·付)은 그대로 (2026-11-02)
MINILUX_ACC = r"^(?!.*(\bwith\b|\bw/|\+|\bmit\b|付)).*(dat[ae] ?back|datenr|デート|데이터 ?백)|\b18 ?525\b"
fam("leica:body:minilux", "Leica Minilux", "라이카 미니룩스", None, [r"minilux"], [r"zoom|줌", MINILUX_ACC], ["미니룩스"])
fam("leica:body:minilux-zoom", "Leica Minilux Zoom", "라이카 미니룩스 줌", None, [r"minilux", r"zoom|줌"], [MINILUX_ACC], ["minilux zoom", "미니룩스 줌"])
fam("leica:body:cm", "Leica CM", "라이카 CM", None, [r"\bCM\b"], [r"zoom|줌"], [])
fam("leica:body:cm-zoom", "Leica CM Zoom", "라이카 CM 줌", None, [r"\bCM\b", r"zoom|줌"], [], ["cm zoom"])
fam("leica:body:c-series", "Leica C1 · C2 · C3 · C11", "라이카 C1·C2·C3", None, [r"\bC ?(1|2|3|11)\b(?! ?[0-9])"], [r"C-?Lux", r"AF-?C ?1", r"C ?2-? ?zoom"], ["c1", "c2", "c3", "c11"])
fam("leica:body:c2-zoom", "Leica C2-Zoom (1991)", "라이카 C2-Zoom", None, [r"C ?2-? ?zoom"], [], ["c2 zoom", "c2-zoom", "c2zoom"])
fam("leica:body:af-c1", "Leica AF-C1", "라이카 AF-C1", None, [r"AF-? ?C ?1\b"], [], ["af-c1", "afc1", "af c1"])
fam("leica:body:z2x", "Leica Z2X", "라이카 Z2X", None, [r"\bZ2X\b"], [], [])
fam("leica:body:sofort", "Leica Sofort (2016)", "라이카 소포트", None, [r"sofort"], [r"sofort ?2"], ["소포트"])
fam("leica:body:sofort-2", "Leica Sofort 2", "라이카 소포트 2", None, [r"sofort ?2"], [], ["sofort2", "소포트 2"], [
    v("burton", "Leica Sofort 2 Burton Edition", "소포트 2 버튼", r"burton|버튼", ["sofort 2 burton"]),
])

# ── 바르낙 (스크루마운트) ──
BARNACK = [
    ("i", "Leica I (Model A · C)", r"\bI\b ?\(?[AC]\)?(?!\w)|\bLeica I\b(?! ?[cfg]\b)|\bI ?a\b|\bLeica [AC]型"), ("ic", "Leica Ic", r"\bI ?c\b"), ("if", "Leica If", r"\bI ?f\b"), ("ig", "Leica Ig", r"\bI ?g\b"),
    ("ii", "Leica II (Model D)", r"\bII\b ?\(?D?\)?(?! ?[a-f]\b)|\bIID\b"), ("iia", "Leica IIa", r"\bII ?a\b"), ("iic", "Leica IIc", r"\bII ?c\b"), ("iif", "Leica IIf", r"\bII ?f\b"),
    ("iii", "Leica III (Model F)", r"\bIII\b ?\(?F?\)?(?! ?[a-g]\b)"), ("iiia", "Leica IIIa", r"\bIII ?a\b"), ("iiib", "Leica IIIb", r"\bIII ?b\b"), ("iiic", "Leica IIIc", r"\bIII ?c\b"),
    ("iiid", "Leica IIId", r"\bIII ?d\b"), ("iiif", "Leica IIIf", r"\bIII ?f\b|ⅢF"), ("iiig", "Leica IIIg", r"\bIII ?g\b"), ("72", "Leica 72", r"leica ?72\b"),
    ("250", "Leica 250 Reporter", r"\b250\b.*reporter|reporter.*\b250\b"),
    ("standard", "Leica Standard (E)", r"\bstandard\b"),
]
for slug, name, pattern in BARNACK:
    short = _short(name).split(" (")[0].lower()
    fam(f"leica:body:{slug}", name, f"라이카 {_short(name).split(' (')[0]}", None, [pattern],
        [r"\bM ?\d", r"\bR ?\d", r"\bSL\b", r"\bQ\b", r"\bX\b", r"\bS ?\d", r"\bQ ?\d", r"magnifier|data ?back|soft ?release|vit\b", r"leicaflex"] if slug in ("i", "ii", "iii", "standard") else [r"\bM ?\d"],
        [short, f"barnack {short}", f"바르낙 {short}"])

MODELS["leica:body:iii"]["title_must_not"].append(BLACK_PAINT[0])
MODELS["leica:body:ii"]["title_must_not"].append(r"linhof|technorama")  # 'Linhof Technorama 612 PC II' (카탈로그 JSON에만 있던 규칙을 원본으로, 2026-11-21)
MODELS["leica:body:i"]["title_must_not"].append(r"compur")
fam("leica:body:i-compur", "Leica I Model B (Compur)", "라이카 I 콤푸어 (모델 B)", None, [r"compur"],
    [r"summicron|\bM ?\d", r"\bII+\b"], ["leica compur", "compur leica", "model b", "콤푸어 라이카"])
for slug in ("iii", "iiia", "iiib", "iiic"):
    MODELS[f"leica:body:{slug}"]["title_must_not"].append(MILITARY)
MODELS["leica:body:iiig"]["title_must_not"].append(SWEDISH)
MODELS["leica:body:iiia"]["title_must_not"].append(r"mont[eé] ?en ?sarre|\bsaar")
MODELS["leica:body:standard"]["title_must_not"].append(r"x-?ray|r[öo]ntgen")
fam("leica:body:barnack-military", "Leica III · IIIa · IIIb · IIIc Military (Luftwaffe · Heer · K)", "라이카 III~IIIc 군용 (루프트바페·헤어)", None,
    [r"\bIII ?[abc]?\b", MILITARY], [r"\bM ?\d"], ["luftwaffe", "luftwaffe leica", "heer leica", "iiic k", "iiic military", "루프트바페", "군용 라이카"])
fam("leica:body:iiig-swedish", "Leica IIIg Swedish Armed Forces (Three Crowns)", "라이카 IIIg 스웨덴군", None,
    [r"\bIII ?g\b", SWEDISH], [r"\bM ?\d"], ["iiig swedish", "iiig sweden", "swedish iiig", "three crowns", "iiig 스웨덴"])
fam("leica:body:iiia-monte-en-sarre", "Leica IIIa 'Monté en Sarre'", "라이카 IIIa 몽테 앙 사르", None,
    [r"mont[eé] ?en ?sarre|\bsaar"], [r"\bM ?\d"], ["monte en sarre", "monté en sarre", "iiia sarre", "몽테 앙 사르"])
fam("leica:body:x-ray", "Leica X-Ray Camera (Standard body)", "라이카 X-Ray 카메라", None, [r"x-?ray|r[öo]ntgen"], [r"\bM ?\d"], ["x-ray", "xray leica", "엑스레이 라이카"])
fam("leica:body:mifilmca", "Leica MIFILMCA (microscope camera)", "라이카 MIFILMCA (현미경용)", None, [r"mifilmca"], [], ["mifilmca"])
fam("leica:body:iii-black-paint", "Leica III (Model F) Black Paint", "라이카 III 블랙페인트", None, [r"\bIII\b(?! ?[a-g]\b)", BLACK_PAINT[0]],
    [r"\bM ?\d", REPAINT], ["iii black paint", "barnack iii black paint", "바르낙 iii 블랙페인트"])

# ── R · 라이카플렉스 ──
fam("leica:body:leicaflex", "Leicaflex", "라이카플렉스", "R", [LEICAFLEX], [rf"(?:{LEICAFLEX}) ?sl"], ["leicaflex", "라이카플렉스"])
fam("leica:body:leicaflex-sl", "Leicaflex SL", "라이카플렉스 SL", "R", [rf"(?:{LEICAFLEX}) ?sl\b(?! ?2)"], [r"\bNASA\b"], ["leicaflex sl"])
fam("leica:body:leicaflex-sl2", "Leicaflex SL2", "라이카플렉스 SL2", "R", [rf"(?:{LEICAFLEX}) ?sl ?2"], [], ["leicaflex sl2"])
for model_name in ("R3", "R4", "R4s", "R5", "R-E", "R6", "R6.2", "R7", "R8", "R9"):
    slug = model_name.lower().replace(".", "-")
    pat = {"R3": r"\bR ?3\b", "R4": r"\bR ?4\b(?!s)", "R4s": r"\bR ?4 ?s\b", "R5": r"\bR ?5\b", "R-E": r"\bR-E\b(?!-?issue)",
           "R6": r"\bR ?6\b(?!\.2)", "R6.2": r"\bR ?6\.2\b", "R7": r"\bR ?7\b", "R8": r"\bR ?8\b", "R9": r"\bR ?9\b"}[model_name]
    variants = [v("gold", "Leica R3 Gold", "R3 골드", r"gold|골드", ["r3 gold"]),
                v("safari", "Leica R3 Safari", "R3 사파리", r"safari|사파리", ["r3 safari"])] if model_name == "R3" else []
    fam(f"leica:body:{slug}", f"Leica {model_name}", f"라이카 {model_name}", "R", [pat],
        [r"\b\d{2,3}\s?mm\b(?!.*(set|세트|\+))", r"\bR ?\d[,.]\d{1,2}\s?/\s?\d{2,3}"], [], variants)  # 뒤쪽: R 렌즈 'R 4,0/21'(조리개/초점거리)

# ── 그 밖 ──
fam("leica:body:0-series-2004", "Leica 0-Series Replica (Oskar Barnack Edition, 2004)", "라이카 0-시리즈 복각 (2004)", None,
    [r"(0-?series|o-?series|0 ?serie|null ?serie|oskar ?barnack.*(1879|2004))"], [r"\bMP\b"], ["0 series", "0-series replica", "oskar barnack edition", "0시리즈"])
fam("leica:body:mini", "Leica mini · mini II · mini 3 · mini zoom", "라이카 미니", None, [r"\bmini\b(?!lux)"], [r"cooper|data ?back"], ["leica mini", "mini zoom", "mini ii", "미니"])

# ── M 바디 갈래표 (2026-11-21 분류 설계 시범): 리페인트·캐나다·시제품·확인 필요 갈래를 더한다. 매물을 옮기는 건 body_buckets.py ──
import buckets as _buckets  # noqa: E402

_buckets.add_children(MODELS, PARENTS, ALIASES, NAME_KO)


# 기본형(standard)에서만 빼는 말 — JSON에만 있던 것을 코드로 옮김 (2026-11-23). build_entity_catalog.py가 title_must_not에 더함
TIGHTEN: dict[str, list[str]] = {
    "leica:body:m2:standard": [r"後塗|repaint|リペイント|리페인트|\bKS ?-?15|M2-?S\b|M2-?\(R\)"],
    "leica:body:mp-film:standard": [r"titan|チタン|티탄"],
}
# M6 TTL 티탄은 일본어 표기도 읽는다 (기본 갈래들의 '티탄 제외' 말은 그대로 두고 이 모델만 넓힘)
MODELS["leica:body:m6:ttl-titan"]["title_must"] = [M6, TTL, r"titan|티탄|チタン|チタニウム"]
