// The 100 possible results of a plan, as bubbles.
import { $, clamp, signed, still, tip, whenSeen } from "../motion";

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
