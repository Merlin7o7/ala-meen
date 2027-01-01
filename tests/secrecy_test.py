"""Attacks the real Firebase access rules: a TV, two players and an outsider, each its own anonymous sign-in.
Creates one throwaway room and deletes it and the sign-ins afterwards. Run: python tests/secrecy_test.py"""
import functools, http.server, pathlib, threading
from playwright.sync_api import sync_playwright
root = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://localhost:{srv.server_port}/play.html"
TRY = """async ([op, path, val]) => { const r = firebase.database().ref(path || undefined);
  try { if (op === 'get') await r.get(); else if (op === 'set') await r.set(val); else await r.remove(); return 'ALLOWED'; }
  catch (e) { return /permission/i.test(e.message + e.code) ? 'denied' : 'ERROR ' + e.message; } }"""
bad = []
with sync_playwright() as p:
    b = p.chromium.launch()
    who = {}
    for n in ("tv", "a", "b", "x"):
        g = b.new_context().new_page(); g.goto(URL); g.evaluate("Net.init()"); who[n] = g
    uid = {n: g.evaluate("Net.uid") for n, g in who.items()}
    def attempt(actor, op, path, val=None): return who[actor].evaluate(TRY, [op, path, val])
    def expect(want, label, actor, op, path, val=None):
        got = attempt(actor, op, path, val)
        print(f"  {'ok ' if got == want else 'BAD'} {label}: {got}")
        if got != want: bad.append(label)
    CODE = "ZZQT"; R = f"rooms/{CODE}"
    try:
        stamp = {".sv": "timestamp"}
        expect("ALLOWED", "TV creates a room", "tv", "set", R, {"meta": {"tv": uid["tv"], "created": stamp, "v": "t", "tvOn": True, "host": ""}})
        expect("ALLOWED", "TV lists it for deletion", "tv", "set", f"expiry/{CODE}", stamp)
        for n in "ab": expect("ALLOWED", f"player {n} joins", n, "set", f"{R}/players/{uid[n]}", {"seats": {"0": {"name": n, "hero": 1}}, "on": True})
        expect("ALLOWED", "TV sends a secret to a", "tv", "set", f"{R}/inbox/{uid['a']}", {"0": {"step": "s", "q": "secret-a"}})
        expect("ALLOWED", "TV sends a secret to b", "tv", "set", f"{R}/inbox/{uid['b']}", {"0": {"step": "s", "q": "secret-b"}})
        expect("ALLOWED", "a reads own secret", "a", "get", f"{R}/inbox/{uid['a']}")
        expect("ALLOWED", "a answers", "a", "set", f"{R}/outbox/{uid['a']}/0", {"step": "s", "v": "hello"})
        expect("ALLOWED", "TV reads all answers", "tv", "get", f"{R}/outbox")
        print(" -- things a player must NOT be able to do")
        for label, op, path, val in [
            ("read b's secret", "get", f"{R}/inbox/{uid['b']}", None), ("read every secret", "get", f"{R}/inbox", None),
            ("read the whole room", "get", R, None), ("list all rooms", "get", "rooms", None), ("read the whole database", "get", "", None),
            ("read all answers", "get", f"{R}/outbox", None), ("read b's answer", "get", f"{R}/outbox/{uid['b']}", None),
            ("vote as b", "set", f"{R}/outbox/{uid['b']}/0", {"step": "s", "v": "forged"}), ("rename b", "set", f"{R}/players/{uid['b']}/seats/0/name", "hacked"),
            ("change its own secret", "set", f"{R}/inbox/{uid['a']}/0/q", "x"), ("change the TV screen", "set", f"{R}/screen", {"now": "x"}),
            ("make itself host", "set", f"{R}/meta/host", uid["a"]), ("take over the TV", "set", f"{R}/meta/tv", uid["a"]),
            ("press host buttons", "set", f"{R}/press", {"id": "1", "i": 0}), ("kick b", "set", f"{R}/kicked/{uid['b']}", True),
            ("delete the room", "remove", R, None), ("delete the expiry entry", "remove", f"expiry/{CODE}", None),
            ("list live room codes", "get", "expiry", None), ("send a very long answer", "set", f"{R}/outbox/{uid['a']}/0", {"step": "s", "v": "x" * 41})]:
            expect("denied", label, "a", op, path, val)
        print(" -- things an outsider who did not join must NOT be able to do")
        for label, op, path, val in [("read the players", "get", f"{R}/players", None), ("read the screen", "get", f"{R}/screen", None),
            ("read a's secret", "get", f"{R}/inbox/{uid['a']}", None), ("answer without joining", "set", f"{R}/outbox/{uid['x']}/0", {"step": "s", "v": "x"}),
            ("overwrite the room", "set", R, {"meta": {"tv": uid["x"], "created": 1}}), ("read the host buttons", "get", f"{R}/ctl", None)]:
            expect("denied", label, "x", op, path, val)
        print(" -- removing a player")
        expect("ALLOWED", "TV removes b", "tv", "set", f"{R}/kicked/{uid['b']}", True)
        expect("ALLOWED", "TV deletes b's entry", "tv", "remove", f"{R}/players/{uid['b']}")
        expect("denied", "b cannot come back", "b", "set", f"{R}/players/{uid['b']}", {"seats": {"0": {"name": "b", "hero": 1}}})
    finally:
        print("  clean-up:", attempt("tv", "remove", f"expiry/{CODE}"), attempt("tv", "remove", f"{R}"))
        for g in who.values():
            try: g.evaluate("firebase.auth().currentUser.delete()")
            except Exception as e: print("  could not delete a sign-in:", e)
        b.close()
srv.shutdown()
print("FAILED:" if bad else "all rules behaved", bad or "")
