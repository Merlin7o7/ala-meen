/* Every Arabic line of the game, in one file: text/ar.txt.
   node tools/text.js extract   writes text/ar.txt from the code
   node tools/text.js apply     writes the lines you changed in text/ar.txt back into the code
   Edit only the text after the tab. Keep every {1} {2}: they are filled in while playing (names, numbers). */
"use strict";
const fs = require("fs"), crypto = require("crypto"), cp = require("child_process"), path = require("path");
const ROOT = path.join(__dirname, ".."), OUT = path.join(ROOT, "text", "ar.txt");
const AR = /[\u0621-\u064A]/;
const files = () => [...fs.readdirSync(path.join(ROOT, "js")).filter(f => f.endsWith(".js")).sort().map(f => "js/" + f), "index.html", "play.html"];
const read = f => fs.readFileSync(path.join(ROOT, f), "utf8");
const hash = s => crypto.createHash("sha1").update(s).digest("hex").slice(0, 10);

/* ---------- a small scanner: finds string and template literals, and the expressions inside templates ---------- */
function literals(src) {
  const out = [];
  let i = 0;
  function code(stopAtBrace) {
    let depth = 0, prev = "";
    while (i < src.length) {
      const c = src[i], d = src[i + 1];
      if (c === "/" && d === "/") { while (i < src.length && src[i] !== "\n") i++; continue; }
      if (c === "/" && d === "*") { i = src.indexOf("*/", i + 2) + 2; continue; }
      if (c === '"' || c === "'") { string(c); prev = "x"; continue; }
      if (c === "`") { template(); prev = "x"; continue; }
      if (c === "/" && (prev === "" || /[(,=:\[!&|?{};+\-*%<>~^]/.test(prev) || /\b(return|typeof|case|of|in)\s*$/.test(src.slice(Math.max(0, i - 8), i)))) {
        let cls = false;
        for (i++; i < src.length && src[i] !== "\n"; i++) { if (src[i] === "\\") i++; else if (src[i] === "[") cls = true; else if (src[i] === "]") cls = false; else if (src[i] === "/" && !cls) break; }
        i++; prev = "x"; continue;
      }
      if (c === "{") depth++;
      if (c === "}") { if (stopAtBrace && !depth) return; depth--; }
      if (!/\s/.test(c)) prev = c;
      i++;
    }
  }
  function string(q) {
    const open = i++, units = [];
    while (i < src.length && src[i] !== q) { const n = src[i] === "\\" ? 2 : 1; units.push({ s: i, e: i + n }); i += n; }
    out.push({ q, open, close: i++, units });
  }
  function template() {
    const lit = { q: "`", open: i++, units: [] };
    while (i < src.length && src[i] !== "`") {
      if (src[i] === "$" && src[i + 1] === "{") { const s = i; i += 2; code(true); i++; lit.units.push({ s, e: i, expr: true }); }
      else { const n = src[i] === "\\" ? 2 : 1; lit.units.push({ s: i, e: i + n }); i += n; }
    }
    lit.close = i++; out.push(lit);
  }
  code(false);
  return out;
}

/* ---------- a literal is cut into lines at HTML tags and line breaks ---------- */
function segments(src, lit) {
  const segs = [], u = lit.units, ch = k => u[k] && !u[k].expr ? src.slice(u[k].s, u[k].e) : "";
  let run = [];
  const flush = () => {
    while (run.length && !run[0].expr && /^(\s|\\[nt])$/.test(src.slice(run[0].s, run[0].e))) run.shift();
    while (run.length && !run.at(-1).expr && /^(\s|\\[nt])$/.test(src.slice(run.at(-1).s, run.at(-1).e))) run.pop();
    if (run.some(x => !x.expr && AR.test(src.slice(x.s, x.e)))) segs.push({ lit, units: run, s: run[0].s, e: run.at(-1).e });
    run = [];
  };
  for (let k = 0; k < u.length; k++) {
    if (ch(k) === "<" && /^[a-zA-Z\/!]$/.test(ch(k + 1))) {
      flush();
      /* inside a tag only attribute values can be read on screen: placeholder="…", data-t="…" */
      while (k < u.length && ch(k) !== ">") {
        if (ch(k) === "=" && (ch(k + 1) === '"' || ch(k + 1) === "'")) { const q = ch(k + 1); for (k += 2; k < u.length && ch(k) !== q; k++) run.push(u[k]); flush(); }
        k++;
      }
      continue;
    }
    if (ch(k) === "\n" || ch(k) === "\\n") { flush(); continue; }
    run.push(u[k]);
  }
  flush();
  return segs;
}
function htmlSegments(src) {
  const plain = src.replace(/<!--[\s\S]*?-->|<(script|style)[\s\S]*?<\/\1>/g, m => " ".repeat(m.length)), segs = [];
  for (const m of plain.matchAll(/[^<>"=\n]*[\u0621-\u064A][^<>"\n]*/g)) {
    const lead = m[0].length - m[0].trimStart().length, text = m[0].trim(), s = m.index + lead;
    segs.push({ s, e: s + text.length, units: [{ s, e: s + text.length }], lit: { q: "" } });
  }
  return segs;
}
/** every editable line of one file, in order, with its placeholders */
function entries(f) {
  const src = read(f);
  const segs = f.endsWith(".html") ? htmlSegments(src) : literals(src).flatMap(l => segments(src, l));
  segs.sort((a, b) => a.s - b.s || b.e - a.e);
  const name = path.basename(f).replace(/\.(js|html)$/, f.endsWith(".html") ? "-page" : "");
  return { src, list: segs.map((g, n) => {
    const holes = [];
    const text = g.units.map(x => x.expr ? (holes.push(x), `{${holes.length}}`) : src.slice(x.s, x.e)).join("");
    const before = src.slice(Math.max(0, g.lit.open - 4), g.lit.open ?? 0), after = src.slice((g.lit.close ?? 0) + 1, (g.lit.close ?? 0) + 3);
    const key = /[=!]==?\s*$/.test(before) || /^\s?[=!]=/.test(after);
    return { id: `${name}:${String(n + 1).padStart(4, "0")}`, ...g, holes, text, key };
  }) };
}

function extract() {
  let out = "# كل كلام اللعبة. عدّل اللي بعد المسافة الطويلة (tab) فقط، واترك {1} {2} مثل ما هي، ثم: node tools/text.js apply\n";
  let total = 0;
  for (const f of files()) {
    const { src, list } = entries(f);
    if (!list.length) continue;
    out += `\n## ${f} ${hash(src)}\n`;
    for (const x of list) {
      if (x.holes.length) out += `#   ${x.holes.map((h, k) => `{${k + 1}} = ${src.slice(h.s + 2, h.e - 1).replace(/\s+/g, " ").slice(0, 60)}`).join("   ")}\n`;
      if (x.key) out += "#   ⚠ the code compares this text: change every copy the same way\n";
      out += `${x.id}\t${x.text}\n`;
    }
    total += list.length;
  }
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, out);
  console.log(`${total} lines written to text/ar.txt`);
}

function apply() {
  const wanted = {};
  let file = "";
  for (const line of fs.readFileSync(OUT, "utf8").split(/\r?\n/)) {
    const h = line.match(/^## (\S+) (\w+)$/);
    if (h) { file = h[1]; wanted[file] = { hash: h[2], lines: {} }; continue; }
    const t = line.match(/^([\w-]+:\d+)\t(.*)$/);
    if (t && file) wanted[file].lines[t[1]] = t[2];
  }
  const done = [], old = {};
  let changed = 0;
  for (const [f, w] of Object.entries(wanted)) {
    const { src, list } = entries(f);
    const edits = list.filter(x => w.lines[x.id] !== undefined && w.lines[x.id] !== x.text);
    if (!edits.length) continue;
    if (hash(src) !== w.hash) throw new Error(`${f} changed since the last extract. Run extract again, then redo the edits.`);
    for (const x of edits) {
      const want = x.holes.map((_, k) => `{${k + 1}}`), got = w.lines[x.id].match(/\{\d+\}/g) || [];
      if (want.some(p => !got.includes(p)) || got.some(p => !want.includes(p))) throw new Error(`${x.id}: keep exactly these: ${want.join(" ") || "no {n}"}`);
    }
    /* a line can hold another line inside one of its {n}, so build from the inside out */
    const render = (s, e, self) => {
      let out = "", at = s;
      for (const x of edits) {
        if (x === self || x.s < at || x.e > e) continue;
        let text = w.lines[x.id];
        if (x.lit.q) text = text.replace(/(?<!\\)(["'`])/g, (m, q) => q === x.lit.q ? "\\" + q : q);
        if (x.lit.q === "`") text = text.replace(/(?<!\\)\$\{/g, "\\${");
        text = text.replace(/\{(\d+)\}/g, (_, k) => { const h = x.holes[k - 1]; return render(h.s, h.e, x); });
        out += src.slice(at, x.s) + text; at = x.e;
      }
      return out + src.slice(at, e);
    };
    old[f] = src; fs.writeFileSync(path.join(ROOT, f), render(0, src.length));
    changed += edits.length; done.push(f);
  }
  for (const f of done.filter(f => f.endsWith(".js"))) {
    try { cp.execFileSync(process.execPath, ["--check", path.join(ROOT, f)], { stdio: "pipe" }); }
    catch (e) { for (const [k, v] of Object.entries(old)) fs.writeFileSync(path.join(ROOT, k), v); throw new Error(`${f} would break; nothing was changed.\n${e.stderr}`); }
  }
  console.log(`${changed} lines changed in ${done.length} files`);
  if (changed) extract();
}
({ extract, apply })[process.argv[2] || "extract"]();
