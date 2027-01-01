"""Edit names before and during a night with 2, 8 and 16 players. Local stand-in only (?local=1).
python tests/names_test.py <shots folder>"""
import functools, http.server, pathlib, sys, threading
from playwright.sync_api import sync_playwright
root = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/"
bad = []
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok: bad.append(what)
names = lambda tv: tv.evaluate("live().map(p=>p.name)")
def rename(tv, i, new):
    box = tv.locator("#roster input[data-p]").nth(i); box.fill(new); box.press("Tab"); tv.wait_for_timeout(80)
with sync_playwright() as p:
    b = p.chromium.launch()
    for n in (2, 8, 16):
        c = b.new_context(viewport={"width": 1920, "height": 1080}); tv = c.new_page(); errs = []
        tv.on("pageerror", lambda e: errs.append(str(e))); tv.goto(BASE + "index.html?local=1&fast=1")
        press = lambda t: tv.locator("#screen .act button", has_text=t).first.click(timeout=15000)
        def to_roster():
            press("ابدأوا السهرة"); press("لوحة المملكة"); press("قصيرة"); press("على الشاشة"); tv.locator("#roster").wait_for()
        to_roster()
        have = len(names(tv))
        while have < n: tv.click("#roster [data-add='%d']" % (have % 2)); have += 1
        while have > n: tv.locator("#roster [data-del]").last.click(); have -= 1
        for i in range(n): rename(tv, i, f"اسم {i + 1}")
        got = names(tv)
        check(len(got) == n and all(x.startswith("اسم ") for x in got) and len(set(got)) == n, f"{n}: all names changed before the night")
        check(tv.evaluate("document.querySelector('#roster').scrollHeight<=1081 && [...document.querySelectorAll('#roster input, #roster [data-ok]')].every(e=>{const r=e.getBoundingClientRect(); return r.bottom<=1081&&r.top>=0&&r.height>0})"), f"{n}: every name box and the start button are on screen")
        if n == 16: check(tv.locator("#roster [data-add]:not([disabled])").count() == 0 or (tv.click("#roster [data-add='0']") or len(names(tv)) == 16), "16: a 17th player is refused")
        if n == 2: check(tv.locator("#roster [data-del]:not([disabled])").count() == 0 or (tv.locator("#roster [data-del]").first.click() or len(names(tv)) == 2), "2: cannot drop below 2")
        tv.screenshot(path=OUT / f"roster_{n}.png")
        tv.click("#roster [data-ok]")
        for _ in range(10):
            if tv.locator("#screen .act.mmdeal").count(): break
            try:                                            # the buttons slide in, and may be replaced under the click
                for t in ("تخطّوا", "فهمنا"):
                    if tv.locator("#screen .act button", has_text=t).count(): tv.locator("#screen .act button", has_text=t).first.click(timeout=2000); break
            except Exception: pass
            tv.wait_for_timeout(300)
        check(tv.locator("#screen .act.mmdeal").count() == 1, f"{n}: the night reaches the first game choice")
        tv.click("#menuBtn"); tv.locator("#menu .items button", has_text="اللاعبين والفرق").click(); tv.locator("#roster").wait_for()
        rename(tv, 0, "الجديد")
        if n < 16: tv.click("#roster [data-add='0']")
        if n > 2: tv.locator("#roster [data-del]").nth(1).click()
        tv.click("#roster [data-ok]"); tv.wait_for_timeout(300)
        want = names(tv)
        state = tv.evaluate("({p:MMG.S.players.map(x=>x.name), w:Object.keys(MMG.S.wallets).length, keys:new Set(MMG.S.players.map(x=>MMG.key(x))).size})")
        check("الجديد" in want and sorted(state["p"]) == sorted(want) and state["w"] == state["keys"], f"{n}: the board follows the edit during the night ({len(want)} players)")
        tv.reload(); press("كمّلوا السهرة"); tv.wait_for_timeout(700)
        check(sorted(names(tv)) == sorted(want), f"{n}: names kept after closing and reopening the night")
        tv.reload(); to_roster()
        check(sorted(names(tv)) == sorted(want), f"{n}: names offered again next time")
        check(not errs, f"{n}: no page errors {errs[:3]}")
        c.close()
    b.close()
print("FAILED:" if bad else "all passed", bad if bad else "")
