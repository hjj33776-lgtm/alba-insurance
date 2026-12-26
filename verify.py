#!/usr/bin/env python3
"""알바보험돋보기(ALBA INSURANCE) 자체 검수 — 정적 문구·고지·규정 경계값 독립 참조 모델 전수 대조·화면 조작·폭 넘침·다크모드·인쇄.

사용:
  python3 work/venture/alba_insurance/verify.py                  # 로컬 (index.html + 로컬 서버)
  python3 work/venture/alba_insurance/verify.py --live           # https://alba.pickteller.com/
  python3 work/venture/alba_insurance/verify.py --live <URL>
"""
from __future__ import annotations

import functools
import http.server
import math
import os
import pathlib
import re
import socketserver
import sys
import threading
import time
import urllib.request

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ["FONTCONFIG_FILE"] = "/workspace/work/venture/fonts.conf"
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
PORT = 8976
LIVE = "https://alba.pickteller.com/"
SITE_URL = LIVE
SHOTS = ROOT / "screenshots"


class Report:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def check(self, cond: bool, name: str, detail: str = ""):
        if cond:
            self.passed += 1
        else:
            self.failed.append(f"{name}" + (f" — {detail}" if detail else ""))


# ── 독립 참조 모델 (규정 수치를 이 스크립트에서 따로 계산) ──────────────
W = 365 / 7 / 12
LIMIT = 800_000
MIN27 = 10_700
MIN26 = 10_320
PREM_EE = 0.009
PREM_ER = 0.009
STAB = 0.0025
PREM_EE_AN = 0.010
PREM_ER_AN = 0.010
BEN_LOW_2027 = 68_480
BEN_HIGH_2027 = 68_100
BEN_LOW_2026 = 66_048
BEN_AN = 70_568


def jsround(x: float) -> int:
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def ref_pay(wage, hours, holiday='auto'):
    w = max(0.0, float(wage))
    h = max(0.0, float(hours))
    mh = h * W
    base = w * h * W
    hol_h = (min(h, 40.0) / 40.0 * 8.0) if h >= 15 else 0.0
    hol_on = (h >= 15) and holiday != 'no'
    hol_pay = (w * hol_h * W) if hol_on else 0.0
    return {
        "pay": jsround(base + hol_pay), "base": jsround(base), "holpay": jsround(hol_pay),
        "hol_on": hol_on, "hol_h": hol_h, "mh": mh,
    }


def add_months(y, mo, d):
    idx = y * 12 + (mo - 1) + d
    return idx // 12, idx % 12 + 1


def ref_deadline(ym):
    m = re.match(r"^(\d{4})-(\d{2})$", str(ym or ''))
    if not m:
        y, mo = 2027, 1
    else:
        y, mo = int(m.group(1)), int(m.group(2))
        if mo < 1 or mo > 12:
            y, mo = 2027, 1
    sy, sm = add_months(y, mo, 1)
    ey, em = add_months(y, mo, 3)
    last = (ey, em + 1, 0)
    import datetime
    ld = (datetime.date(ey, em, 1) + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
    return {"target": f"{y}-{mo:02d}", "start": f"{sy}-{sm:02d}-01", "end": ld.isoformat()}


def ref_judge(inp):
    wage = inp.get("wage", 15500)
    hours = inp.get("hours", 12)
    jobs = inp.get("jobs", '1')
    wage2 = inp.get("wage2", 12000)
    hours2 = inp.get("hours2", 8)
    holiday = inp.get("holiday", 'auto')
    long_term = inp.get("longTerm", 'no') == 'yes'
    daily = inp.get("daily", 'no') == 'yes'
    senior = inp.get("senior", 'no') == 'yes'
    prior = inp.get("prior", 'no') == 'yes'
    two = jobs == '2'

    j1 = ref_pay(wage, hours, holiday)
    j1["hours"] = max(0.0, float(hours))
    j2 = None
    if two:
        j2 = ref_pay(wage2, hours2, holiday)
        j2["hours"] = max(0.0, float(hours2))
    pay = j1["pay"] + (j2["pay"] if j2 else 0)

    ok26_1 = j1["hours"] >= 15 and j1["mh"] >= 60 - 1e-9
    ok26_2 = (j2["hours"] >= 15 and j2["mh"] >= 60 - 1e-9) if j2 else False
    if senior:
        st26 = "senior"
    elif daily or long_term:
        st26 = "applied"
    elif prior:
        st26 = "applied"
    else:
        st26 = "applied" if (ok26_1 or ok26_2) else "excluded"

    m1 = j1["pay"] >= LIMIT
    m2 = (j2["pay"] >= LIMIT) if j2 else False
    if senior:
        st27 = "senior"
    elif daily:
        st27 = "applied"
    elif long_term:
        st27 = "applied"
    elif m1 or m2:
        st27 = "applied"
    elif prior:
        st27 = "maintained"
    elif j2 and pay >= LIMIT:
        st27 = "combine"
    else:
        st27 = "excluded"

    why26 = "none"
    if st26 == "excluded":
        w1 = j1["hours"] < 15
        mo1 = j1["mh"] < 60 - 1e-9
        if j2:
            w2 = j2["hours"] < 15
            mo2 = j2["mh"] < 60 - 1e-9
            why26 = "both_jobs" if ((w1 or mo1) and (w2 or mo2)) else "hours"
        else:
            why26 = "weekly" if w1 else ("monthly" if mo1 else "hours")

    ee = jsround(pay * PREM_EE)
    er_u = jsround(pay * PREM_ER)
    er_s = jsround(pay * STAB)
    er = er_u + er_s
    return {
        "pay1": j1["pay"], "pay2": (j2["pay"] if j2 else 0), "pay": pay, "gap": LIMIT - pay,
        "hol_on": j1["hol_on"], "hol_h": j1["hol_h"], "mh1": j1["mh"],
        "ok26_1": ok26_1, "ok26_2": ok26_2, "st26": st26, "st27": st27, "why26": why26,
        "ee": ee, "er_u": er_u, "er_s": er_s, "er": er, "total": ee + er,
        "ee_an": jsround(pay * PREM_EE_AN), "er_an": jsround(pay * (PREM_ER_AN + STAB)),
        "deadline": ref_deadline(inp.get("combineMonth", "2027-01")),
        "two": two, "meets27": m1 or m2,
    }


# ── 정적 검사 ────────────────────────────────────────────────────────────
REQUIRED_PHRASES = [
    "2026-12-23", "2027-01-01", "2026-12-31",
    "고용보험법 제10조", "제21473호", "제21472호", "제36588호", "제35935호",
    "공고 제2026-357호", "제2026-357호", "공고 제2026-450호", "공고 제2026-446호", "제2026-446호",
    "고시 제2026-60호", "10,700원", "10,320원", "2,236,300원",
    "80만원", "주 15시간", "월 60시간", "1개월 60시간", "월평균보수",
    "3개월 이상", "일용근로자", "65세", "경과조치", "보수 합산", "보수합산",
    "2027-02-01", "2027-04-30", "다음 달 1일", "3개월이 되는 달",
    "0.9%", "1.15%", "0.25%", "0.45%", "0.65%", "0.85%", "1.8%", "2.0%",
    "7,200원", "7,274원", "9,295원",
    "68,480원", "68,100원", "66,048원", "113,500원", "380원", "70,568원", "제46조",
    "836,893", "697,411", "557,929", "800,028", "808,214", "1,042,857", "782,143", "17,857",
    "4.345", "주휴수당", "비과세", "고용24", "근로복지공단", "1588-0075", "1350",
    "고용노동부·근로복지공단의 공식 서비스가 아닌", "참고용", "확인일 2026-12-23",
    "공포 전", "입법예고안", "예고안", "차관회의", "법제처 심사",
    "exit.pickteller.com", "payout.pickteller.com", "seller.pickteller.com", "pickteller.com",
    "A4", "공유 텍스트", "localStorage",
    "https://alba.pickteller.com/", "https://move.pickteller.com/", "https://implant.pickteller.com/",
]


def static_checks(html: str, rep: Report):
    for p in REQUIRED_PHRASES:
        rep.check(p in html, f"정적: 문구 '{p}'")
    hero = html.split("<!-- ── 딸깍이")[0]
    rep.check("공식 서비스 아님" in hero, "정적: 히어로에 참고용 고지")
    rep.check("고용보험법 제10조" in hero and "공고 제2026-357호" in hero, "정적: 히어로에 근거·예고안 번호")
    rep.check('name="color-scheme" content="light"' in html, "정적: meta color-scheme light")
    rep.check("color-scheme:light" in html, "정적: CSS color-scheme light 강제")
    rep.check("prefers-color-scheme: dark" in html, "정적: 다크모드 방어 블록")
    rep.check('<details class="detail-box" id="detail-box">' in html, "정적: 세부 조건 details 기본 접힘")
    verdict_html = html.split('id="verdict"')[1].split("</aside>")[0] if 'id="verdict"' in html else ""
    rep.check("고용노동부·근로복지공단의 공식 서비스가 아닌 참고용 판정" in verdict_html, "정적: 결과 카드에 면책 고지")
    rep.check("입법예고안(공고 제2026-357호)" in verdict_html, "정적: 결과 카드에 예고안 라벨")
    rep.check("고용24" in verdict_html and "근로복지공단" in verdict_html, "정적: 결과 카드에 최종 확인처")
    print_head = html.split('class="print-only print-head"')[1].split("</div>")[0] if 'class="print-only print-head"' in html else ""
    rep.check("공식 서비스 아님" in print_head and "참고용" in print_head, "정적: 인쇄 머리말 면책 고지")
    rep.check("2027-01-01" in print_head and "공고 제2026-357호" in print_head and "공포 전" in print_head, "정적: 인쇄 머리말에 기준일·예고안")
    rep.check('<link rel="canonical" href="' + SITE_URL + '">' in html, "정적: canonical = 배포 URL")
    rep.check('<meta property="og:url" content="' + SITE_URL + '">' in html, "정적: og:url = 배포 URL")
    rep.check('<meta property="og:image" content="' + SITE_URL + 'assets/og.png">' in html, "정적: og:image = 배포 URL/assets/og.png")
    rep.check('<meta name="twitter:image" content="' + SITE_URL + 'assets/og.png">' in html, "정적: twitter:image")
    rep.check("http://" not in html.replace("http://www.w3.org", ""), "정적: http:// 링크 0")
    # 패밀리 바 23칩
    fam = html.split('<nav class="pf-family"')[1].split("</nav>")[0] if '<nav class="pf-family"' in html else ""
    rep.check(fam.count('class="pf-tool') == 23, "정적: 패밀리 바 23칩", str(fam.count('class="pf-tool')))
    rep.check(fam.count("is-here") == 1 and "알바보험돋보기 — 알바보험돋보기" in fam, "정적: 패밀리 바 is-here 1개 = 알바보험돋보기")
    for sub in ["tax", "forms", "quote", "payout", "seller", "homeshop", "care", "stay", "pension",
                "chairstack", "benefit", "saju", "vitals", "imo", "exit", "lighthouse", "jeonse", "customs", "rental", "implant"]:
        rep.check(f"https://{sub}.pickteller.com/" in fam, f"정적: 패밀리 바 링크 {sub}.pickteller.com")
    rep.check("https://pickteller.com/" in fam, "정적: 패밀리 바 허브 링크")
    rep.check(html.count("<script") == 4, "정적: script 태그 4개(JSON-LD 2 + 모션 + 앱)", str(html.count("<script")))
    for bad in ["document.cookie", "XMLHttpRequest", "sendBeacon", "gtag(", "googletagmanager", "navigator.sendBeacon"]:
        rep.check(bad not in html, f"정적: 금지 코드 '{bad}' 없음")
    faq_html = html.split('id="faq"')[1].split("</section>")[0] if 'id="faq"' in html else ""
    rep.check(faq_html.count("<details") == 12, "정적: FAQ 12문항", str(faq_html.count("<details")))
    src_html = html.split('id="sources"')[1].split("</section>")[0] if 'id="sources"' in html else ""
    rep.check(src_html.count("<tr>") >= 11, "정적: 출처 표 10행 이상", str(src_html.count("<tr>")))
    # 80만원 선 표 숫자 재계산 대조
    for w in (10700, 12000, 15000, 15343, 15500, 20000):
        rep.check(f"{ref_pay(w, 12)['pay']:,}" in html, f"정적: 주 12시간 · 시급 {w:,} → {ref_pay(w, 12)['pay']:,}")
    for h in (6, 10, 12, 15, 20, 30):
        rep.check(f"{ref_pay(10700, h)['pay']:,}" in html, f"정적: 최저시급 · 주 {h}시간 → {ref_pay(10700, h)['pay']:,}")
    rep.check(f"{BEN_LOW_2027:,}" in html and f"{BEN_HIGH_2027:,}" in html and f"{BEN_LOW_2026:,}" in html, "정적: 실업급여 하한·상한 숫자")
    # 보험료 예시 재계산 (808,214원)
    p = 808214
    for v in (jsround(p * PREM_EE), jsround(p * PREM_ER)):
        rep.check(f"{v:,}" in html, f"정적: 808,214원 보험료 계산값 {v:,}원")


# ── 엔진 전수 대조 ───────────────────────────────────────────────────────
ENGINE_JS = r"""
(inp) => {
  const A = window.AlbaInsurance;
  if (!A) return {error: 'no api'};
  return JSON.parse(JSON.stringify(A.judge(inp)));
}
"""


def engine_checks(pg, rep: Report):
    def jsj(inp):
        return pg.evaluate(ENGINE_JS, inp)

    # ① 월 보수 계산 (시급 × 시간 × 4.345 + 주휴)
    wages = [0, 5000, 10700, 12000, 15000, 15342, 15343, 15500, 20000, 30000, 100000]
    hours = [0, 4, 6, 10, 12, 14.9, 15, 15.5, 16, 17, 17.2, 18, 20, 30, 40, 52, 60]
    bad_pay = []
    n_pay = 0
    for w in wages:
        for h in hours:
            for hol in ('auto', 'yes', 'no'):
                n_pay += 1
                got = jsj({"wage": w, "hours": h, "jobs": "1", "holiday": hol})
                if "error" in got:
                    rep.check(False, "엔진: window.AlbaInsurance 접근", got["error"])
                    return
                exp = ref_pay(w, h, hol)
                if got["pay"] != exp["pay"] or bool(got["j1"]["holidayOn"]) != exp["hol_on"]:
                    bad_pay.append((w, h, hol, got["pay"], exp["pay"], got["j1"]["holidayOn"], exp["hol_on"]))
    rep.check(not bad_pay, f"엔진: 월 보수 {n_pay}건 독립 계산과 100% 일치", str(bad_pay[:3]))

    # ② 판정 전수
    cases = []
    for w in (10700, 15343, 15500, 20000):
        for h in (10, 12, 14, 15, 16, 17, 20):
            for jobs in ('1', '2'):
                for lt in ('no', 'yes'):
                    for dy in ('no', 'yes'):
                        for sr in ('no', 'yes'):
                            for pr in ('no', 'yes'):
                                cases.append({"wage": w, "hours": h, "jobs": jobs, "wage2": 12000, "hours2": 8,
                                              "holiday": "auto", "longTerm": lt, "daily": dy, "senior": sr, "prior": pr})
    for w in (10700, 15000):
        for h in (15, 16, 17, 18, 20):
            cases.append({"wage": w, "hours": h, "jobs": "1", "holiday": "no"})
    # 경계·특수 케이스
    cases += [
        {"wage": 15342, "hours": 12, "holiday": "auto"},          # 799,976 < 80만
        {"wage": 15343, "hours": 12, "holiday": "auto"},          # 800,028 ≥ 80만
        {"wage": 10700, "hours": 15, "holiday": "auto"},          # 836,893 (주휴 포함)
        {"wage": 10700, "hours": 15, "holiday": "no"},            # 697,411 (주휴 없음)
        {"wage": 10700, "hours": 14.99, "holiday": "auto"},       # 14.99시간 → 2026 제외
        {"wage": 10700, "hours": 5, "longTerm": "yes"},           # 3개월 이상 → 가입
        {"wage": 0, "hours": 0, "daily": "yes"},                  # 일용 → 가입
        {"wage": 15500, "hours": 12, "prior": "yes"},             # 경과조치 유지
        {"wage": 15500, "hours": 12, "senior": "yes"},            # 65세 → 제외
        {"wage": 15500, "hours": 12, "jobs": "2", "wage2": 12000, "hours2": 8},            # 합산 1,225,357
        {"wage": 20000, "hours": 20, "jobs": "2", "wage2": 12000, "hours2": 8},            # 한 곳만 충족
        {"wage": 10700, "hours": 15, "jobs": "2", "holiday": "no", "wage2": 10700, "hours2": 16},  # 둘 다 15h+ 이지만 보수<80만 → 합산
        {"wage": 15500, "hours": 12, "jobs": "2", "wage2": 10700, "hours2": 5},            # 합계 779,460 < 80만
        {"wage": 15500, "hours": 12, "jobs": "2", "wage2": 11000, "hours2": 6},            # 합계 1,094,999?
        {"wage": 10700, "hours": 17.2, "holiday": "no"},          # 799,698
        {"wage": 10700, "hours": 17.3, "holiday": "no"},          # 804,150
        {"wage": 15500, "hours": 12, "jobs": "2", "wage2": 10700, "hours2": 5, "combineMonth": "2027-07"},
        {"wage": 15500, "hours": 12, "jobs": "2", "wage2": 10700, "hours2": 5, "combineMonth": "2027-12"},
    ]
    bad = []
    for c in cases:
        got = jsj(c)
        exp = ref_judge(c)
        g = (got["pay"], got["st26"], got["st27"], got["why26"], got["ee"], got["er"], got["total"],
             got["erU"], got["erS"], got["eeAn"], got["erAn"], got["gap"], got["deadline"]["start"], got["deadline"]["end"])
        e = (exp["pay"], exp["st26"], exp["st27"], exp["why26"], exp["ee"], exp["er"], exp["total"],
             exp["er_u"], exp["er_s"], exp["ee_an"], exp["er_an"], exp["gap"], exp["deadline"]["start"], exp["deadline"]["end"])
        if g != e:
            bad.append({"case": c, "got": g, "exp": e})
    rep.check(not bad, f"엔진: 판정 {len(cases)}건 독립 참조 모델과 100% 일치", str(bad[:2]))

    # ③ 합산 신청 기한 12개월 + 경계
    dmonths = [f"2027-{m:02d}" for m in range(1, 13)] + ["2028-01", "2026-12", "", "bad"]
    bad_dl = []
    for ym in dmonths:
        got = pg.evaluate("(ym) => window.AlbaInsurance.deadline(ym)", ym)
        exp = ref_deadline(ym)
        if got["start"] != exp["start"] or got["end"] != exp["end"] or got["target"] != exp["target"]:
            bad_dl.append((ym, got, exp))
    rep.check(not bad_dl, f"엔진: 합산 신청 기한 {len(dmonths)}건 일치", str(bad_dl[:2]))

    # ④ 규정 상수
    d = pg.evaluate("window.AlbaInsurance.D")
    rep.check(d["LIMIT_2027"] == 800000 and d["MIN_WAGE_2027"] == 10700 and d["MIN_WAGE_2026"] == 10320, "엔진: 상수 80만원·최저시급 10,700·10,320", str(d)[:160])
    rep.check(d["PREM_EE"] == 0.009 and d["PREM_ER"] == 0.009 and d["STAB_PUB"] == 0.0025, "엔진: 요율 0.9%·0.9%·0.25%")
    rep.check(d["BEN_LOW_2027"] == 68480 and d["BEN_HIGH_2027"] == 68100 and d["BEN_LOW_2026"] == 66048, "엔진: 구직급여 하한·상한 상수")
    print(f"  · 엔진 대조: 월 보수 {n_pay} · 판정 {len(cases)} · 합산 기한 {len(dmonths)} · 상수 11")


# ── 브라우저 검사 ─────────────────────────────────────────────────────────
class Server(socketserver.TCPServer):
    allow_reuse_address = True


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def goto_retry(pg, url, **kw):
    last = None
    for _ in range(4):
        try:
            return pg.goto(url, **kw)
        except Exception as e:  # noqa: BLE001
            last = e
            pg.wait_for_timeout(1500)
    raise last


def txt(pg, sel):
    try:
        return pg.inner_text(sel)
    except Exception:  # noqa: BLE001
        return ""


def browser_checks(base: str, rep: Report, live: bool):
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-color-profile=srgb"])
        ctx = b.new_context(viewport={"width": 1440, "height": 950}, device_scale_factor=1, locale="ko-KR")
        pg = ctx.new_page()
        errs, hosts = [], set()

        def on_req(r):
            m = re.match(r"https?://([^/]+)", r.url)
            if m:
                hosts.add(m.group(1).split(":")[0])
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", on_req)
        goto_retry(pg, base, wait_until="load")
        pg.wait_for_timeout(1100)

        rep.check(not errs, "브라우저: 콘솔·페이지 오류 0", str(errs[:3]))
        allowed_hosts = {"127.0.0.1", "cdn.jsdelivr.net", "alba.pickteller.com"}
        ext = hosts - allowed_hosts
        rep.check(not ext, "브라우저: 외부 요청은 웹폰트뿐", str(sorted(ext)))

        # ── 엔진 전수 대조 ──
        engine_checks(pg, rep)

        st0 = pg.evaluate("window.AlbaInsurance.state()")
        rep.check(st0.get("wage") == 15500 and st0.get("hours") == 12 and st0.get("jobs") == "1"
                  and st0.get("holiday") == "auto" and st0.get("longTerm") == "no", "기본 상태: 시급 15,500원 · 주 12시간 · 1곳", str(st0))

        # ── 기본 화면 ──
        rep.check("2026 제외" in txt(pg, "#v-main") and "2027" in txt(pg, "#v-main") and "가입" in txt(pg, "#v-main"),
                  "기본: 판정 '2026 제외 → 2027 가입'", txt(pg, "#v-main"))
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald", "기본: 결과 톤 emerald")
        vsub = txt(pg, "#v-sub")
        rep.check("808,214원" in vsub and "8,214원" in vsub and "주 15시간 미만" in vsub and "새로 가입" in vsub,
                  "기본: 이유에 월 보수·초과액·신규 가입", vsub[:160])
        vch = txt(pg, "#v-chips")
        rep.check("2026: 제외" in vch and "2027: 가입" in vch and "월 보수 808,214원" in vch and "80만원 +8,214원" in vch,
                  "기본: 결과 칩 4개", vch.replace("\n", " | "))
        rep.check(txt(pg, "#k-pay").strip() == "808,214원" and "12h" in txt(pg, "#k-pay-s") and "주휴 없음" in txt(pg, "#k-pay-s"),
                  "기본: KPI 월 보수 808,214원", txt(pg, "#k-pay") + " / " + txt(pg, "#k-pay-s"))
        rep.check(txt(pg, "#k-gap").strip() == "8,214원 초과" and "kpi hi" in (pg.get_attribute("#k-gap-box", "class") or ""),
                  "기본: KPI 80만원 8,214원 초과", txt(pg, "#k-gap"))
        rep.check(txt(pg, "#k-ee").strip() == "7,274원" and "0.9%" in txt(pg, "#k-ee-s"), "기본: KPI 내 고용보험료 7,274원", txt(pg, "#k-ee"))
        rep.check(txt(pg, "#k-er").strip() == "9,295원" and "1.15" not in txt(pg, "#k-er-s") and "0.25%" in txt(pg, "#k-er-s"),
                  "기본: KPI 사업주 부담 9,295원", txt(pg, "#k-er") + " / " + txt(pg, "#k-er-s"))

        rep.check("is-no" in (pg.get_attribute("#door-2026", "class") or "") and txt(pg, "#d26-status").strip().startswith("제외"), "기본: 2026 카드 제외", txt(pg, "#d26-status"))
        rep.check("is-ok" in (pg.get_attribute("#door-2027", "class") or "") and txt(pg, "#d27-status").strip().startswith("가입"), "기본: 2027 카드 가입", txt(pg, "#d27-status"))
        rep.check(pg.locator("#d26-rows .gate-row").count() == 3 and pg.locator("#d27-rows .gate-row").count() == 2, "기본: 조건 행 3 · 2")
        d26 = txt(pg, "#d26-rows")
        rep.check("15시간 미만" in d26 and "60시간 미만" in d26 and "2026년에는 보지 않아요" in d26 and "52.1시간" in d26, "기본: 2026 조건 행 내용", d26[:160])
        d27 = txt(pg, "#d27-rows")
        rep.check("808,214원" in d27 and "8,214원 초과" in d27 and "80만원 이상" in d27 and "주휴 없음" in d27, "기본: 2027 조건 행 내용", d27[:160])
        rep.check("주 15시간·월 60시간" in txt(pg, "#d26-foot") or "제3조①" in txt(pg, "#d26-foot"), "기본: 2026 카드 근거")
        rep.check("공포 전" in txt(pg, "#d27-foot") and "예고안" in txt(pg, "#d27-foot"), "기본: 2027 카드 예고안 라벨", txt(pg, "#d27-foot")[:120])

        prem = txt(pg, "#prem-boxes")
        rep.check("7,274원" in prem and "2,021원" in prem and "16,569원" in prem and "0.9%" in prem and "0.25%" in prem, "기본: 보험료 상자", prem.replace("\n", " | ")[:220])
        rep.check("8,082원" in txt(pg, "#prem-note") and "10,103원" in txt(pg, "#prem-note"), "기본: 인상안 보험료 안내(8,082·10,103)", txt(pg, "#prem-note")[:160])
        rep.check("2곳 이상" in txt(pg, "#combine-body") and "2027-02-01 ~ 2027-04-30" in txt(pg, "#combine-body"), "기본: 합산 안내(1곳일 때 예시 기한)")

        # ── 세부 조건 열기 ──
        rep.check(pg.locator("#detail-box").get_attribute("open") is None, "세부 조건: 기본 접힘")
        pg.click("#detail-box > summary"); pg.wait_for_timeout(250)
        rep.check(pg.locator("#detail-box").get_attribute("open") is not None, "세부 조건: 클릭하면 펼침")
        rep.check(pg.locator("#detail-box .opt[data-holiday]").count() == 3 and pg.locator("#detail-box .opt[data-longterm]").count() == 2
                  and pg.locator("#detail-box .opt[data-daily]").count() == 2 and pg.locator("#detail-box .opt[data-senior]").count() == 2
                  and pg.locator("#detail-box .opt[data-prior]").count() == 2 and pg.locator("#combine-month").count() == 1,
                  "세부 조건: 주휴 3 · 3개월 2 · 일용 2 · 65세 2 · 기존가입 2 · 합산월 1")
        rep.check(pg.locator("#jobs2-fields").is_hidden() and pg.locator("#combine-month-wrap").is_hidden(), "세부 조건: 1곳일 때 투잡 입력 숨김")

        # ── 조작: 최저시급·12시간 → 2026 제외·2027 제외 ──
        pg.click('.qchip[data-wage="10700"]'); pg.wait_for_timeout(200)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "slate" and "2026 제외" in txt(pg, "#v-main") and "제외" in txt(pg, "#v-main"),
                  "조작: 최저시급·12시간 → 2026 제외·2027 제외", txt(pg, "#v-main"))
        rep.check(txt(pg, "#k-pay").strip() == "557,929원" and txt(pg, "#k-gap").strip() == "242,071원 부족" and "kpi warn" in (pg.get_attribute("#k-gap-box", "class") or ""),
                  "조작: 월 보수 557,929원 · 242,071원 부족", txt(pg, "#k-pay") + " / " + txt(pg, "#k-gap"))
        rep.check(pg.input_value("#wage") == "10700" and pg.get_attribute('.qchip[data-wage="10700"]', "aria-pressed") == "true", "조작: 시급 입력·칩 반영")

        # ── 조작: 주 15시간 → 주휴 포함 836,893 → 2026·2027 가입 ──
        pg.click('.qchip[data-hours="15"]'); pg.wait_for_timeout(220)
        rep.check(txt(pg, "#k-pay").strip() == "836,893원" and "주휴 포함" in txt(pg, "#k-pay-s"), "조작: 주 15시간 → 주휴 포함 836,893원", txt(pg, "#k-pay") + " / " + txt(pg, "#k-pay-s"))
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald" and "2026 가입" in txt(pg, "#v-main") and "가입" in txt(pg, "#v-main"),
                  "조작: 주 15시간 → 2026·2027 가입", txt(pg, "#v-main"))
        rep.check("주휴 포함" in txt(pg, "#v-chips"), "조작: 결과 칩 '주휴 포함'")

        # ── 조작: 주휴 못 받음(5인 미만) → 697,411 → 2026 가입 → 2027 제외 ──
        pg.click('.opt[data-holiday="no"]'); pg.wait_for_timeout(220)
        rep.check(txt(pg, "#k-pay").strip() == "697,411원" and "주휴 없음" in txt(pg, "#k-pay-s"), "조작: 주휴 없음 → 697,411원", txt(pg, "#k-pay"))
        rep.check(pg.get_attribute("#verdict", "data-tone") == "coral" and "2026 가입" in txt(pg, "#v-main") and "제외" in txt(pg, "#v-main"),
                  "조작: 주 15시간·주휴 없음 → 2026 가입 → 2027 제외", txt(pg, "#v-main"))
        rep.check("102,589원" in txt(pg, "#v-sub"), "조작: 부족액 102,589원 표시", txt(pg, "#v-sub")[:160])

        # ── 조작: 3개월 이상 계속 근무 → 보수 무관 가입 ──
        pg.click('.opt[data-longterm="yes"]'); pg.wait_for_timeout(220)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald" and "2026 가입" in txt(pg, "#v-main"), "조작: 3개월 이상 → 2026·2027 가입", txt(pg, "#v-main"))
        rep.check("3개월 이상 계속 근로" in txt(pg, "#v-chips"), "조작: 결과 칩 '3개월 이상 계속 근로'", txt(pg, "#v-chips").replace("\n", " | "))
        pg.click('.opt[data-longterm="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 기존 가입자(경과조치) ──
        pg.click('.opt[data-prior="yes"]'); pg.wait_for_timeout(220)
        rep.check("경과조치" in txt(pg, "#v-main") and "유지" in txt(pg, "#v-main"), "조작: 기존 가입자 → 경과조치 유지", txt(pg, "#v-main"))
        rep.check(txt(pg, "#d27-status").strip().startswith("유지"), "조작: 2027 카드 '유지'", txt(pg, "#d27-status"))
        pg.click('.opt[data-prior="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 일용근로자 ──
        pg.click('.opt[data-daily="yes"]'); pg.wait_for_timeout(220)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald" and "가입" in txt(pg, "#v-main"), "조작: 일용근로자 → 가입", txt(pg, "#v-main"))
        rep.check("일용근로자" in txt(pg, "#v-chips"), "조작: 결과 칩 '일용근로자'")
        pg.click('.opt[data-daily="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 65세 이후 신규 ──
        pg.click('.opt[data-senior="yes"]'); pg.wait_for_timeout(220)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "coral" and "65세" in txt(pg, "#v-main") and "제외" in txt(pg, "#v-main"),
                  "조작: 65세 이후 신규 → 제외", txt(pg, "#v-main"))
        rep.check(txt(pg, "#d26-status").strip().startswith("제외") and txt(pg, "#d27-status").strip().startswith("제외"), "조작: 65세 → 두 카드 제외")
        pg.click('.opt[data-senior="no"]'); pg.wait_for_timeout(150)

        # ── 조작: 초기화 후 투잡 ──
        pg.click("#reset"); pg.wait_for_timeout(250)
        rep.check(pg.input_value("#wage") == "15500" and pg.input_value("#hours") == "12" and "가입" in txt(pg, "#v-main"),
                  "초기화: 기본 예시값 복귀", pg.input_value("#wage"))
        pg.click('.qchip[data-wage="15000"]'); pg.wait_for_timeout(200)
        pg.click('.opt[data-jobs="2"]'); pg.wait_for_timeout(250)
        rep.check(pg.locator("#jobs2-fields").is_visible() and pg.locator("#combine-month-wrap").is_visible(), "투잡: 두 번째 일자리 입력 표시")
        rep.check(txt(pg, "#k-pay").strip() == "1,199,286원", "투잡: 합계 1,199,286원 (782,143 + 417,143)", txt(pg, "#k-pay"))
        rep.check(pg.get_attribute("#verdict", "data-tone") == "amber" and "합산 신청" in txt(pg, "#v-main"), "투잡: 합산 신청 시 가입", txt(pg, "#v-main"))
        cb = txt(pg, "#combine-body")
        rep.check("782,143원 + 417,143원 = 1,199,286원" in cb and "2027-02-01 ~ 2027-04-30" in cb and "2027년 1월" in cb, "투잡: 합산액·신청 기간", cb.replace("\n", " ")[:220])
        rep.check("신청 2027-02-01 ~ 2027-04-30" in txt(pg, "#v-chips"), "투잡: 결과 칩 신청 기한")
        # 합산 대상 달 변경 → 기한 자동 계산
        pg.fill("#combine-month", "2027-07"); pg.dispatch_event("#combine-month", "change"); pg.wait_for_timeout(250)
        rep.check("2027-08-01 ~ 2027-10-31" in txt(pg, "#combine-body") and "2027년 7월" in txt(pg, "#combine-body"), "투잡: 대상 달 2027-07 → 2027-08-01~2027-10-31", txt(pg, "#combine-body")[:200])
        pg.fill("#combine-month", "2027-01"); pg.dispatch_event("#combine-month", "change"); pg.wait_for_timeout(200)
        # 두 번째 일자리 시급을 올려 20시간 → 한 곳이 80만원 넘으면 가입
        pg.fill("#wage2", "20000"); pg.fill("#hours2", "20"); pg.wait_for_timeout(250)
        rep.check(pg.get_attribute("#verdict", "data-tone") == "emerald" and "2026 가입" in txt(pg, "#v-main"), "투잡: 두 번째 일자리 80만원 이상 → 2026·2027 가입", txt(pg, "#v-main"))
        rep.check(txt(pg, "#k-pay").strip() == "2,867,857원", "투잡: 합계 2,867,857원 (782,143 + 2,085,714)", txt(pg, "#k-pay"))
        # 2곳 모두 15시간 이상·80만원 미만 → 2026 가입 · 2027 합산
        pg.fill("#wage2", "10700"); pg.fill("#hours2", "16"); pg.wait_for_timeout(200)
        pg.click('.opt[data-holiday="no"]'); pg.wait_for_timeout(250)
        rep.check("합산 신청" in txt(pg, "#v-main") and "두 곳 합계" in txt(pg, "#v-main"), "투잡: 둘 다 15시간 이상·보수 미달 → 2027 합산", txt(pg, "#v-main"))
        rep.check(txt(pg, "#d26-status").strip().startswith("가입"), "투잡: 2026 카드 가입(둘째 일자리 16시간)", txt(pg, "#d26-status"))
        rep.check(txt(pg, "#k-pay").strip() == "1,526,048원", "투잡: 합계 1,526,048원 (782,143 + 743,905)", txt(pg, "#k-pay"))
        pg.click('.opt[data-holiday="auto"]'); pg.click("#reset"); pg.wait_for_timeout(250)
        rep.check(pg.locator("#jobs2-fields").is_hidden(), "초기화: 투잡 입력 다시 숨김")

        # ── 공유 텍스트 ──
        share = pg.evaluate("window.AlbaInsurance.shareText()")
        rep.check("[알바보험돋보기]" in share and "2026 제외 → 2027 가입" in share and "시급 15,500원 · 주 12시간 · 일자리 1곳" in share
                  and "월 보수(비과세 제외): 808,214원 (80만원 +8,214원)" in share and "2026 (주 15시간·월 60시간): 제외" in share
                  and "2027 (월 보수 80만원·시행령 공포 전): 가입" in share and "근로자 7,274원 · 사업주 9,295원" in share
                  and "확인일 2026-12-23" in share and SITE_URL in share, "공유: 공유 텍스트 내용", share[:200])
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        pg.click("#share-btn"); pg.wait_for_timeout(350)
        rep.check("복사했어요" in txt(pg, "#toast"), "공유: 복사 버튼 토스트", txt(pg, "#toast"))
        try:
            clip = pg.evaluate("navigator.clipboard.readText()")
            rep.check("[알바보험돋보기]" in clip, "공유: 클립보드에 공유 텍스트", clip[:40])
        except Exception:  # noqa: BLE001
            rep.check(True, "공유: 클립보드 읽기 건너뜀(브라우저 제한)")

        # ── 인쇄 ──
        pg.evaluate("(() => { window.__printed = 0; window.print = function () { window.__printed += 1; }; return typeof window.print; })()")
        pg.click("#print-btn"); pg.wait_for_timeout(180)
        rep.check(pg.evaluate("window.__printed") == 1, "인쇄: A4 인쇄 버튼이 window.print 호출", str(pg.evaluate("window.__printed")))
        pg.click("#print-btn2"); pg.wait_for_timeout(180)
        rep.check(pg.evaluate("window.__printed") == 2, "인쇄: 체크리스트 A4 인쇄 버튼", str(pg.evaluate("window.__printed")))

        # ── 체크리스트 ──
        rep.check(pg.locator(".checklist input[type=checkbox]").count() == 8, "체크리스트: 8항목", str(pg.locator(".checklist input[type=checkbox]").count()))
        rep.check(txt(pg, "#cl-count").strip() == "0 / 8 완료", "체크리스트: 초기 0 / 8", txt(pg, "#cl-count"))
        pg.check("#cl3"); pg.wait_for_timeout(120)
        pg.check("#cl4"); pg.wait_for_timeout(120)
        rep.check(txt(pg, "#cl-count").strip() == "2 / 8 완료", "체크리스트: 2개 체크 → 2 / 8", txt(pg, "#cl-count"))
        pg.reload(wait_until="load"); pg.wait_for_timeout(800)
        rep.check(pg.is_checked("#cl3") and pg.is_checked("#cl4") and txt(pg, "#cl-count").strip() == "2 / 8 완료",
                  "체크리스트: 새로고침 후 유지(localStorage)", txt(pg, "#cl-count"))
        pg.click("#cl-reset"); pg.wait_for_timeout(150)
        rep.check(txt(pg, "#cl-count").strip() == "0 / 8 완료" and not pg.is_checked("#cl3"), "체크리스트: 비우기", txt(pg, "#cl-count"))

        # ── 섹션·FAQ·출처·면책 ──
        rep.check(pg.locator("#faq details").count() == 12, "FAQ: 12개 질문", str(pg.locator("#faq details").count()))
        pg.evaluate("document.querySelectorAll('#faq details').forEach(d => d.open = true)")
        pg.wait_for_timeout(200)
        faq = txt(pg, "#faq")
        rep.check(all(x in faq for x in ["2027년 1월 1일", "공포 기록이 없어요", "비과세", "15,343원", "3개월 이상", "일용근로자", "65세",
                                          "보수 합산", "0.9%", "68,480원", "2027-03-15", "국민연금·건강보험"]), "FAQ: 주요 질문 포함")
        cmp_txt = txt(pg, "#compare")
        rep.check(all(x in cmp_txt for x in ["15시간 미만", "60시간 미만", "월 보수 80만원", "제21473호", "예고안", "경과조치", "1.8%", "2.0%",
                                              "2027-03-15", "국민연금·건강보험", "공포 기록 없음"]), "비교표: 핵심 내용")
        line_txt = txt(pg, "#line")
        rep.check(all(x in line_txt for x in ["557,929", "782,143", "800,028", "808,214", "1,042,857", "836,893", "1,115,857", "1,673,786",
                                               "15,343", "697,411", "17.21시간"]), "80만원 선: 표 숫자")
        prem_txt = txt(pg, "#premium")
        rep.check(all(x in prem_txt for x in ["0.9%", "1.15%", "0.25%", "0.45%", "0.65%", "0.85%", "7,200원", "9,200원", "2027-03-15",
                                               "다음 달 말일", "매월 10일", "2.0%"]), "보험료·신고 섹션: 숫자")
        src_txt = txt(pg, "#sources")
        rep.check(all(x in src_txt for x in ["법률 제21473호", "제2026-357호", "제2026-60호", "제2026-450호", "제2026-446호",
                                              "대통령령 제36588호", "대통령령 제35935호", "고용24", "2026-12-23"]), "출처: 출처 표 확인일·번호")
        rep.check(pg.locator("#sources a").count() >= 16, "출처: 링크 수", str(pg.locator("#sources a").count()))
        notice = txt(pg, "#notice")
        rep.check("고용노동부·근로복지공단의 공식 서비스가 아닌 참고용 판정" in notice and "확정되지 않은 항목" in notice and "입법예고안은 바뀔 수 있어요" in notice,
                  "면책: 고지·미확정 항목 명시")
        rep.check(pg.locator(".pf-family .pf-tool").count() == 23 and pg.locator(".pf-family .pf-tool.is-here").count() == 1, "패밀리 바: 23칩 · is-here 1개")
        # 패밀리 칩 이름 말줄임 0 (넘친 칩 텍스트 검사)
        ell = pg.evaluate("""() => Array.from(document.querySelectorAll('.pf-family .pf-txt b, .pf-family .pf-txt i'))
            .filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.textContent)""")
        rep.check(not ell, "패밀리 바: 칩 글자 말줄임 0 (1440)", str(ell))

        # ── 글꼴 ──
        fam = pg.evaluate("getComputedStyle(document.body).fontFamily")
        rep.check("Pretendard" in fam, "글꼴: 본문 Pretendard 계열", fam[:60])
        ctx.close()

        # ── 폭별 넘침·겹침 검사 ──
        widths = [320, 360, 390, 768, 1280, 1440]
        for w in widths:
            c = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950}, device_scale_factor=1,
                              locale="ko-KR", is_mobile=w < 700, has_touch=w < 700)
            p2 = c.new_page()
            e2 = []
            p2.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
            p2.on("pageerror", lambda e2e: e2.append(str(e2e)))
            goto_retry(p2, base, wait_until="load")
            p2.wait_for_timeout(900)
            sw = p2.evaluate("document.documentElement.scrollWidth")
            iw = p2.evaluate("window.innerWidth")
            rep.check(sw <= iw, f"폭 {w}px: 가로 넘침 0 (scrollWidth {sw} ≤ {iw})")
            rep.check(not e2, f"폭 {w}px: 콘솔 오류 0", str(e2[:2]))
            overflow = p2.evaluate("""() => {
              const out = [];
              document.querySelectorAll('body *').forEach(el => {
                if (el.closest('.sources-wrap') || el.closest('.cmp-wrap') || el.closest('.hero-art') || el.classList.contains('skip')) return;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden') return;
                const r = el.getBoundingClientRect();
                if (r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1)) {
                  out.push((el.id ? '#' + el.id : (typeof el.className === 'string' && el.className ? '.' + el.className.split(' ')[0] : el.tagName)) + ':' + Math.round(r.left) + '..' + Math.round(r.right));
                }
              });
              return out.slice(0, 10);
            }""")
            rep.check(not overflow, f"폭 {w}px: 화면 밖으로 나간 요소 0", str(overflow))
            overlap = p2.evaluate("""() => {
              const groups = ['.top-in > *', '.step-head > *', '.kpis > .kpi', '.opt-grid.two > .opt', '.opt-grid.three > .opt',
                '.tl-grid > .tl-card', '.prep-grid > .pcard', '.foot-links > a', '.doors > .door', '.calc-grid > .calc-box'];
              const bad = [];
              groups.forEach(sel => {
                const els = Array.from(document.querySelectorAll(sel)).filter(el => {
                  const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
                  return r.width > 0 && r.height > 0 && cs.display !== 'none';
                });
                for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
                  const a = els[i].getBoundingClientRect(), b = els[j].getBoundingClientRect();
                  const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                  const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                  if (ox > 2 && oy > 2) bad.push(sel + '#' + i + '×' + j);
                }
              });
              return bad.slice(0, 10);
            }""")
            rep.check(not overlap, f"폭 {w}px: 주요 요소 겹침 0", str(overlap))
            rep.check(p2.locator(".hero h1").is_visible() and p2.locator("#form").is_visible() and p2.locator("#result").is_visible(),
                      f"폭 {w}px: 히어로·입력·결과 표시")
            btn = p2.locator(".top .btn.sm").bounding_box()
            rep.check(btn is not None and btn["x"] + btn["width"] <= w + 1, f"폭 {w}px: 상단 버튼 화면 안", str(btn))
            hdr = p2.evaluate("""() => Array.from(document.querySelectorAll('.step-head')).map(h => {
              const n = h.querySelector('.step-n').getBoundingClientRect();
              const t = h.querySelector('h3').getBoundingClientRect();
              return Math.abs((n.top + n.height/2) - (t.top + t.height/2));
            })""")
            rep.check(max(hdr) <= 6, f"폭 {w}px: 단계 번호·제목 세로 정렬", str(hdr))
            clip = p2.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('.kpi, .calc-box, .door').forEach(box => {
                const br = box.getBoundingClientRect();
                box.querySelectorAll('.v, b, .gate-v').forEach(el => {
                  const r = el.getBoundingClientRect();
                  if (r.width > 0 && (r.right > br.right + 1.5 || r.left < br.left - 1.5)) bad.push((box.className.split(' ')[0]) + ':' + (el.id || el.textContent.slice(0, 12)));
                });
              });
              return bad.slice(0, 8);
            }""")
            rep.check(not clip, f"폭 {w}px: 카드 안 값 잘림 0", str(clip))
            ell2 = p2.evaluate("""() => Array.from(document.querySelectorAll('.pf-family .pf-txt b, .pf-family .pf-txt i'))
              .filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.textContent)""")
            rep.check(not ell2, f"폭 {w}px: 패밀리 칩 말줄임 0", str(ell2))
            c.close()

        # ── 다크모드 시뮬레이션 ──
        for w in (390, 1440):
            c = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950}, device_scale_factor=1,
                              locale="ko-KR", color_scheme="dark", is_mobile=w < 700, has_touch=w < 700)
            p3 = c.new_page()
            e3 = []
            p3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
            p3.on("pageerror", lambda e3e: e3.append(str(e3e)))
            goto_retry(p3, base, wait_until="load")
            p3.wait_for_timeout(800)
            bg = p3.evaluate("getComputedStyle(document.body).backgroundColor")
            rep.check(bg == "rgb(244, 242, 236)", f"다크모드 {w}px: 배경 유지", bg)
            h1c = p3.evaluate("getComputedStyle(document.querySelector('.hero h1')).color")
            rep.check(h1c == "rgb(255, 255, 255)", f"다크모드 {w}px: 히어로 제목 흰색 유지", h1c)
            opt = p3.evaluate("getComputedStyle(document.querySelector('.opt:not(.is-on)')).backgroundColor")
            rep.check(opt == "rgb(255, 255, 255)", f"다크모드 {w}px: 입력 옵션 흰 배경 유지", opt)
            pan = p3.evaluate("getComputedStyle(document.querySelector('.panel')).backgroundColor")
            rep.check(pan == "rgb(255, 255, 255)", f"다크모드 {w}px: 패널 흰 배경 유지", pan)
            rep.check(p3.evaluate("document.documentElement.scrollWidth") <= w, f"다크모드 {w}px: 가로 넘침 0")
            rep.check(not e3, f"다크모드 {w}px: 콘솔 오류 0", str(e3[:2]))
            c.close()

        # ── 강제 반전(forced-colors) ──
        c = b.new_context(viewport={"width": 390, "height": 900}, device_scale_factor=1, locale="ko-KR",
                          color_scheme="dark", forced_colors="active", is_mobile=True, has_touch=True)
        p4 = c.new_page()
        goto_retry(p4, base, wait_until="load")
        p4.wait_for_timeout(700)
        rep.check(p4.evaluate("document.documentElement.scrollWidth") <= 390, "강제 반전 390px: 가로 넘침 0")
        rep.check("2027" in txt(p4, "#v-main"), "강제 반전 390px: 판정 정상", txt(p4, "#v-main"))
        c.close()

        # ── 인쇄 PDF ──
        try:
            pdf_path = SHOTS / ("print_live.pdf" if live else "print_local.pdf")
            SHOTS.mkdir(exist_ok=True)
            c = b.new_context(viewport={"width": 1280, "height": 950}, locale="ko-KR")
            p5 = c.new_page()
            goto_retry(p5, base, wait_until="load")
            p5.wait_for_timeout(900)
            p5.emulate_media(media="print")
            rep.check(p5.locator(".top").is_hidden() and p5.locator("#form").is_hidden(), "인쇄: 상단·입력폼 숨김")
            rep.check(p5.locator(".print-head").is_visible() and p5.locator("#result").is_visible(), "인쇄: 머리말·결과 표시")
            rep.check(p5.locator(".pf-family").is_hidden() and p5.locator("#faq").is_hidden() and p5.locator("#detail-box").is_hidden(), "인쇄: 패밀리 바·FAQ·세부 조건 숨김")
            rep.check("공식 서비스 아님" in txt(p5, ".print-head"), "인쇄: 머리말 면책 고지")
            p5.pdf(path=str(pdf_path), format="A4", print_background=True)
            rep.check(pdf_path.exists() and pdf_path.stat().st_size > 15000, "인쇄: A4 PDF 생성", str(pdf_path.stat().st_size if pdf_path.exists() else 0))
            c.close()
        except Exception as ex:  # noqa: BLE001
            rep.check(False, "인쇄: A4 PDF 생성", repr(ex))

        # ── 라이브 자산 ──
        if live:
            for rel in ["assets/app.css", "assets/app.js", "assets/favicon.svg", "assets/og.png", "robots.txt", "sitemap.xml"]:
                try:
                    with urllib.request.urlopen(base + rel, timeout=30) as r:
                        rep.check(r.status == 200, f"라이브 자산: {rel} HTTP 200", str(r.status))
                except Exception as ex:  # noqa: BLE001
                    rep.check(False, f"라이브 자산: {rel}", repr(ex))
        for rel in ["assets/og.png", "sitemap.xml", "robots.txt", "assets/favicon.svg"]:
            rep.check((ROOT / rel).exists(), f"로컬 산출물 존재: {rel}")

        b.close()


def main() -> int:
    args = sys.argv[1:]
    live = "--live" in args
    base = LIVE
    if live:
        idx = args.index("--live")
        if len(args) > idx + 1 and args[idx + 1].startswith("http"):
            base = args[idx + 1]
        if not base.endswith("/"):
            base += "/"
    rep = Report()
    if live:
        last = None
        html = ""
        for _ in range(5):
            try:
                with urllib.request.urlopen(base, timeout=30) as r:
                    html = r.read().decode("utf-8", "replace")
                    rep.check(r.status == 200, "라이브: HTTP 200", str(r.status))
                last = None
                break
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(2)
        if last is not None:
            rep.check(False, "라이브: HTML 가져오기", repr(last))
    else:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
    static_checks(html, rep)

    httpd = None
    if live:
        browser_checks(base, rep, True)
    else:
        httpd = serve()
        try:
            browser_checks(f"http://127.0.0.1:{PORT}/index.html", rep, False)
        finally:
            httpd.shutdown()

    print(f"\n{'[LIVE] ' if live else '[LOCAL] '}{base}")
    print(f"PASS {rep.passed} / FAIL {len(rep.failed)}")
    for f in rep.failed[:100]:
        print("  FAIL:", f)
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
