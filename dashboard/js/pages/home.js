import { $, COLOR, api, colorOf, cr, day, insights, nameOf, num, signed, swing, $$ } from "../lib.js";
import { shelf } from "../bottles.js";
import { barChart, lineChart, rangeChart } from "../charts.js";

export async function show(root, { done, alive }) {
  root.innerHTML = `<section class="hero"><div>
      <h1>Pour the ad budget where it sells more</h1>
      <p class="lead">Aquaveil sells detergents, dishwash and cleaners across India. This planner shows what each ad channel adds to sales, and the best way to split any budget.</p>
      <div class="caps"><a class="cap big" href="#/planner">Plan a budget</a><a class="cap big plain" href="#/overview">See the results</a></div>
    </div><div><div class="hero-stage"></div></div></section>`;
  const [plan, model, channels, d] = await Promise.all([api("/plan", {}), api("/model"), api("/channels"), insights()]);
  if (!alive()) return;
  const now = plan.media.map((m) => m.current_spend_cr), best = plan.media.map((m) => m.plan_spend_cr), t = plan.totals, gain = t.gain_cr;
  $(".hero > div", root).insertAdjacentHTML("beforeend", `<div class="hero-foot"><div class="caps" role="group" aria-label="Which split the bottles show">
      <button class="cap plain small" type="button" aria-pressed="true">Last 52 weeks</button><button class="cap plain small" type="button" aria-pressed="false">Recommended</button></div>
      <span class="tag stripes">Striped = synthetic data</span></div>`);
  const s = shelf($(".hero-stage", root), plan.media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic, value: m.current_spend_cr })), 50);
  done(s.stop);
  const [a, b] = $$(".hero-foot button", root), pick = (rec) => { a.setAttribute("aria-pressed", !rec); b.setAttribute("aria-pressed", rec); s.set(rec ? best : now); };
  a.onclick = () => { clearTimeout(first); pick(false); }; b.onclick = () => { clearTimeout(first); pick(true); };
  const first = setTimeout(() => pick(true), 2200);
  done(() => clearTimeout(first));

  const lift = d.model_checks.find((c) => c.group === "Lift test").detail.match(/model ([\d.]+).*lift test ([\d.]+)/), media = d.model_checks.find((c) => c.criterion.startsWith("Media")).detail.match(/([\d.]+)% \(90%: ([\d.]+)–([\d.]+)%/);
  const claims = d.agency_claims.filter((c) => !c.name.startsWith("PMax")).reduce((x, c) => x + c.claimed_share_of_sales_pct, 0);
  root.insertAdjacentHTML("beforeend", `
    <section class="band" style="--ground:#fff"><h2>What came out in the wash</h2>
      <div class="lines">
        <div class="pegged" style="--ground2:var(--mint)"><span>Expected gain</span><b>${signed(gain.mean)} crore</b><p>More sales from the same ${cr(t.budget_cr)}. It can also be anywhere from ${signed(gain.low_90)} to ${signed(gain.high_90)} crore.</p></div>
        <div class="pegged" style="--ground2:var(--pale)"><span>Chance the plan is better</span><b>${num(t.chance_plan_is_better * 100, 0)}%</b><p>Likely, but not certain. So move the money in steps.</p></div>
        <div class="pegged" style="--ground2:var(--petal)"><span>Forecast error</span><b>${num(model.test_mape_pct)}%</b><p>On ${d.holdout_weeks} weeks the model had never seen. The goal was 10% or less.</p></div>
        <div class="pegged" style="--ground2:var(--lavender)"><span>Meta sales per ₹1</span><b>₹${num(+lift[1], 2)}</b><p>A real test, with ads switched on in one country only, measured ₹${num(+lift[2], 2)}.</p></div>
      </div></section>
    <section class="band" style="--ground:var(--mint)"><div class="step"><div><span class="n">Step 1: collect</span><h2>${d.facts.weeks} weeks of real sales and online ads</h2>
      <p>The sales, discounts and online ad spend come from ${d.facts.brands} real brands, joined into one Indian brand. TV, Outdoor and Sampling were not in that data, so they are made up and always drawn with stripes.</p><a class="cap" href="#/sales">See the sales data</a></div><div class="board"><div class="chart" id="h1"></div></div></div></section>
    <section class="band" style="--ground:var(--petal)"><div class="step"><div><span class="n">Step 2: question</span><h2>The channels claim ${num(claims, 0)}% of all sales</h2>
      <p>Every channel advertises in the big November sale, so every channel takes the credit for it. The model looks at all of them together and finds about ${num(+media[1], 0)}% (between ${num(+media[2], 0)}% and ${num(+media[3], 0)}%).</p><a class="cap" href="#/sales">See all 10 insights</a></div><div class="board"><div class="chart" id="h2"></div></div></div></section>
    <section class="band" style="--ground:var(--lavender)"><div class="step"><div><span class="n">Step 3: measure</span><h2>What ₹1 of ads brings back</h2>
      <p>The dot is the best estimate and the bar is where the true value is with 90% probability. Long bars mean the data cannot tell exactly, and the planner knows that.</p><a class="cap" href="#/channels">See the channel results</a></div><div class="board"><div class="chart" id="h3"></div></div></div></section>
    <section class="band" style="--ground:var(--pale)"><div class="step"><div><span class="n">Step 4: check</span><h2>${num(model.test_mape_pct)}% off on weeks it had never seen</h2>
      <p>The last ${d.holdout_weeks} weeks were kept away from the model. Then its forecast was compared with the real sales. ${d.model_checks.length} of ${d.model_checks.length} checks passed.</p><a class="cap" href="#/how">See every check</a></div><div class="board"><div class="chart" id="h4"></div></div></div></section>
    <section class="band" style="--ground:var(--water)"><div class="step"><div><span class="n">Step 5: plan</span><h2>One best plan for every budget</h2>
      <p>Choose a total and watch the money move. The planner compares its split with the current one at the same total, and says how sure it is.</p><a class="cap big" href="#/planner">Plan a budget</a></div><div class="board"><div class="chart" id="h5"></div></div></div></section>
    <section class="band" style="--ground:#fff"><h2>How the parts connect</h2><ol class="flow">
      <li><h3>Data</h3><p>12 tables, one row for each week. ${d.quality.checks} checks, ${d.quality.failed} failed.</p></li><li><h3>Features</h3><p>19 inputs besides ads: trend, season, festivals, price, competitors, economy.</p></li>
      <li><h3>Model</h3><p>A Bayesian media mix model in PyMC-Marketing with 9 media inputs.</p></li><li><h3>API</h3><p>FastAPI gives the results and makes a plan in under a second.</p></li><li><h3>Dashboard</h3><p>This site asks the API and draws the answers.</p></li></ol></section>
    <footer class="foot on-ink"><div><p>Aquaveil is a fictional brand. The real sales and online ad data come from the public Conjura MMM dataset (CC BY 4.0). TV, Outdoor and Sampling are synthetic.</p><a class="cap" href="#/overview">Open dashboard</a></div></footer>`);
  $$(".pegged", root).forEach(swing);

  const w = d.weekly, ticks = w.date.map((x, i) => [i, x]).filter(([, x]) => /-01-0[1-7]$/.test(x)).map(([i, x]) => [i, x.slice(0, 4)]);
  lineChart($("#h1"), { label: "Weekly net sales from November 2020 to May 2024 in ₹ crore, with a peak every November", height: 330, x: { min: 0, max: w.date.length - 1, ticks }, y: { min: 0, max: 125, ticks: [[0, "0"], [50, "₹50 cr"], [100, "₹100 cr"]] },
    series: [{ name: "Sales", color: COLOR.Shopping, points: w.sales.map((v, i) => [i, v]) }], marks: [{ x: 156, y: w.sales[156], text: `Black Friday 2023: ₹${num(w.sales[156], 0)} crore`, at: "end", dx: -12, dy: 5 }], xName: (i) => `Week of ${day(w.date[i])}`, fmt: (v) => cr(v) });
  barChart($("#h2"), { label: "Share of sales: channel claims against the model", groups: ["Channels' own claims", "Model estimate"], series: [{ name: "Share of all sales caused by ads", color: COLOR.Instagram, values: [claims, +media[1]] }], y: { max: 100, ticks: [[0, "0%"], [50, "50%"], [100, "100%"]] }, fmt: (v) => `${num(v, 0)}%`, height: 330 });
  rangeChart($("#h3"), { label: "Sales for each ₹1 of ads, with 90% ranges", max: 7, ticks: [[0, "₹0"], [2, "₹2"], [4, "₹4"], [6, "₹6"]], fmt: (v) => `₹${num(v)}`, rows: channels.media.filter((m) => !m.synthetic).sort((x, y) => y.roi - x.roi).map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), mid: m.roi, low: m.roi_low_90, high: m.roi_high_90 })) });
  forecast($("#h4"), model, 330);
  const curve = await api("/budget-curve");
  if (!alive()) return;
  budgetLines($("#h5"), curve.points, null, 330);
}

export function forecast(el, model, height = 380) {
  const f = model.test_forecast;
  lineChart(el, { label: "Forecast and real sales in the 12 test weeks", height, x: { min: 0, max: f.length - 1, ticks: f.map((r, i) => [i, day(r.week_start_date, { day: "numeric", month: "short" }), i % 3 !== 0]).filter((_, i) => i % 2 === 0 || i % 3 === 0).filter((x) => x[0] % 2 === 0) },
    y: { min: 0, max: 45, ticks: [[0, "0"], [15, "₹15 cr"], [30, "₹30 cr"], [45, "₹45 cr"]] },
    areas: [{ name: "90% range of the forecast", color: "#bfe6f0", points: f.map((r, i) => [i, r.low_90_cr, r.high_90_cr]) }],
    series: [{ name: "Forecast", color: COLOR.Shopping, points: f.map((r, i) => [i, r.predicted_cr]) }, { name: "Real sales", color: "#07364a", points: f.map((r, i) => [i, r.actual_cr]), dots: true }],
    xName: (i) => `Week of ${day(f[i].week_start_date)}`, fmt: (v) => cr(v), more: (i) => `<span>Difference<i style="font-style:normal">${num(Math.abs(f[i].error_pct))}%</i></span>` });
}
export function budgetLines(el, points, at, height = 380) {
  const x = points.map((p) => p.budget_cr);
  lineChart(el, { label: "Sales from ads for each total budget, with the recommended split and with the current split", height, right: 30, x: { min: x[0], max: x.at(-1), ticks: [[60, "₹60 cr"], [90, "₹90 cr"], [120, "₹120 cr"], [150, "₹150 cr"]] },
    y: { min: 0, max: 400, ticks: [[0, "0"], [100, "₹100 cr"], [200, "₹200 cr"], [300, "₹300 cr"], [400, "₹400 cr"]] },
    series: [{ name: "Recommended split", color: COLOR.Shopping, width: 4, points: points.map((p) => [p.budget_cr, p.plan_sales_cr]) }, { name: "Current split", color: "#5f7f8b", dash: true, points: points.map((p) => [p.budget_cr, p.current_split_sales_cr]) }],
    marks: at ? [{ x: at[0], y: at[1], text: `At your budget: ${cr(at[1], 0)}`, at: at[0] < 100 ? "start" : "end", dx: at[0] < 100 ? 6 : -8, dy: at[0] < 100 ? 28 : -14 }] : [], xName: (b) => `Budget ${cr(b)}`, fmt: (v) => cr(v, 0) });
}
