import { $, $$, COLOR, SYN, ApiError, api, colorOf, cr, esc, fold, insights, nameOf, num, panel, roll, signed, swatch, table, wall } from "../lib.js";
import { shelf } from "../bottles.js";
import { rangeChart, rowChart } from "../charts.js";
import { towers } from "../towers.js";
import { budgetLines } from "./home.js";

const change = (p) => (Math.abs(p) < 0.5 ? "same" : `<span class="${p > 0 ? "up" : "down"}">${signed(p)}%</span>`);

export async function show(root, { done, alive }) {
  const [now, first, curve, d] = await Promise.all([api("/current-plan"), api("/plan", {}), api("/budget-curve"), insights()]);
  if (!alive()) return;
  const lo = Math.ceil(now.smallest_budget_cr), hi = Math.floor(now.largest_budget_cr), start = now.budget_cr, truth = d.stress.known_truth, better = truth.filter((t) => t.true_gain_cr > 0).length, tries = d.stress.assumptions;
  root.innerHTML = wall("Plan a budget", "Choose the total for the next 52 weeks. The money pours into the split that is expected to sell the most.", "water")
    + `<div class="budget on-ink"><label for="total">Total budget</label><output for="total" id="total-text"></output><div class="slide"><input id="total" type="range" min="${lo}" max="${hi}" step="1" value="${Math.round(start)}"><div aria-hidden="true"><span>₹${lo} crore</span><span>₹${hi} crore</span></div></div><button class="cap small" type="button" id="back">Use current budget</button></div>`
    + panel({ id: "plan", title: "The recommended split", lead: `<span id="move"></span>`, after: `<div class="stage"><div id="bottles"></div></div><div class="stage-foot"><div class="caps" role="group" aria-label="Which split the bottles show"><button class="cap plain" type="button" aria-pressed="false" data-s="current">Current split</button><button class="cap plain" type="button" aria-pressed="true" data-s="plan">Recommended split</button></div><span class="tag stripes">Striped = synthetic data, keeps its share</span></div><div id="rows" style="margin-top:14px"></div>`,
        note: "A full bottle is ₹70 crore, and each mark on the glass is ₹10 crore. Current split = the last 52 weeks (22 May 2023 to 19 May 2024) at the same total. No media input changes by more than 50%, so the plan stays near the spend that the model has seen. PMax is a campaign type, not a channel." })
    + panel({ id: "result", title: "What it should bring", after: `<div class="answer" aria-live="polite"><div><p class="big"><span id="g"></span> <small>crore</small></p><p id="g-text"></p></div><div class="chart" id="p1"></div></div>`, note: "Sales from ads in 52 weeks. Net sales, not profit." })
    + panel({ id: "budgets", title: "More or less money", lead: `<span id="next"></span>`, chart: "p2", numbers: table(["Budget", "Current split", "Recommended split", "90% range", "Next ₹1 brings"], curve.points.map((p) => [cr(p.budget_cr, 0), cr(p.current_split_sales_cr, 0), cr(p.plan_sales_cr, 0), `${num(p.plan_low_90_cr, 0)} to ${num(p.plan_high_90_cr, 0)}`, `₹${num(p.extra_sales_per_extra_rupee, 2)}`])) })
    + panel({ id: "weeks", title: "When to spend it", lead: "Each media input keeps the timing of the last year, so the budget still peaks before the November sale.", after: `<div id="p3"></div><p style="margin-top:18px"><button class="cap" type="button" id="csv">Download the weekly plan (CSV)</button></p><div id="weekly"></div>`, note: `Ad spend in blocks of 4 weeks. The download has every week in rupees. ${SYN}` })
    + panel({ id: "sure", title: "How sure is this?", lead: `In ${truth.length} trial runs with made-up sales, where the true answer was known, the recommended plan was really better ${better} times.`, after: `<div class="two" style="margin-top:6px"><div><h3>If the model is a little wrong</h3><p>The gain of the plan at the current budget, judged by models with other starting assumptions. It stays above zero in all ${tries.length}.</p><div class="chart" id="p4" style="margin-top:12px"></div></div><div><h3>Trials with a known truth</h3><p>The real gain in each trial, from worst to best.</p><div class="chart" id="p5" style="margin-top:12px"></div></div></div>`, why: "change the split in steps, and measure each step with a lift test. Start with the cut in PMax, because it is the least certain part.", whyLabel: "What to do:" });

  const items = first.media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic, value: m.current_spend_cr }));
  const s = shelf($("#bottles"), items, 70), input = $("#total"), text = $("#total-text");
  done(s.stop);
  let plan = first, side = "plan", ticket = 0, timer = 0, weekly = null, tower = null;
  const pour = () => s.set(plan.media.map((m) => (side === "plan" ? m.plan_spend_cr : m.current_spend_cr)));
  $$("[data-s]", root).forEach((b) => (b.onclick = () => { side = b.dataset.s; $$("[data-s]", root).forEach((x) => x.setAttribute("aria-pressed", x === b)); pour(); }));

  const fill = (budget) => { input.style.setProperty("--at", `${((input.value - lo) / (hi - lo)) * 100}%`); input.setAttribute("aria-valuetext", cr(budget)); roll(text, budget, (v) => cr(v, 1), 250); };
  const show = () => {
    const t = plan.totals, g = t.gain_cr, up = plan.media.filter((m) => m.change_pct > 1).sort((a, b) => b.change_pct - a.change_pct), down = plan.media.filter((m) => m.change_pct < -1).sort((a, b) => a.change_pct - b.change_pct), list = (l) => l.map((m) => nameOf(m.media)).join(", ").replace(/, ([^,]*)$/, " and $1");
    $("#move").textContent = `At ${cr(t.budget_cr)}: more for ${list(up)}, less for ${list(down)}.`;
    $("#rows").innerHTML = table(["₹ crore", "Current", "Recom&shy;mended", "Change", "Sales now", "Sales in the plan"], [...plan.media.map((m) => [swatch(nameOf(m.media)), num(m.current_spend_cr), `<strong>${num(m.plan_spend_cr)}</strong>`, change(m.change_pct), num(m.current_sales_cr), num(m.plan_sales_cr)]), ["Total", num(t.budget_cr), `<strong>${num(t.budget_cr)}</strong>`, "same", num(t.current_sales_cr.mean), num(t.plan_sales_cr.mean)]])
      + (plan.notes.find((n) => n.startsWith("Some weeks")) ? `<p class="note">${esc(plan.notes.find((n) => n.startsWith("Some weeks")).replace("Display + Video (YouTube)", "YouTube"))}</p>` : "");
    roll($("#g"), g.mean, (v) => signed(v));
    $("#g-text").innerHTML = `more sales than the current split at the same total. With 90% probability between <strong>${signed(g.low_90)}</strong> and <strong>${signed(g.high_90)} crore</strong>. Chance that it is better: <strong>${num(t.chance_plan_is_better * 100, 0)}%</strong>.`;
    rangeChart($("#p1"), { label: "Sales from ads: current and recommended split", max: 600, row: 78, ticks: [[0, "0"], [200, "₹200 cr"], [400, "₹400 cr"], [600, "₹600 cr", true]], fmt: (v) => cr(v, 0), rows: [["Current split", "#5f7f8b", t.current_sales_cr], ["Recommended", COLOR.Shopping, t.plan_sales_cr]].map(([name, color, v]) => ({ name, color, mid: v.mean, low: v.low_90, high: v.high_90 })) });
    budgetLines($("#p2"), curve.points, [t.budget_cr, t.plan_sales_cr.mean]);
    const near = curve.points.reduce((a, b) => (Math.abs(b.budget_cr - t.budget_cr) < Math.abs(a.budget_cr - t.budget_cr) ? b : a));
    $("#next").textContent = `At this budget, the next ₹1 of ads should bring about ₹${num(near.extra_sales_per_extra_rupee, 1)} of sales. It falls as the budget grows.`;
  };
  const weeks = async (body, mine) => {
    const w = (await api("/plan/weekly", body)).weeks;
    if (!alive() || mine !== ticket) return;
    weekly = w;
    const ids = plan.media.map((m) => m.media), blocks = Array.from({ length: 13 }, (_, i) => w.slice(i * 4, i * 4 + 4)), values = ids.map((m) => blocks.map((b) => b.reduce((x, r) => x + r[m], 0) / 1e7)), label = blocks.map((b) => new Date(b[0].week_start_date + "T00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "2-digit" }));
    if (tower) tower.update(values);
    else { tower = towers($("#p3"), { label: "Planned spend of each media input in blocks of 4 weeks", rows: plan.media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media) })), cols: label, full: label.map((l) => `4 weeks from ${l}`), values, dx: 1.5, dz: 1.5, up: 6.4, fmt: (v) => cr(v, 2) }); done(tower.stop); }
    const open = $("#weekly details")?.open, most = Math.max(...values.flat());
    $("#weekly").innerHTML = fold("The numbers", table(["₹ crore, 4 weeks from", ...label], ids.map((m, i) => [swatch(nameOf(m)), ...values[i].map((v) => `<span style="background:rgb(88 203 228 / ${(0.08 + (v / most) * 0.8).toFixed(2)});display:block;border-radius:5px;padding:2px 6px">${num(v, 2)}</span>`)]), "heat"));
    if (open) $("#weekly details").open = true;
  };
  const ask = async (budget) => {
    const mine = ++ticket, body = budget == null ? {} : { budget_cr: budget }, area = $("#result .answer");
    area.classList.add("busy");
    try {
      const p = await api("/plan", body);
      if (!alive() || mine !== ticket) return;
      plan = p; pour(); show(); await weeks(body, mine);
    } catch (e) { if (alive() && mine === ticket) $("#g-text").innerHTML = `<strong>${esc(e instanceof ApiError ? e.message : "The plan could not be made.")}</strong> Move the slider to try again.`; } finally { if (mine === ticket) area.classList.remove("busy"); }
  };
  input.oninput = () => { fill(+input.value); clearTimeout(timer); timer = setTimeout(() => ask(+input.value), 140); };
  $("#back").onclick = () => { clearTimeout(timer); input.value = Math.round(start); fill(start); ask(null); };
  $("#csv").onclick = () => {
    if (!weekly) return;
    const head = Object.keys(weekly[0]), a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + [head, ...weekly.map((r) => head.map((h) => r[h]))].map((r) => r.join(",")).join("\r\n")], { type: "text/csv" }));
    a.download = `aquaveil_weekly_plan_${Math.round(plan.totals.budget_cr)}_crore.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  fill(start); show();
  const t0 = setTimeout(pour, 1100);
  done(() => { clearTimeout(t0); clearTimeout(timer); });
  weeks({}, ticket).catch(() => { if (alive()) $("#p3").innerHTML = "<p>The weekly plan could not be loaded. Move the slider to try again.</p>"; });

  const plain = { "same as the final model": "Same as this model", "ROI prior 2.0": "Lower returns expected", "ROI prior 5.0": "Higher returns expected", "wide adstock priors": "Freer carry-over", "no lift calibration": "Without the lift test", "synthetic not shrunk": "Freer TV and Outdoor" };
  rowChart($("#p4"), { label: "Gain with other assumptions", row: 38, min: 0, max: 21, left: [168, 150], ticks: [[0, "0"], [10, "₹10 cr"], [20, "₹20 cr"]], fmt: (v) => signed(v), rows: tries.map((r) => ({ name: plain[r.name] ?? r.name, value: r.gain_cr, color: COLOR.Shopping })) });
  rowChart($("#p5"), { label: "Real gain in the trials with a known truth", row: 26, min: -30, max: 52, left: [66, 66], ticks: [[-20, "−₹20 cr"], [0, "0"], [20, "₹20 cr"], [40, "₹40 cr"]], fmt: (v) => signed(v), rows: truth.toSorted((a, b) => a.true_gain_cr - b.true_gain_cr).map((r) => ({ name: `Trial ${r.test}`, value: r.true_gain_cr, color: r.true_gain_cr < 0 ? COLOR.Instagram : COLOR.YouTube })) });
}
