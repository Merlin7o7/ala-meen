"""Put this folder (branch "rooms") online as the TEST site. It never touches the live game.
Run from the rooms folder: python tools/publish_rooms.py"""
import hashlib, json, pathlib, re, shutil, subprocess, tempfile
REPO = "Merlin7o7/ala-meen-rooms"
root = pathlib.Path(__file__).resolve().parent.parent
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()
user = json.loads(run("gh", "api", "user"))
mail = f"{user['id']}+{user['login']}@users.noreply.github.com"      # never publish a personal address
work = pathlib.Path(tempfile.mkdtemp()) / "site"
run("gh", "repo", "clone", REPO, str(work))
for old in work.iterdir():
    if old.name != ".git": shutil.rmtree(old) if old.is_dir() else old.unlink()
shutil.copytree(root, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "tests", "tools", "docs", "bank", "text", "__pycache__", "sw.js"))
(work / ".nojekyll").write_text("")
files = sorted(p for p in work.rglob("*") if p.is_file() and ".git" not in p.parts and p.suffix != ".md" and p.name not in (".nojekyll", "database.rules.json"))
stamp = hashlib.sha1(b"".join(p.read_bytes() for p in files)).hexdigest()[:10]
# the same version everywhere: the TV writes it into the room, and a phone with another one reloads
config = work / "js" / "config.js"
config.write_text(config.read_text(encoding="utf-8").replace('window.BUILD = "dev"', f'window.BUILD = "{stamp}"'), encoding="utf-8")
for page in ("index.html", "play.html"):
    f = work / page
    f.write_text(re.sub(r'((?:src|href)=")((?:js/[\w-]+\.js)|style\.css|play\.css)"', rf'\1\2?v={stamp}"', f.read_text(encoding="utf-8")), encoding="utf-8")
names = ["./"] + [p.relative_to(work).as_posix() for p in files]
(work / "sw.js").write_text(f"""// newest from the network; the saved copy only when offline. Only removes its own old copies.
const NAME = "alameen-rooms-{stamp}", FILES = {json.dumps(names, ensure_ascii=False)};
self.addEventListener("install", e => e.waitUntil(caches.open(NAME).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith("alameen-rooms-") && x !== NAME).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {{
  if (e.request.method !== "GET" || !e.request.url.startsWith(self.location.origin)) return;
  e.respondWith(fetch(e.request, {{ cache: "no-cache" }}).catch(() => caches.match(e.request, {{ ignoreSearch: true }})));
}});
""", encoding="utf-8")
git = lambda *a: run("git", "-C", str(work), "-c", f"user.name={user['login']}", "-c", f"user.email={mail}", "-c", "core.autocrlf=false", *a)
git("add", "-A")
if git("status", "--porcelain"):
    git("commit", "-m", f"Test build {stamp}\n\nCo-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>")
    git("push", "origin", "HEAD:main")
    print("pushed", stamp, len(files), "files")
else:
    print("nothing changed")
