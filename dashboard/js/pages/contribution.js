import { $, MEDIA, SYN, api, colorOf, cr, day, insights, nameOf, num, panel, swatch, table, wall } from "../lib.js";
import { layerChart, rowChart, ticksTo } from "../charts.js";
import { weekExplorer } from "../parts.js";

export async function show(root, { alive }) {
  const [channels, d] = await Promise.all([api("/channels"), insights()]);
  if (!alive()) return;
  const w = d.week_parts, ids = Object.keys(MEDIA), media = channels.media, total = media.reduce((s, m) => s + m.sales_cr, 0), share = d.model_checks.find((c) => c.criterion.includes("plausible")).detail.match(/([\d.]+)% \(90%: ([\d.]+)–([\d.]+)%/), claimed = d.agency_claims.filter((c) => !c.name.startsWith("PMax")).reduce((s, c) => s + c.claimed_share_of_sales_pct, 0);
  const without = w.model.map((v, i) => v - ids.reduce((s, m) => s + w[m][i], 0));
  root.innerHTML = wall("How much does each channel add?", `Ads add about ${num(+share[1], 0)}% of the sales. This is an estimate with a wide range.`, "mint")
    + panel({ id: "week", title: "What made this week's sales?", lead: "Drag along the weeks. The model splits every week into its reasons, so ads get only what is left for them.", after: `<div id="explore"></div>`, note: "₹ crore, best estimates. Season, price, shops and competitors are compared with an average week, so they can be below zero. * and the type of promotion are synthetic data. The size of the Diwali season and of the small festivals was set by us (see Sales data)." })
    + panel({ id: "with", title: "Sales with and without ads", lead: "The dark part would have come anyway. The coloured layers are what the ads added.", chart: "w1", note: "* synthetic (made-up) data. Sampling is too small to see." })
    + panel({ id: "each", title: "Sales added by each channel", lead: `${nameOf(media[0].media)} adds the most, because it had the biggest budget and the highest return.`, chart: "w2", note: `The 170 weeks the model learnt from. ${SYN} PMax is a campaign type that runs across many channels, so it has its own bar.`, numbers: table(["Media input", "Spend", "Sales added", "90% range"], media.map((m) => [swatch(nameOf(m.media)), cr(m.spend_cr), cr(m.sales_cr), `${num(m.sales_low_90_cr, 0)} to ${num(m.sales_high_90_cr, 0)}`])) });
  weekExplorer($("#explore"), w, ids);
  layerChart($("#w1"), { label: "Weekly sales without ads, and the part added by each media input", x: w.week_start_date, base: { name: "Would have come anyway", color: "#355a6a", values: without }, layers: ids.filter((m) => m !== "sampling").map((m) => ({ name: nameOf(m), color: colorOf(m), values: w[m] })), max: Math.max(...w.model) * 1.12, ticks: ticksTo(Math.max(...w.model), (v) => (v ? `₹${v} cr` : "0"), 3), xName: (i) => `Week of ${day(w.week_start_date[i])}`, fmt: (v) => cr(v, 1) });
  const most = Math.max(...media.map((m) => m.sales_cr));
  rowChart($("#w2"), { label: "Sales added by each media input in ₹ crore", row: 40, min: 0, max: most * (innerWidth < 640 ? 1.6 : 1.32), right: [60, 10], ticks: ticksTo(most, (v) => (v ? `₹${num(v, 0)} cr` : "0")), fmt: (v) => cr(v, v < 10 ? 1 : 0), rows: media.toSorted((a, b) => b.sales_cr - a.sales_cr).map((m) => ({ name: nameOf(m.media), value: m.sales_cr, color: colorOf(m.media), note: m.sales_cr / total > 0.01 ? `(${num((m.sales_cr / total) * 100, 0)}% of the ad effect)` : "" })) });
}
