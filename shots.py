#!/usr/bin/env python3
"""로컬 서버 + 스크린샷 (알바보험돋보기).  python3 shots.py [widths...]"""
import functools, http.server, os, pathlib, socketserver, sys, threading

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
SHOTS = ROOT / "screenshots"
PORT = 8991


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


class Server(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def shoot_states(pg, tag):
    """결과 카드 상태별 캡처 (기본·최저시급·주휴없음·3개월·투잡합산·65세)."""
    pg.evaluate("document.querySelector('#scan').scrollIntoView()")
    pg.wait_for_timeout(500)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-default.png"))
    pg.click('.qchip[data-wage="10700"]'); pg.wait_for_timeout(300)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-minwage.png"))
    pg.click('.qchip[data-hours="15"]'); pg.wait_for_timeout(300)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-15h.png"))
    pg.click("#detail-box > summary"); pg.wait_for_timeout(200)
    pg.click('.opt[data-holiday="no"]'); pg.wait_for_timeout(300)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-lost.png"))
    pg.click('.opt[data-longterm="yes"]'); pg.wait_for_timeout(300)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-longterm.png"))
    pg.click('.opt[data-longterm="no"]'); pg.click('.opt[data-holiday="auto"]'); pg.wait_for_timeout(200)
    pg.click("#reset"); pg.wait_for_timeout(250)
    pg.click('.qchip[data-wage="15000"]'); pg.click('.opt[data-jobs="2"]'); pg.wait_for_timeout(300)
    pg.locator("#result").screenshot(path=str(SHOTS / f"{tag}-state-combine.png"))
    pg.click("#reset"); pg.wait_for_timeout(250)
    pg.click("#detail-box > summary"); pg.wait_for_timeout(200)


def main():
    widths = [int(w) for w in sys.argv[1:]] or [320, 360, 390, 768, 1280, 1440]
    SHOTS.mkdir(exist_ok=True)
    httpd = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-color-profile=srgb"])
        for w in widths:
            ctx = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950},
                                device_scale_factor=1, locale="ko-KR",
                                is_mobile=w < 700, has_touch=w < 700)
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(SHOTS / f"w{w}-top.png"))
            pg.evaluate("document.querySelector('#scan').scrollIntoView()")
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(SHOTS / f"w{w}-scan.png"))
            pg.locator("#result").screenshot(path=str(SHOTS / f"w{w}-result.png"))
            for sec, name in [("#compare", "compare"), ("#line", "line"), ("#premium", "premium"),
                              ("#prepare", "prep"), ("#faq", "faq"), ("#sources", "sources")]:
                pg.evaluate(f"document.querySelector('{sec}').scrollIntoView()")
                pg.wait_for_timeout(650)
                pg.screenshot(path=str(SHOTS / f"w{w}-{name}.png"))
            pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            pg.wait_for_timeout(650)
            pg.screenshot(path=str(SHOTS / f"w{w}-foot.png"))
            if w in (390, 1440):
                shoot_states(pg, f"w{w}")
            sw = pg.evaluate("document.documentElement.scrollWidth")
            iw = pg.evaluate("window.innerWidth")
            wide = pg.evaluate("""() => {
              const out = [];
              document.querySelectorAll('body *').forEach(el => {
                if (el.closest('.sources-wrap') || el.closest('.cmp-wrap') || el.closest('.hero-art')) return;
                const r = el.getBoundingClientRect();
                if (r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1)) {
                  out.push((el.id ? '#' + el.id : el.className ? '.' + String(el.className).split(' ')[0] : el.tagName) + ':' + Math.round(r.left) + '..' + Math.round(r.right));
                }
              });
              return out.slice(0, 12);
            }""")
            print(f"{w}px scrollWidth={sw} innerWidth={iw} errors={errs[:3]} overflow={wide}")
            ctx.close()
        # 다크모드 시뮬레이션
        for w in (390, 1440):
            ctx = b.new_context(viewport={"width": w, "height": 900 if w < 700 else 950},
                                device_scale_factor=1, locale="ko-KR", color_scheme="dark",
                                is_mobile=w < 700, has_touch=w < 700)
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
            pg.wait_for_timeout(1000)
            pg.screenshot(path=str(SHOTS / f"w{w}-dark-top.png"))
            pg.evaluate("document.querySelector('#scan').scrollIntoView()")
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(SHOTS / f"w{w}-dark-scan.png"))
            pg.locator("#result").screenshot(path=str(SHOTS / f"w{w}-dark-result.png"))
            pg.evaluate("document.querySelector('#premium').scrollIntoView()")
            pg.wait_for_timeout(650)
            pg.screenshot(path=str(SHOTS / f"w{w}-dark-premium.png"))
            bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
            print(f"dark {w}px body-bg={bg} errors={errs[:3]}")
            ctx.close()
        b.close()
    httpd.shutdown()


if __name__ == "__main__":
    main()
