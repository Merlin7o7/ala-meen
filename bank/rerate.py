# -*- coding: utf-8 -*-
"""Re-rate every old question. A number keeps it at that level (1..5 = 100..500); R<n>|... rewrites it at level n;
D|reason deletes it. Entries follow the order in js/bank-quiz.js. Writes old-rerated.json. Run: python bank/rerate.py"""
import json, pathlib, re, collections
here = pathlib.Path(__file__).resolve().parent
REASON = dict(give="the wording gives the answer away", dull="too easy and nothing worth saving", two="two answers can be argued correct",
              old="may be outdated", date="a bare date or number", doubt="I could not stand behind it", dup="repeats another question",
              weak="the wrong choices are not believable")

D = {
"مدن ومناطق": ["2", "1", "2", "3", "R2|«عنيزة» يسمونها «باريس نجد»، في أي منطقة؟|القصيم|الرياض|حائل|الزلفي وما حولها", "R5|أي مدينة سعودية هي المقر الإداري لمنطقة الحدود الشمالية؟|عرعر|رفحاء|طريف|القريات",
                "2", "R3|لو بتزور الحِجر ومدائن صالح، حجزك على أي منطقة إداريًا؟|المدينة المنورة|تبوك|حائل|مكة المكرمة", "R4|قرية «رجال ألمع» التراثية تتبع أي منطقة؟|عسير|الباحة|جازان|نجران", "3"],
"هرجتنا ولهجاتنا": ["D|dull", "D|dull", "D|dull", "D|dull", "D|weak", "2", "D|dull", "4", "D|dull", "R4|في لهجتنا القديمة، «الصفري» يقصدون فيه؟|فصل الخريف|شخص لونه أصفر|وقت العصر|الأواني النحاسية"],
"أكل ومطبخ": ["R1|وش الأكلة اللي يدفنون تنورها بالرمل في طلعات البر؟|المندي|الجريش|المرقوق|السليق", "D|give", "3", "3", "R4|«الحنيني» أكلة شتوية، وش أساسها؟|التمر مع خبز البر والسمن|الرز مع اللبن|الطحين مع العسل بدون تمر|السمن مع الدقيق والبيض",
              "2", "D|dull", "D|weak", "2"],
"تاريخنا": ["D|date", "D|dull", "D|date", "2", "2", "3", "D|date", "R4|بئر النفط اللي سموها «بئر الخير»، وش رقمها في الدمام؟|7|1|12|2", "D|dup", "2"],
"عادات وتراث": ["2", "1", "3", "4", "2", "D|weak", "R4|«الروشان» في بيوت جدة القديمة هو؟|شباك خشبي بارز ومزخرف|سطح للنوم|خزان موية|مجلس تحت الأرض", "D|dull", "D|weak"],
"ترفيه وأعمال سعودية": ["1", "2", "2", "3", "D|dull", "5", "3", "D|weak", "4", "4"],
"ون بيس": ["1", "1", "1", "1", "2", "3", "D|two", "4"],
"ناروتو": ["1", "1", "2", "1", "2", "2", "D|two"],
"هجوم العمالقة": ["1", "1", "2", "3", "3", "3", "3"],
"أنمي منوعات": ["1", "1", "2", "2", "3", "1", "2", "2", "2", "2"],
"أفلام عالمية": ["1", "D|dull", "3", "3", "3", "D|weak", "3", "3", "D|dull", "3"],
"أفلام عربية": ["2", "2", "2", "4", "D|two", "4", "3", "4"],
"مسلسلات خليجية وعربية": ["1", "3", "3", "2", "2", "5", "4", "3", "3"],
"ألعاب وشخصيات": ["1", "1", "2", "2", "2", "D|dull", "R3|في «The Last of Us»، وش اسم البنت اللي عندها مناعة؟|إيلي|آبي|تيس|سارة", "2", "5", "3"],
"أجهزة وتاريخ": ["D|dull", "D|dull", "1", "2", "D|weak", "2", "4", "3"],
"الكرة السعودية": ["1", "1", "1", "1", "2", "2", "2", "3", "2", "3"],
"الكرة العالمية": ["1", "1", "1", "2", "2", "1", "3", "1", "3"],
"رياضات ثانية": ["D|dull", "2", "D|dull", "2", "D|dull", "3", "D|old", "4"],
"جغرافيا العالم": ["D|dull", "1", "3", "2", "2", "2", "3", "3", "3"],
"علوم": ["D|dull", "D|dull", "2", "D|dull", "3", "3", "R4|أي كوكب لو عشت فيه تشوف الشمس تطلع من الغرب؟|الزهرة|المريخ|زحل|عطارد", "1", "3"],
"تاريخ العالم": ["D|dull", "D|dull", "2", "2", "1", "3", "3", "2"],
"أكل العالم": ["D|dull", "D|dull", "2", "2", "1", "4", "D|weak", "3"],
"ألغاز": ["2", "2", "3", "3", "2", "2", "D|dull", "3"],
"رتّب الحروف": ["D|dull", "D|dull", "D|dull", "D|dull", "2", "D|dull", "3", "3"],
"كمّل المثل": ["D|dull", "D|dull", "D|dull", "1", "D|dull", "1", "3", "2"],
"عالم الحيوان": ["D|dull", "D|dull", "D|dull", "3", "2", "1", "D|dull", "D|dull"],
"أعلام الدول": ["1", "1", "2", "D|dull", "2", "2", "3", "4"],
}

def originals():
    src = (here.parent / "js" / "bank-quiz.js").read_text(encoding="utf-8")
    out = {}
    for name, body in re.findall(r'Q\("[^"]+", "([^"]+)", "[^"]+", `\n(.*?)`\);', src, re.S):
        out[name] = [dict(lv=int(p[0]), q=p[1], a=p[2:]) for p in (l.split("|") for l in body.strip().split("\n"))]
    flags = src[src.index('name: "أعلام الدول"'):]
    out["أعلام الدول"] = [dict(lv=int(l), q="علم أي دولة؟ (%s)" % n, a=[n]) for l, n in re.findall(r'\[(\d), "([^"]+)", (?:flag|bands|posts)\(', flags)]
    return out

old = originals()
assert list(old) == list(D), (set(old) ^ set(D))
rows, count = [], collections.Counter()
for cat, qs in old.items():
    assert len(qs) == len(D[cat]), (cat, len(qs), len(D[cat]))
    for o, d in zip(qs, D[cat]):
        row = dict(category=cat, before=o["q"], answer=o["a"][0], was=o["lv"])
        if d.startswith("D|"): row.update(action="deleted", why=REASON[d[2:]])
        elif d.startswith("R"):
            lv, q, *a = d[1:].split("|"); assert len(a) == 4, (cat, d)
            row.update(action="rewritten", now=int(lv) * 100, after=q, choices=a, answer=a[0])
        else: row.update(action="kept", now=int(d) * 100, choices=o["a"])
        count[row["action"]] += 1
        if "now" in row: count[row["now"]] += 1
        rows.append(row)
assert len(rows) == 236, len(rows)
(here / "old-rerated.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(rows), dict(count))
