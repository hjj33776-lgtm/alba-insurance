#!/usr/bin/env python3
"""OG 이미지(1200×630) 생성 — assets/og.png"""
import os, pathlib, sys
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ["FONTCONFIG_FILE"] = "/workspace/work/venture/fonts.conf"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from brand_marks import mark  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>
*{{box-sizing:border-box}} body{{margin:0;width:1200px;height:630px;font-family:"Pretendard Variable",Pretendard,sans-serif;
 background:radial-gradient(80% 100% at 96% 0%,rgba(147,168,255,.30),transparent 55%),radial-gradient(60% 90% at 0% 100%,rgba(138,201,38,.20),transparent 60%),linear-gradient(150deg,#1D2A5C 0%,#101636 55%,#070A1C 100%);
 color:#fff;padding:54px 62px;display:flex;flex-direction:column;position:relative;overflow:hidden}}
.top{{display:flex;align-items:center;gap:18px}} .top b{{font-size:30px;font-weight:800;letter-spacing:-.02em}}
.top i{{font-style:normal;font-size:14px;letter-spacing:.14em;color:#A9BAFF;font-weight:700}}
h1{{margin:34px 0 0;font-size:74px;line-height:1.12;letter-spacing:-.04em;font-weight:800}}
h1 em{{font-style:normal;background:linear-gradient(100deg,#EAF0FF,#93A8FF 52%,#C4F26B);-webkit-background-clip:text;background-clip:text;color:transparent}}
p{{margin:18px 0 0;font-size:25px;line-height:1.55;color:#C4CEE6;font-weight:560}}
.row{{margin-top:auto;display:flex;gap:14px;align-items:stretch}}
.card{{flex:1;border-radius:20px;padding:18px 22px;border:1px solid rgba(169,186,255,.34);background:rgba(255,255,255,.06)}}
.card .k{{font-size:15px;font-weight:700;color:#A9BAFF;letter-spacing:.04em}}
.card .v{{font-size:34px;font-weight:800;margin-top:4px;letter-spacing:-.02em}}
.card.hi{{background:rgba(138,201,38,.16);border-color:rgba(180,240,74,.55)}} .card.hi .v{{color:#C4F26B}} .card.hi .k{{color:#DDF7B4}}
.badge{{position:absolute;right:62px;top:60px;font-size:9px}}
.badge svg{{width:96px;height:96px}}
</style></head><body>
<div class="badge">{mark('alba', 96, suffix='og')}</div>
<div class="top"><b>알바보험돋보기</b><i>ALBA INSURANCE · 2026 → 2027</i></div>
<h1>알바 고용보험,<br><em>월 80만원</em>이 문턱</h1>
<p>시급·주 근무시간 두 개만 넣으면 2026년(주 15시간)과 2027년(월 보수 80만원) 가입 판정 · 월 보험료 · 투잡 합산 기한까지</p>
<div class="row">
  <div class="card"><div class="k">월 보수 (비과세 제외)</div><div class="v">808,214원</div></div>
  <div class="card"><div class="k">월 보험료 (가입 시)</div><div class="v">근로자 7,274원</div></div>
  <div class="card hi"><div class="k">2026 제외 → 2027 가입</div><div class="v">80만원 +8,214원</div></div>
</div>
</body></html>"""


def main():
    tmp = ROOT / "tools" / "og_alba.html"
    tmp.write_text(HTML, encoding="utf-8")
    out = ROOT / "assets" / "og.png"
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-color-profile=srgb"])
        pg = b.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        pg.goto(tmp.as_uri(), wait_until="load")
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(out))
        b.close()
    print("og.png", out.stat().st_size)


if __name__ == "__main__":
    main()
