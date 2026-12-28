// Bigger pieces that a page can use: the 100 possible results, the week explorer and the carry-over drops.
import { $, $$, clamp, cr, day, esc, nameOf, num, signed, still, tip, whenSeen } from "./lib.js";

/** 100 bubbles, one for each possible result of the plan. They rise and stack up; a new budget moves them. */
export function hundred(el, gains) {
  const N = gains.length, better = gains.filter((g) => g > 0).length;
  el._gains = gains;
  if (!el._ready) {
    el._ready = true;
    el.classList.add("hundred");
    el.innerHTML = `<svg role="img"><g class="axis"></g>${gains.map(() => '<circle r="1"/>').join("")}</svg>`;
    let w = 0;
    new ResizeObserver(() => { const n = el.clientWidth; if (n && n !== w) { w = n; el._draw?.(); } }).observe(el);
    const svg = $("svg", el);
    svg.onpointermove = (e) => { const i = [...svg.querySelectorAll("circle")].indexOf(e.target); tip(i >= 0 ? `<b>${signed(el._gains[i])} crore</b>${el._gains[i] > 0 ? "The recommended split sells more" : "The recommended split sells less"}` : "", e.clientX, e.clientY); };
    svg.onpointerleave = () => tip();
    if (!still()) { el.classList.add("below"); whenSeen(el, () => el.classList.remove("below"), 0.35); }
  }
  el._draw = () => {
    const w = el.clientWidth, small = w < 560, wide = (small ? 10 : w > 900 ? 3.5 : 7) * Math.max(1, Math.max(...gains) / 110), span = Math.max(...gains.map(Math.abs)) + 2, lo = -wide * Math.ceil(Math.max(small ? 40 : 34, Math.min(50, 14 - Math.min(...gains))) / wide), hi = Math.max(small ? 90 : 91, span), bins = Math.ceil((hi - lo) / wide), col = w / bins, r = Math.min(col / 2 - 1, 12), stack = {}, base = small ? 250 : 285, svg = $("svg", el);
    const X = (v) => ((v - lo) / (hi - lo)) * w, dots = gains.map((g) => { const b = Math.floor((clamp(g, lo, hi - 0.01) - lo) / wide), n = (stack[b] = (stack[b] ?? 0) + 1); return [(b + 0.5) * col, base - r - 2 - (n - 1) * (r * 2 + 1.5)]; });
    const top = Math.min(...dots.map((d) => d[1])) - r - 30, h = base + 34 - top;
    svg.setAttribute("viewBox", `0 ${top} ${w} ${h}`); svg.style.height = `${h}px`;
    svg.setAttribute("aria-label", `100 possible results of the recommended split: ${better} sell more than the current split and ${N - better} sell less`);
    $(".axis", svg).innerHTML = `<line x1="0" x2="${w}" y1="${base}" y2="${base}" class="zero"/><line x1="${X(0)}" x2="${X(0)}" y1="${top + 4}" y2="${base}" class="zero" stroke-dasharray="3 5"/>`
      + [[-40, "−₹40 cr"], [0, "no change"], [40, "+₹40 cr"], [80, "+₹80 cr"], [120, "+₹120 cr"]].filter(([v]) => v > lo + 5 && v < hi - 6).map(([v, t]) => `<text x="${X(v)}" y="${base + 23}" text-anchor="middle">${t}</text>`).join("")
      + `<text class="strong" x="${X(0) - 10}" y="${top + 16}" text-anchor="end">${N - better} sell less</text><text class="strong" x="${X(0) + 10}" y="${top + 16}">${better} sell more</text>`;
    [...svg.querySelectorAll("circle")].forEach((c, i) => { c.style.setProperty("--x", `${dots[i][0]}px`); c.style.setProperty("--y", `${dots[i][1]}px`); c.setAttribute("r", r); c.style.setProperty("--d", `${(i % 25) * 22 + Math.floor(i / 25) * 40}ms`); c.classList.toggle("less", gains[i] <= 0); });
  };
  if (el.clientWidth) el._draw();
}

const DRIVERS = [
  ["base", "Normal sales and growth", "#07364a"], ["season", "Time of the year", "#2b98b1"], ["sale_weeks", "Diwali season", "#eda100"], ["festivals", "Small festivals", "#d4588a"],
  ["price_promotions", "Price and promotions", "#8a6fd1"], ["distribution", "Shops and stock*", "#0f8aa3"], ["competitors", "Competitors*", "#0f8aa3"], ["ads", "All ads together", "#2a78d6"],
];
/** What made the sales of one week: drag along the weeks, or press a named week. */
export function weekExplorer(el, d, ids) {
  const n = d.week_start_date.length, ads = d.week_start_date.map((_, i) => ids.reduce((s, m) => s + d[m][i], 0)), at = (s) => d.week_start_date.indexOf(s);
  const named = [["A normal week", at("2023-08-07")], ["Holi 2023", at("2023-03-06")], ["Before Diwali 2023", at("2023-10-30")], ["Diwali week 2023", at("2023-11-06")]].filter((x) => x[1] >= 0);
  const top = Math.max(...d.actual, ...d.model), max = top * (innerWidth < 640 ? 1.28 : 1.08), pct = (v) => (v / max) * 100;
  el.innerHTML = `<div class="caps" role="group" aria-label="Weeks to look at">${named.map(([t, i]) => `<button class="cap plain small" type="button" data-w="${i}" aria-pressed="false">${t}</button>`).join("")}</div>
    <div class="hill"><svg preserveAspectRatio="none" viewBox="0 0 ${n - 1} 100" aria-hidden="true"><path d="M0 100${d.actual.map((v, i) => `L${i} ${(100 - (v / top) * 94).toFixed(2)}`).join("")}L${n - 1} 100Z"/></svg><i class="pin-line"></i>
      <input type="range" min="0" max="${n - 1}" value="0" aria-label="Week" id="week"></div>
    <div class="hill-years" aria-hidden="true">${[2021, 2022, 2023, 2024].map((y) => { const i = d.week_start_date.findIndex((x) => x.startsWith(y)); return `<span style="left:${(i / (n - 1)) * 100}%">${y}</span>`; }).join("")}</div>
    <h3 class="week-name" aria-live="polite"></h3>
    <div class="falls">${[...DRIVERS, ["model", "The model's total", "#07364a"], ["actual", "Real sales", "#5f7f8b"]].map(([k, t, c]) => `<div class="fall${["model", "actual"].includes(k) ? " sum" : ""}${t.endsWith("*") ? " syn" : ""}" data-k="${k}"><span>${t}</span><div><i style="--c:${c}"></i><b></b></div></div>`).join("")}</div>`;
  const input = $("#week", el), rows = Object.fromEntries($$(".fall", el).map((r) => [r.dataset.k, r]));
  const show = (i) => {
    let sum = 0;
    input.value = i; el.style.setProperty("--at", i / (n - 1));
    input.setAttribute("aria-valuetext", `Week of ${day(d.week_start_date[i])}`);
    $(".week-name", el).textContent = `Week of ${day(d.week_start_date[i])}: ${cr(d.actual[i], 1)} of sales`;
    for (const [k] of [...DRIVERS, ["model"], ["actual"]]) {
      const v = k === "ads" ? ads[i] : d[k][i], whole = k === "model" || k === "actual", from = whole ? 0 : Math.min(sum, sum + v), bar = $("i", rows[k]), b = $("b", rows[k]);
      bar.style.left = `${pct(from)}%`; bar.style.width = `${Math.max(pct(Math.abs(v)), 0.35)}%`;
      b.style.left = `calc(${pct(from + Math.abs(v))}% + 9px)`; b.textContent = whole || k === "base" ? num(v) : signed(v, 1);
      rows[k].classList.toggle("minus", v < -0.05);
      if (!whole) sum += v;
    }
    $$("[data-w]", el).forEach((x) => x.setAttribute("aria-pressed", +x.dataset.w === i));
  };
  input.oninput = () => show(+input.value);
  $$("[data-w]", el).forEach((b) => (b.onclick = () => show(+b.dataset.w)));
  show(named[0][1]);
  whenSeen(el, () => { if (!still()) setTimeout(() => el.isConnected && +input.value === named[0][1] && show(named[2][1]), 1500); }, 0.6);
}

/** One ad, eight weeks: how much of its effect arrives in each week. */
export function carryDrops(el, media) {
  el.innerHTML = `<div class="caps" role="group" aria-label="Media input">${media.map((m, i) => `<button type="button" class="cap plain small" data-m="${i}" aria-pressed="false">${esc(nameOf(m.media))}</button>`).join("")}</div>
    <div class="weeks8">${Array.from({ length: 8 }, (_, i) => `<div><b></b><i></i><span>${i ? `${i} week${i > 1 ? "s" : ""} later` : "the week of the ad"}</span></div>`).join("")}</div><p class="lead" aria-live="polite"></p>`;
  const cols = $$(".weeks8 > div", el);
  const show = (k) => {
    const m = media[k];
    $$("[data-m]", el).forEach((b) => b.setAttribute("aria-pressed", +b.dataset.m === k));
    const box = $(".weeks8", el); box.classList.toggle("syn", m.synthetic); box.classList.remove("run"); void box.offsetWidth;
    cols.forEach((c, i) => { const v = m.effect_by_week_pct[i]; c.style.setProperty("--h", v / 100); c.style.setProperty("--d", `${i * 170}ms`); $("b", c).textContent = v < 0.5 ? "" : `${num(v, 0)}%`; });
    box.classList.add("run");
    $(".lead", el).innerHTML = `${esc(nameOf(m.media))}: <strong>${num(m.after_first_week_pct, 0)}%</strong> of the effect comes after the first week (90%: ${num(m.after_first_week_pct_low_90, 0)}–${num(m.after_first_week_pct_high_90, 0)}%).`;
  };
  $$("[data-m]", el).forEach((b) => (b.onclick = () => show(+b.dataset.m)));
  whenSeen(el, () => show(media.findIndex((m) => m.media === "meta_instagram")), 0.4);
}
