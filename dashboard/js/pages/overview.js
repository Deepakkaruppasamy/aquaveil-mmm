import { $, $$, SYN, api, colorOf, cr, insights, lean, nameOf, num, panel, signed, swatch, table, wall } from "../lib.js";
import { rowChart } from "../charts.js";

const goal = (name, value, text, w, g) => `<div class="goal"><div class="row"><span>${name}</span><b>${value}</b></div>${w == null ? "" : `<div class="track" style="--w:${w}%;--g:${g}%"><i></i><em></em></div>`}<p>${text}</p></div>`;

export async function show(root, { alive }) {
  const [plan, model, channels, d] = await Promise.all([api("/plan", {}), api("/model"), api("/channels"), insights()]);
  if (!alive()) return;
  const t = plan.totals, check = (s) => d.model_checks.find((c) => c.criterion.includes(s)), lift = check("lift test").detail.match(/model ([\d.]+).*lift test ([\d.]+) \(90%: (-?[\d.]+) to ([\d.]+)/), media = check("plausible").detail.match(/([\d.]+)% \(90%: ([\d.]+)–([\d.]+)%\) of ₹([\d,]+)/);
  const up = plan.media.filter((m) => m.change_pct > 1).map((m) => nameOf(m.media)), down = plan.media.filter((m) => m.change_pct < -1).map((m) => nameOf(m.media));
  const total = channels.media.reduce((s, m) => s + m.sales_cr, 0), and = (l) => l.join(", ").replace(/, ([^,]*)$/, " and $1"), rhat = check("R-hat").detail.match(/[\d.]+/)[0];
  root.innerHTML = wall("Overview", `Same ad money, better split: about ${cr(t.gain_cr.mean, 0)} more sales a year.`, "water")
    + panel({ id: "answer", title: "The answer", lead: `Keep the total at ${cr(t.budget_cr)}. Put more into ${and(up)}, and less into ${and(down)}.`, after: `<div class="answer"><div><p class="big" style="font:800 4.2rem/1 var(--display)">${signed(t.gain_cr.mean)} <small>crore</small></p><p>expected extra sales in 52 weeks</p></div>
        <div><p>The gain is not certain. With 90% probability it is between <strong>${signed(t.gain_cr.low_90)}</strong> and <strong>${signed(t.gain_cr.high_90)} crore</strong>, and the chance that the new split is better is <strong>${num(t.chance_plan_is_better * 100, 0)}%</strong>. Change the budget in steps and check each step with a lift test.</p><p style="margin-top:16px"><a class="cap" href="#/planner">Plan a budget</a></p></div></div>` })
    + panel({ id: "goals", title: "The four goals of the project", lead: "All four are met. The dark mark is the goal.", after: `<div class="goals">
        ${goal("Forecast error on the last 12 weeks", `${num(model.test_mape_pct)}%`, "Goal: 10% or less (MAPE).", (model.test_mape_pct / 15) * 100, (10 / 15) * 100)}
        ${goal("Convergence of the model", rhat, "Goal: R-hat of 1.01 or less for every parameter. 1.000 is perfect.", ((rhat - 1) / 0.015) * 100, (0.01 / 0.015) * 100)}
        ${goal("Meta sales per ₹1, against the lift test", `₹${num(+lift[1], 2)}`, `Goal: near the real test, which measured ₹${num(+lift[2], 2)} (90%: ${num(+lift[3], 2)} to ${num(+lift[4], 2)}). The mark is the test.`, (lift[1] / 3) * 100, (lift[2] / 3) * 100)}
        ${goal("Plan compared with today, with uncertainty", `${num(t.chance_plan_is_better * 100, 0)}%`, "Goal: show recommended against current with a range. This is the chance that the recommended plan is better; the mark is 50%, a coin toss.", t.chance_plan_is_better * 100, 50)}</div>` })
    + panel({ id: "from", title: "Where the sales come from", lead: `Ads caused about ${num(+media[1], 0)}% of the sales (90%: ${num(+media[2], 0)}–${num(+media[3], 0)}%). The rest would have come anyway: regular buyers, season, price and growth.`, chart: "c-from",
        note: `Sales added by each media input in the 170 weeks the model learnt from. ${SYN} PMax is a campaign type that runs across many channels.`, numbers: table(["Media input", "Spend", "Sales added", "90% range"], channels.media.map((m) => [swatch(nameOf(m.media)), cr(m.spend_cr), cr(m.sales_cr), `${num(m.sales_low_90_cr, 0)} to ${num(m.sales_high_90_cr, 0)}`])) })
    + `<nav class="doors" aria-label="Go to"><a class="door" style="--ground:var(--mint);--edge:#6fbf9e" href="#/sales"><h3>Sales data</h3><p>10 insights about sales, seasons and ads.</p></a><a class="door" style="--ground:var(--lavender);--edge:#9a8edb" href="#/channels"><h3>Channel results</h3><p>What each channel brings back, and where it gets full.</p></a><a class="door" style="--ground:var(--water);--edge:#2b98b1" href="#/planner"><h3>Plan a budget</h3><p>The best split for any total.</p></a><a class="door" style="--ground:var(--petal);--edge:#dc90a6" href="#/how"><h3>How it works</h3><p>The method, the data and every check.</p></a></nav>`;
  $$(".door", root).forEach(lean);
  const most = Math.max(...channels.media.map((m) => m.sales_cr));
  rowChart($("#c-from"), { label: "Sales added by each media input in ₹ crore", row: 40, min: 0, max: most * (innerWidth < 640 ? 1.5 : 1.22), right: [60, 10], ticks: [[0, "0"], [100, "₹100 cr"], [200, "₹200 cr", true], [300, "₹300 cr"]], fmt: (v) => cr(v, v < 10 ? 1 : 0), rows: channels.media.toSorted((a, b) => b.sales_cr - a.sales_cr).map((m) => ({ name: nameOf(m.media), value: m.sales_cr, color: colorOf(m.media), note: m.sales_cr / total > 0.01 ? `(${num((m.sales_cr / total) * 100, 0)}% of the ad effect)` : "" })) });
}
