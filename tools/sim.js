/* Plays whole board nights with bots, using the real rules. node tools/sim.js [nights]
   Bots are not people: "skill" is a random strength, and they choose by simple habits. Use the figures to catch
   broken balance, not as a promise of how a real night feels. */
"use strict";
const { Game, C, TYPE, MARKS } = require("../js/mm-rules.js");
let seed = 7; const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;

/* one player's choice under a habit */
function choose(g, p, habit) {
  const o = g.options(p), by = id => o.find(x => x.id === id);
  if (habit === "bold") return "bold";
  if (habit === "save") return "save";
  if (habit === "adjust") return by("plus").dallah || !by("minus").dallah ? "plus" : "minus";
  if (habit === "trap") return (o.find(x => x.id.startsWith("trap:")) || by("save")).id;
  if (habit === "random") return o[Math.floor(random() * o.length)].id;
  if (habit.startsWith("no-")) { const c = best(g, p, o.filter(x => !({ "no-bold": x.id === "bold", "no-save": x.id === "save", "no-adjust": x.id === "plus" || x.id === "minus", "no-trap": x.id.startsWith("trap:") })[habit])); return c; }
  const c = best(g, p, o), k = c.startsWith("trap") ? "trap" : c === "plus" || c === "minus" ? "adjust" : c.startsWith("item") ? "item" : c;
  picks[k] = (picks[k] || 0) + 1;
  return c;
}
const picks = {};
function best(g, p, o) {
  /* "smart": get the dallah if you can pay for it, else take the best-looking tile, else save or trap */
  const can = g.W(p).money >= g.price(p);
  const value = x => {
    const t = TYPE[x.to], trapRisk = x.steps === p.base ? C.TRAP * .3 : 0;
    let v = t === "points" ? C.POINTS : t === "mark" ? (g.S.rival[x.to] ? -C.TOLL : g.S.owners[x.to] === undefined && g.sponsoring() && g.W(p).money >= 350 ? 110 : C.LAND) : t === "luck" ? 20 : C.LAND;
    if (x.id === "bold") v = v * 2 - (t === "luck" ? 40 : 0) - C.FUEL;
    if (x.id === "save") v += C.SAVE;
    if (x.id.startsWith("trap:")) v += C.TRAP * .35;
    if (x.dallah && can) v += 900;
    if (x.id === "item:wasta") v += x.dallah ? 300 : -200;
    if (x.id === "item:magnet") v += 30;
    return v - trapRisk + random() * 40;
  };
  return o.map(x => [value(x), x.id]).sort((a, b) => b[0] - a[0])[0][1];
}

function night(n, opts, habits) {
  const people = Array.from({ length: n }, (_, i) => ({ id: i, name: "p" + i, team: i % 2 }));
  const g = Game(people, opts, random), S = g.S;
  const skill = people.map(() => .6 + random() * .8);
  const roll = i => random() * skill[i];
  let seconds = 45, longest = 0, half = null;
  for (S.round = 0; S.round < S.rounds; S.round++) {
    if (S.round === S.twist) { half = g.rank(); g.doTwist(); seconds += 45; }
    g.setSteps(people.map((_, i) => [roll(i), i]).sort((a, b) => b[0] - a[0]).map(x => x[1]));
    g.move(Object.fromEntries(S.players.map(p => [p.id, choose(g, p, habits[p.id])])));
    let t = 8 + 4 + 15 + 5;                                              // question, its answer, the choice, moving
    const buyers = g.buyers();
    if (buyers.length === 1) { const p = buyers[0]; p.asked = 2; g.sold(p, g.price(p, p.wasta)); t += 10; }
    else if (buyers.length > 1) {
      buyers.forEach(p => p.asked = 2);
      g.auction(buyers, Object.fromEntries(buyers.map(p => [p.id, Math.min(g.W(p).money, g.price(p, p.wasta) + Math.floor(random() * 3) * 50)]))); t += 17;
    }
    g.tiles(); t += 7;
    let offered = false;
    for (const p of S.players) { const o = g.offer(p); if (o && (habits[p.id] !== "random" || random() < .5) && g.W(p).money - o.cost >= (o.kind === "metro" ? g.S.price - 100 : 60)) { g.accept(p, o); p.asked = 2; offered = true; } }
    if (offered) t += 8;
    const ev = g.nextEvent(), a = g.byId(ev.id), money = {};
    let winner = null;
    if (["penalty", "seller"].includes(ev.ev)) { const b = g.rivalOf(a); winner = roll(a.id) > roll(b.id) ? a.id : b.id; money[winner] = 180; }
    else if (["kafd", "tower", "coaster", "stage", "hum"].includes(ev.ev)) { if (random() < .6) { winner = a.id; money[a.id] = 200; } }
    else { const order = S.players.map(p => [roll(p.id), p.id]).sort((x, y) => y[0] - x[0]); winner = order[0][1]; money[winner] = 150; if (order[1]) money[order[1][1]] = 70; }
    g.settle(ev, money, winner);
    t += { penalty: 28, kafd: 36, tower: 34, coaster: 30, dive: 24, stage: 36, race: 18, hum: 34, lie: 36, seller: 34, snap: 24, who: 26 }[ev.ev];
    longest = Math.max(longest, t); seconds += t;
  }
  const boss = g.rivalBid();
  g.finale(Object.fromEntries(Object.entries(S.wallets).map(([w, x]) => [w, Math.round(x.money * (.6 + random() * .4))])), boss);
  seconds += 60;
  const end = g.rank();
  return { g, half, end, seconds, turn: (seconds - 150) / S.rounds, longest };
}

const NIGHTS = +process.argv[2] || 600;
const pct = (a, b) => (100 * a / b).toFixed(0) + "%";
for (const short of [false, true]) for (const n of [4, 8, 16]) {
  let lead = 0, lastWin = 0, lastUp = 0, sec = 0, turn = 0, long = 0, sales = 0, price = 0, per = 0, none = 0;
  for (let i = 0; i < NIGHTS; i++) {
    const r = night(n, { short }, Array(n).fill("smart"));
    if (r.end[0] === r.half[0]) lead++;
    if (r.end[0] === r.half.at(-1)) lastWin++;
    if (r.end.indexOf(r.half.at(-1)) < Math.ceil(r.end.length / 2)) lastUp++;
    sec += r.seconds; turn += r.turn; long = Math.max(long, r.longest); sales += r.g.S.sales; price += r.g.S.price;
    none += Object.values(r.g.S.wallets).filter(w => !w.dallah).length / n; per += Object.values(r.g.S.wallets)[0].money;
  }
  console.log(`${short ? "short" : "full "} ${String(n).padStart(2)}p | halfway leader wins ${pct(lead, NIGHTS)} | halfway last: wins ${pct(lastWin, NIGHTS)}, ends top half ${pct(lastUp, NIGHTS)} | night ${(sec / NIGHTS / 60).toFixed(0)} min, turn ${(turn / NIGHTS).toFixed(0)}s (max ${long}s) | dallahs sold ${(sales / NIGHTS).toFixed(1)}, end price ${(price / NIGHTS).toFixed(0)}, players with none ${pct(none, NIGHTS)}`);
}
/* is any choice clearly best or useless? Take one option away from one player (everyone else plays smart) and see
   how much their chance falls; and count how often a smart player picks each one. Fair share = 1/n */
if (process.argv[3] !== "fast") for (const short of [false, true]) {
  const n = 8, row = [];
  for (const h of ["smart", "no-bold", "no-save", "no-adjust", "no-trap", "bold", "save", "adjust", "trap", "random", "lone-smart"]) {
    let wins = 0;
    for (let i = 0; i < NIGHTS * 3; i++) {
      const seat = i % n, habits = Array(n).fill(h === "lone-smart" ? "random" : "smart"); habits[seat] = h === "lone-smart" ? "smart" : h;
      if (night(n, { short }, habits).end[0] === "p" + seat) wins++;
    }
    row.push(`${h} ${pct(wins, NIGHTS * 3)}`);
  }
  console.log(`${short ? "short" : "full "} one player of 8 (fair 13%): ${row.join(" | ")}`);
  console.log(`      smart players pick: ${Object.entries(picks).map(([k, v]) => `${k} ${pct(v, Object.values(picks).reduce((a, b) => a + b))}`).join(", ")}`);
}
