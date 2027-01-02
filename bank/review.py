# -*- coding: utf-8 -*-
"""Build review.html: only what changed in the first 5 categories, with a short reason for each."""
import collections, html, json, pathlib, random, re
here = pathlib.Path(__file__).resolve().parent
bank = json.loads((here / "bank.json").read_text(encoding="utf-8"))
changes = json.loads((here / "changes.json").read_text(encoding="utf-8"))
e = lambda s: html.escape(str(s))
count = collections.Counter()
for c in changes:
    for k in c["kind"].split("+"): count[k] += 1
touched_rewrite = sum("rewritten" in c["kind"] for c in changes)
style = lambda r: bool(re.match(r"(مين أنا|وش الغريب|وش المشترك|رتّب|صح ولا غلط|ليش)", r["q"])) or bool((r.get("picture") or {}).get("clue"))
random.seed(1)
def card(c):
    r = next(r for r in bank if r["q"] == c["newq"])
    opts = [r["answer"], *r["wrong"]]; random.shuffle(opts)
    p = r.get("picture")
    img = f'<img loading="lazy" src="{e(p["thumb"])}" alt="">' if p else ""
    o = " · ".join(f'<b class="a">{e(x)}</b>' if x == r["answer"] else e(x) for x in opts)
    return f'<div class="q"><span class="lv">{r["level"]}</span><div>{e(r["q"])}<br><span class="w">{o}</span><br><a href="{e(r["source"])}">المصدر</a></div>{img}</div>'
out = ["""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>بنك الأسئلة — التعديلات</title>
<style>body{font:17px/1.6 "Segoe UI",Tahoma,sans-serif;background:#140c3a;color:#fff6e0;max-width:900px;margin:auto;padding:16px}h1,h2,h3{color:#ffc933}.en{direction:ltr;text-align:left}
.q{background:#241a52;border-radius:12px;padding:10px 14px;margin:8px 0;display:flex;gap:12px}.q>div{flex:1}.lv{font-weight:700;color:#ffc933;min-width:38px}.a{color:#6ee7a0}.w{opacity:.85}
a{color:#8fd3ff;font-size:13px}img{width:130px;height:100px;object-fit:cover;border-radius:10px}summary{cursor:pointer;font-size:24px;color:#ffc933;margin:14px 0}
table{border-collapse:collapse;width:100%;font-size:15px;margin-bottom:10px}td,th{border:1px solid #4b3a99;padding:5px;vertical-align:top}.why{direction:ltr;text-align:left;font-size:13px;opacity:.8}</style>"""]
out.append(f'<h1>التعديلات على أول 5 فئات</h1><p class="en"><b>Of the first 200:</b> {count["moved"]} moved to another level, {touched_rewrite} rewritten, {count["deleted"]} deleted (a question can be both moved and rewritten). <b>{count["added"]} new</b> ones replace the deleted. Still 40 per category, 8 per level.</p>')
out.append('<table class="en"><tr><th>Category</th><th>Moved</th><th>Rewritten</th><th>Deleted</th><th>New</th><th>Not a plain name question (of 40)</th></tr>')
cats = list(dict.fromkeys(r["category"] for r in bank))
for cat in cats:
    cs = [c for c in changes if c["cat"] == cat]
    n = lambda k: sum(k in c["kind"] for c in cs)
    out.append(f'<tr><td>{e(cat)}</td><td>{n("moved")}</td><td>{n("rewritten")}</td><td>{n("deleted")}</td><td>{n("added")}</td><td>{sum(style(r) for r in bank if r["category"] == cat)}</td></tr>')
out.append("</table>")
for cat in cats:
    cs = [c for c in changes if c["cat"] == cat]
    out.append(f"<details><summary>{e(cat)}</summary>")
    new = sorted((c for c in cs if c["kind"] == "added"), key=lambda c: c["now"])
    out.append(f"<h3>جديدة ({len(new)})</h3>" + "".join(map(card, new)))
    rw = [c for c in cs if "rewritten" in c["kind"]]
    out.append(f"<h3>انعادت صياغتها ({len(rw)})</h3><table><tr><th>قبل</th><th>بعد</th></tr>" + "".join(
        f'<tr><td>{c["was"]} · {e(c["q"])}</td><td>{c["now"]} · {e(c["newq"])}<br><b class="a">{e(c["newanswer"])}</b><div class="why">{e(c["why"])}</div></td></tr>' for c in rw) + "</table>")
    mv = [c for c in cs if c["kind"] == "moved"]
    out.append(f"<h3>تغير مستواها ({len(mv)})</h3><table><tr><th>السؤال</th><th>من ← إلى</th><th>Why</th></tr>" + "".join(
        f'<tr><td>{e(c["q"])} — <b class="a">{e(c["answer"])}</b></td><td>{c["was"]} ← {c["now"]}</td><td class="why">{e(c["why"])}</td></tr>' for c in mv) + "</table>")
    dl = [c for c in cs if c["kind"] == "deleted"]
    out.append(f"<h3>انحذفت ({len(dl)})</h3><table>" + "".join(f'<tr><td>{c["was"]} · {e(c["q"])} — {e(c["answer"])}</td><td class="why">{e(c["why"])}</td></tr>' for c in dl) + "</table></details>")
(here / "review.html").write_text("\n".join(out), encoding="utf-8")
(here / "sources.json").write_text(json.dumps([{k: r[k] for k in ("category", "level", "q", "answer", "source")} for r in bank], ensure_ascii=False, indent=1), encoding="utf-8")
print(dict(count), "rewritten", touched_rewrite, {c: sum(style(r) for r in bank if r["category"] == c) for c in cats})
