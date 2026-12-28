// Try your own split: type an amount for each media input and see what the model expects.
// It only judges the typed split. The one plan is still the planner's, shown next to it for the same total.
import { $, $$, COLOR, SYN, ApiError, api, carry, clamp, colorOf, cr, esc, nameOf, num, panel, roll, signed, swatch, table, wall } from "../lib.js";
import { shelf } from "../bottles.js";
import { rangeChart, ticksTo } from "../charts.js";

const TOP = 3;                                       // the API accepts up to 3 times the current spend of an input
const one = (v) => Math.round(v * 10) / 10;

export async function show(root, { done, alive }) {
  const [now, first] = await Promise.all([api("/current-plan"), api("/plan", {})]);
  if (!alive()) return;
  const media = first.media.map((m) => ({ id: m.media, name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic, now: m.current_spend_cr, best: m.plan_spend_cr, max: Math.floor(m.current_spend_cr * TOP * 10) / 10 }));
  const lo = now.smallest_budget_cr, hi = now.largest_budget_cr;
  root.innerHTML = wall("Try your own split", "Type what you spend on each channel. See what it should sell, and the best split of the same total.", "lavender")
    + `<div class="budget mine on-ink"><span class="lab">Your total</span><output id="sum"></output><p id="say" aria-live="polite"></p><div class="live"><span>Sales from ads</span><b id="live-sales"></b></div><div class="live"><span>Against current split</span><b id="live-diff"></b></div></div>`
    + panel({ id: "amounts", title: "Your amounts", lead: "Spend for 52 weeks, in ₹ crore. Move a slider or type a number.", before: `<div class="caps" style="margin-bottom:16px"><button class="cap plain" type="button" data-from="now">Fill in the last 52 weeks</button><button class="cap plain" type="button" data-from="best">Fill in the recommended split</button></div>`,
        after: `<div class="own"><div class="rows">${media.map((m, i) => `<div class="own-row"><label for="a${i}">${swatch(m.name)}</label><input type="range" data-i="${i}" min="0" max="${m.max}" step="0.1" aria-label="${esc(m.name)}, slider"><input type="number" id="a${i}" data-i="${i}" min="0" max="${m.max}" step="0.1" inputmode="decimal"></div>`).join("")}</div><div class="stage"><div id="own-bottles"></div></div></div>`,
        note: `Each channel can go up to 3 times its spend of the last 52 weeks, and the total from ${cr(lo, 1)} to ${cr(hi, 1)}. A full bottle is ₹70 crore. ${SYN} PMax is a campaign type, not a channel.` })
    + panel({ id: "result", title: "What your split should bring", lead: `<span id="verdict"></span>`, chart: "t1", after: `<p class="note" id="far" hidden></p>`, note: "The dot is the best estimate and the bar is the 90% range. Sales from ads in 52 weeks. Net sales, not profit." })
    + panel({ id: "compare", title: "Your split and the recommended split", lead: `<span id="tip-best"></span>`, after: `<div id="t2"></div><p style="margin-top:18px"><a class="cap" href="#planner" id="open">Open this total in the planner</a></p>`, note: "The recommended split comes from the same planner as on the Plan next year page. It changes no input by more than 50% from the current split." });

  const s = shelf($("#own-bottles"), media.map((m) => ({ name: m.name, color: m.color, synthetic: m.synthetic, value: m.now })), { max: 70 });
  done(s.stop);
  const slide = $$('input[type="range"]', root), box = $$('input[type="number"]', root), values = media.map((m) => one(m.now));
  let timer = 0, ticket = 0;
  done(() => clearTimeout(timer));

  const total = () => one(values.reduce((a, b) => a + b, 0));
  const paint = (skip) => {
    media.forEach((m, i) => { slide[i].value = values[i]; slide[i].style.setProperty("--at", `${(values[i] / m.max) * 100}%`); slide[i].setAttribute("aria-valuetext", cr(values[i], 1)); if (box[i] !== skip) box[i].value = values[i].toFixed(1); });
    roll($("#sum"), total(), (v) => cr(v, 1), 250);
  };
  const stop = (text) => {
    $("#say").textContent = text; $(".mine").classList.add("bad");
    for (const q of ["#live-sales", "#live-diff"]) { const el = $(q); cancelAnimationFrame(el._r); el._v = undefined; el.textContent = "–"; }
    $("#result").classList.add("busy"); $("#compare").classList.add("busy");
  };
  const ask = async () => {
    const mine = ++ticket, sum = total();
    s.set(values.slice());
    if (sum < lo || sum > hi) return stop(sum < lo ? `Add ${cr(lo - sum, 1)}: the model knows totals from ${cr(lo, 1)}.` : `Take away ${cr(sum - hi, 1)}: the model knows totals up to ${cr(hi, 1)}.`);
    try {
      const [own, plan] = await Promise.all([api("/simulate", { spend_cr: Object.fromEntries(media.map((m, i) => [m.id, values[i]])) }), api("/plan", { budget_cr: sum })]);
      if (!alive() || mine !== ticket) return;
      const t = own.totals, b = plan.totals, g = t.gain_cr, more = b.plan_sales_cr.mean - t.plan_sales_cr.mean, same = Math.abs(g.mean) < 0.5;
      $(".mine").classList.remove("bad"); $("#result").classList.remove("busy"); $("#compare").classList.remove("busy");
      $("#say").textContent = same ? "About the same as the current split." : g.mean > 0 ? "Better than the current split, best estimate." : "Below the current split, best estimate.";
      roll($("#live-sales"), t.plan_sales_cr.mean, (v) => cr(v, 0)); roll($("#live-diff"), g.mean, (v) => `${signed(v)} crore`);
      $("#verdict").innerHTML = `Your ${cr(sum, 1)} should bring about <strong>${cr(t.plan_sales_cr.mean, 0)}</strong> of sales. ` + (same ? "That is about the same as the current split at this total." : `That is <strong>${cr(Math.abs(g.mean), 0)} ${g.mean > 0 ? "more" : "less"}</strong> than the current split at this total (90%: ${signed(g.low_90)} to ${signed(g.high_90)}). Chance that yours is better: ${num(t.chance_plan_is_better * 100, 0)}%.`);
      rangeChart($("#t1"), { label: "Sales from ads: current split, your split and recommended split", max: 1.05 * b.plan_sales_cr.high_90, row: 74, ticks: ticksTo(b.plan_sales_cr.high_90, (v) => (v ? `₹${num(v, 0)} cr` : "0")), fmt: (v) => cr(v, 0), rows: [["Current split", "#5f7f8b", t.current_sales_cr], ["Your split", COLOR.Search, t.plan_sales_cr], ["Recommended", COLOR.Shopping, b.plan_sales_cr]].map(([name, color, v]) => ({ name, color, mid: v.mean, low: v.low_90, high: v.high_90 })) });
      const far = own.media.filter((m) => Math.abs(m.change_pct) > 50.5 && !m.synthetic).map((m) => nameOf(m.media));
      $("#far").hidden = !far.length;
      $("#far").innerHTML = far.length ? `<strong>Be careful:</strong> ${esc(far.join(", ").replace(/, ([^,]*)$/, " and $1"))} change${far.length > 1 ? "" : "s"} by more than 50% from the current split. The model has seen little of such spend, so the result is less sure.` : "";
      $("#tip-best").innerHTML = more > 0.5 ? `For the same ${cr(sum, 1)}, the recommended split should sell about <strong>${cr(more, 0)} more</strong> than yours.` : more < -0.5 ? `The estimate for your split is ${cr(-more, 0)} higher, but it goes outside the 50% limit of the planner, so it is less sure.` : "Your split and the recommended split should sell about the same.";
      $("#t2").innerHTML = table(["₹ crore", "Yours", "Recom&shy;mended", "Move"], [...plan.media.map((m, i) => { const move = one(m.plan_spend_cr) - values[i]; return [swatch(nameOf(m.media)), num(values[i]), `<strong>${num(m.plan_spend_cr)}</strong>`, Math.abs(move) < 0.05 ? "same" : `<span class="${move > 0 ? "up" : "down"}">${signed(move, 1)}</span>`]; }), ["Total", num(sum), `<strong>${num(b.budget_cr)}</strong>`, "same"]]);
    } catch (e) { if (alive() && mine === ticket) stop(e instanceof ApiError ? e.message : "The result could not be calculated."); }
  };
  const change = (i, v, from) => { values[i] = one(clamp(Number.isFinite(v) ? v : 0, 0, media[i].max)); paint(from); clearTimeout(timer); timer = setTimeout(ask, 160); };
  slide.forEach((el, i) => { el.oninput = () => change(i, +el.value); });
  box.forEach((el, i) => { el.oninput = () => change(i, parseFloat(el.value), el); el.onchange = () => paint(); el.onfocus = () => el.select(); });
  $$("[data-from]", root).forEach((b) => (b.onclick = () => { media.forEach((m, i) => { values[i] = one(m[b.dataset.from]); }); paint(); clearTimeout(timer); ask(); }));
  $("#open").onclick = () => { carry.budget = clamp(Math.round(total()), Math.ceil(lo), Math.floor(hi)); };
  paint(); await ask();
}
