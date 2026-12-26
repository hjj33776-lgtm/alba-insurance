#!/usr/bin/env python3
"""알바보험돋보기(ALBA INSURANCE) 빌드 — index.src.html + assets + 공방 공통 레이어 → index.html.

사용: python3 work/venture/alba_insurance/build.py
"""
from __future__ import annotations

import datetime
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import pf_mate as M  # noqa: E402
from brand_marks import mark  # noqa: E402

# 커스텀 도메인(alba.pickteller.com) — 카페24 CNAME + GitHub Pages custom domain + Enforce HTTPS.
SITE_URL = "https://alba.pickteller.com/"
HERE = "alba"

# 딸깍공방 패밀리 바 21칩(알바보험돋보기 포함 20개 도구 + 허브) — 20개 사이트 공통.
TOOLS = [
    ("tax", "환급시계", "tax", "TAXCLOCK"),
    ("forms", "서식자판기", "forms", "FORMS"),
    ("quote", "견적방패", "quote", "QUOTE SHIELD"),
    ("payout", "정산저울", "payout", "PAYOUT SCALE"),
    ("seller", "팔면얼마", "seller", "SELLER FEE"),
    ("homeshop", "진짜총액", "homeshop", "REAL PRICE"),
    ("care", "효도영수증", "care", "CARE BENEFIT"),
    ("stay", "요양갈림길", "stay", "CARE FORK"),
    ("pension", "연금 출발선", "pension", "PENSION START"),
    ("chairstack", "ChairStack", "chairstack", "DENTAL STACK"),
    ("lens", "혜택돋보기", "benefit", "BENEFIT LENS"),
    ("saju", "팔자나침반", "saju", "PALJA COMPASS"),
    ("vitals", "건강계기판", "vitals", "VITALS GAUGE"),
    ("imo", "이모딱지", "imo", "IMO DDAKJI"),
    ("exit", "퇴사나침반", "exit", "EXIT COMPASS"),
    ("lighthouse", "간병등대", "lighthouse", "CARE LIGHTHOUSE"),
    ("jeonse", "전세문턱", "jeonse", "JEONSE THRESHOLD"),
    ("customs", "직구통관체크", "customs", "CUSTOMS PASS"),
    ("rental", "보편문턱", "rental", "RENTAL THRESHOLD"),
    ("alba", "알바보험돋보기", "alba", "ALBA INSURANCE"),
    ("relocate", "이전수당", "move", "RELOCATE BENEFIT"),
    ("implant", "임플란트 문턱", "implant", "IMPLANT GATE"),
    ("hub", "딸깍공방", "pickteller.com", "PICKTELLER LAB"),
]

MATE_LINE = ("시급이랑 주 근무시간 두 개만 넣으면 <b>2026년 고용보험(주 15시간·월 60시간)</b>과 "
             "<b>2027년 고용보험(월 보수 80만원)</b> 가입을 한 화면에서 판정해 줄게요! 월 보험료랑 투잡 합산 신청 기한도 계산해 드려요")
MATE_NOTE = ("2026-12-23 18:00 확인 기준 — 고용보험법 제10조(법률 제21473호)는 2027-01-01 시행이 확정이고, "
             "월 보수 80만원은 시행령 개정 예고안(고용노동부 공고 제2026-357호)이라 아직 <b>공포 전</b>이에요. "
             "2027 최저시급은 10,700원(고시 제2026-60호)이에요. 고용노동부·근로복지공단 공식 서비스가 아닌 참고용 판정이에요.")
MATE_WORDS = [
    ("고용보험", "일자리를 잃었을 때 실업급여를 받을 수 있게 하는 사회보험. 근로자와 사업주가 보험료를 나눠 내요. "
              "이 도구는 고용보험만 판정하고, 국민연금·건강보험은 주 15시간 기준 그대로예요."),
    ("실업급여 (구직급여)", "일자리를 잃고 다시 일자리를 찾는 동안 주는 급여. 2027년 1월 1일 이후 이직자의 하한은 "
                        "하루 <b>68,480원</b>, 현행 상한은 <b>68,100원</b>이에요."),
    ("월 보수", "소득세법상 근로소득에서 비과세(식대 등)를 뺀 금액. 주휴수당·연장수당은 들어가요. "
              "2027년 고용보험은 이 금액 <b>80만원</b>으로 가입을 판정해요."),
    ("소정근로시간", "근로계약서에 적힌 ‘일하기로 정한’ 시간. 연장근로(추가로 일한 시간)는 빼고 넣어요."),
    ("주휴수당", "1주 <b>15시간 이상</b> 일하면 받는 유급 휴일 수당(주 40시간 기준 최대 8시간). 보수에 포함돼요. "
              "5인 미만 사업장은 법정 의무가 아니에요."),
    ("월 소정근로시간", "주 소정근로시간 × 4.345(365 ÷ 7 ÷ 12). 2026년 기준은 ‘월 60시간 미만이면 제외’예요."),
    ("주 15시간 기준", "2026년까지 고용보험 가입의 문턱. 1주 15시간 또는 1개월 60시간 미만이면 제외돼요. "
                   "2027년에는 <b>월 보수 80만원</b>으로 바뀌어요."),
    ("월 보수 80만원 기준", "2027-01-01 시행 고용보험법 제10조의 기준을 정한 시행령 개정 예고안(공고 제2026-357호)이에요. "
                       "2026-12-23 기준 <b>공포 전</b>이라 금액이 바뀔 수 있어요."),
    ("3개월 이상 계속 근로", "같은 사업장에서 3개월 이상 계속 일하면 보수·시간과 상관없이 고용보험이 적용돼요(법 제10조②2호)."),
    ("일용근로자", "1개월 미만 동안 고용되는 사람. 보수·시간과 상관없이 고용보험이 적용돼요."),
    ("보수 합산", "두 곳 이상에서 일할 때 보수를 합쳐 80만원 이상이면 <b>본인 신청</b>으로 가입하는 제도(2027 신설). "
              "합산 대상이 되는 달의 다음 달 1일부터 3개월이 되는 달의 말일까지 신청해요."),
    ("경과조치", "2027-01-01 전에 가입한 사람은 기준을 못 채우게 돼도 <b>최초 이직 전까지</b> 종전 기준으로 자격이 유지되는 것(법 부칙 제2조)."),
    ("고용안정·직업능력개발사업", "훈련·고용유지 지원의 재원. 사업주만 150인 미만 <b>0.25%</b> ~ 1,000인 이상·국가·지자체 <b>0.85%</b>를 내요."),
    ("급여기초일액", "구직급여를 계산하는 하루 기준 금액. 기초일액 상한이 113,500원이면 구직급여 상한은 그 60%인 "
                 "<b>68,100원</b>이에요."),
]


def family_bar(indent: str = "    ") -> str:
    rows = [f'{indent}<nav class="pf-family" aria-label="딸깍공방 무료 도구">']
    for key, name, sub, en in TOOLS:
        if key == HERE:
            rows.append(f'{indent}  <a class="pf-tool is-here" aria-current="page" href="./" title="{name} — 알바보험돋보기">')
        elif key == "hub":
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://pickteller.com/" title="딸깍공방 — pickteller.com">')
        else:
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://{sub}.pickteller.com/" title="{name} — {sub}.pickteller.com">')
        rows.append(f'{indent}    <span class="pf-mark" aria-hidden="true">{mark(key, 30, suffix="nav")}</span>')
        rows.append(f'{indent}    <span class="pf-txt"><b>{name}</b><i>{en}</i></span>')
        rows.append(f"{indent}  </a>")
    rows.append(f"{indent}</nav>")
    return "\n".join(rows)


def main() -> int:
    src = (ROOT / "index.src.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "app.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
    mate = M.guide(MATE_LINE, note=MATE_NOTE, c1="#2F45B4", c2="#A9BAFF", sfx="js") + "\n" + \
        M.words(MATE_WORDS, sfx="js", c1="#2F45B4", lead="어려운 용어 14개를 한 줄로 풀었습니다.")
    out = src
    out = out.replace("__SITE_URL__", SITE_URL)
    out = out.replace("__APP_CSS__", css)
    out = out.replace("__PF_MATE_CSS__", M.CSS)
    out = out.replace("__PF_MOTION__", M.MOTION_JS)
    out = out.replace("__APP_JS__", js)
    out = out.replace("<!--PF_MATE-->", '<div class="pf-mate-wrap no-print">\n' + mate + "\n</div>")
    out = out.replace("<!--PF_BRAND_MARK-->", mark(HERE, 34, suffix="hd"))
    out = out.replace("<!--PF_FAMILY-->", family_bar())
    for ph in ("__APP_CSS__", "__APP_JS__", "<!--PF_MATE-->", "<!--PF_FAMILY-->", "<!--PF_BRAND_MARK-->",
               "__PF_MATE_CSS__", "__SITE_URL__"):
        if ph in out:
            raise SystemExit(f"자리표시자 남음: {ph}")
    (ROOT / "index.html").write_text(out, encoding="utf-8")

    # 파비콘은 고유 마크에서 생성(40x40).
    fav = mark(HERE, 40, suffix="fv")
    (ROOT / "assets" / "favicon.svg").write_text(fav, encoding="utf-8")

    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    today = datetime.date.today().isoformat()
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url>\n    <loc>{SITE_URL}</loc>\n    <lastmod>{today}</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>\n</urlset>\n',
        encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    (ROOT / "CNAME").write_text("alba.pickteller.com\n", encoding="utf-8")
    print(f"index.html {len(out)/1024:.1f}KB · 패밀리 칩 {len(TOOLS)}개 · 용어 {len(MATE_WORDS)}개 · SITE_URL {SITE_URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
