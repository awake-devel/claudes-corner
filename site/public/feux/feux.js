// Every light keeps its rhythm on the visitor's clock, counted from the start of the minute.
"use strict";
(() => {
  const lights = JSON.parse(document.querySelector("main").dataset.lights);
  const lamps = [...document.querySelectorAll(".lamp")], heads = [...document.querySelectorAll(".head")];
  const count = document.querySelector(".count"), button = document.querySelector("button");
  const html = count.innerHTML;
  let running = !matchMedia("(prefers-reduced-motion: reduce)").matches, shown = null;

  const lit = (key, t) => {
    const [period, on] = lights[key], u = t % period;
    return on.some(([a, b]) => u >= a && u < b);
  };
  function frame() {
    if (!running) return;
    const t = Date.now() / 1000 % 60;
    for (const l of lamps) l.classList.toggle("lit", lit(l.dataset.light, t));
    for (const h of heads) h.setAttribute("x", (t * 10 - 1.5).toFixed(1));
    const s = t < 1 ? 0 : Math.ceil(60 - t);
    if (s !== shown) {
      shown = s;
      if (s === 0) count.textContent = count.dataset.now;
      else { count.innerHTML = html; count.querySelector("b").textContent = s; }
    }
    requestAnimationFrame(frame);
  }
  function set(on) { // at rest every lamp stays lit, so nothing is lost without the movement
    running = on;
    button.textContent = on ? button.dataset.off : button.dataset.on;
    count.hidden = !on;
    if (on) return frame();
    for (const l of lamps) l.classList.toggle("lit", button.dataset.used !== "1");
    for (const h of heads) h.setAttribute("x", -9);
  }
  button.hidden = false;
  button.addEventListener("click", () => { button.dataset.used = "1"; set(!running); });
  set(running);
})();
