# -*- coding: utf-8 -*-
"""Build review.html: the first 5 categories and the re-rating examples, for the owner to approve."""
import collections, html, json, pathlib
here = pathlib.Path(__file__).resolve().parent
bank = json.loads((here / "bank.json").read_text(encoding="utf-8"))
old = json.loads((here / "old-rerated.json").read_text(encoding="utf-8"))
e = lambda s: html.escape(str(s))
WAS = {1: 200, 2: 400, 3: 600}
want = ["وش المدينة اللي", "أبها", "إذا واحد قال لك «أبشر»", "مغبّر", "الأكلة اللي تنطبخ", "المفطّح", "مين مؤسس المملكة", "أول بئر بترول", "السدو", "شباب البومب", "أخو لوفي", "فاكهة الشيطان", "باين", "The Last of Us", "القنفذ", "الكوكب الأحمر", "أقرب كوكب للأرض", "رتّبوا الحروف: «ل ج م»", "الباب اللي يجيك", "وش أسرع حيوان", "إيطاليا"]
picked = []
for w in want:
    for r in old:
        if w in r["before"] and r not in picked: picked.append(r); break
picked = picked[:20]
counts = collections.Counter(r.get("now") for r in old if r["action"] != "deleted")
A = {"kept": "Kept", "rewritten": "Rewritten", "deleted": "Deleted"}
out = ["""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>بنك الأسئلة — للموافقة</title>
<style>body{font:17px/1.6 "Segoe UI",Tahoma,sans-serif;background:#140c3a;color:#fff6e0;max-width:900px;margin:auto;padding:16px}h1,h2{color:#ffc933}.en{direction:ltr;text-align:left}
.q{background:#241a52;border-radius:12px;padding:10px 14px;margin:8px 0;display:flex;gap:12px}.q>div{flex:1}.lv{font-weight:700;color:#ffc933;min-width:38px}.a{color:#6ee7a0;font-weight:700}.w{opacity:.65}
a{color:#8fd3ff;font-size:13px}img{width:130px;height:100px;object-fit:cover;border-radius:10px}.tag{font-size:12px;background:#4b3a99;border-radius:6px;padding:0 6px}summary{cursor:pointer;font-size:24px;color:#ffc933;margin:14px 0}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{border:1px solid #4b3a99;padding:6px;vertical-align:top}</style>"""]
out.append(f'<h1>بنك الأسئلة</h1><p class="en">Old bank re-rated: {len(old)} questions → {sum(r["action"]=="kept" for r in old)} kept, {sum(r["action"]=="rewritten" for r in old)} rewritten, {sum(r["action"]=="deleted" for r in old)} deleted. By level: ' + ", ".join(f"{k}: {counts[k]}" for k in (100, 200, 300, 400, 500)) + ".</p>")
out.append('<h2 class="en">20 before-and-after examples</h2><p class="en">"Before" is what the game showed (200 / 400 / 600).</p><table><tr><th>السؤال</th><th>قبل</th><th>بعد</th></tr>')
for r in picked:
    after = "<b>انحذف</b><br><span class=en>" + e(r["why"]) + "</span>" if r["action"] == "deleted" else f'<b>{r["now"]}</b> ({A[r["action"]]})' + (f'<br>{e(r["after"])} <span class="a">{e(r["answer"])}</span>' if "after" in r else "")
    out.append(f'<tr><td>{e(r["before"])}<br><span class="a">{e(r["answer"])}</span></td><td>{WAS[r["was"]]}</td><td>{after}</td></tr>')
out.append(f'</table><h2>أول ٥ فئات</h2><p class="en">{len(bank)} questions, 8 per level. Green is the right answer. «صورة = السؤال» means the picture is the clue; other pictures would show with the answer.</p>')
for cat in dict.fromkeys(r["category"] for r in bank):
    rows = sorted((r for r in bank if r["category"] == cat), key=lambda r: r["level"])
    out.append(f"<details><summary>{e(cat)} ({len(rows)})</summary>")
    for r in rows:
        p = r.get("picture")
        img = f'<a href="{e(p["page"])}"><img loading="lazy" src="{e(p["thumb"])}" alt="" title="{e(p["licence"])}"></a>' if p else ""
        tag = ' <span class="tag">صورة = السؤال</span>' if p and p.get("clue") else ""
        out.append(f'<div class="q"><span class="lv">{r["level"]}</span><div>{e(r["q"])}{tag}<br><span class="a">{e(r["answer"])}</span> <span class="w">· {" · ".join(map(e, r["wrong"]))}</span><br><a href="{e(r["source"])}">المصدر</a></div>{img}</div>')
    out.append("</details>")
(here / "review.html").write_text("\n".join(out), encoding="utf-8")
(here / "sources.json").write_text(json.dumps([{k: r[k] for k in ("category", "level", "q", "answer", "source")} for r in bank], ensure_ascii=False, indent=1), encoding="utf-8")
print("examples", len(picked), "| picture clues", sum(bool(r.get("picture", {}) and r["picture"].get("clue")) for r in bank if r.get("picture")), "| any picture", sum(bool(r.get("picture")) for r in bank))
