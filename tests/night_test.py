"""Plays a whole night from the real menu with bots. Local stand-in only (?local=1): not Firebase, not real phones.
python tests/night_test.py <shots folder> <mm-short|mm-full|quick|full|quiz|all|custom:id,id> <phones|screen> [players] [mix|solo|team] [switch]
The minutes it prints are a MODEL (4 s a host tap outside countdowns, 70% of each countdown, 45 s to read instructions), not a measurement."""
import functools, http.server, json, pathlib, random, sys, threading, time
from playwright.sync_api import sync_playwright
root = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
NIGHT, HOW = sys.argv[2], sys.argv[3]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 6
FMT = sys.argv[5] if len(sys.argv) > 5 else "mix"
SWITCH = "switch" in sys.argv
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/"
NAMES = "تركي نوف منصور دانة ريان سارة فهد لمى سعود هيا بندر شهد ماجد غادة فيصل ريم".split()
random.seed(N + len(NIGHT))
errs, over, played, switches = [], set(), [], 0
HOOK = """()=>{ window.__t={game:0,board:0}; window.__r={}; const seg=()=> S&&S.mm&&S.mm.phase==='game'?'game':'board', add=s=>{__t[seg()]+=s; if(S&&S.mm){const k=S.mm.round+'-'+seg(); __r[k]=(__r[k]||0)+s}};
  let lt=0; const t0=timer; timer=function(sec){ if(!(sec<lt && lt-sec<6)){add(sec*.7)} lt=sec; return t0(sec)};   // a timer restarted where it left off is the same countdown
 
  const a0=ask; ask=function(b,c){ const teach=document.querySelector('#screen.teach .goal'); const clocked=!!document.querySelector('.ring'); return a0(b,c).then(v=>{if(!clocked)add(teach?45:4); return v}) };   // a tap during a countdown takes no extra time
 
  const s0=sleep; sleep=function(ms){ add(ms/1000); return s0(ms)}; if(typeof mmPause!=='undefined') mmPause=ms=>s0(ms); }"""
STATE = """()=>{const s=document.querySelector('#screen'), m=s.querySelector('.mm-mid');
 const vis=q=>[...document.querySelectorAll(q)].filter(e=>e.offsetParent!==null&&!e.disabled);
 return {h:[...s.querySelectorAll('h1,h2')].map(e=>e.textContent).join(' | '), cls:s.className,
  b:vis('#screen .act button').map(e=>e.textContent.trim()), cells:vis('#screen [data-cell]').length, ans:vis('#screen [data-a]:not(.open)').length,
  roster:!!document.querySelector('#roster'), picker:!!document.querySelector('.act.picker'), input:vis('#screen input').length,
  game:typeof G!=='undefined'&&G?G.id:'', round:S&&S.mm?S.mm.round:null, at:S&&S.live?S.at:null,
  over: m&&s.classList.contains('mm') ? Math.max(m.scrollHeight+(s.querySelector(':scope>.act')?.offsetHeight||0)-s.clientHeight, m.scrollWidth-s.clientWidth) : Math.max(s.scrollHeight-s.clientHeight, s.scrollWidth-s.clientWidth)}}"""
AVOID = ("إيه، ورّونا البطاقات", "رجوع", "ارجعوا للبداية", "ارجعوا للبداية (السهرة محفوظة)", "تخطّوا المشهد", "تخطّوا الشرح", "السابق", "ما وصل؟ اعرضوه على الشاشة", "كروت ثانية", "كل الألعاب", "كمّلوا بدونهم", "زيدوا 10 ثواني", "تراجع", "بدون جواب", "شوفوا مثال")
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context()
    def page(url, w, h):
        g = c.new_page(); g.set_viewport_size({"width": w, "height": h})
        g.on("pageerror", lambda e: errs.append(str(e))); g.on("console", lambda m: m.type == "error" and errs.append(m.text)); g.goto(url); return g
    tv = page(BASE + "index.html?local=1" + ("" if HOW == "phones" and not SWITCH else "&fast=1" if HOW == "screen" and not SWITCH else ""), 1920, 1080)
    tv.evaluate("localStorage.clear()"); tv.reload(); tv.evaluate(HOOK)
    def press(text): tv.locator("#screen .act button", has_text=text).first.click(timeout=15000)
    press("ابدأوا السهرة")
    ids = {"mm-short": "لوحة المملكة", "mm-full": "لوحة المملكة", "quick": "سهرة سريعة", "full": "سهرة كاملة", "quiz": "مسابقة أصابع فوق", "grand": "الليلة الكبيرة", "board": "لوحة المملكة (القديمة)"}
    custom = NIGHT.startswith("custom:")
    press("على كيفكم" if custom or NIGHT == "all" else "لوحة المملكة" if NIGHT == "events" else ids[NIGHT])
    if NIGHT == "events": press("قصيرة")
    if NIGHT.startswith("mm"): press("قصيرة" if NIGHT == "mm-short" else "كاملة")
    press("بالجوالات" if HOW == "phones" else "على الشاشة")
    if HOW == "phones": press("لابتوب")
    # the bot taps the TV itself, so keep its buttons even with a host phone connected (setup tests cover hiding them)
    tv.add_style_tag(content="#screen#screen#screen .act button{display:inline-block!important; pointer-events:auto!important} #roster#roster#roster footer{display:flex!important}")
    tv.locator("#roster").wait_for()
    tv.click(f"#roster [data-fmt='{FMT}']")
    have = tv.evaluate("live().length")
    while have < N: tv.click("#roster [data-add='%d']" % (have % 2)); have += 1
    while have > N: tv.locator("#roster [data-del]").last.click(); have -= 1
    roster = tv.evaluate("live().map(p=>p.name)")
    phones = []
    def join():
        code = tv.evaluate("Room.code")
        for i, name in enumerate(roster):
            g = page(f"{BASE}play.html?local=1&r={code}&u=p{i}", *[(390, 844), (360, 740), (375, 667)][i % 3])
            g.locator("#join").wait_for(); g.fill("[data-name='0']", name); g.click(f"[data-hero='0.{i % 8}']"); g.click("#join"); g.locator("#help").wait_for(); phones.append(g)
    if HOW == "phones":
        join(); tv.wait_for_timeout(600)
        linked = tv.evaluate("live().filter(p=>Secret.seat(p)).length")
        print("linked to phones:", linked, "of", N, "· list size", tv.evaluate("live().length"))
        tv.click("#roster [data-hostphone]")
    tv.screenshot(path=OUT / "roster.png")
    tv.click("#roster [data-ok]")
    queue, ran = [], []
    if NIGHT == "events":                    # each board event on its own, over the first "next game" screen
        tv.wait_for_timeout(500)
        for _ in range(12):
            if tv.locator("#screen .act.mmdeal").count(): break
            try: press("تخطّوا" if tv.locator("#screen .act button", has_text="تخطّوا").count() else "")
            except Exception: pass
            tv.wait_for_timeout(300)
        queue = tv.evaluate("Object.keys(MMEVENTS).filter(e=>eventFits(e, mmPeople.length))"); tv.evaluate("window.__ev=1")
    if custom or NIGHT == "all":
        want = tv.evaluate("Object.values(GAMES).filter(g=>usable(g)&&(S.format!=='solo'||g.solo)).map(g=>[g.id,g.name])")
        pick = [x for x in want if NIGHT == "all" or x[0] in NIGHT[7:].split(",")]
        for gid, name in pick: tv.locator("#screen .act button", has=tv.locator(f"b:text-is('{name}')")).first.click()
        tv.locator("#screen .act button.wide").click()
    swlog = []
    start, last, moved, shots, seen, done = time.time(), "", time.time(), 0, set(), False
    while not done and time.time() - start < 2400:
        tv.wait_for_timeout(60)
        if NIGHT == "events" and tv.evaluate("__ev"):
            r = tv.evaluate("__ev")
            if r != 1: ran.append(r)
            if not queue: done = True; break
            ev = queue.pop(0); moved = time.time()
            tv.evaluate("ev=>{window.__ev=null; const a=mmPeople[0], b=mmPeople[1]; MMEVENTS[ev](mmHelpers(a,b)).then(o=>{Secret.clear(); __ev=ev+':ok'}, e=>__ev=ev+':ERR '+e.message)}", ev)
        st = tv.evaluate(STATE)
        if st["h"] != last:
            last, moved = st["h"], time.time()
            if st["cls"] == "teach" and st["game"] and (not played or played[-1] != st["game"]): played.append(st["game"])
            key = f"{st['game']}-{st['cls']}"
            if key not in seen and shots < 90: seen.add(key); shots += 1; tv.wait_for_timeout(250); tv.screenshot(path=OUT / f"{shots:02d}_{key.replace(' ', '_')}.png")
            if SWITCH and st["at"] is not None and st["at"] > switches and "teach" not in st["cls"]:                 # change how secrets travel, in the middle of the night
                switches = st["at"]
                tv.keyboard.press("Escape"); tv.locator("#menu .items button", has_text="الأسرار").click(); tv.wait_for_timeout(500)
                now = tv.evaluate("S.secrets")
                if now == "phones":
                    if not phones: join()
                    tv.wait_for_timeout(500); tv.click("#roster [data-ok]")
                swlog.append(f"{now}@{st['game']}")
        if st["over"] > 2 and not st["roster"] and not st["picker"]:
            tv.wait_for_timeout(700); again = tv.evaluate(STATE)          # ignore things still sliding into place
            if again["h"] == st["h"] and again["over"] > 2 and not again["picker"]:
                if not any(o[:2] == (st["game"], st["h"][:50]) for o in over): tv.screenshot(path=OUT / f"over_{len(over):02d}_{st['game']}.png")
                over.add((st["game"], st["h"][:50], again["over"]))
        if time.time() - moved > 90: errs.append("stuck: " + st["game"] + " " + st["h"] + str(st["b"])); tv.screenshot(path=OUT / "stuck.png"); break
        if st["b"] and any(x in st["b"] for x in ("العبوا مرة ثانية", "سهرة ثانية", "خلّوها")) and "خلّوها" not in st["b"]: done = True; tv.screenshot(path=OUT / "end.png"); break
        acted = False
        if st["input"] and random.random() < .9:
            try: tv.locator("#screen input").first.fill("كذبة " + str(random.randrange(999)), timeout=500)
            except Exception: pass
        if st["roster"]: tv.click("#roster [data-ok]"); continue
        try:
            if tv.locator("#screen .act.keypad").count():                 # type like a host would: one number, then done
                tv.locator("#screen .act.keypad button").nth(random.randrange(9)).click(timeout=800)
                tv.locator("#screen .act.keypad button", has_text="تم").click(timeout=800); acted = True
            elif st["picker"]:                                            # one name, then done
                if random.random() < .5: tv.locator(".act.picker .person").nth(random.randrange(tv.locator(".act.picker .person").count())).click(timeout=800)
                tv.locator(".act.picker button:not(.person)").last.click(timeout=800); acted = True
            elif st["cells"]: tv.locator("#screen [data-cell]:not([disabled])").first.click(timeout=800); tv.evaluate("__t[S.mm&&S.mm.phase==='game'?'game':'board']+=4"); acted = True
            elif st["ans"] and random.random() < .6: tv.locator("#screen [data-a]:not(.open)").first.click(timeout=800); acted = True
            else:
                usable = [t for t in st["b"] if t not in AVOID]
                if usable:
                    done_ = [t for t in usable if t.startswith("تمام")]
                    pickt = done_[0] if done_ and random.random() < .45 else random.choice(usable)
                    tv.locator("#screen .act button", has_text=pickt).first.click(timeout=800); acted = True
        except Exception: pass
        if HOW == "phones" or phones:
            for g in phones:
                try:
                    if g.locator(".lamp.green").count(): g.locator(".lamp").dispatch_event("pointerdown"); continue
                    if g.locator("#amt").count(): g.click("#send" if random.random() < .7 else "#pass", timeout=300); continue
                    if g.locator("#ans").count(): g.fill("#ans", "جواب " + str(random.randrange(99)), timeout=300); g.click("#send", timeout=300); continue
                    v = g.locator("#main [data-v]")
                    if v.count(): v.nth(random.randrange(v.count())).click(timeout=300)
                    if g.evaluate("document.documentElement.scrollWidth > innerWidth + 1"): over.add(("phone", "wider than screen", 1))
                except Exception: pass
    t = tv.evaluate("__t"); total = t["game"] + t["board"]
    print(f"{NIGHT} {HOW} {N} players {FMT}: finished={done} bot minutes={(time.time() - start) / 60:.1f}")
    plan = tv.evaluate("S?S.plan:[]"); r = tv.evaluate("__r")
    print("games played:", len(plan), "different:", len(set(plan)), [f"{g} {r.get(f'{i}-game', 0) / 60:.1f}m" for i, g in enumerate(plan)] if NIGHT.startswith("mm") else plan)
    if NIGHT.startswith("mm"):
        print(f"MODEL minutes: games {t['game'] / 60:.0f}, board {t['board'] / 60:.0f}, games share {100 * t['game'] / max(total, 1):.0f}%")
        r = tv.evaluate("__r"); n = tv.evaluate("S.mm.rounds")
        print("per round, model seconds, game/board:", [f"{r.get(f'{i}-game', 0):.0f}/{r.get(f'{i}-board', 0):.0f}" for i in range(n)], "finale+ending", round(r.get(f"{n}-board", 0)))
        print("board:", tv.evaluate("S&&S.mm&&{round:S.mm.round, dallahs:Object.values(S.mm.wallets).map(w=>w.dallah)}"))
    if NIGHT == "events": print("events:", len(ran), ran)
    print("overflow:", sorted(o for o in over if "ارفعوا أصابعكم" not in o[1])[:10])      # that one is the countdown zoom
    if SWITCH: print("switches:", tv.evaluate("1") and len(swlog), swlog)
    print("errors:", errs[:6] or "none")
    b.close()
