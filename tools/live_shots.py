#!/usr/bin/env python3
"""라이브(https://hjj33776-lgtm.github.io/alba-insurance/) PC 1440 · 모바일 390 · 다크모드 스크린샷."""
import os, pathlib
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
URL = "https://hjj33776-lgtm.github.io/alba-insurance/"


def goto(pg):
    last = None
    for _ in range(6):
        try:
            return pg.goto(URL, wait_until="load")
        except Exception as e:  # noqa: BLE001
            last = e
            pg.wait_for_timeout(2000)
    raise last


with sync_playwright() as p:
    b = p.chromium.launch(args=["--force-color-profile=srgb"])
    for w in (1440, 390):
        ctx = b.new_context(viewport={"width": w, "height": 950 if w >= 700 else 900}, device_scale_factor=1,
                            locale="ko-KR", is_mobile=w < 700, has_touch=w < 700)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        goto(pg)
        pg.wait_for_timeout(1300)
        pg.screenshot(path=str(SHOTS / f"live_{w}_top.png"))
        pg.evaluate("document.querySelector('#scan').scrollIntoView()")
        pg.wait_for_timeout(800)
        pg.screenshot(path=str(SHOTS / f"live_{w}_scan.png"))
        pg.locator("#result").screenshot(path=str(SHOTS / f"live_{w}_result.png"))
        for sec, name in [("#compare", "compare"), ("#line", "line"), ("#premium", "premium"), ("#prepare", "prep")]:
            pg.evaluate(f"document.querySelector('{sec}').scrollIntoView()")
            pg.wait_for_timeout(650)
            pg.screenshot(path=str(SHOTS / f"live_{w}_{name}.png"))
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(700)
        pg.screenshot(path=str(SHOTS / f"live_{w}_foot.png"))
        print(f"live {w}px scrollWidth={pg.evaluate('document.documentElement.scrollWidth')} title={pg.title()!r} errors={errs[:2]}")
        ctx.close()
    # 다크모드 (모바일 390)
    ctx = b.new_context(viewport={"width": 390, "height": 900}, device_scale_factor=1, locale="ko-KR",
                        color_scheme="dark", is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    goto(pg)
    pg.wait_for_timeout(1100)
    pg.screenshot(path=str(SHOTS / "live_390_dark.png"))
    pg.evaluate("document.querySelector('#scan').scrollIntoView()")
    pg.wait_for_timeout(800)
    pg.screenshot(path=str(SHOTS / "live_390_dark_scan.png"))
    pg.locator("#result").screenshot(path=str(SHOTS / "live_390_dark_result.png"))
    print("live dark 390px body-bg=", pg.evaluate("getComputedStyle(document.body).backgroundColor"), "errors=", errs[:2])
    ctx.close()
    b.close()
