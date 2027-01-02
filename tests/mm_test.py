"""Plays whole لوحة المملكة nights with bot phones against the local stand-in (?local=1). Not Firebase, not real phones.
python tests/mm_test.py <shots folder> [players] [short|full] [solo|teams|plain]"""
import functools, http.server, os, pathlib, random, sys, threading, time
from playwright.sync_api import sync_playwright
root = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
N, LEN, MODE = int(sys.argv[2]), sys.argv[3], sys.argv[4]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
REAL = os.environ.get("REAL") == "1"   # the real Firebase project and its access rules, each phone its own sign-in
BASE = f"http://{'localhost' if REAL else '127.0.0.1'}:{srv.server_port}/"
LOCAL = "" if REAL else "local=1&"
NAMES = "تركي نوف منصور دانة ريان سارة فهد لمى سعود هيا بندر شهد ماجد غادة وليد رهف".split()
random.seed(N)
errs, events, seen, over, asked = [], [], set(), set(), {}
TV_STATE = """()=>{const s=document.querySelector('#screen'); const m=s.querySelector('.mm-mid');
 return {h:[...s.querySelectorAll('h1,h2')].map(e=>e.textContent).join(' | '), b:[...s.querySelectorAll('.act button')].map(e=>e.textContent.trim()),
 over: m && s.classList.contains('mm') ? Math.max(m.scrollHeight + (s.querySelector(':scope>.act')?.offsetHeight||0) - s.clientHeight, m.scrollWidth - s.clientWidth) : 0,
 round: (typeof MMG!=='undefined' && MMG) && MMG.S.round, asked: (typeof MMG!=='undefined' && MMG) && Math.max(0,...MMG.S.players.map(p=>p.asked)), tile: [...document.querySelectorAll('.mmtile')].filter(t=>{const w=t.querySelector('.crew'); return w && w.scrollWidth>t.clientWidth+2}).length}}"""
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context()
    def page(url, w, h):
        g = (b.new_context() if REAL else c).new_page(); g.set_viewport_size({"width": w, "height": h})
        g.on("pageerror", lambda e: errs.append(str(e))); g.on("console", lambda m: m.type == "error" and errs.append(m.text)); g.goto(url); return g
    tv = page(BASE + ("index.html" if MODE == "plain" or REAL else "index.html?local=1"), 1920, 1080)
    tv.evaluate("localStorage.clear()"); tv.reload()
    def press(text): tv.locator("#screen .act button", has_text=text).first.click(timeout=15000)
    press("العبوا لوحة المملكة")
    press("العبوا بدون جوالات" if MODE == "plain" else "العبوا بالجوالات")
    press("القصيرة" if False else ("سهرة قصيرة" if LEN == "short" else "سهرة كاملة"))
    phones = []
    if MODE == "plain":
        tv.locator("#screen .act button", has_text="4").first.click(); press("يلا")
    else:
        tv.locator(".code").wait_for(); code = tv.locator(".code").inner_text()
        for i in range(N):
            g = page(f"{BASE}play.html?{LOCAL}r={code}&u=p{i}", *[(390, 844), (360, 740), (375, 667)][i % 3])
            g.locator("#join").wait_for(); g.fill("[data-name='0']", NAMES[i]); g.click(f"[data-hero='0.{i % 8}']"); g.click("#join"); g.locator("#help").wait_for(); phones.append(g)
        tv.wait_for_timeout(500); press("ابدأوا اللعب"); press("فريقين" if MODE == "teams" else "كل لاعب لحاله")
        if MODE == "teams": press("يلا")
    start, last, stuck, shots = time.time(), "", time.time(), 0
    def shot(g, name):
        g.screenshot(path=OUT / f"{name}.png")
    done = False
    while not done and time.time() - start < 1500:
        tv.wait_for_timeout(150)
        st = tv.evaluate(TV_STATE)
        key = st["h"][:24]
        if st["h"] != last:
            last, stuck = st["h"], time.time()
            if st["h"].startswith("لعبة الجولة"): events.append(st["h"].split(" | ")[1])
            kind = "".join(ch for ch in key if not ch.isdigit() and ch not in "0123456789")[:14]
            if kind not in seen and shots < 60:
                seen.add(kind); shots += 1; tv.wait_for_timeout(650); shot(tv, f"{shots:02d}_tv")
        if st["over"] > 2: over.add((st["h"][:60], st["over"]))
        if st["tile"]: over.add(("tile crowd", st["tile"]))
        if time.time() - stuck > 100: errs.append("stuck on: " + st["h"] + str(st["b"])); shot(tv, "stuck"); break
        buttons = st["b"]
        if "سهرة ثانية" in buttons: done = True; shot(tv, "99_end"); break
        usable = [t for t in buttons if t not in ("كمّلوا بدونهم", "ارجعوا للبداية", "تخطّوا المشهد")]
        if usable and time.time() - stuck > .6:
            pick = usable[0]
            if len(usable) > 1 and usable[0] != "يلا": pick = random.choice(usable[:-1] if len(usable) > 3 else usable)
            if "✓ صح" in usable: pick = "✓ صح" if random.random() < .8 else "خلص"
            if "أعلى ⬆" in usable: pick = random.choice(usable)
            try: tv.locator("#screen .act button", has_text=pick).first.click(timeout=1500); stuck = time.time()
            except Exception: pass
        for i, g in enumerate(phones):
            try:
                if g.locator(".lamp.green").count(): g.locator(".lamp").dispatch_event("pointerdown"); continue
                if g.locator("#send").count() and g.locator("#amt").count():
                    for _ in range(random.randint(0, 2)): g.click("[data-d='50']", timeout=500)
                    g.click("#send" if random.random() < .8 else "#pass", timeout=500); continue
                if "waitnames" not in seen and g.locator("#main p", has_text="ننتظر").count(): seen.add("waitnames"); shot(g, "phone_waiting"); print("phone waiting:", g.locator("#main").inner_text().replace("\n", " / "))
                v = g.locator("#main [data-v]")
                if v.count():
                    if i == 0 and v.first.get_attribute("class").find("opt") >= 0 and "menu" not in seen: seen.add("menu"); shot(g, "phone_menu")
                    if i == 0 and "quiz" not in seen and g.locator(".q").count(): seen.add("quiz"); shot(g, "phone_quiz")
                    v.nth(random.randrange(v.count())).click(timeout=500)
                if g.evaluate("document.documentElement.scrollWidth > innerWidth + 1"): over.add(("phone wider than screen", i))
            except Exception: pass
    info = tv.evaluate("(typeof MMG!=='undefined' && MMG) && {round:MMG.S.round, dallahs:Object.values(MMG.S.wallets).map(w=>w.dallah), money:Object.values(MMG.S.wallets).map(w=>w.money), sales:MMG.S.sales}")
    print(f"{N} players {LEN} {MODE}: finished={done} minutes={(time.time() - start) / 60:.1f} {info}")
    print("events:", len(events), sorted(set(events)))
    print("overflow:", sorted(over)[:12])
    print("errors:", errs[:8] or "none")
    b.close()
