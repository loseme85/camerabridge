"""사장님 전용 방문 현황 화면: /owner/usage

사용 기록(api/usage.py 가 쌓은 Blob usage/)과 의견(feedback/)을 읽어 한 화면에 보여 준다.
들어가기: /owner/usage?key=<OWNER_DASHBOARD_KEY> 로 한 번 열면 쿠키가 남아 다음부터는 /owner/usage 만으로 열림.
기간: ?days=1 · 7(기본) · 30, 하루만: ?date=YYYY-MM-DD (날짜별 표·막대를 누르면 그날로)
2026-11-07부터 둘러보기만 한 방문(첫 화면·모델 시세 페이지)도 남고, 들어온 곳은 도메인+경로까지 남는다.
"""
from __future__ import annotations

import collections
import datetime as dt
import hmac
import html
import json
import os
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.usage_report import group_visits, summarize, visitor_key  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
COOKIE = "cb_owner"
# 이 화면을 연 브라우저(사장님)는 방문 기록에서 뺀다: /api/usage 에만 가는 표시 쿠키 (값은 비밀 아님, 끄면 기록이 빠질 뿐)
SKIP_USAGE_COOKIE = "cb_skip_usage=1; Path=/api/usage; Max-Age=31536000; HttpOnly; Secure; SameSite=Lax"
ANALYTICS_URL = "https://vercel.com/camerabridge/camerabridge/analytics"
# 들어온 곳 묶음 이름: 도메인에 이 글자가 들어가면 (위에서부터 먼저 맞는 것)
REFERRER_GROUPS = [
    ("com.reddit.frontpage", "레딧 앱"), ("reddit.com", "레딧"), ("google.", "구글 검색"), ("naver.com", "네이버"),
    ("bing.com", "Bing 검색"), ("daum.net", "다음"), ("duckduckgo.com", "DuckDuckGo"), ("yahoo.", "야후"),
    ("yandex.", "얀덱스"), ("ecosia.org", "Ecosia"), ("chatgpt.com", "ChatGPT"), ("perplexity.ai", "Perplexity"),
    ("instagram.com", "인스타그램"), ("facebook.com", "페이스북"), ("threads.", "스레드"), ("t.co", "X(트위터)"),
    ("x.com", "X(트위터)"), ("youtube.com", "유튜브"), ("clien.net", "클리앙"), ("dcinside.com", "디시인사이드"),
    ("slrclub.com", "SLR클럽"), ("kakao.com", "카카오"), ("github.com", "GitHub"), ("rangefinderforum.com", "Rangefinder Forum"),
    ("l-camera-forum.com", "L-Camera Forum"), ("fredmiranda.com", "FredMiranda"), ("vercel.app", "Vercel 미리보기"),
]
SEARCH_GROUPS = {"구글 검색", "네이버", "Bing 검색", "다음", "DuckDuckGo", "야후", "얀덱스", "Ecosia"}
MAX_READS = 400  # 한 번 열 때 읽는 기록 수 상한 (Blob 읽기 한도 아끼기)


def authorized(key: str, cookie_value: str) -> bool:
    expected = os.environ.get("OWNER_DASHBOARD_KEY", "")
    if len(expected) < 16:
        return False
    return any(value and hmac.compare_digest(value, expected) for value in (key, cookie_value))


def _read_many(blob, items) -> list[dict]:
    def read(item):
        try:
            return json.loads(blob.get(item.url, access="private").content)
        except Exception:  # noqa: BLE001
            return None
    with ThreadPoolExecutor(max_workers=8) as pool:
        return [entry for entry in pool.map(read, items) if entry]


def load(days: int, date: str | None = None) -> tuple[list[dict], list[dict], bool]:
    import pgstore  # noqa: WPS433
    if pgstore.enabled():  # Neon Postgres (2026-11 Blob 무료 한도 초과 뒤) — 400건 상한 없이 한 번에
        start = date or (dt.datetime.now(KST).date() - dt.timedelta(days=days - 1)).isoformat()
        entries = pgstore.usage_since(start, date)
        try:
            feedback = pgstore.recent_feedback(20)
        except Exception:  # noqa: BLE001
            feedback = []
        return entries, feedback, False
    from vercel import blob  # noqa: WPS433

    if date:  # 하루만
        usage_items = list(blob.iter_objects(prefix=f"usage/{date}/"))
    else:
        start = (dt.datetime.now(KST).date() - dt.timedelta(days=days - 1)).isoformat()
        usage_items = [i for i in blob.iter_objects(prefix="usage/") if i.pathname.split("/")[1] >= start]
    usage_items.sort(key=lambda i: i.pathname, reverse=True)
    cut = len(usage_items) > MAX_READS
    feedback_items = sorted(blob.iter_objects(prefix="feedback/"), key=lambda i: i.pathname, reverse=True)[:20]
    return _read_many(blob, usage_items[:MAX_READS]), _read_many(blob, feedback_items), cut


def load_alert_log(limit: int = 30) -> list[dict]:
    """알림 신청 기록(board/alert-log/, api/board.py 가 신청 때마다 한 건) 최신순. 못 읽으면 빈 목록."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import board  # noqa: WPS433
        blob = board._blob()
        items = sorted(board._names(blob, "board/alert-log/"), key=lambda i: i.pathname, reverse=True)[:limit]
        return [e for e in board._read_many(blob, items) if e]
    except Exception:  # noqa: BLE001
        return []


COUNTRY_NAMES = {"KR": "한국", "JP": "일본", "US": "미국", "GB": "영국", "DE": "독일", "FR": "프랑스", "IT": "이탈리아",
                 "NL": "네덜란드", "CN": "중국", "TW": "대만", "HK": "홍콩", "SG": "싱가포르", "CA": "캐나다", "AU": "호주",
                 "CH": "스위스", "AT": "오스트리아", "ES": "스페인", "DK": "덴마크", "SE": "스웨덴", "BE": "벨기에"}


def _time_key(value: str) -> dt.datetime:
    """시간대가 섞여 있어도 실제 시각으로 비교. 시간대 없는 예전 기록은 한국 기준."""
    try:
        when = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return (when if when.tzinfo else when.replace(tzinfo=KST)).astimezone(KST)
    except (TypeError, ValueError):
        return dt.datetime.min.replace(tzinfo=KST)


def _kst_time(value: str, fmt: str = "%m-%d %H:%M:%S") -> str:
    when = _time_key(value)
    return when.strftime(fmt) if when.year > 1 else "시각 확인 불가"


def _country_name(code: str | None) -> str:
    """'KR' → '🇰🇷 한국'. 2026-10-29 전 기록에는 나라가 없음."""
    if not code:
        return "기록 전"
    flag = "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in code)
    return f"{flag} {COUNTRY_NAMES.get(code, code)}"


def _ref_name(host: str | None, landing: str | None = None) -> str:
    """들어온 곳 묶음 이름. host 는 2026-11-07부터 '도메인/경로', 그 전은 도메인만."""
    if not host and "utm_source=model_page" in (landing or ""):
        return "카메라브릿지 모델 페이지"
    if not host and "utm_source=chatgpt.com" in (landing or ""):
        return "ChatGPT (링크에 붙은 표시)"  # ChatGPT 앱·웹은 출처를 안 알려 줘 주소의 utm_source 로 구분
    if not host:
        return "직접·앱 (주소 입력·즐겨찾기·레딧 앱 등)"
    domain = host.split("/", 1)[0].lower()
    for key, name in REFERRER_GROUPS:
        # 'google.' 처럼 점으로 끝나면 나라별 도메인(google.co.kr 등)까지, 아니면 그 도메인과 하위 도메인만
        hit = ("." + key) in ("." + domain) if key.endswith(".") else domain == key or domain.endswith("." + key)
        if hit:
            return name
    return domain


def _ref_detail(host: str | None) -> str | None:
    """검색엔진은 경로가 의미 없어 묶음 이름만, 그 밖(커뮤니티 글 등)은 도메인+경로 그대로."""
    if not host:
        return None
    return _ref_name(host) if _ref_name(host) in SEARCH_GROUPS else host


def visits(entries: list[dict]) -> list[dict]:
    """방문별 최신순. 브라우저별 30분 간격, 예전 기록은 IP·날짜별."""
    entries = group_visits(entries)
    grouped: dict[str, dict] = {}
    for e in sorted(entries, key=lambda e: (visitor_key(e), _time_key(e.get("created_at", "")), e.get("part", 1))):
        v = grouped.setdefault(visitor_key(e), {"vid": e.get("vid"), "start": e.get("created_at", ""), "end": e.get("created_at", ""), "referrer": e.get("referrer"), "landing": e.get("landing"),
                                          "locale": e.get("locale"), "currency": e.get("currency"), "mobile": e.get("mobile"), "country": e.get("country"), "tz": e.get("tz"),
                                          "duration_s": 0, "scroll": 0, "steps": []})
        v["start"] = min(v["start"], e.get("created_at", ""), key=_time_key) or v["start"]
        v["end"] = max(v["end"], e.get("created_at", ""), key=_time_key)
        v["duration_s"] = max(v["duration_s"], e.get("duration_s") or 0)
        v["scroll"] = max(v.get("scroll") or 0, e.get("scroll") or 0)
        v["country"] = v["country"] or e.get("country")
        v["tz"] = v["tz"] or e.get("tz")
        page = [("페이지", {"page": e["page"], "s": None})] if e.get("page") and e["page"] not in v.setdefault("pages", []) else []
        if page:
            v["pages"].append(e["page"])
        v["steps"] += page + [("검색", s) for s in e.get("searches", [])] + [("클릭", c) for c in e.get("clicks", [])]
    for v in grouped.values():
        v["steps"].sort(key=lambda step: -1 if step[1].get("s") is None else step[1]["s"])
    return sorted(grouped.values(), key=lambda v: _time_key(v["start"]), reverse=True)


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def _table(title: str, rows, empty="없음", note="") -> str:
    body = "".join(f"<tr><td>{_esc(name)}</td><td class=n>{_esc(count)}</td></tr>" for name, count in rows) or f"<tr><td class=muted>{empty}</td><td></td></tr>"
    return f"<section class=card><h2>{_esc(title)}</h2>{f'<p class=muted>{note}</p>' if note else ''}<table>{body}</table></section>"


def _bars(entries: list[dict], days: int, date: str | None = None) -> str:
    today = dt.datetime.now(KST).date()
    per_day = collections.defaultdict(set)
    for e in entries:
        per_day[str(e.get("created_at", ""))[:10]].add(visitor_key(e))
    labels = [str(today - dt.timedelta(days=i)) for i in range(days - 1, -1, -1)]
    if days == 1 or date:  # 하루는 시간별
        per_hour = collections.defaultdict(set)
        for e in entries:
            per_hour[str(e.get("created_at", ""))[11:13]].add(visitor_key(e))
        labels, counts = [f"{h:02d}" for h in range(24)], [len(per_hour[f"{h:02d}"]) for h in range(24)]
    else:
        counts = [len(per_day[d]) for d in labels]
    top = max(counts + [1])
    hourly = days == 1 or bool(date)

    def bar(l, c):
        inner = f"<span style='height:{round(c / top * 100)}%'></span><b>{c or ''}</b><i>{_esc(l + '시' if hourly else l[-5:])}</i>"
        if not hourly:  # 날짜 막대를 누르면 그날 하루 보기
            inner = f"<a href='?date={_esc(l)}'>{inner}</a>"
        return f"<div class=bar title='{_esc(l)}: {c}'>{inner}</div>"
    bars = "".join(bar(l, c) for l, c in zip(labels, counts))
    title = f"{date} 시간별" if date else ("오늘 시간별" if days == 1 else "날짜별 (막대를 누르면 그날 보기)")
    return f"<section class='card wide'><h2>{_esc(title)} 방문</h2><div class=bars>{bars}</div></section>"


def _day_table(entries: list[dict], days: int, stats: dict[str, list[int]] | None = None) -> str:
    """날짜별 한 줄: 방문·직접 검색한 방문·판매처 간 방문·많이 온 곳. 날짜를 누르면 그날 보기."""
    today = dt.datetime.now(KST).date()
    by_day: dict[str, list[dict]] = collections.defaultdict(list)
    for e in entries:
        by_day[str(e.get("created_at", ""))[:10]].append(e)
    rows = []
    for i in range(days):
        d = str(today - dt.timedelta(days=i))
        es = by_day.get(d, [])
        sids = {visitor_key(e) for e in es}
        typed = {visitor_key(e) for e in es if any(x.get("via") in ("typed", "pick") for x in e.get("searches", []))}
        clicked = {visitor_key(e) for e in es if any(not str(c.get("host") or "").startswith("@") for c in e.get("clicks", []))}
        firsts = {visitor_key(e): e for e in sorted(es, key=lambda e: e.get("created_at", ""), reverse=True)}.values()
        top = ", ".join(f"{n} {c}" for n, c in collections.Counter(_ref_name(e.get("referrer"), e.get("landing")) for e in firsts).most_common(3))
        first, back, _ = (stats or {}).get(d, [0, 0, 0])
        rows.append(f"<tr><td class=nowrap><a href='?date={d}'>{d[5:]}</a></td><td class=n>{len(sids)}</td><td class=n>{len(typed)}</td>"
                    f"<td class=n>{len(clicked)}</td><td class=n>{_return_rate(first, back)}</td><td><small>{_esc(top) or '-'}</small></td></tr>")
    head = ("<tr><td class=muted>날짜</td><td class='muted n'>방문</td><td class='muted n'>직접 검색</td><td class='muted n'>판매처로</td>"
            "<td class='muted n'>재방문율</td><td class=muted>많이 온 곳</td></tr>")
    return f"<section class='card wide days'><h2>날짜별 (날짜를 누르면 그날 하루)</h2><table>{head}{''.join(rows)}</table></section>"


def load_browser_history(entries: list[dict]) -> dict[str, dict] | None:
    import pgstore
    ids = sorted({e["vid"] for e in entries if e.get("vid")})
    if not ids:
        return {}
    if not pgstore.enabled():
        return None  # Blob 조회 기간만으로 누적 횟수를 추정하지 않는다.
    try:
        return pgstore.browser_history(ids)
    except Exception:  # 누적 집계 실패로 기존 방문 화면까지 막지 않는다.
        return None


def _prior_visit_count(v: dict, history: dict[str, dict] | None) -> int | None:
    """이번 방문 전에 몇 번 왔는지. 뒤에 일어난 방문은 세지 않고, 이력에서 못 찾으면 None."""
    record = (history or {}).get(v.get("vid"))
    if record:
        try:
            when = dt.datetime.fromisoformat(v["start"].replace("Z", "+00:00"))
            for previous, span in enumerate(record.get("sessions") or []):
                first = dt.datetime.fromisoformat(str(span["first_seen"]).replace("Z", "+00:00"))
                last = dt.datetime.fromisoformat(str(span["last_seen"]).replace("Z", "+00:00"))
                if first <= when <= last:
                    return previous
        except (KeyError, TypeError, ValueError):
            pass
    return None


def _prior_visit_badge(v: dict, history: dict[str, dict] | None) -> str:
    previous = _prior_visit_count(v, history)
    if previous is None:
        return '<span class="prior-visit muted">이전 방문 확인 불가</span>'
    if previous == 0:
        return '<span class="prior-visit muted">첫 방문</span>'
    return f'<span class="prior-visit returning">이전에 {previous}번 방문</span>'


def return_stats(all_visits: list[dict], history: dict[str, dict] | None) -> dict[str, list[int]]:
    """날짜(한국 시간, 방문 시작 기준)별 [첫 방문, 재방문, 확인 불가]. 60행 표시 상한과 무관하게 전부 센다."""
    stats: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0])
    for v in all_visits:
        previous = _prior_visit_count(v, history)
        stats[_time_key(v["start"]).date().isoformat()][2 if previous is None else (1 if previous else 0)] += 1
    return stats


def people_return_stats(history: dict[str, dict] | None) -> dict[str, list[int]]:
    """사람(브라우저) 기준: 처음 온 날(한국 시간)별 [처음 온 사람, 그 뒤 다른 날 다시 온 사람].

    같은 날 다시 온 것은 세지 않는다 (탭 다시 열기·잠깐 나갔다 오기 제외). 이력은 365일 전체라
    처음 온 날이 기간 안이면 그 뒤 방문까지 모두 보인다. 최근 날일수록 다시 올 시간이 짧아 낮게 나온다.
    """
    stats: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    for record in (history or {}).values():
        days = sorted({_time_key(span.get("first_seen")).date() for span in record.get("sessions") or []
                       if _time_key(span.get("first_seen")).year > 1})
        if not days:
            continue
        row = stats[days[0].isoformat()]
        row[0] += 1
        row[1] += len(days) > 1
    return stats


def previously_visited_people(history: dict[str, dict] | None, period_days: set[str]) -> tuple[int, int]:
    """조회 기간에 온 사람(브라우저) 수와, 그중 그 전 날에도 온 적 있는 사람 수.

    기간 안에서 가장 늦게 온 날보다 앞선 날(기간 이전 포함, 이력 365일)에 방문 기록이 있으면 '이전에 방문했던 사람'이다.
    같은 날 여러 번 온 것은 세지 않는다.
    """
    total = back = 0
    for record in (history or {}).values():
        days = {_time_key(span.get("first_seen")).date() for span in record.get("sessions") or []
                if _time_key(span.get("first_seen")).year > 1}
        inside = [d for d in days if d.isoformat() in period_days]
        if not inside:
            continue
        total += 1
        back += any(d < max(inside) for d in days)
    return total, back


def _people_return_table(people: dict[str, list[int]], days: int) -> str:
    today = dt.datetime.now(KST).date()
    labels = [str(today - dt.timedelta(days=i)) for i in range(days - 1, -1, -1)]
    rows = []
    for d in reversed(labels):
        new, back = people.get(d, [0, 0])
        if not new:
            continue
        waited = (today - dt.date.fromisoformat(d)).days
        note = "오늘 처음 온 사람" if waited == 0 else (f"{waited}일 지남 · 아직 오를 수 있음" if waited < 7 else "7일 넘게 지켜봄")
        rows.append(f"<tr><td><a href='?date={_esc(d)}'>{_esc(d[5:])}</a></td><td class=n>{new}</td><td class=n>{back}</td>"
                    f"<td class=n><b>{_return_rate(new - back, back)}</b></td><td><small class=muted>{note}</small></td></tr>")
    head = ("<tr><td class=muted>처음 온 날</td><td class='muted n'>처음 온 사람</td><td class='muted n'>다른 날 다시 옴</td>"
            "<td class='muted n'>비율</td><td class=muted></td></tr>")
    return ("<section class='card wide days'><h2>사람 기준 재방문 (다른 날 다시 온 사람)</h2>"
            "<p class=muted>처음 온 날별로 브라우저를 묶어, 그 뒤 다른 날 한 번이라도 다시 온 비율. 같은 날 다시 온 것은 안 셈. "
            "최근 날일수록 다시 올 시간이 짧아 낮게 나옴 → 7일 넘게 지켜본 날을 기준으로 보기. 브라우저 기준이라 기기·브라우저를 바꾸면 다른 사람으로 셈</p>"
            f"<table>{head}{''.join(rows)}</table></section>")


def _return_rate(first: int, back: int) -> str:
    return f"{round(back / (first + back) * 100)}%" if first + back else "-"


def _return_bars(stats: dict[str, list[int]], days: int) -> str:
    """날짜별 재방문율 꺾은선 = 재방문 ÷ (첫 방문 + 재방문). 이전 방문 확인 불가는 분모에서 뺀다.

    세로축은 기간 중 가장 높은 날 기준(작은 차이도 보이게). 확인된 방문이 없는 날은 점을 찍지 않고 선을 끊는다.
    선은 늘어나는 SVG, 점·글자는 HTML이라 화면 폭이 바뀌어도 글자 크기는 그대로.
    """
    today = dt.datetime.now(KST).date()
    labels = [str(today - dt.timedelta(days=i)) for i in range(days - 1, -1, -1)]
    rates = []
    for d in labels:
        first, back, _ = stats.get(d, [0, 0, 0])
        rates.append(back / (first + back) if first + back else None)
    top = max([r for r in rates if r is not None] + [0.01])
    xy = [((i + 0.5) / len(labels) * 100, 18 + 72 * (1 - r / top)) if r is not None else None for i, r in enumerate(rates)]
    lines, run = [], []
    for point in xy + [None]:
        if point:
            run.append(point)
        elif run:
            if len(run) > 1:
                lines.append("<polyline points='" + " ".join(f"{x:.2f},{y:.2f}" for x, y in run) + "'/>")
            run = []
    points, days_row = [], []
    for i, (d, point) in enumerate(zip(labels, xy)):
        first, back, unknown = stats.get(d, [0, 0, 0])
        if point:
            tip = f"{d}: 재방문율 {_return_rate(first, back)} · 재방문 {back} / 확인된 방문 {first + back} (확인 불가 {unknown})"
            points.append(f"<a class=pt href='?date={_esc(d)}' title='{_esc(tip)}' style='left:{point[0]:.2f}%;top:{point[1]:.2f}%'>"
                          f"<b>{_return_rate(first, back)}</b></a>")
        shown = days <= 14 or (len(labels) - 1 - i) % 5 == 0
        days_row.append(f"<i>{_esc(d[-5:]) if shown else ''}</i>")
    return ("<section class='card wide'><h2>날짜별 재방문율</h2>"
            "<p class=muted>재방문 ÷ (첫 방문 + 재방문). 이전 방문 확인 불가는 뺌. 방문 기준(같은 날 30분 넘게 비고 다시 와도 재방문)이라 사람 수·7일 유지율과 다름. 2026-11-11 브라우저 식별 시작. 점을 누르면 그날 보기</p>"
            f"<div class=rate-line><svg viewBox='0 0 100 100' preserveAspectRatio=none aria-hidden=true>{''.join(lines)}</svg>{''.join(points)}</div>"
            f"<div class=rate-days>{''.join(days_row)}</div></section>")


def _step_href(kind: str, s: dict) -> str | None:
    """'한 일' 단계를 누르면 그 손님이 본 화면으로: 페이지는 그 주소, 검색·매장 클릭은 그 모델(없으면 검색어) 검색 결과."""
    if kind == "페이지":
        page = str(s.get("page") or "")
        return page if page.startswith("/") and not page.startswith("//") else None
    if s.get("entity"):
        return "/?" + urllib.parse.urlencode({"entity": s["entity"]})
    if s.get("q"):
        return "/?" + urllib.parse.urlencode({"q": s["q"]})
    return None


def _step(kind: str, s: dict, cls: str, label: str) -> str:
    href = _step_href(kind, s)
    if href:
        return f"<a class='{cls}' href='{_esc(href)}' target=_blank rel=noopener>{label}</a>"
    return f"<span class='{cls}'>{label}</span>"


def render(entries: list[dict], feedback: list[dict], days: int, cut: bool, date: str | None = None,
           history: dict[str, dict] | None = None, alert_log: list[dict] | None = None) -> str:
    entries = [dict(e, created_at=_time_key(e.get("created_at", "")).isoformat())
               if _time_key(e.get("created_at", "")).year > 1 else dict(e) for e in entries]
    entries = group_visits(entries, history)
    r = summarize(entries)
    firsts = {visitor_key(e): e for e in sorted(entries, key=lambda e: (e.get("created_at", ""), e.get("part", 1)), reverse=True)}.values()
    ref_counts = collections.Counter(_ref_name(e.get("referrer"), e.get("landing")) for e in firsts)
    ref_details = collections.Counter(d for d in (_ref_detail(e.get("referrer")) for e in firsts) if d)
    country_counts = collections.Counter(_country_name(v["country"]) for v in visits(entries))
    pct = lambda x: "-" if x is None else f"{round(x * 100)}%"  # noqa: E731
    now = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    tabs = "".join(f"<a class='{'on' if d == days and not date else ''}' href='?days={d}'>{label}</a>" for d, label in ((1, "오늘"), (7, "7일"), (30, "30일")))
    if date:  # 하루 보기: 전날·다음날
        day = dt.date.fromisoformat(date)
        prev_d, next_d = day - dt.timedelta(days=1), day + dt.timedelta(days=1)
        nxt = f"<a href='?date={next_d}'>다음날 ▶</a>" if next_d <= dt.datetime.now(KST).date() else ""
        tabs = f"<a href='?date={prev_d}'>◀ 전날</a><a class=on href='?date={date}'>{date[5:]}</a>{nxt}" + tabs

    all_visits = visits(entries)
    stats = return_stats(all_visits, history)
    total_first, total_back = sum(x[0] for x in stats.values()), sum(x[1] for x in stats.values())
    people = people_return_stats(history)
    cohort_days = {str(dt.datetime.now(KST).date() - dt.timedelta(days=i)) for i in range(days)} if not date else {date}
    people_new, people_back = previously_visited_people(history, cohort_days)
    recent = all_visits[:60]
    rows = []
    for v in recent:
        steps = []
        for kind, s in v["steps"]:
            if kind == "페이지":
                steps.append(_step(kind, s, "step page", f"📄 {_esc(s.get('page'))}"))
                continue
            if kind == "검색":
                tail = "결과 없음" if s.get("results") == 0 else f"판매 중 {s.get('active', 0)} / 전체 {s.get('results', 0)}"
                via = s.get("via")
                if via == "typed":
                    label = f"⌨️ 직접 검색 “{_esc(s.get('q'))}”"
                elif via == "pick":
                    label = (f"⌨️ “{_esc(s.get('typed'))}” 치고 → {_esc(s.get('q'))} 고름" if s.get("typed") else f"⌨️ 후보에서 {_esc(s.get('q'))} 고름")
                elif via == "link":
                    label = f"🔗 링크로 열림: {_esc(s.get('q'))}"
                elif via == "chip":
                    label = f"👆 모델 버튼: {_esc(s.get('q'))}"
                else:
                    label = f"🔎 {_esc(s.get('q'))}"
                steps.append(_step(kind, s, "step typed" if via in ("typed", "pick") else "step", f"{label} <small>{tail}</small>"))
            else:
                if str(s.get("host") or "") == "@recent":
                    model = " (" + _esc(s.get("entity")) + ")" if s.get("entity") else ""
                    steps.append(_step(kind, s, "step", "🕘 지난번 본 모델" + model))
                elif str(s.get("host") or "") == "@alert":
                    model = " (" + _esc(s.get("entity")) + ")" if s.get("entity") else ""
                    steps.append(_step(kind, s, "step", "🔔 알림 버튼" + model))
                else:
                    steps.append(_step(kind, s, "step click", f"↗ {_esc(s.get('host'))}"))
        when = _kst_time(v["start"])
        prior = _prior_visit_badge(v, history)
        device = "📱" if v["mobile"] else "💻"
        rows.append(f"<tr class=visit-row><td data-label='방문 시각 (한국)'>{_esc(when)}<br>{prior}</td><td data-label='어디서 왔나'>{_esc(_ref_name(v['referrer'], v['landing']))}{f"<br><small>{_esc(v['referrer'])}</small>" if v['referrer'] and '/' in v['referrer'] else ''}{f"<br><small>→ {_esc(v['landing'])}</small>" if v['landing'] and v['landing'] != '/' else ''}</td><td data-label='나라·기기·언어'>{_esc(_country_name(v['country']))}<br><small>{device} {_esc(v['locale'] or '-')} · {_esc(v['currency'] or '')}</small></td>"
                    f"<td data-label='머문 시간'>{_esc(v['duration_s'] // 60)}분 {_esc(v['duration_s'] % 60)}초{f"<br><span class=muted>{_esc(v['scroll'])}% 내려 봄</span>" if v.get('scroll') else ''}</td><td data-label='한 일'>{''.join(steps)}</td></tr>")
    visit_table = "".join(rows) or "<tr class=empty><td colspan=5 class=muted>이 기간에 방문이 없습니다</td></tr>"

    alert_rows = "".join(
        f"<tr><td class=nowrap>{_esc(_kst_time(a.get('at', ''), '%m-%d %H:%M'))}</td><td>{'🔔 알림 켬' if a.get('kind') == 'on' else '🎯 원하는 매물'}</td>"
        f"<td>{_esc(a.get('email'))}</td><td>{_esc(a.get('detail'))}</td><td>{'발송' if a.get('confirm_mailed') else '못 보냄'}</td></tr>"
        for a in (alert_log or [])) or "<tr><td colspan=5 class=muted>아직 없음</td></tr>"
    fb_rows = "".join(f"<tr><td class=nowrap>{_esc(_kst_time(f.get('created_at', ''), "%m-%d %H:%M"))}</td><td>{_esc(f.get('locale') or '-')}</td><td>{_esc(f.get('message'))}</td></tr>" for f in feedback) \
        or "<tr><td colspan=3 class=muted>아직 없음</td></tr>"

    return f"""<!doctype html><html lang=ko><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta name=robots content="noindex,nofollow"><title>방문 현황 · Camera Bridge</title><style>
:root{{--bg:#f6f6f4;--card:#fff;--text:#1d1d1b;--muted:#77756f;--line:#e4e2dc;--accent:#c8102e;--soft:#f1efe9}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--card:#1e1e1c;--text:#eceae4;--muted:#9a978f;--line:#33322f;--accent:#ff5a6e;--soft:#272724}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo",sans-serif}}
main{{width:100%;max-width:1440px;margin:0 auto;padding:20px 16px 60px}}header{{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}}
h1{{font-size:22px;margin:0}}h2{{font-size:15px;margin:0 0 10px}}.muted{{color:var(--muted)}}small{{color:var(--muted)}}
.tabs{{display:flex;flex-wrap:wrap;gap:6px}}
.tabs a{{padding:6px 12px;border:1px solid var(--line);border-radius:999px;color:var(--text);text-decoration:none;margin-left:0}}.tabs a.on{{background:var(--text);color:var(--bg)}}
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0}}.kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}}
.kpi b{{display:block;font-size:26px}}.kpi span{{color:var(--muted);font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}}.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0;overflow-wrap:anywhere}}.wide{{grid-column:1/-1}}
table{{width:100%;border-collapse:collapse}}td{{overflow-wrap:anywhere;padding:6px 4px;border-top:1px solid var(--line);vertical-align:top}}tr:first-child td{{border-top:0}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}.nowrap{{white-space:nowrap}}
.visit-table{{width:100%;table-layout:fixed}}
.visit-table th{{padding:8px 4px;text-align:left;font-size:13px;font-weight:400}}
.visit-table th:nth-child(1){{width:17%}}.visit-table th:nth-child(2){{width:22%}}.visit-table th:nth-child(3){{width:15%}}.visit-table th:nth-child(4){{width:12%}}.visit-table th:nth-child(5){{width:34%}}
.visit-table td{{white-space:normal;overflow-wrap:anywhere}}.visit-table .step{{max-width:100%;vertical-align:top;white-space:normal;overflow-wrap:anywhere}}
.prior-visit{{display:inline-block;font-size:13px;margin-top:3px}}.prior-visit.returning{{font-weight:700}}
.step{{display:inline-block;background:var(--soft);border-radius:8px;padding:2px 8px;margin:2px 4px 2px 0}}.step.click{{background:var(--accent);color:#fff}}.step.page{{background:transparent;border:1px solid var(--line)}}.step.typed{{outline:2px solid var(--text)}}a.step{{color:inherit;text-decoration:none}}a.step:hover{{text-decoration:underline}}
.days td a{{color:var(--text)}}.days tr.on td{{font-weight:700}}.bar a{{display:contents;color:inherit}}
.bars{{display:flex;gap:4px;align-items:flex-end;height:130px}}.bar{{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;min-width:0}}
.bar span{{display:block;width:100%;background:var(--accent);border-radius:4px 4px 0 0;min-height:1px}}.bar b{{font-size:11px;order:-1}}.bar i{{font-size:10px;color:var(--muted);font-style:normal;white-space:nowrap}}
.rate-line{{position:relative;height:140px}}.rate-line svg{{position:absolute;inset:0;width:100%;height:100%;overflow:visible}}.rate-line polyline{{fill:none;stroke:var(--accent);stroke-width:2;vector-effect:non-scaling-stroke}}.rate-line .pt{{position:absolute;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;background:var(--accent);color:var(--text)}}.rate-line .pt b{{position:absolute;bottom:13px;left:50%;transform:translateX(-50%);font-size:11px;white-space:nowrap}}.rate-days{{display:flex}}.rate-days i{{flex:1;min-width:0;text-align:center;font-size:10px;color:var(--muted);font-style:normal;white-space:nowrap}}
.note{{background:var(--soft);border-radius:10px;padding:10px 12px;margin-top:12px;font-size:13px}}a{{color:var(--accent)}}
@media (max-width:900px){{
.visit-table,.visit-table tbody{{display:block}}.visit-table thead{{display:none}}
.visit-table .visit-row{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-areas:"time device" "source source" "duration duration" "activity activity";gap:10px 16px;border-top:1px solid var(--line);padding:14px 0}}
.visit-table td{{display:block;min-width:0;border:0;padding:0}}
.visit-table td::before{{content:attr(data-label);display:block;font-size:12px;color:var(--muted);margin-bottom:3px}}
.visit-table td:nth-child(1){{grid-area:time}}.visit-table td:nth-child(2){{grid-area:source}}.visit-table td:nth-child(3){{grid-area:device}}.visit-table td:nth-child(4){{grid-area:duration}}.visit-table td:nth-child(5){{grid-area:activity}}
.visit-table td:nth-child(4)::before{{display:inline;margin-right:8px}}
.visit-table .empty,.visit-table .empty td{{display:block}}.visit-table .empty td::before{{content:none}}
}}
@media (max-width:760px){{.kpis{{grid-template-columns:repeat(2,minmax(0,1fr))}}.grid{{grid-template-columns:1fr}}td{{font-size:13px}}}}
</style></head><body><main>
<header><div><h1>방문 현황{f' · {_esc(date)}' if date else ''}</h1><span class=muted>{now} 한국 시간 기준</span></div><nav class=tabs>{tabs}</nav></header>
<div class=kpis>
<div class=kpi><b>{r['visits']}</b><span>방문</span></div>
<div class=kpi><b>{r['visits_with_activity']}</b><span>검색·클릭한 방문</span></div>
<div class=kpi><b>{r['visits_with_click']}</b><span>판매처까지 간 방문</span></div>
<div class=kpi><b>{r.get('visits_with_alert_button', 0)}</b><span>알림 버튼 누른 방문</span></div>
<div class=kpi><b>{r.get('visits_with_recent', 0)}</b><span>'지난번 본 모델' 누른 방문</span></div>
<div class=kpi><b>{pct(r['mobile_share'])}</b><span>휴대폰</span></div>
<div class=kpi><b>{_return_rate(total_first, total_back)}</b><span>재방문율 ({total_back}/{total_first + total_back})</span></div>
<div class=kpi><b>{_return_rate(people_new - people_back, people_back)}</b><span>이전에 방문했던 사람 ({people_back}/{people_new})</span></div></div>
<div class=grid>
{_bars(entries, days, date)}
{_return_bars(stats, days) if days > 1 and not date else ''}
{_people_return_table(people, days) if days > 1 and not date and history is not None else ''}
{_day_table(entries, days, stats) if days > 1 and not date else ''}
{_table('어디서 왔나', ref_counts.most_common(12), note='휴대폰 앱(레딧·카카오톡 앱 등)은 출처를 안 알려 줘서 "직접·앱"으로 잡힘')}
{_table('들어온 곳 자세히', ref_details.most_common(15), note='커뮤니티 글·사이트는 주소까지. 구글은 검색어를 안 알려 줌 → 검색어는 서치 콘솔에서')}
{_table('처음 들어온 페이지', r['landings'])}
{_table('많이 본 페이지', r['pages'][:10])}
{_table('나라별 방문', country_counts.most_common(15), note='접속한 곳 기준 (2026-10-29부터 기록, 그 전은 "기록 전")')}
{_table('화면 언어', r['locales'])}
{_table('클릭한 판매처', r['click_hosts'])}
{_table('손님이 직접 친 검색어', r['typed_queries'][:10], note='검색창에 직접 친 것 (후보를 골랐으면 고르기 전에 친 글자)')}
{_table('링크·버튼으로 연 모델', r['opened_models'][:10], note='모델 시세 페이지의 "전체 매물 보기"나 첫 화면 모델 버튼')}
{_table('결과 0건 검색어 (고칠 것)', r['zero_result_queries'][:10])}
{_table('판매 중 0건 검색어', r['no_active_queries'][:10])}
<section class='card wide'><h2>최근 방문</h2>
<p class=muted>각 방문 아래에 그전에 방문한 횟수를 표시합니다. 기록된 최근 1년 · 같은 브라우저 기준입니다.</p>
<table class=visit-table><thead><tr><th scope=col class=muted>방문 시각 (한국) · 이전 방문</th><th scope=col class=muted>어디서 · 처음 들어온 주소</th><th scope=col class=muted>나라·기기·언어</th><th scope=col class=muted>머문 시간</th><th scope=col class=muted>한 일</th></tr></thead><tbody>{visit_table}</tbody></table></section>
<section class='card wide'><h2>알림 신청 기록 (🔔 최근 30건)</h2><p class=muted>이메일은 가린 모양만 저장합니다. 확인 메일 발송 여부는 신청 때 보낸 결과입니다.</p><table>{alert_rows}</table></section>
<section class='card wide'><h2>최근 의견 (💬 의견 보내기)</h2><table>{fb_rows}</table></section>
</div>
<p class=note>2026-11-07 전 기록은 검색·클릭한 방문만 남아 있습니다. 집계 방식이 다른 <a href="{ANALYTICS_URL}" target=_blank rel=noopener>Vercel Analytics</a> 통계와 숫자가 다를 수 있습니다.
{'<br>⚠️ 기록이 많아 최근 ' + str(MAX_READS) + '건만 읽었습니다.' if cut else ''}</p>
</main></body></html>"""


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: str, extra: dict | None = None) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("cache-control", "no-store")
        self.send_header("x-robots-tag", "noindex, nofollow")
        for name, value in (extra or {}).items():
            for one in (value if isinstance(value, list) else [value]):
                self.send_header(name, one)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        query = parse_qs(urlparse(self.path).query)
        key = (query.get("key") or [""])[0]
        cookie = SimpleCookie(self.headers.get("cookie") or "")
        cookie_value = cookie[COOKIE].value if COOKIE in cookie else ""
        if not authorized(key, cookie_value):
            return self._send(401, "<!doctype html><meta charset=utf-8><meta name=robots content=noindex><p>권한이 없습니다.</p>")
        if key:  # 키는 쿠키로 옮기고 주소창에서 지움
            return self._send(302, "", {"location": "/owner/usage",
                                        "set-cookie": [f"{COOKIE}={key}; Path=/owner; Max-Age=7776000; HttpOnly; Secure; SameSite=Lax",
                                                       SKIP_USAGE_COOKIE]})
        try:
            days = max(1, min(int((query.get("days") or ["7"])[0]), 30))
        except ValueError:
            days = 7
        date = (query.get("date") or [""])[0]
        try:
            date = dt.date.fromisoformat(date).isoformat() if date else None
        except ValueError:
            date = None
        try:
            entries, feedback, cut = load(days, date)
        except Exception as error:  # noqa: BLE001
            return self._send(500, f"<!doctype html><meta charset=utf-8><p>기록을 읽지 못했습니다: {_esc(type(error).__name__)}</p>")
        return self._send(200, render(entries, feedback, days, cut, date, load_browser_history(entries), load_alert_log()), {"set-cookie": SKIP_USAGE_COOKIE})
