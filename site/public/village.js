// The village of veillée, ported by hand from veillee.rs. No library, nothing is sent anywhere.
"use strict";
(() => {
const canvas = document.getElementById("village");
if (!canvas) return;
const ctx = canvas.getContext("2d");
const TAU = Math.PI * 2, SOLID = 1, SNOW = 2;

// ---- random numbers: the same generator as the original (splitmix64) ----
function maker(seed) {
  let s = BigInt(seed);
  const M = (1n << 64n) - 1n;
  const next = () => {
    s = (s + 0x9E3779B97F4A7C15n) & M;
    let z = s;
    z = ((z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n) & M;
    z = ((z ^ (z >> 27n)) * 0x94D049BB133111EBn) & M;
    return z ^ (z >> 31n);
  };
  const f = () => Number(next() >> 40n) / (1 << 24);
  return { f, range: (a, b) => a + (b - a) * f(), int: (a, b) => a + Number(next() % BigInt(b - a + 1)) };
}
const rnd = Math.random, clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const mix = (a, b, t) => { t = clamp(t, 0, 1); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; };
const mul = (a, b) => [a[0] * b[0], a[1] * b[1], a[2] * b[2]];

// ---- time of day, around the 48th parallel ----
const NIGHT = { top: [.020, .030, .085], low: [.085, .105, .21], amb: [.29, .35, .56], stars: 1 };
const DAWN = { top: [.20, .26, .46], low: [.93, .62, .52], amb: [.68, .63, .72], stars: .15 };
const DAY = { top: [.56, .66, .78], low: [.82, .87, .91], amb: [.93, .95, 1], stars: 0 };
const DUSK = { top: [.17, .15, .36], low: [.95, .50, .33], amb: [.63, .53, .66], stars: .2 };
const LATE = { top: [.045, .055, .15], low: [.27, .19, .33], amb: [.36, .38, .58], stars: .7 };
function skyAt(c) {
  const k = c.dusk, up = c.rise, down = c.set;
  const keys = [[down - 24, DUSK], [down - 24 + k, LATE], [down - 24 + 2.3 * k, NIGHT], [up - 1.2 * k, NIGHT], [up, DAWN], [up + 1.2, DAY],
    [down - 1.3, DAY], [down, DUSK], [down + k, LATE], [down + 2.3 * k, NIGHT], [up + 24 - 1.2 * k, NIGHT]];
  for (let i = 1; i < keys.length; i++) {
    const [a, s] = keys[i - 1], [b, t] = keys[i];
    if (c.hour >= a && c.hour < b) {
      const k = (c.hour - a) / (b - a);
      return { top: mix(s.top, t.top, k), low: mix(s.low, t.low, k), amb: mix(s.amb, t.amb, k), stars: s.stars + (t.stars - s.stars) * k };
    }
  }
  return NIGHT;
}
// The same hour under a lid of cloud: greyer, darker, no stars.
function overcast(s) {
  const grey = (c, k, by) => { const v = (c[0] + c[1] + c[2]) / 3; return mul(mix(c, [v, v, v], k), by); }, n = s.stars;
  return { top: grey(s.top, .75, [.76, .80, .86]), low: grey(s.low, .80, [.70 + .30 * n, .74 + .30 * n, .78 + .35 * n]), amb: grey(s.amb, .45, [.72 + .20 * n, .77 + .20 * n, .82 + .20 * n]), stars: 0 };
}
// Sunrise, sunset and how slowly it gets dark (1 = as in December).
function sun(yday, summer) {
  const year = d => d * TAU / 365, deg = Math.PI / 180;
  const half = (d, alt) => {
    const decl = -23.44 * deg * Math.cos(year(d + 10)), lat = 48 * deg;
    return Math.acos(clamp((Math.sin(alt * deg) - Math.sin(lat) * Math.sin(decl)) / (Math.cos(lat) * Math.cos(decl)), -1, 1)) * 24 / TAU;
  };
  const b = year(yday - 80), noon = 12.75 + (summer ? 1 : 0) - (9.87 * Math.sin(2 * b) - 7.53 * Math.cos(b) - 1.5 * Math.sin(b)) / 60;
  const dusk = d => half(d, -12) - half(d, -.83);
  return { rise: noon - half(yday, -.83), set: noon + half(yday, -.83), dusk: dusk(yday) / dusk(355) };
}
const ydayOf = d => Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12) - new Date(d.getFullYear(), 0, 1, 12)) / 864e5);
// What the day is like, with the same dice as the original. Christmas and New Year are always white.
const ODDS = [[.82, .18], [.65, .25], [.15, .35], [0, .40], [0, .35], [0, .25], [0, .20], [0, .20], [0, .30], [0, .45], [.05, .55], [.75, .25]];
function dayOf(d) {
  const month = d.getMonth() + 1, mday = d.getDate(), yday = ydayOf(d), [snow, rain] = ODDS[month - 1];
  const dice = maker((d.getFullYear() * 1000 + yday) ^ 0x9A1E).f(), feast = month === 12 && mday >= 20 || month === 1 && mday <= 6;
  return { year: d.getFullYear(), month, mday, yday, weather: feast || dice < snow ? "snow" : dice < snow + rain ? "rain" : "clear" };
}
// The snowman is the one thing that stays when the village changes. He is built on Christmas afternoon and the thaw
// starts after Epiphany: 1 is whole, 0 is a hat on the grass, null is before him or after somebody has come for the hat.
const LOSS = { snow: 0, clear: .10, rain: .45 };
function snowman(day, c) {
  if (day.month === 12) return day.mday >= 25 ? 1 : null;
  if (day.month > 3) return null;
  let left = 1 - (day.mday > 6 || day.month > 1 ? LOSS[day.weather] * ((c.hour + 20) % 24) / 24 : 0);
  for (let k = 6; k < day.yday; k++) left -= LOSS[dayOf(new Date(day.year, 0, k + 1, 12)).weather];
  return left > -.25 ? left : null;
}
// h hat, d coal, c carrot, s scarf, w snow, x snow in the shade. From whole to nothing.
const SNOWMAN = [
  [.85, ["..hhh..", ".hhhhh.", "..dwd..", "..wwcc.", "..ssss.", ".wwwws.", ".wwwww.", "wwwwwww", "wwwwwww"]],
  [.65, ["..hhh..", ".hhhhh.", "..dwd..", "..wwcc.", ".sssss.", ".wwwws.", "wwwwwww"]],
  [.42, [".hhh...", "hhhhh..", "..wcc..", ".sssss.", ".wwwws.", "wwwwwww"]],
  [.20, [".hhh...", "hhhhhc.", ".sssss.", "wwwwwww"]],
  [0, [".hhh...", "hhhhhc.", "wwwssss"]],
  [-9, [".hhh...", "hhhhhc.", "..sssss"]]];
const PLAIN = ["..www..", "..www..", "..xxx..", ".wwwww.", ".xxxxx.", "wwwwwww", "wwwwwww"];
const WORN = { h: [.17, .15, .20], d: [.12, .11, .14], c: [.98, .50, .12], s: [.78, .17, .16], x: [.66, .73, .90] };
const WHITE = [1, 1, 1], SHADE = [.70, .77, .92];
// The colour of the fields when there is no snow on them: January, April, July, October.
const FIELDS = [[.40, .42, .29], [.36, .50, .25], [.50, .55, .28], [.47, .42, .25]];
function grass(yday) { const at = ((yday - 15 + 365) % 365) / 91.25, k = Math.trunc(at); return mix(FIELDS[k % 4], FIELDS[(k + 1) % 4], at - k); }

let chosen = null; // an hour picked with the slider, or null for the visitor's clock
function clock() {
  const d = new Date();
  if (chosen !== null) { // the village's day runs from four to four, so 00:30 is the coming night
    d.setDate(d.getDate() + (chosen < 4 && d.getHours() >= 4 ? 1 : chosen >= 4 && d.getHours() < 4 ? -1 : 0));
    d.setHours(Math.floor(chosen), Math.round((chosen % 1) * 60), 0, 0);
  }
  const summer = d.getTimezoneOffset() < Math.max(new Date(d.getFullYear(), 0, 1).getTimezoneOffset(), new Date(d.getFullYear(), 6, 1).getTimezoneOffset());
  return { ...sun(ydayOf(d), summer), summer, hour: d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600, month: d.getMonth() + 1, day: d.getDate(), unix: d.getTime() / 1000 };
}
const moonPhase = u => ((((u - 947182440) / 86400 / 29.530588853) % 1) + 1) % 1;

function isLit(w, c) {
  if (w.always) return !(c.hour >= c.rise + .9 && c.hour < c.set - .9);
  const first = c.month === 1 && c.day === 1, eve = c.month === 12 && (c.day === 24 || c.day === 31), noel = c.month === 12 && c.day === 25 || first;
  if (first && w.nave) return false; // no mass that night, only the clock
  if (noel && c.hour < 1.1) return true; // midnight: everyone is up, and the lamp waits for those who went out
  const bed = w.bed + (eve ? 2 : 0), past = w.bed + (noel ? 2 : 0) - 24;
  return (c.hour >= w.on + c.set - 16.9 && c.hour < bed) || c.hour < past || (c.hour >= w.wake && c.hour < c.rise + .3);
}

// Seconds before (-) or after midnight on Christmas Eve, if it is that night.
const eveAt = c => c.month !== 12 ? null : c.day === 24 && c.hour > 22 ? (c.hour - 24) * 3600 : c.day === 25 && c.hour < 2 ? c.hour * 3600 : null;
// Seconds after midnight on the first of January, until the street lamps go out.
const newYear = c => c.month === 1 && c.day === 1 && c.hour < 8.4 ? c.hour * 3600 : null;
const COATS = [[.50, .16, .15], [.20, .30, .24], [.42, .30, .18], [.30, .22, .34], [.55, .45, .32], [.16, .18, .26]];
const HELLO = 25; // seconds on the doorstep
const PACE = .42; // pixels a second: they are in no hurry

// ---- the village ----
function World(w, h, seed, day) {
  const snowy = day.weather === "snow", rainy = day.weather === "rain", field = grass(day.yday);
  const r = maker(seed), n = w * h;
  const mat = new Uint8Array(n), base = new Float32Array(n * 3), light = new Float32Array(n * 3);
  const hills = (amp, freq) => Array.from({ length: 4 }, (_, i) => { const k = 1.9 ** i; return [amp / k, freq * k * r.range(.8, 1.2), r.range(0, 6.28)]; });
  const line = (hl, at) => Int32Array.from({ length: w }, (_, x) => Math.trunc(h * at + hl.reduce((s, [a, f, p]) => s + a * Math.sin(x * f + p), 0)));
  const H1 = hills(h * .10, .045), H2 = hills(h * .045, .05), H3 = hills(1.4, .04), H4 = hills(1, .06);
  const far = line(H1, .50), mid = line(H2, .64), ground = line(H3, .80), path = line(H4, .92);
  const stars = [], windows = [], lamps = [], chimneys = [], treeLights = [], flakes = [], doors = [], walkers = [];
  let porch = null;
  let puffs = [], prints = [], rings = [], wet = null, fox = null, foxWait = 6, t = 0, lit = [], bg = null;
  const at = (x, y) => x >= 0 && y >= 0 && x < w && y < h ? y * w + x : -1;
  const put = (x, y, c, k = 1) => { const i = at(x, y); if (i >= 0) { mat[i] = SOLID; base[i * 3] = c[0] * k; base[i * 3 + 1] = c[1] * k; base[i * 3 + 2] = c[2] * k; } };
  const rect = (x, y, rw, rh, c) => { for (let b = y; b < y + rh; b++) for (let a = x; a < x + rw; a++) put(a, b, c, 1 + .025 * ((((a * 7 + b * 13) % 5) + 5) % 5 - 2)); };
  const floor = (x, fw) => { let m = 0; for (let a = Math.max(0, x); a < Math.min(w, x + fw); a++) m = Math.max(m, ground[a]); return m || h; };
  const HUES = [[1, .74, .36], [1, .66, .28], [1, .82, .52]];
  const pane = (x, y, pw, ph) => windows.push({ x, y, w: pw, h: ph, on: r.range(16.2, 18.2), bed: r.range(21.2, 24.8), wake: r.range(6.2, 8.4), always: false, nave: false, hue: HUES[r.int(0, 2)] });

  function house(x) {
    const wall = [[.62, .42, .33], [.70, .62, .52], [.50, .36, .30], [.58, .55, .56], [.66, .50, .38]][r.int(0, 4)];
    const roof = [[.36, .20, .19], [.27, .26, .33], [.40, .25, .18]][r.int(0, 2)];
    const hw = r.int(5, 7) * 2 + 1, floors = h > 56 ? r.int(1, 2) : 1, wh = floors * 5 + 1, gy = floor(x, hw), top = gy - wh, half = hw >> 1, cx = x + half;
    rect(x + 1, top, hw - 2, wh, wall);
    const rh = (half * 3 >> 2) + 1, ch = r.f() < .5 ? cx - (hw >> 2) : cx + (hw >> 2);
    rect(ch, top - rh + 1, 2, rh, [.42, .28, .25]);
    chimneys.push([ch, top - rh]);
    for (let k = 0; k < rh; k++) { const s = Math.min(Math.trunc((k + 1) * (half + 1) / rh), half); rect(cx - s, top - rh + k, s * 2 + 1, 1, roof); }
    const door = r.int(0, 1) === 0;
    for (let f = 0; f < floors; f++) for (let wx = x + 3; wx + 2 <= x + hw - 3; wx += 4) {
      const y = top + 1 + f * 5;
      if (f === floors - 1 && ((door && wx === x + 3) || (!door && wx + 6 > x + hw - 3))) { rect(wx, y + 1, 2, 4, [.30, .17, .13]); doors.push([wx, y + 1]); } else pane(wx, y + 1, 2, 2);
    }
    return hw;
  }
  function church(x) {
    const tw = 7, nave = 15, gy = floor(x, tw + nave), th = Math.trunc(h * .24), sh = Math.trunc(th * 2 / 3), gold = [.75, .62, .30];
    rect(x + tw, gy - 8, nave, 8, [.60, .58, .60]);
    for (let k = 0; k < 6; k++) rect(x + tw, gy - 14 + k, nave - 5 + k, 1, [.27, .27, .35]);
    rect(x, gy - th, tw, th, [.66, .64, .65]);
    for (let k = 0; k < sh; k++) { const s = Math.trunc(k * 4 / sh); rect(x + 3 - s, gy - th - sh + k, s * 2 + 1, 1, [.25, .27, .36]); }
    const tip = gy - th - sh;
    for (let k = 1; k < 4; k++) put(x + 3, tip - k, gold);
    put(x + 2, tip - 2, gold); put(x + 4, tip - 2, gold);
    pane(x + 2, gy - th + 2, 3, 3); // the clock face
    for (let k = 0; k < 3; k++) pane(x + tw + 2 + k * 4, gy - 6, 2, 4);
    rect(x + 2, gy - 4, 3, 4, [.30, .18, .14]);
    porch = [x + 2, gy - 4];
    windows.slice(-4).forEach((p, k) => { p.bed = 23.9; p.nave = k > 0; p.hue = [[1, .86, .60], [1, .45, .35], [.55, .70, 1], [1, .75, .35]][k]; });
    return tw + nave;
  }
  function pine(x) {
    const ph = r.int(9, Math.max(Math.trunc(h / 5), 11)), half = Math.trunc(ph * 2 / 5), cx = x + half, gy = floor(x, half * 2 + 1);
    const green = [r.range(.10, .17), r.range(.27, .36), r.range(.20, .27)];
    rect(cx, gy - 2, 1, 2, [.28, .18, .13]);
    const festive = r.f() < .22;
    for (let k = 0; k < ph - 1; k++) {
      const tier = k % 4, hw = Math.min(Math.trunc(k * half / ph) + (tier === 3 ? 1 : 0), half);
      rect(cx - hw, gy - 1 - ph + k, hw * 2 + 1, 1, tier === 0 ? mul(green, [.75, .75, .75]) : green);
      if (festive && k > 1 && k % 2 === 0) treeLights.push([cx + r.int(-hw, hw), gy - 1 - ph + k, [[1, .25, .2], [1, .8, .3], [.35, .6, 1], [.4, 1, .45]][r.int(0, 3)], r.range(0, 6.28)]);
    }
    if (festive) treeLights.push([cx, gy - 2 - ph, [1, .9, .5], 0]);
    return half * 2 + 1;
  }
  function lamp(x) {
    const gy = floor(x, 1), c = [.20, .20, .24];
    for (let y = gy - 8; y < gy; y++) put(x, y, c);
    put(x - 1, gy - 9, c); put(x, gy - 9, c); put(x + 1, gy - 9, c);
    lamps.push([x, gy - 8]);
  }
  function flake(anywhere) {
    const near = rnd() < .25;
    if (rainy) return { x: rnd() * (w + 20) - 10, y: anywhere ? rnd() * h : -1 - rnd() * 7, v: near ? 2.3 + rnd() * .6 : 1.5 + rnd() * .6, s: near ? .4 + rnd() * .6 : rnd() * .7, near }; // s: how far down the ground it lands
    return { x: rnd() * (w + 20) - 10, y: anywhere ? rnd() * h : -1, v: near ? .42 + rnd() * .2 : .18 + rnd() * .18, s: rnd() * TAU, near };
  }

  for (let k = 0; k < Math.trunc(n / 90); k++) stars.push([r.int(0, w - 1), r.int(0, h >> 1), r.range(.2, 1), r.range(0, 6.28)]);
  for (let x = 0; x < w; x++) for (let y = ground[x]; y < h; y++) put(x, y, snowy ? [.80, .85, .94] : field, snowy ? 1 : 1 + .035 * (((x * 7 + y * 31) ^ (Math.trunc(x / 3) * 13 + y * 5)) % 5 - 2)); // grass comes in tufts
  {
    const churchAt = w * r.range(.36, .60);
    let x = r.int(1, 4), done = false;
    while (x < w - 6) {
      if (!done && x >= churchAt && x + 22 < w) { x += church(x) + r.int(2, 4); done = true; continue; }
      const roll = r.f();
      if (roll < .52 && x + 17 < w) x += house(x) + r.int(1, 4); else if (roll < .90) x += pine(x) + r.int(0, 2); else { lamp(x + 1); x += 4; }
    }
    if (!lamps.length) lamp(Math.trunc(w / 3));
    if (windows.length) windows[r.int(0, windows.length - 1)].always = true; // this one never goes out
    if (snowy || rainy) for (let k = 0; k < Math.trunc(n / (rainy ? 70 : 38)); k++) flakes.push(flake(true));
  }
  if (rainy) { // how wet the ground is, from .2 (damp grass) to 1 (a puddle); water lies flat, so the shapes are long
    const q = maker(seed ^ 0x9A1E), waves = freq => Array.from({ length: 4 }, (_, i) => { const k = 1.9 ** i; return [1 / k, freq * k * q.range(.8, 1.2), q.range(0, 6.28)]; });
    const A = waves(.055), B = waves(.30), sum = (hl, x) => hl.reduce((s, [a, f, p]) => s + a * Math.sin(x * f + p), 0);
    wet = new Float32Array(n);
    for (let x = 0; x < w; x++) for (let y = Math.max(ground[x], 0); y < h; y++) wet[y * w + x] = .2 + .8 * clamp((sum(A, x + y * 3.1) + .9 * sum(B, y + 60) + .02 * (y - ground[x]) - .15) * 4, 0, 1);
  }
  if (porch) { // who goes to midnight mass, and when they arrive and leave, in seconds from midnight
    const q = maker(seed ^ 0x1224);
    for (const d of doors) {
      if (q.f() < .15) continue; // somebody has to watch the fire
      const m = q.int(1, 4), there = q.range(-1500, -330), back = 2700 + q.range(0, 260);
      for (let i = 0; i < m; i++) {
        const lag = i * q.range(9, 13), child = i > 0 && q.f() < .5;
        walkers.push({ home: d[0] + .5, there: there + lag, back: back + lag, child, lantern: i === 0, coat: COATS[q.int(0, 5)] });
      }
    }
  }

  const relay = [], doorsteps = doors.map(() => 0); // who carries the new year to whom, and when each door gets its light
  {
    const q = maker(seed ^ 0x0101), order = doors.map((_, k) => k);
    if (q.f() < .5) order.reverse();
    let leave = HELLO;
    for (let k = 1; k < order.length; k++) {
      const [from, to] = [order[k - 1], order[k]], there = leave + Math.abs(doors[to][0] - doors[from][0]) / PACE;
      relay.push({ from, to, leave, there, back: there + HELLO + 9, child: q.f() < .4, coats: [COATS[q.int(0, 5)], COATS[q.int(0, 5)]] });
      doorsteps[to] = there;
      leave = there + HELLO;
    }
  }

  function relight(c) {
    const now = windows.map(p => isLit(p, c)), first = newYear(c);
    for (const s of doorsteps) now.push(first !== null && first >= s);
    now.push(!(c.hour >= c.rise - .2 && c.hour < c.set - .3));
    if (now.length === lit.length && now.every((v, k) => v === lit[k])) return;
    const src = windows.filter((_, k) => now[k]).map(p => [p.x + p.w / 2 - .5, p.y + p.h / 2, p.hue, .20, 9]);
    if (now[now.length - 1]) lamps.forEach(l => src.push([l[0], l[1], [1, .72, .36], .42, 18]));
    light.fill(0);
    for (const [sx, sy, hue, power, reach] of src)
      for (let y = Math.trunc(sy - reach); y <= sy + reach; y++) for (let x = Math.trunc(sx - reach); x <= sx + reach; x++) {
        const d = Math.hypot(x - sx, y - sy) / reach, i = at(x, y);
        if (d < 1 && i >= 0) { const v = power * (1 - d) ** 2; light[i * 3] += hue[0] * v; light[i * 3 + 1] += hue[1] * v; light[i * 3 + 2] += hue[2] * v; }
      }
    lit = now;
  }

  function settle(x, y) {
    const free = (a, b) => { const i = at(a, b); return i >= 0 && mat[i] === 0; };
    for (let k = 0; k < h; k++) {
      if (free(x, y + 1)) { y++; continue; }
      const d = rnd() < .5 ? 1 : -1, slope = d => free(x + d, y) && free(x + d, y + 1) && free(x + d, y + 2);
      if (slope(d)) { x += d; y++; } else if (slope(-d)) { x -= d; y++; } else break;
    }
    const i = at(x, y);
    if (i < 0 || mat[i]) return;
    let depth = 0;
    while (at(x, y + 1 + depth) >= 0 && mat[at(x, y + 1 + depth)] === SNOW) depth++;
    if (depth < (y + 1 + depth < h && y + 1 + depth >= ground[x] ? 4 : 2)) mat[i] = SNOW;
  }
  const windAt = t => .10 * Math.sin(t * .11) + .07 * Math.sin(t * .043 + 1);

  function pour(wind) {
    for (let k = 0; k < flakes.length; k++) {
      const f = flakes[k];
      f.y += f.v; f.x += (wind * 1.2 + .12) * f.v;
      const x = Math.round(f.x), y = Math.round(f.y), inside = x >= 0 && x < w, g = inside ? ground[x] : h, land = g + Math.trunc((h - g) * f.s), i = at(x, y);
      const roof = !f.near && y < g && i >= 0 && mat[i] !== 0;
      if (!roof && y < land) continue;
      if (inside && rnd() < .5) rings.push([x, roof ? y - 1 : Math.min(land, h - 1), roof ? .35 : 1]);
      flakes[k] = flake(false);
    }
    for (const p of rings) p[2] -= .14;
    rings = rings.filter(p => p[2] > 0);
  }
  const fires = day.month < 5 || day.month > 9;
  function step() {
    t += .05;
    const wind = windAt(t);
    if (rainy) pour(wind); else for (let k = 0; k < flakes.length; k++) {
      const f = flakes[k];
      f.y += f.v;
      f.x += wind * (f.near ? 1.7 : 1) + .09 * Math.sin(t * 1.3 + f.s);
      const x = Math.round(f.x), y = Math.round(f.y), i = at(x, y), hit = !f.near && i >= 0 && mat[i] !== 0;
      if (hit && y > 0) settle(x, y - 1);
      if (hit || y >= h || f.x < -12 || f.x > w + 12) flakes[k] = flake(false);
    }
    for (let k = 0; k < n / 2500 + 1; k++) { // a little of it blows away again
      const i = Math.trunc(rnd() * (n - w)) + w;
      if (mat[i] === SNOW && mat[i - w] === 0 && rnd() < .25) mat[i] = 0;
    }
    if (fires) for (const c of chimneys) if (rnd() < .10) puffs.push({ x: c[0] + rnd(), y: c[1], age: 0 });
    for (const p of puffs) { p.age += .011; p.y -= .13; p.x += wind * 1.2 + .05 * Math.sin(p.y * .5 + t); }
    puffs = puffs.filter(p => p.age < 1);
    for (const p of prints) p[2] -= .0012;
    prints = prints.filter(p => p[2] > 0);
    if (!fox) {
      foxWait -= .05;
      if (foxWait < 0) { const right = rnd() < .5; fox = { x: right ? -8 : w + 8, dir: right ? 1 : -1, pause: 0 }; }
    } else if (fox.pause > 0) fox.pause -= .05;
    else {
      const before = Math.trunc(fox.x);
      fox.x += fox.dir * .27;
      const x = Math.trunc(fox.x);
      if (x !== before && x % 3 === 0 && x >= 0 && x < w && snowy) prints.push([x, path[x] + (x / 3) % 2, 1]);
      if (rnd() < .004) fox.pause = 1.5 + rnd() * 2.5; // stops, listens
      if (fox.x < -9 || fox.x > w + 9) { fox = null; foxWait = 40 + rnd() * 80; }
    }
  }

  // Sky, moon and hills only change with the hour: painted once, then copied.
  function backdrop(c, sky) {
    const px = new Float32Array(n * 3), hz = h * .66;
    const set = (i, v) => { px[i * 3] = v[0]; px[i * 3 + 1] = v[1]; px[i * 3 + 2] = v[2]; };
    for (let y = 0; y < h; y++) { const v = mix(sky.top, sky.low, (y / hz) ** 1.5); for (let x = 0; x < w; x++) set(y * w + x, v); }
    const ph = moonPhase(c.unix), d = ((c.hour - (c.summer ? 1 : 0) - (12 + ph * 24) + 36) % 24 + 24) % 24 - 12;
    if (!rainy && Math.abs(d) <= 7.5) {
      const mx = w * (.5 + d / 17), my = h * (.13 + .30 * (d / 7.5) ** 2), rad = clamp(h / 17, 2.5, 6), lum = .25 + .75 * sky.stars, full = (1 - Math.cos(ph * TAU)) / 2, a = ph * TAU;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const dx = (x - mx) / rad, dy = (y - my) / rad, r2 = dx * dx + dy * dy, i = y * w + x;
        if (r2 > 40) continue;
        const g = .16 * full * lum * (1 - r2 / 40) ** 3;
        px[i * 3] += .55 * g; px[i * 3 + 1] += .62 * g; px[i * 3 + 2] += .80 * g;
        if (r2 <= 1) {
          const sea = (p, q, s) => (dx - p) ** 2 + (dy - q) ** 2 < s * s;
          const m = sea(-.35, -.30, .34) || sea(.25, -.38, .22) || sea(.42, .05, .24) || sea(-.45, .25, .20) ? .86 : 1;
          const sun = dx * Math.sin(a) - Math.sqrt(1 - r2) * Math.cos(a);
          set(i, mix([px[i * 3], px[i * 3 + 1], px[i * 3 + 2]], [.98 * m, .96 * m, .88 * m], clamp(sun * 5 + .5, .04, 1) * lum));
        }
      }
    }
    const rock = mix(mul(snowy ? [.38, .44, .58] : mix(field, [.36, .44, .54], .55), sky.amb), sky.low, .42), cap = snowy ? mix(mul([.72, .78, .90], sky.amb), sky.low, .42) : rock;
    const wood = mix(mul(snowy ? [.24, .33, .38] : mix(field, [.16, .30, .26], .65), sky.amb), sky.low, .20);
    for (let x = 0; x < w; x++) {
      for (let y = Math.max(far[x], 0); y < h; y++) set(y * w + x, y - far[x] < 3 + x * 5 % 4 && far[x] < h / 2 + 2 ? cap : rock);
      for (let y = Math.max(mid[x] - [0, 2, 1, 3, 0, 1][x % 6], 0); y < h; y++) set(y * w + x, wood);
    }
    return px;
  }

  const FOX = [
    ["..........o.o.", "..........oooo", "oo..oooooooowd", "wooooooooooww.", ".ww.ooooooow..", "....o.o..o.o..", "....d.d..d.d.."],
    ["..........o.o.", "o.........oooo", "wo..oooooooowd", ".oooooooooowww", "..w.ooooooow..", "...o..o..o..o.", "...d...dd...d."],
    ["..........o.o.", "..........oooo", "..........oowd", "....oooooooww.", "oooooooooooow.", "wwo.o.o..o.o..", "....d.d..d.d.."]];
  const FUR = { o: [.92, .45, .16], w: [.95, .92, .88], d: [.22, .13, .12] };
  let bgKey = "";

  const feet = x => ground[clamp(Math.trunc(x), 0, w - 1)] + 2;
  function glow(px, blend, gx, gy, reach, power) {
    for (let y = gy - reach; y <= gy + reach; y++) for (let x = gx - reach; x <= gx + reach; x++) {
      const i = at(x, y), d = Math.hypot(x - gx, y - gy) / reach;
      if (i >= 0 && d < 1) { const v = .25 + 1.1 * (px[i * 3] + px[i * 3 + 1] + px[i * 3 + 2]) / 3; blend(i, [v, v * .66, v * .34], Math.min(power * (1 - d) ** 1.6, .85)); }
    }
  }
  // The steps of one walk begun at `start`; they fill in again after `life` seconds.
  function steps(worn, from, way, all, start, s, life) {
    for (let d = 0; d < Math.min(all, (s - start) * PACE); d += 3) {
      const a = 1 - (s - start - d / PACE) / life, x = from + way * d, i = at(Math.trunc(x), feet(x) + 1 + Math.trunc(d / 3) % 2);
      if (a > 0 && i >= 0) worn.set(i, Math.max(worn.get(i) || 0, a));
    }
  }
  const tread = (px, worn) => { for (const [i, a] of worn) { px[i * 3] *= 1 - .34 * a; px[i * 3 + 1] *= 1 - .30 * a; px[i * 3 + 2] *= 1 - .20 * a; } };
  // `gone` is how far they have walked, for the legs; `flicker` is null without a lantern.
  function person(px, A, blend, x, dir, gone, child, coat, flicker, y = feet(x)) {
    const xi = Math.trunc(x), up = child ? 1 : 2, l = Math.max(at(xi, y), 0) * 3;
    const shade = [A[0] + .30 + light[l] * 1.2, A[1] + .22 + light[l + 1] * 1.2, A[2] + .12 + light[l + 2] * 1.2];
    const dot = (a, b, v) => { const i = at(a, b); if (i >= 0) blend(i, mul(v, shade), 1); };
    for (let k = 1; k <= up; k++) { dot(xi, y - k, coat); dot(xi + 1, y - k, coat); }
    dot(xi + (dir > 0 ? 1 : 0), y - up - 1, [.88, .66, .52]);
    dot(xi + (dir > 0 ? 0 : 1), y - up - 1, mul(coat, [.7, .7, .7]));
    dot(xi + Math.trunc(gone / 1.5) % 2, y, [.16, .13, .15]);
    if (flicker !== null) {
      const lx = dir > 0 ? xi + 3 : xi - 2, i = at(lx, y - 1);
      glow(px, blend, lx, y - 1, 11, .85 + .08 * Math.sin(t * 2.3 + flicker));
      if (i >= 0) blend(i, [1, .88, .55], 1);
    }
  }

  function mass(s, A, px, blend) {
    const [door, top] = porch, goal = door + 1;
    const worn = new Map(); // steps stay in the snow for a while; walking in someone's steps makes them no deeper
    for (const p of walkers) {
      const dir = Math.sign(goal - p.home), all = Math.abs(goal - p.home);
      for (const [from, start, way] of [[p.home, p.there - all / PACE, dir], [goal, p.back, -dir]])
        steps(worn, from, way, all, start, s, 1500);
    }
    tread(px, worn);
    if ((s >= -1700 && s < -200) || (s >= 2640 && s < 3060)) {
      for (let y = top; y < top + 4; y++) for (let x = door; x < door + 3; x++) { const i = at(x, y); if (i >= 0) blend(i, [1, .78, .44], 1); }
      glow(px, blend, door + 1, top + 4, 12, .8);
    }
    for (const p of walkers) {
      let dir = Math.sign(goal - p.home);
      const all = Math.abs(goal - p.home), going = s <= p.there, x = goal - dir * (going ? p.there - s : Math.max(s - p.back, 0)) * PACE, gone = Math.abs(goal - x);
      if (!going) dir = -dir;
      if (gone > all || gone < .5) continue; // at home, or inside
      person(px, A, blend, x, dir, gone, p.child, p.coat, p.lantern ? p.home : null);
    }
  }
  // New Year's night: each house carries the lantern to the next one, then walks home.
  function carry(s, A, px, blend) {
    const worn = new Map(), door = k => doors[k][0] + .5;
    for (const v of relay) {
      const a = door(v.from), b = door(v.to), dir = Math.sign(b - a), all = Math.abs(b - a);
      steps(worn, a, dir, all, v.leave, s, 14400); steps(worn, b, -dir, all, v.back, s, 14400);
    }
    tread(px, worn);
    doors.forEach(([x, y], k) => { // a door is open from the moment the light comes until it has gone on
      if (s < doorsteps[k] - 4 || s > doorsteps[k] + HELLO + 12) return;
      for (let b = y; b < y + 4; b++) for (let a = x; a < x + 2; a++) { const i = at(a, b); if (i >= 0) blend(i, [1, .78, .44], 1); }
      glow(px, blend, x + 1, y + 4, 10, .6);
    });
    for (const v of relay) {
      const a = door(v.from), b = door(v.to), dir = Math.sign(b - a), all = Math.abs(b - a), going = s < v.back;
      const gone = going ? Math.min((s - v.leave) * PACE, all) : all - (s - v.back) * PACE;
      if (gone <= 0) continue; // at home
      const x = a + dir * gone, way = going ? dir : -dir;
      if (v.child && gone > 6) person(px, A, blend, x - dir * 5, way, gone + 1, true, v.coats[1], null); // behind on the way there, ahead on the way home
      person(px, A, blend, x, way, gone, false, v.coats[0], s < v.there + HELLO ? a : null); // then the neighbour takes the lantern
    }
  }

  // Where the snowman stands: the same side every year, but not in front of a door or a lamp.
  function clearing() {
    let best = 1e9, x = w >> 1;
    for (let a = w >> 2; a <= Math.trunc(w * 4 / 5); a++) {
      const near = doors.filter(d => Math.abs(d[0] + 1 - a) < 7).length + lamps.filter(l => Math.abs(l[0] - a) < 6).length;
      const cost = Math.abs(a - Math.trunc(w * 5 / 8)) + 60 * near;
      if (cost < best) { best = cost; x = a; }
    }
    return [x, ground[x] + Math.max(Math.trunc((path[x] - ground[x]) * 5 / 9), 3)];
  }
  const packed = (i, v, A) => [0, 1, 2].map(e => v[e] * (A[e] + .10 + light[i * 3 + e] * 1.2));
  function drawSnowman(art, A, px, blend) {
    const [x0, y0] = man;
    for (let k = -3; k <= 4; k++) { const i = at(x0 + k, y0 + 1) * 3; if (i >= 0) { px[i] *= .84; px[i + 1] *= .87; px[i + 2] *= .93; } } // his shadow
    art.forEach((row, b) => [...row].forEach((ch, k) => {
      const i = at(x0 + k - 3, y0 + 1 - art.length + b);
      if (ch !== "." && i >= 0) blend(i, packed(i, ch === "w" ? mix(WHITE, SHADE, clamp((k - 2) / 4, 0, 1)) : WORN[ch], A), 1);
    }));
  }
  // Christmas afternoon, `m` minutes after three: three children, three snowballs. The smallest goes home for the hat.
  function building(m, A, px, blend) {
    if (m < 0) return;
    const [cx, cy] = man;
    // Where something is on its way through [minute, place] pairs, and which way it is going.
    const along = keys => {
      for (let k = 1; k < keys.length; k++) if (m < keys[k][0]) { const [a, x] = keys[k - 1], [b, y] = keys[k]; return [x + (y - x) * clamp((m - a) / (b - a), 0, 1), y - x]; }
      return [keys[keys.length - 1][1], 0];
    };
    const homes = doors.map(d => d[0] + .5).sort((a, b) => Math.abs(a - cx) - Math.abs(b - cx));
    const home = k => homes[Math.min(k, homes.length - 1)] ?? -9, trip = k => Math.abs(home(k) - cx) / PACE / 60;
    const hat = 50 + 2 * trip(0), end = Math.max(hat + 14, 78); // when the smallest is back with it, and when they go in
    const first = [[4, cx - 30], [11, cx + 24], [11.5, cx + 24], [18, cx]], third = [[40, cx - 20], [46, cx - 5]];
    const second = [[19, cx + 34], [25, cx + 12], [25.5, cx + 12], [31, cx + 30], [31.5, cx + 30], [38, cx + 5]];
    // What has been rolled up leaves a bare lane, until it has snowed on it for a few hours.
    const bare = mix(WHITE, [.80, .84, .90], Math.max(1 - Math.max(m - 45, 0) / 240, 0));
    for (const [keys, lane] of [[first, 0], [second, -1], [third, 0]]) {
      if (m < keys[0][0]) continue;
      const seen = [along(keys)[0], ...keys.filter(k => k[0] <= m).map(k => k[1])];
      for (let x = Math.trunc(Math.min(...seen)); x <= Math.trunc(Math.max(...seen)); x++) { const i = at(x, cy + lane) * 3; if (i >= 0) for (let e = 0; e < 3; e++) px[i + e] *= bare[e]; }
    }
    const art = m >= hat ? SNOWMAN[0][1] : m >= 47 ? PLAIN : m >= 39 ? PLAIN.slice(3) : m >= 18 ? [".wwwww.", "wwwwwww", "wwwwwww"] : null;
    if (art) drawSnowman(art, A, px, blend);
    for (const [keys, small, big, lane, rest] of [[first, 2, 5.9, 0, 0], [second, 2, 4.9, -1, 1], [third, 2, 3.9, 0, 1]]) {
      const start = keys[0][0], stop = keys[keys.length - 1][0];
      if (m < start || m >= stop + rest) continue;
      // Its corners come off once it is big enough to be round.
      const n = Math.trunc(small + (big - small) * Math.min((m - start) / (stop - start), 1)), x = Math.trunc(along(keys)[0]);
      for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) {
        if (n > 3 && (a === 0 || a === n - 1) && (b === 0 || b === n - 1)) continue;
        const i = at(x + a - (n >> 1), cy + lane - b);
        if (i >= 0) blend(i, packed(i, mix(WHITE, SHADE, a / n), A), 1);
      }
    }
    if (!homes.length) return;
    const outing = (k, mid) => {
      const v = [[.3 * k, home(k)], [.3 * k + trip(k), mid[0][1]]];
      v.push(...mid.filter(p => p[0] > v[1][0] + .1));
      const last = v[v.length - 1][1];
      v.push([end + .4 * k, last], [end + .4 * k + Math.abs(home(k) - last) / PACE / 60, home(k)]);
      return v;
    };
    const smallest = outing(0, [[3.9, cx - 9], [38.8, cx - 9], [39.8, cx - 23], [46, cx - 8], [47, cx - 5], [48, cx - 5], [48 + trip(0), home(0)], [49 + trip(0), home(0)], [hat - .6, cx - 5], [hat + 6, cx - 5], [hat + 6.5, cx - 9]]);
    const pusher = outing(1, [[4, cx - 34], [11, cx + 20], [11.5, cx + 28], [18, cx + 4], [18.6, cx + 13], [hat + 1, cx + 13], [hat + 1.6, cx + 5]]);
    const other = outing(2, [[4, cx + 9], [17, cx + 9], [19, cx + 37], [25, cx + 15], [25.5, cx + 8], [31, cx + 26], [31.5, cx + 33], [38, cx + 8], [hat + 3, cx + 8], [hat + 5, cx + 22], [hat + 8, cx + 9]]);
    for (const [k, keys, coat, lane] of [[2, other, COATS[4], -1], [1, pusher, COATS[1], 0], [0, smallest, COATS[0], 1]]) {
      if (m < keys[0][0] || m >= keys[keys.length - 1][0]) continue;
      const [x, going] = along(keys), out = Math.min(Math.abs(x - home(k)) / 8, 1), y = feet(x); // from the doorstep down to the field
      person(px, A, blend, x, Math.sign(going || cx - x), going ? Math.abs(x) : 0, true, coat, null, y + Math.trunc((cy + lane - y) * out));
    }
  }

  // Wet ground shows what stands on it a second time, upside down, longer and less sure of itself.
  function mirror(px, sky) {
    const up = px.slice(), top = sky.top;
    for (let x = 0; x < w; x++) for (let g = ground[x], y = Math.max(g, 0); y < h; y++) {
      const i = y * w + x, j = i * 3, d = y - g, sway = (.05 * d + .4) * Math.sin(y * 1.9 + t * 1.6 + Math.sin(x * .13));
      const sx = clamp(Math.round(x + sway), 0, w - 1), deep = Math.trunc(d * 4 / 5), look = e => at(sx, g - 1 - e) * 3, from = look(deep);
      // A light runs down towards whoever is looking: keep the brightest thing just below it.
      let best = 0, lamp = 0;
      for (let k = 0, m = Math.trunc(d / 2); k <= m; k++) {
        const q = look(deep - k);
        if (q < 0) continue;
        const v = Math.max(up[q] - .55, up[q + 2] - up[q] - .2, 0) * (1 - k / (m + 1));
        if (v > best) { best = v; lamp = q; }
      }
      const a = wet[i] * .72, b = Math.min(best * (1 - sky.amb[0]) * (.9 + 1.1 * wet[i]), 1);
      for (let e = 0; e < 3; e++) {
        const v = px[j + e] * [.80, .82, .86][e] * (1 - a) + (from >= 0 ? up[from + e] : top[e]) * [.86, .88, .92][e] * a;
        px[j + e] = b > 0 ? v + (up[lamp + e] - v) * b : v;
      }
    }
  }
  function drops(px, A, blend) {
    const lean = windAt(t) * 1.2 + .12, B = [A[0] * .95 + .06, A[1] + .06, A[2] * 1.08 + .06];
    for (const [x, y, a] of rings) for (const [dx, k] of [[-1, .6], [0, .25], [1, .6]]) {
      const i = at(x + dx, y) * 3;
      if (i >= 0) for (let e = 0; e < 3; e++) px[i + e] += (A[e] + light[i + e] * 1.2) * .28 * a * k;
    }
    for (const f of flakes) {
      const [long, a] = f.near ? [5, .30] : [3, .17];
      for (let k = 0; k < long; k++) {
        const i = at(Math.round(f.x - k * lean), Math.round(f.y) - k), l = i * 3;
        if (i >= 0) blend(i, [B[0] + light[l] * 2.2, B[1] + light[l + 1] * 2.2, B[2] + light[l + 2] * 2.2], a * (1 - k / (long + 1)) + .5 * Math.min(light[l], .5));
      }
    }
  }

  function render(c, out) {
    relight(c);
    const sky = rainy ? overcast(skyAt(c)) : skyAt(c), key = Math.floor(c.hour * 60) + "/" + c.day;
    if (key !== bgKey) { bg = backdrop(c, sky); bgKey = key; }
    const px = Float32Array.from(bg), A = sky.amb;
    const blend = (i, v, a) => { i *= 3; px[i] += (v[0] - px[i]) * a; px[i + 1] += (v[1] - px[i + 1]) * a; px[i + 2] += (v[2] - px[i + 2]) * a; };
    if (sky.stars > 0) for (const [x, y, b, p] of stars) if (y < far[x] && y < mid[x] - 3) {
      const v = sky.stars * b * (.55 + .35 * Math.sin(t * .9 + p)), i = (y * w + x) * 3;
      px[i] += .8 * v; px[i + 1] += .85 * v; px[i + 2] += v;
    }
    for (let i = 0; i < n; i++) {
      const j = i * 3, m = mat[i];
      if (m === 0) { px[j] += light[j] * .3; px[j + 1] += light[j + 1] * .3; px[j + 2] += light[j + 2] * .3; continue; }
      const s = m === SNOW;
      px[j] = (s ? .95 : base[j]) * (A[0] + light[j] * 1.5);
      px[j + 1] = (s ? .97 : base[j + 1]) * (A[1] + light[j + 1] * 1.5);
      px[j + 2] = (s ? 1 : base[j + 2]) * (A[2] + light[j + 2] * 1.5);
    }
    for (let x = 0; x < w; x++) for (let y = Math.max(ground[x], 0), g = y; y < h; y++) {
      const i = y * w + x;
      if (mat[i] === SOLID) { const k = 1 - .20 * (y - g) / Math.max(h - 1 - g, 1); px[i * 3] *= k * .97; px[i * 3 + 1] *= k * .98; px[i * 3 + 2] *= k; }
    }
    windows.forEach((p, k) => {
      const f = .95 + .05 * Math.sin(t * 2.1 + k * 1.7), v = lit[k] ? mul(p.hue, [f, f, f]) : mul([.20, .24, .32], A);
      for (let y = p.y; y < p.y + p.h; y++) for (let x = p.x; x < p.x + p.w; x++) { const i = at(x, y); if (i >= 0) blend(i, v, 1); }
    });
    const on = lit[lit.length - 1];
    for (const [x, y] of lamps) { const i = at(x, y); if (i >= 0) blend(i, on ? [1, .90, .62] : [.5, .5, .5], 1); }
    if (on && (day.month === 12 || day.month === 1 && day.mday <= 10)) for (const [x, y, v, p] of treeLights) { const i = at(x, y); if (i >= 0 && mat[i] !== SNOW) blend(i, v, .55 + .45 * Math.sin(t * 1.6 + p)); }
    const smoke = [.8 * (A[0] + .1), .8 * (A[1] + .1), .86 * (A[2] + .1)];
    for (const p of puffs) {
      const rad = .6 + p.age * 1.9, a = .30 * (1 - p.age);
      for (let y = Math.trunc(p.y - rad); y <= Math.trunc(p.y + rad); y++) for (let x = Math.trunc(p.x - rad); x <= Math.trunc(p.x + rad); x++) { const i = at(x, y); if (i >= 0) blend(i, smoke, a); }
    }
    for (const [x, y, a] of prints) { const i = at(x, y) * 3; if (i >= 0) { px[i] *= 1 - .38 * a; px[i + 1] *= 1 - .34 * a; px[i + 2] *= 1 - .24 * a; } }
    const s = porch ? eveAt(c) : null;
    doors.forEach(([d], k) => {
      if (!lit[windows.length + k]) return;
      const x = d + 2, y = ground[Math.min(x, w - 1)], i = at(x, y);
      glow(px, blend, x, y, 8, .70 + .05 * Math.sin(t * 1.7 + x));
      if (i >= 0) blend(i, [1, .88, .55], 1);
    });
    if (s !== null) mass(s, A, px, blend);
    const first = newYear(c);
    if (first !== null) carry(first, A, px, blend);
    if (wet) mirror(px, sky);
    const left = snowman(day, c);
    if (left !== null) {
      if (day.month === 12 && day.mday === 25) building((c.hour - 15 + (c.hour < 4 ? 24 : 0)) * 60, A, px, blend);
      else drawSnowman(SNOWMAN.find(s => left > s[0])[1], A, px, blend);
    }
    if (fox) {
      const x0 = Math.trunc(fox.x), gy = path[clamp(x0, 0, w - 1)], art = FOX[fox.pause > 0 ? 2 : Math.trunc(Math.abs(fox.x) * .4) % 2];
      art.forEach((row, b) => [...row].forEach((ch, a) => {
        const i = at(x0 + (fox.dir > 0 ? a - 7 : 7 - a), gy - 6 + b);
        if (FUR[ch] && i >= 0) blend(i, mul(FUR[ch], [A[0] + .26 + light[i * 3] * 1.2, A[1] + .20 + light[i * 3 + 1] * 1.2, A[2] + .10 + light[i * 3 + 2] * 1.2]), 1);
      }));
    }
    if (rainy) drops(px, A, blend); else for (const f of flakes) {
      const i = at(Math.round(f.x), Math.round(f.y));
      if (i >= 0) blend(i, [A[0] + .12 + light[i * 3] * 1.2, A[1] + .12 + light[i * 3 + 1] * 1.2, A[2] + .12 + light[i * 3 + 2] * 1.2], f.near ? .92 : .55);
    }
    const o = out.data; // a clamped array: it rounds and limits by itself
    for (let i = 0, j = 0, k = 0; i < n; i++) { o[k++] = px[j++] * 255; o[k++] = px[j++] * 255; o[k++] = px[j++] * 255; o[k++] = 255; }
    const edge = snowy ? [.80, .85, .94] : rainy ? mul(field, [.80, .82, .86]) : field; // the ground at the bottom of the picture
    return [edge[0] * .97 * .8 * A[0], edge[1] * .98 * .8 * A[1], edge[2] * .8 * A[2]].map(v => Math.trunc(clamp(v, 0, 1) * 255));
  }
  const man = clearing();
  return { step, render };
}

// ---- on the page ----
const slider = document.getElementById("hour"), shown = document.getElementById("hour-shown"), back = document.getElementById("hour-now");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let world, image, size = "";

function build() {
  const box = canvas.getBoundingClientRect();
  const dot = Math.max(box.width < 600 ? 3 : box.width < 1500 ? 4 : 5, Math.ceil(box.height / 185));
  const w = Math.ceil(box.width / dot), h = Math.ceil(box.height / dot);
  if (size === w + "x" + h) return;
  size = w + "x" + h;
  canvas.width = w; canvas.height = h;
  image = ctx.createImageData(w, h);
  const d = new Date(Date.now() - 4 * 3600e3); // a new village every day, at four in the morning
  world = World(w, h, d.getFullYear() * 1000 + ydayOf(d), dayOf(d));
  for (let k = 0; k < 500; k++) world.step();
}
const lum = c => { const f = c.map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
let lastGround = "";
function draw() {
  const c = clock(), g = world.render(c, image);
  ctx.putImageData(image, 0, 0);
  if (lastGround !== g.join()) { // the page is the same ground as the village
    lastGround = g.join();
    const root = document.documentElement.style, l = lum(g), dark = (l + .05) / .055 > 1.05 / (l + .05);
    root.setProperty("--snow", `rgb(${g})`);
    root.setProperty("--ink", dark ? "#050914" : "#ffffff");
    root.setProperty("color-scheme", dark ? "light" : "dark");
  }
  const hh = String(Math.floor(c.hour)).padStart(2, "0"), mm = String(Math.floor(c.hour % 1 * 60 + 1e-6)).padStart(2, "0"), s = `${hh}:${mm}`;
  if (shown && shown.textContent !== s) { shown.textContent = s; slider.setAttribute("aria-valuetext", s); }
  if (chosen === null && slider) slider.value = Math.round(c.hour * 12) / 12;
}
let last = 0;
function loop(now) {
  if (now - last >= 48) { last = now; world.step(); draw(); }
  if (!calm.matches && !document.hidden && visible) requestAnimationFrame(loop); else running = false;
}
let running = false, visible = true;
const start = () => { if (!running && !calm.matches && !document.hidden && visible) { running = true; requestAnimationFrame(loop); } };

const wanted = /^(\d{1,2}):(\d{2})$/.exec(new URLSearchParams(location.search).get("h") || "");
if (wanted) chosen = Math.min(23.98, +wanted[1] + wanted[2] / 60);
if (slider) {
  slider.closest("form").hidden = false;
  if (chosen !== null) { slider.value = chosen; back.hidden = false; }
  slider.addEventListener("input", () => { chosen = Math.min(23.98, +slider.value); back.hidden = false; draw(); });
  back.addEventListener("click", () => { chosen = null; back.hidden = true; draw(); slider.focus(); });
}
build(); draw(); start();
let wait;
addEventListener("resize", () => { clearTimeout(wait); wait = setTimeout(() => { build(); draw(); }, 200); });
document.addEventListener("visibilitychange", start);
calm.addEventListener("change", start);
new IntersectionObserver(e => { visible = e[0].isIntersecting; start(); }).observe(canvas);
setInterval(() => { if (!running) draw(); }, 30000); // still pictures keep up with the hour

// The chart opens on the village, not on its top left corner.
const sheet = document.getElementById("chart");
if (sheet) {
  const img = sheet.querySelector("img");
  const go = () => { sheet.scrollLeft = img.offsetWidth * .745 - sheet.clientWidth * .62; sheet.scrollTop = img.offsetHeight * .345 - sheet.clientHeight * .5; };
  go(); // width and height are in the HTML, so there is no need to wait for the picture
  let from = null;
  sheet.addEventListener("pointerdown", e => { if (e.pointerType === "mouse" && e.button === 0) { from = [e.clientX + sheet.scrollLeft, e.clientY + sheet.scrollTop]; sheet.setPointerCapture(e.pointerId); sheet.classList.add("held"); e.preventDefault(); sheet.focus({ preventScroll: true }); } });
  sheet.addEventListener("pointermove", e => { if (from) { sheet.scrollLeft = from[0] - e.clientX; sheet.scrollTop = from[1] - e.clientY; } });
  for (const k of ["pointerup", "pointercancel"]) sheet.addEventListener(k, () => { from = null; sheet.classList.remove("held"); });
}
})();
