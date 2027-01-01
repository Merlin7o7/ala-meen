# -*- coding: utf-8 -*-
"""Check every new question against its source: the evidence pattern must be on that page (or in that ayah).
Also checks the shape (8 per level, 4 different choices, no repeats) and, for pictures, that the page's main image
is under a free licence on Wikimedia Commons (nothing is saved, only the file name and licence).
This shows the source mentions the fact; it does not replace reading it. Run: python bank/verify.py <cache folder>"""
import collections, json, pathlib, re, sys, time, urllib.parse, urllib.request

here = pathlib.Path(__file__).resolve().parent
cache = pathlib.Path(sys.argv[1]); cache.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "party-quiz-factcheck/1.0"}

def get(url):
    key = cache / (re.sub(r"\W+", "_", url)[-140:] + ".json")
    if key.exists(): return json.loads(key.read_text(encoding="utf-8"))
    for wait in (0, 5, 20, 60):
        time.sleep(wait + .4)
        try:
            data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)); break
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
    key.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data

def wiki(lang, **params):
    params.update(action="query", format="json", formatversion="2", redirects="1")
    return get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))["query"]

def norm(s):
    s = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", s)
    return s.translate(str.maketrans("أإآٱىة", "ااااية".replace("ية", "يه")))

quran = None
def source_text(src):
    global quran
    kind, ref = src.split(":", 1)
    if kind == "q":
        quran = quran or get("https://api.alquran.cloud/v1/quran/quran-simple-clean")["data"]["surahs"]
        s, a = map(int, ref.split(":"))
        return quran[s - 1]["ayahs"][a - 1]["text"], f"https://quran.com/{s}/{a}"
    lang = {"e": "en", "a": "ar"}[kind]
    page = wiki(lang, prop="extracts", explaintext="1", titles=ref)["pages"][0]
    url = f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_"))
    return ("" if page.get("missing") else page["title"] + "\n" + page.get("extract", "")), url

def picture(src):
    lang, title = {"e": "en", "a": "ar"}[src[0]], src[2:]
    page = wiki(lang, prop="pageimages", piprop="name|thumbnail", pithumbsize="480", titles=title)["pages"][0]
    name = page.get("pageimage")
    if not name: return None
    info = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", prop="imageinfo", iiprop="extmetadata|url", titles="File:" + name)))["query"]["pages"][0]
    if info.get("missing") and "imageinfo" not in info: return None          # a non-free file that lives only on Wikipedia
    licence = info["imageinfo"][0]["extmetadata"].get("LicenseShortName", {}).get("value", "")
    if not re.match(r"(CC0|CC BY|Public domain|Attribution|GFDL|OGL|KOGL)", licence, re.I): return None
    return dict(file=name, licence=licence, thumb=page["thumbnail"]["source"], page=info["imageinfo"][0]["descriptionurl"])

bank, problems, seen = [], [], {}
cat = None
for f in sorted(here.glob("batch*.txt")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"): continue
        if line.startswith("@"): cat = line[1:].strip(); continue
        # the evidence pattern may itself contain "|", so split from both ends
        head = line.split("|", 7)
        lv, q, *choices, src = head[:7]
        rest = head[7]
        pic = ""
        m = re.search(r"\|(|\??[ea]:[^|()]*(\([^|]*\))?[^|]*)$", rest)
        if m: rest, pic = rest[:m.start()], m.group(1)
        if q in seen: problems.append(f"repeated: {q}")
        seen[q] = 1
        if len(set(choices)) != 4: problems.append(f"choices not distinct: {q}")
        row = dict(category=cat, level=int(lv), q=q, answer=choices[0], wrong=choices[1:], source="", checked=False)
        try:
            # "a;;b" = several sources, each with its own evidence; all must be found
            found_all, url = True, ""
            for one, ev in zip(src.split(";;"), rest.split(";;")):
                text, u = source_text(one); url = url or u
                arabic = one[0] in "qa"
                found_all &= bool(re.search(norm(ev) if arabic else ev, norm(text) if arabic else text, re.I | re.S))
            row["source"], row["checked"] = url, found_all and len(src.split(";;")) == len(rest.split(";;"))
            if pic:
                found = picture(pic.lstrip("?"))
                if found: row["picture"] = dict(found, clue=pic.startswith("?"))
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"
        bank.append(row)

(here / "bank.json").write_text(json.dumps(bank, ensure_ascii=False, indent=1), encoding="utf-8")
shape = collections.Counter((r["category"], r["level"]) for r in bank)
for c in dict.fromkeys(r["category"] for r in bank):
    rows = [r for r in bank if r["category"] == c]
    print(c, len(rows), "levels", [shape[c, l] for l in (100, 200, 300, 400, 500)], "found on source", sum(r["checked"] for r in rows), "pictures", sum(bool(r.get("picture")) for r in rows))
for r in bank:
    if not r["checked"]: problems.append(f"NOT FOUND [{r['category']} {r['level']}] {r['q']} -> {r['answer']} | {r['source']} {r.get('error','')}")
print("\n".join(problems) or "no problems")
