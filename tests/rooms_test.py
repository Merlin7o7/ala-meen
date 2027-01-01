"""Phone rooms against the local stand-in (?local=1): one browser, a TV page and many phone pages.
This does NOT test Firebase or its access rules. Run: python tests/rooms_test.py <screenshot folder> [players]"""
import functools, http.server, os, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright
root = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); N = int(sys.argv[2]) if len(sys.argv) > 2 else 8
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
REAL = os.environ.get("REAL") == "1"        # REAL=1: the real Firebase project, each phone its own sign-in
BASE = f"http://{'localhost' if REAL else '127.0.0.1'}:{srv.server_port}/"
NAMES = "تركي نوف منصور دانة ريان سارة فهد لمى سعود هيا بندر شهد ماجد غادة وليد رهف خالد جود".split()
errs, bad, notes = [], [], []
def check(name, ok):
    if not ok: bad.append(name)
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context()
    own, used, uids = {}, [], {}
    def page(url, w, h):
        if REAL:
            key = url.split("&u=")[-1] if "&u=" in url else "tv"     # a reopened phone keeps its sign-in
            if key not in own: own[key] = b.new_context()
            g = own[key].new_page()
        else: g = c.new_page()
        g.set_viewport_size({"width": w, "height": h}); g.on("pageerror", lambda e: errs.append(str(e))); g.goto(url); return g
    tv = page(BASE + ("index.html" if REAL else "index.html?local=1"), 1920, 1080)
    tv.evaluate("localStorage.clear()"); tv.reload()
    def press(text): tv.locator("#screen .act button", has_text=text).first.click(timeout=15000)
    def shot(g, n): g.wait_for_timeout(700); g.screenshot(path=OUT / f"{n}.png")
    press("العبوا بالجوالات"); tv.locator(".code").wait_for()
    code = tv.locator(".code").inner_text(); shot(tv, "01_lobby_empty")
    SIZES = [(390, 844), (360, 800), (430, 932), (375, 667)]
    def phone(i, names):
        g = page(f"{BASE}play.html?{'' if REAL else 'local=1&'}r={code}&u=p{i}", *SIZES[i % 4])
        g.locator("#join").wait_for()
        if len(names) == 2: g.click("#two")
        for k, n in enumerate(names): g.fill(f"[data-name='{k}']", n)
        g.click(f"[data-hero='0.{i % 8}']")
        if i == 0: shot(g, "02_join")
        g.click("#join"); g.locator("#help").wait_for(); uids[f"p{i}"] = g.evaluate("Net.uid"); return g
    # two players cannot start مين الأطرش
    phones = [phone(0, [NAMES[0]]), phone(1, [NAMES[1]])]
    press("يلا نبدأ"); tv.wait_for_timeout(400); check("2 players: game does not start", tv.locator(".code").count() == 1)
    # the rest join; the third phone is shared by two people
    seats_wanted = N
    if N >= 8: phones.append(phone(2, [NAMES[2], NAMES[3]])); i = 4
    else: phones.append(phone(2, [NAMES[2]])); i = 3
    while i < seats_wanted: phones.append(phone(len(phones), [NAMES[i]])); i += 1
    tv.wait_for_timeout(600); check("everyone in lobby", tv.locator("#chips .pchip").count() == N); shot(tv, "03_lobby")
    # phone 1 becomes host: it sees the TV's buttons and drives the slides
    tv.click("#peopleBtn"); tv.locator(f"#people [data-host='{uids['p0']}']").click(); shot(tv, "04_people"); tv.click("#people .close")
    phones[0].locator("#host button[data-i='0']").wait_for(timeout=8000); shot(phones[0], "05_host_phone")
    check("non-host has no host panel", phones[1].locator("#host").is_hidden())
    phones[0].locator("#host button", has_text="يلا نبدأ").click()
    for k in range(6):
        tv.locator("#screen.slide").wait_for(); shot(tv, f"06_slide{k+1}")
        low = tv.evaluate("[...document.querySelectorAll('#screen *')].filter(e=>{const r=e.getBoundingClientRect(); return r.width && (r.top<-2||r.bottom>1082||r.left<-2||r.right>1922)}).length")
        check(f"slide {k+1} fits", not low)
        if k == 0:
            phones[0].locator("#host button", has_text="التالي").click(); tv.wait_for_timeout(300)
        else: press("التالي")
    press("يلا نجرّب")

    def answer(g, text):
        """answer whatever this phone is asking, for every seat on it"""
        for _ in range(3):
            g.wait_for_timeout(120)
            if g.locator("#mine").count(): g.click("#mine")
            if g.locator("#ans").count(): g.fill("#ans", text); g.click("#send")
            elif g.locator("[data-v]").count(): g.locator("[data-v]").first.click()
            else: return
    def play_round(label, extra=None):
        tv.locator("#screen.waitscreen #chips").wait_for(timeout=30000)
        phones[1].locator("#ans").wait_for(timeout=8000)
        if label == "practice": shot(phones[1], "07_phone_question"); shot(tv, "08_tv_waiting")
        if extra: extra()
        for i, g in enumerate(phones): 
            if not g.is_closed(): answer(g, f"جواب {i}")
        tv.locator(".answers").wait_for(timeout=40000)
        if label == "practice": shot(tv, "09_tv_answers")
        press("نصوّت")
        tv.locator("#screen.waitscreen #chips").wait_for(timeout=15000)
        if label == "practice": shot(phones[1], "10_phone_vote")
        for g in phones:
            if not g.is_closed(): answer(g, "")
        tv.locator(".tally").wait_for(timeout=40000)
        if label == "practice": shot(tv, "11_reveal")
        press("النقاط"); tv.locator(".ranks").wait_for()
        if label in ("practice", "r1"): shot(tv, f"12_standings_{label}")
    t0 = time.time(); play_round("practice"); notes.append(f"practice round {time.time()-t0:.0f}s")
    scores = lambda: tv.evaluate("Object.values(Room.data.scores).reduce((a,b)=>a+b,0)")
    check("practice does not count", scores() == 0); press("يلا نبدأ الجد")

    def drops():
        # two phones press at the same moment, one refreshes mid-question, one locks (closes) and comes back
        g = phones[1]; g.reload(); g.locator("#ans").wait_for(timeout=8000); check("refresh returns to the question", True)
        url = phones[3].url if len(phones) > 3 else None
        if url:
            phones[3].close(); tv.wait_for_timeout(500); check("TV marks the locked phone", tv.locator("#chips .pchip.off").count() >= 1)
            phones[3] = page(url, 390, 844); phones[3].locator("#ans, #mine").first.wait_for(timeout=8000)
        a, d = phones[0], phones[1]
        for g in (a, d): g.fill("#ans", "مع بعض")
        a.evaluate("document.querySelector('#send').click()"); d.evaluate("document.querySelector('#send').click()")
        # a late player joins during the round: waits, then plays from the next one
        phones.append(phone(len(phones), ["متأخر"])); check("late player is not asked mid-round", phones[-1].locator("#ans").count() == 0)
    play_round("r1", drops)
    press("اللي بعده")
    def silent():
        # one phone never answers: the game moves on by itself
        phones[-1].close()
        check("late player is in round 2", tv.locator("#chips .pchip").count() == N + 1)
    t0 = time.time(); play_round("r2", silent); notes.append(f"round with a missing phone {time.time()-t0:.0f}s")
    # the host removes the phone that vanished
    gone = uids[f"p{len(phones)-1}"]; tv.click("#peopleBtn"); tv.locator(f"#people [data-kick='{gone}']").click(); tv.click("#people .close")
    press("اللي بعده")
    # the TV itself is refreshed in the middle of round 3
    tv.locator("#screen.waitscreen #chips").wait_for(timeout=30000)
    before = scores(); tv.reload(); press("العبوا بالجوالات"); tv.locator(".code").wait_for(timeout=10000)
    check("TV refresh keeps the code", tv.locator(".code").inner_text() == code); check("TV refresh keeps scores", scores() == before)
    first = tv.locator("#chips .pchip").count(); tv.wait_for_timeout(3000); now = tv.locator("#chips .pchip").count()
    notes.append(f"after TV refresh: {first} players at once, {now} three seconds later"); check("players still there", now == N)
    press("يلا نبدأ"); play_round("r3")
    press("اللي بعده"); tv.locator("text=ثلاث جولات ثانية").wait_for(timeout=10000); shot(tv, "13_winner")
    # removed player's phone says so
    g = phones[1]; tv.click("#peopleBtn"); tv.locator(f"#people [data-kick='{uids['p1']}']").click(); g.locator("text=طلّعك").wait_for(timeout=8000)
    if REAL:                                      # leave nothing behind in the project
        tv.evaluate("async c => { await Net.remove('expiry/' + c); await Net.remove('rooms/' + c); }", code)
        for key, ctx in own.items():
            try:
                g = next((x for x in ctx.pages if not x.is_closed()), None)
                if not g: g = ctx.new_page(); g.goto(BASE + "play.html")
                g.wait_for_function("window.firebase?.auth?.().currentUser"); g.evaluate("firebase.auth().currentUser.delete()")
            except Exception as e: notes.append(f"sign-in {key} not deleted")
    print(f"{N} players | notes: {notes} | total score {scores()}")
    print("problems:", bad or "none", "| errors:", errs or "none"); b.close()
srv.shutdown()
