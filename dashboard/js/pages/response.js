import { $, $$, SYN, api, colorOf, nameOf, num, panel, swatch, table, wall } from "../lib.js";
import { shelf } from "../bottles.js";
import { lineChart } from "../charts.js";
import { carryDrops } from "../parts.js";

export async function show(root, { done, alive }) {
  const { media } = await api("/behaviour");
  if (!alive()) return;
  const real = media.filter((m) => !m.synthetic), full = real.toSorted((a, b) => b.full_pct - a.full_pct), late = real.toSorted((a, b) => b.after_first_week_pct - a.after_first_week_pct);
  root.innerHTML = wall("How long do ads work, and when is it enough?", "Carry-over is the effect that comes late. Saturation is the point where more money adds little.", "petal")
    + panel({ id: "carry", title: "Carry-over (Adstock)", lead: "One ad runs for one week. How much of its effect comes in that week, and how much later?", after: `<div id="drops"></div>`, note: `The data says little about this, so the result stays close to our starting assumption for each channel. ${SYN}`, numbers: table(["Media input", "Effect after the first week", "90% range"], late.concat(media.filter((m) => m.synthetic)).map((m) => [swatch(nameOf(m.media)), `${num(m.after_first_week_pct, 0)}%`, `${num(m.after_first_week_pct_low_90, 0)} to ${num(m.after_first_week_pct_high_90, 0)}%`])) })
    + panel({ id: "saturation", title: "Saturation: how full is each channel?", lead: `A full bottle means that more money adds nothing. ${nameOf(full[0].media)} is the fullest at ${num(full[0].full_pct, 0)}%, so the planner takes money out of it. ${nameOf(full.at(-1).media)} has the most room, but room alone is not enough: the return must be good too.`, after: `<div class="stage"><div id="fullness"></div></div>`, note: `Effect in an average week of the last 52 weeks, as a share of the largest effect that the input can reach. The marks are 20% steps. The ranges are wide. ${SYN}`, numbers: table(["Media input", "How full", "90% range"], media.map((m) => [swatch(nameOf(m.media)), `${num(m.full_pct, 0)}%`, `${num(m.full_pct_low_90, 0)} to ${num(m.full_pct_high_90, 0)}%`])) })
    + panel({ id: "curves", title: "Response curves", lead: "Move the weekly spend of one media input and see what the next rupee brings.", before: `<div class="caps" role="group" aria-label="Media input" style="margin-bottom:18px">${media.map((m, i) => `<button type="button" class="cap plain small" data-m="${m.media}" aria-pressed="${!i}">${nameOf(m.media)}</button>`).join("")}</div>`, chart: "k2", after: `<div class="spend on-ink"><label for="spend">Weekly spend</label><input id="spend" type="range" min="0" max="1000" value="0"><p aria-live="polite" id="k2-text"></p></div>`, note: "Average week with steady spend, 1 crore = 100 lakh. In the pale zone the model never saw such a high spend, so the curve is a guess there." });
  carryDrops($("#drops"), media);
  const s = shelf($("#fullness"), media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic, value: 0 })), { max: 100, step: 20, write: (v) => `${num(v, 0)}%` });
  done(s.stop);
  const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); s.set(media.map((m) => m.full_pct)); } }, { threshold: 0.5 });
  io.observe($("#fullness")); done(() => io.disconnect());

  const slider = $("#spend"); let r, busy = 0;
  const read = (x) => { const c = r.curve, k = Math.min(c.length - 1, Math.max(1, c.findIndex((p) => p.weekly_spend >= x))), a = c[k - 1], b = c[k], t = (x - a.weekly_spend) / (b.weekly_spend - a.weekly_spend); return { y: a.weekly_sales + t * (b.weekly_sales - a.weekly_sales), next: (b.weekly_sales - a.weekly_sales) / (b.weekly_spend - a.weekly_spend) }; };
  const draw = (x) => {
    const c = r.curve, now = r.current_weekly_spend, end = c.findLast((p) => p.seen_in_training)?.weekly_spend ?? 0, last = c.at(-1).weekly_spend, { y, next } = read(x), id = r.media, moved = Math.abs(x - now) > last * 0.004;
    const top = Math.max(...c.map((p) => p.high_90)), nice = (m) => { const p = 10 ** Math.floor(Math.log10(m)); return [1, 2, 2.5, 5, 10].map((q) => q * p).find((q) => m / q <= 5) ?? p * 10; }, ticks = (st, m) => Array.from({ length: Math.floor(m / st) + 1 }, (_, i) => i * st), f = (v) => (v === 0 ? "0" : `₹${num(v, v < 10 && v % 1 ? 1 : 0)} L`);
    lineChart($("#k2"), { label: `Weekly sales for each weekly spend, ${nameOf(id)}`, height: 380, x: { min: 0, max: last, ticks: ticks(nice(last), last * 0.98).map((v, i) => [v, f(v), i % 2]) }, y: { min: 0, max: top * 1.04, ticks: ticks(nice(top), top * 1.04).map((v) => [v, f(v)]) }, spans: end < last ? [{ from: end, to: last, color: "#eff8fa", text: "never seen", wide: true }] : [], areas: [{ name: "90% range", color: `${colorOf(id)}2e`, points: c.map((p) => [p.weekly_spend, p.low_90, p.high_90]) }], series: [{ name: "Sales added in a week", color: colorOf(id), width: 4, points: c.map((p) => [p.weekly_spend, p.weekly_sales]) }],
      marks: [...(moved ? [{ x: now, y: read(now).y, text: "now", color: "#8aa6b0", at: "start", dx: 9, dy: 20 }] : []), { x, y, text: moved ? "your spend" : "average week now", at: x > last * 0.7 ? "end" : "start", dx: x > last * 0.7 ? -10 : 12, dy: x > last * 0.7 ? -14 : 20 }], xName: (v) => `Weekly spend ₹${num(v, 1)} lakh`, fmt: (v) => `₹${num(v, 1)} lakh` });
    slider.style.setProperty("--at", `${(x / last) * 100}%`); slider.setAttribute("aria-valuetext", `₹${num(x, 1)} lakh`);
    $("#k2-text").innerHTML = `₹${num(x, 1)} lakh a week brings about ₹${num(y, 1)} lakh. The next ₹1 brings <strong>₹${num(next, 2)}</strong>.`;
  };
  const pick = async (id) => { const mine = ++busy, x = await api(`/response-curves/${id}`); if (!alive() || mine !== busy) return; r = x; slider.value = (r.current_weekly_spend / r.curve.at(-1).weekly_spend) * 1000; draw(r.current_weekly_spend); };
  slider.oninput = () => r && draw((slider.value / 1000) * r.curve.at(-1).weekly_spend);
  $$("[data-m]", $("#curves")).forEach((b) => (b.onclick = () => { $$("[data-m]", $("#curves")).forEach((x) => x.setAttribute("aria-pressed", x === b)); pick(b.dataset.m); }));
  await pick(media[0].media);
}
