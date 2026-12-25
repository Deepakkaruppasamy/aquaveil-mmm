// Shared helpers: numbers, API calls, small motions.
export const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const $ = (q, el = document) => el.querySelector(q);
export const $$ = (q, el = document) => [...el.querySelectorAll(q)];
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

// ---- numbers -------------------------------------------------------------------------------------------------------
export const num = (v, d = 1) => (Number(v.toFixed(d)) || 0).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
export const cr = (v, d = Math.abs(v) >= 100 ? 0 : 1) => `₹${num(v, d)} crore`;
export const signed = (v, d = 0) => (Number(v.toFixed(d)) > 0 ? "+" : "") + num(v, d);
export const day = (s, o = { day: "numeric", month: "short", year: "numeric" }) => new Date(s + "T00:00").toLocaleDateString("en-GB", o);

// ---- media: one name and one colour everywhere ----------------------------------------------------------------------
export const MEDIA = {
  google_shopping: ["Shopping", "#2a78d6"], google_pmax: ["PMax (campaign)", "#66777f"], meta_facebook: ["Facebook", "#4a3aa7"],
  meta_instagram: ["Instagram", "#e34948"], google_search: ["Search", "#eda100"], google_display_video: ["YouTube", "#1baa7a"],
  tv: ["TV*", "#0f8aa3"], outdoor: ["Outdoor*", "#0f8aa3"], sampling: ["Sampling*", "#0f8aa3"],
};
export const COLOR = Object.fromEntries(Object.values(MEDIA));
export const nameOf = (id) => MEDIA[id][0];
export const colorOf = (id) => MEDIA[id][1];
export const isSyn = (name) => name.endsWith("*");
export const SYN = "* synthetic (made-up) data, drawn with stripes. Do not use it for a real decision.";

// ---- data ------------------------------------------------------------------------------------------------------------
const seen = new Map();
export class ApiError extends Error {}
export function api(path, body) {
  const key = path + JSON.stringify(body ?? null);
  if (!seen.has(key)) {
    const ask = (async () => {
      let r;
      try {
        r = await fetch((window.AQUAVEIL_API || "") + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
      } catch { throw new ApiError("The API does not answer."); }
      const data = await r.json().catch(() => null);
      if (!r.ok || !data) throw new ApiError(typeof data?.detail === "string" ? data.detail : `The API answered with error ${r.status}.`);
      return data;
    })();
    ask.catch(() => seen.delete(key));
    seen.set(key, ask);
  }
  return seen.get(key);
}
let file;
export const insights = () => (file ??= fetch("data/insights.json").then((r) => { if (!r.ok) throw new Error("data/insights.json is missing."); return r.json(); }));

/** A value that one page hands to the next: the total budget from "Try your own split" to the planner. */
export const carry = { budget: null };

// ---- motion ------------------------------------------------------------------------------------------------------------
/** Roll a number to its new value. */
export function roll(el, to, write, ms = 600) {
  const from = el._v ?? to;
  el._v = to;
  cancelAnimationFrame(el._r);
  if (still() || from === to) { el.textContent = write(to); return; }
  const t0 = performance.now();
  const step = (t) => {
    const k = clamp((t - t0) / ms, 0, 1), e = 1 - (1 - k) ** 3;
    el.textContent = write(from + (to - from) * e);
    if (k < 1) el._r = requestAnimationFrame(step);
  };
  el._r = requestAnimationFrame(step);
}
export function whenSeen(el, fn, threshold = 0.2) {
  const io = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) { io.disconnect(); fn(); } }, { threshold });
  io.observe(el);
}
/** Something hanging from a peg: the pointer and scrolling make it swing, and it comes to rest. */
export function swing(el) {
  if (still()) return;
  let a = 0, v = 0, raf = 0, last = 0, y = scrollY;
  const tick = (t) => {
    const dt = Math.min(0.03, (t - last) / 1000 || 0.016);
    last = t;
    v += (-70 * a - 1.5 * v) * dt; a += v * dt;
    el.style.setProperty("--swing", `${a.toFixed(2)}deg`);
    raf = Math.abs(a) + Math.abs(v) > 0.08 && el.isConnected ? requestAnimationFrame(tick) : 0;
  };
  const push = (p) => { v = clamp(v + p, -70, 70); if (!raf) { last = performance.now(); raf = requestAnimationFrame(tick); } };
  el.addEventListener("pointermove", (e) => push(clamp(-e.movementX, -20, 20)));
  el.addEventListener("pointerdown", () => push(45));
  whenSeen(el, () => push(34));
  const onScroll = () => { if (!el.isConnected) return removeEventListener("scroll", onScroll); push(clamp((scrollY - y) * 0.12, -8, 8)); y = scrollY; };
  addEventListener("scroll", onScroll, { passive: true });
}
/** A card that leans towards a mouse pointer. */
export function lean(el) {
  if (still()) return;
  el.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    const r = el.getBoundingClientRect();
    el.classList.add("lean");
    el.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - 0.5) * 12}deg`);
    el.style.setProperty("--rx", `${(0.5 - (e.clientY - r.top) / r.height) * 12}deg`);
  });
  el.addEventListener("pointerleave", () => { el.classList.remove("lean"); el.style.removeProperty("--rx"); el.style.removeProperty("--ry"); });
}

// ---- tooltip -------------------------------------------------------------------------------------------------------------
export function tip(html, x, y) {
  const b = $("#bubble");
  if (!html) { b.hidden = true; return; }
  if (b._h !== html) b.innerHTML = b._h = html;
  b.hidden = false;
  const { offsetWidth: w, offsetHeight: h } = b;
  b.style.transform = `translate(${clamp(x + 14, 8, innerWidth - w - 8)}px, ${y - h - 14 < 8 ? y + 18 : y - h - 14}px)`;
}

// ---- pieces of a page ----------------------------------------------------------------------------------------------------
export const ICON = {
  drop: '<svg viewBox="0 0 34 34" aria-hidden="true"><rect width="34" height="34" rx="10" fill="#58cbe4"/><path d="M17 5c5.4 6.4 8.4 10.7 8.4 15a8.4 8.4 0 0 1-16.8 0C8.6 15.7 11.6 11.4 17 5z" fill="#07364a"/><circle cx="13.8" cy="21" r="2.7" fill="#fff"/></svg>',
  home: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>', chart: '<path d="M4 4v16h16M8 15l4-5 3 3 5-7"/>', coins: '<path d="M4 20V9M10 20V4M16 20v-8M21 20H3"/>',
  bottle: '<path d="M10 3h4v4l3 4v10H7V11l3-4zM7 15h10"/>', book: '<path d="M4 5h6a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h6z"/>',
  sliders: '<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.5" cy="7" r="2.5"/><circle cx="8.5" cy="17" r="2.5"/>', pipes: '<path d="M3 4h6v6H3zM15 14h6v6h-6zM9 7h5a4 4 0 0 1 4 4v3"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>', drop2: '<path d="M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z"/>', check: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>', pause: '<path d="M8 5v14M16 5v14"/>', play: '<path d="M7 5l12 7-12 7z"/>', left: '<path d="M5 9a8 8 0 1 1-1 6M5 4v5h5"/>', right: '<path d="M19 9a8 8 0 1 0 1 6M19 4v5h-5"/>',
};
export const icon = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`;
export const table = (head, rows, cls = "") => `<div class="scroll" tabindex="0" role="region" aria-label="Table"><table class="${cls}"><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => (i ? `<td>${c}</td>` : `<th scope="row">${c}</th>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
export const fold = (label, html) => `<details class="fold"><summary>${label}</summary>${html}</details>`;
export const swatch = (name) => `<i class="dot${isSyn(name) ? " syn" : ""}" style="--c:${COLOR[name]}"></i>${esc(name)}`;
/** One topic of a page: its name, its finding, one chart, and the numbers folded below. */
export const panel = ({ id, title, lead, why, whyLabel = "For the model:", chart, note, numbers, before = "", after = "" }) => `
  <section class="panel" id="${id}" aria-labelledby="${id}-t">
    <header><h2 id="${id}-t">${title}</h2>${lead ? `<p class="lead">${lead}</p>` : ""}</header>
    ${before}${chart ? `<div class="chart" id="${chart}"></div>` : ""}${after}
    ${note ? `<p class="note">${note}</p>` : ""}${why ? `<p class="why"><strong>${whyLabel}</strong> ${why}</p>` : ""}${numbers ? fold("The numbers", numbers) : ""}
  </section>`;
export const wall = (title, lead, ground) => `<div class="wall" style="--ground:var(--${ground})"><canvas aria-hidden="true"></canvas><h1>${title}</h1><p>${lead}</p></div>`;
