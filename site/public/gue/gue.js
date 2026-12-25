// The same tide as coast/tides.py, on the visitor's clock. ?t=2027-06-24T00:00+02:00 shows another moment.
(() => {
  const main = document.querySelector("main"), D = JSON.parse(main.dataset.tide), fr = document.documentElement.lang === "fr";
  const R = Math.PI / 180, asked = Date.parse(new URLSearchParams(location.search).get("t") || ""), shift = isNaN(asked) ? 0 : asked - Date.now();
  const clock = () => (Date.now() + shift) / 1000;

  function height(t) {
    const d = t / 86400 - 10957.5, c = d / 36525, T = 360 * ((((d + .5) % 1) + 1) % 1);
    const s = 218.3165 + 481267.8813 * c, h = 280.4665 + 36000.7698 * c, p = 83.3532 + 4069.0137 * c, N = 125.0445 - 1934.1363 * c, q = 282.9373 + 1.7195 * c;
    const C = Math.cos(N * R), S = Math.sin(N * R), lunar = [1 - .037 * C, -2.1 * S], day = [1.009 + .187 * C, 10.8 * S];
    const node = { M2: lunar, N2: lunar, "2N2": lunar, nu2: lunar, L2: lunar, K2: [1.024 + .286 * C, -17.7 * S], K1: [1.006 + .115 * C, -8.9 * S], O1: day, Q1: day };
    let y = 0;
    for (const [name, k, add, amp, g] of D.waves) {
      const [f, u] = node[name] || [1, 0];
      y += f * amp * Math.cos((k[0] * (T + 180) + k[1] * s + k[2] * h + k[3] * p - k[4] * N + k[5] * q + add - (k[0] === 1 ? 180 : 0) + u - g) * R);
    }
    return (y - D.low) * D.k;
  }

  const part = (t, o) => new Intl.DateTimeFormat(fr ? "fr-FR" : "en-GB", { timeZone: "Europe/Paris", ...o }).format(t * 1000);
  const numbers = t => Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Paris", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", hourCycle: "h23" }).formatToParts(t * 1000).map(p => [p.type, +p.value]));
  const dayOf = n => Date.UTC(n.year, n.month - 1, n.day) / 864e5;
  function when(t, now) {
    const n = numbers(t), away = dayOf(n) - dayOf(numbers(now)), mm = String(n.minute).padStart(2, "0");
    const hour = fr ? `${n.hour}\u00a0h\u00a0${mm}` : `${n.hour}:${mm}`;
    if (!away) return (fr ? "à " : "at ") + hour;
    if (away === 1) return (fr ? "demain à " : "tomorrow at ") + hour;
    const date = part(t, { day: "numeric", month: "long" }), week = part(t, { weekday: "long" });
    return fr ? `${away < 7 ? week : "le " + date} à ${hour}` : `on ${away < 7 ? week : date} at ${hour}`;
  }

  let change = 0, open;                                  // the next time the ford opens or closes
  function next(t) {
    open = height(t) < D.ford;
    let u = t;
    while (height(u) < D.ford === open && u < t + 30 * 86400) u += 60;
    let a = u - 60, b = u;
    while (b - a > 1) { const m = (a + b) / 2; if (height(m) < D.ford === open) a = m; else b = m; }
    change = b;
  }

  const state = document.getElementById("state"), sea = document.getElementById("sea"), mark = document.getElementById("now");
  let said = "";
  function tick() {
    const t = clock(), y = height(t), rising = height(t + 60) > y;
    if (t >= change) next(t);
    sea.setAttribute("y", (D.zero - y * D.up).toFixed(1));
    const m = fr ? y.toFixed(2).replace(".", ",") : y.toFixed(2), at = when(open ? change : Math.ceil(change / 60) * 60, t);   // never promise it a minute early
    const first = open ? (fr ? `Ouvert. Il ferme ${at}.` : `Open. It closes ${at}.`) : (fr ? `Fermé. Il ouvre ${at}.` : `Closed. It opens ${at}.`);
    if (first !== said) state.firstElementChild.textContent = said = first;
    state.lastElementChild.textContent = fr ? `La mer est à ${m}\u00a0m et elle ${rising ? "monte" : "descend"}.` : `The sea is at ${m}\u00a0m and ${rising ? "rising" : "falling"}.`;
    const n = numbers(t), minutes = n.hour * 60 + n.minute - 720;
    const row = dayOf(n) - Date.UTC(D.year, 0, 1) / 864e5 - (minutes < 0 ? 1 : 0);
    mark.hidden = row < 0 || row >= D.days;
    mark.classList.toggle("late", (minutes + 1440) % 1440 > 1000);     // near the edge, the word goes on the left
    mark.style.setProperty("--x", ((minutes + 1440) % 1440) / 1440);
    mark.style.setProperty("--y", (row + .5) / D.days);
  }
  state.hidden = false;
  tick();
  setInterval(tick, 5000);
  window.gueHeight = height;
})();
