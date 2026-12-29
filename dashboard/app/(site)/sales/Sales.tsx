"use client";
// The 10 insights of the EDA (docs/eda/eda_findings.md), with the same topics and the same kinds of charts.
import { useEffect, useRef, useState } from "react";
import { BarChart, LineChart, PairChart, RowChart, ShareChart } from "@/components/charts";
import { Towers } from "@/components/scenes";
import { Panel, Swatch, Table, useNarrow, Wall } from "@/components/ui";
import { claimed, claims, insights as d } from "@/lib/insights";
import { COLOR, isSyn, SYN } from "@/lib/media";
import { still } from "@/lib/motion";
import { cr, day, num, signed, type Tick } from "@/lib/numbers";

const ONLINE = ["Shopping", "Facebook", "Instagram", "Search", "YouTube"], PMAX = "PMax (campaign)";
const NOT = "PMax is a campaign type that runs across many channels, so it is not shown here.";
const GROUPS = ["Lowest-spend weeks", "Low", "Middle", "High", "Highest-spend weeks"], FIVE = [1, 2, 3, 4, 5] as const;
const MONTHS: Tick[] = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].map((m, i) => [i * 4.35 + 2.6, m, i % 3 !== 0]);
const W = d.weekly, avg = d.seasonality.average, wk = d.seasonality.weeks, years = Object.entries(d.seasonality.years), split = d.budget_split.rows, sat = d.saturation, big = d.discounts.at(-1)!;
const g = Object.fromEntries(d.sales_growth.map((r) => [r.year, r])), growth = (y: number) => (g[y].net_sales_cr / g[y - 1].net_sales_cr - 1) * 100;
const lows = sat.flatMap((r) => ([1, 2, 3, 4] as const).map((k) => r[`group ${k}`])), test = W.sales.slice(-d.holdout_weeks);
const tops = d.diwali_peaks.map((x) => ({ i: W.date.indexOf(x.week), v: x.times_normal, year: x.week.slice(0, 4), w: x.week_of_year })), lastTop = tops.at(-1)!;
/** The two channels that move together the most. */
const pair = d.correlation.values.flatMap((r, i) => r.slice(0, i).map((v, j) => ({ v, a: d.correlation.names[j], b: d.correlation.names[i] }))).reduce((a, b) => (b.v > a.v ? b : a));
const discount = (r: (typeof d.discounts)[number]) => `${r.name[0].toUpperCase()}${r.name.slice(1)} (${num(r.discount_from_pct, 0)}–${num(r.discount_to_pct, 0)}% off)`;
const at = (s: string) => W.date.findIndex((x) => x >= s), n = W.date.length, from = n - 40, cut = n - d.holdout_weeks;
const YEARS = [2021, 2022, 2023].map((y, i) => ({ from: at(`${y}-01-01`), to: at(`${y + 1}-01-01`), color: i % 2 ? "#fff" : "#eff8fa", text: `${y}: ${cr(g[y].net_sales_cr)}${y > 2021 ? ` (${signed(growth(y))}%)` : ""}`, wide: true }));
const weekly = { fmt: (v: number) => cr(v), xName: (i: number) => `Week of ${day(W.date[i])}`, y: { min: 0, max: 56, ticks: [[0, "0"], [15, "₹15 cr"], [30, "₹30 cr"], [45, "₹45 cr"]] as Tick[] } };
const MOVES: Record<string, string> = { Muharram: "(changes from year to year)", "Id-ul-Zuha (Bakrid)": "(changes from year to year)" };

/** The season of every year in 3D. It opens on request. */
function EveryYear() {
  const [open, setOpen] = useState(false), [made, setMade] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (open) box.current?.scrollIntoView({ block: "center", behavior: still() ? "auto" : "smooth" }); }, [open]);
  return <><div className="caps" style={{ marginTop: 14 }}><button className="cap plain" type="button" aria-expanded={open} onClick={() => { setOpen(!open); setMade(true); }}>{open ? "Hide the 3D view" : "Show every year in 3D"}</button></div>
    <div ref={box} hidden={!open} style={{ marginTop: 14 }}>{made && <Towers label="Sales of every week against a normal week, by year" rows={years.map(([y], i) => ({ name: y, color: ["#b7d6f5", "#8dbdf0", "#5a9ee6", "#2a78d6", "#1a5aa8"][i] }))} cols={wk.map((w) => ({ 1: "Jan", 9: "Mar", 18: "May", 27: "Jul", 35: "Sep", 44: "Nov" })[w] ?? "")} full={wk.map((w) => `week ${w}`)} values={years.map(([, v]) => v)} dz={2.6} dx={0.62} up={8} deep={0.62} fmt={(v) => `${num(v, 2)} times a normal week`} />}</div></>;
}

export default function Sales() {
  const phone = useNarrow(640);
  return <>
    <Wall title="Sales data" lead={`${d.facts.weeks} weeks, ${cr(d.facts.sales_cr)} of sales, and ten things they tell us.`} ground="mint" />

    <Panel id="claims" title="Agency Claims" lead={`If each channel counts every extra sale in its busy weeks, together they claim ${num(claimed, 0)}% of all sales.`} why="measure all channels together, so that one sale is counted once." note={`Claim = sales in a channel's high-spend weeks minus its low-spend weeks. ${SYN} ${NOT}`}
      numbers={<Table head={["Channel", "Share of ad spend", "Claimed share of sales"]} rows={claims.map((c) => [<Swatch key="c" name={c.name} />, `${num(c.share_of_spend_pct)}%`, `${num(c.claimed_share_of_sales_pct)}%`])} />}>
      <BarChart label="Share of ad spend and claimed share of sales by channel" groups={claims.map((c) => c.name)} stripe={isSyn} series={[{ name: "Share of ad spend", color: "#9dc8f7", values: claims.map((c) => c.share_of_spend_pct) }, { name: "Claimed share of all sales", color: "#257de0", values: claims.map((c) => c.claimed_share_of_sales_pct) }]} y={{ min: 0, max: 40, ticks: [[0, "0%"], [20, "20%"], [40, "40%"]] }} fmt={(v) => num(v, v < 1 && v > 0 ? 1 : 0)} height={360} bottom={56} />
    </Panel>

    <Panel id="season" title="Seasonality" lead={`Sales peak in the week before Diwali: ${num(Math.min(...tops.map((p) => p.v)))} to ${num(Math.max(...tops.map((p) => p.v)))} times a normal week. Diwali moves, so the peak is in October or early November.`} why="the week before Diwali, the Diwali week and the build-up get their own inputs, so ads do not take the credit for them."
      note="Normal week = the middle sales of the 13 weeks around it, so growth does not count. The season follows an assumed Indian pattern: the source brands peak on Black Friday, and that peak was moved before Diwali and made smaller."
      numbers={<Table head={["Week", "Average", ...years.map(([y]) => y)]} rows={wk.map((w, i) => [w, num(avg[i], 2), ...years.map(([, y]) => (y[i] == null ? "" : num(y[i], 2)))])} />}>
      <LineChart label="Weekly sales compared with a normal week" height={390} left={phone ? 44 : 92} x={{ min: 1, max: 53, ticks: MONTHS }} y={{ min: 0, max: 1.8, ticks: phone ? [[0, "0"], [0.5, "0.5×"], [1, "1×"], [1.5, "1.5×"]] : [[0, "0"], [0.5, "half"], [1, "normal week"], [1.5, "1.5 times"]] }}
        series={[...years.map(([y, v]) => ({ name: y, color: "#c3d0d5", width: 1.6, quiet: true, points: v.map((x, i) => [wk[i], x] as [number, number | null]) })), { name: "Average of the years", color: "#257de0", width: 3.5, points: avg.map((v, i) => [wk[i], v]) }]}
        marks={tops.map((p, k) => ({ x: p.w, y: p.v, text: `${k === 1 ? "Before Diwali " : ""}${p.year}: ${num(p.v)}×`, at: k === 1 ? "end" : "start", dx: k === 1 ? -10 : 10, dy: 0, wide: k === 0 }))} xName={(w) => `Week ${w} of the year`} fmt={(v) => `${num(v, 2)}× normal`} />
      <EveryYear />
    </Panel>

    <Panel id="carry" title="Carry-over (Adstock)" lead="Shopping ads work mostly in the same week. For the other channels the link in this data is weak, so the model starts from assumptions." why="each channel gets its own carry-over, so late sales are counted too." note={`0 = no link, 1 = perfect link between ad spend and sales. In the pale band the link is too small to be sure. ${NOT}`}
      numbers={<Table head={["Channel", "Same week", "1 week later", "2 weeks later", "3 weeks later"]} rows={ONLINE.map((c) => [<Swatch key="c" name={c} />, ...d.carry_over[c].slice(0, 4).map((v) => num(v, 2))])} />}>
      <LineChart label="Link between ad spend and sales in the following weeks" height={370} x={{ min: -0.15, max: 3.15, ticks: [[0, "same week"], [1, "1 week later", false, "1 week"], [2, "2 weeks later", false, "2 weeks"], [3, "3 weeks later", false, "3 weeks"]] }} y={{ min: -0.25, max: 0.75, zero: 0, ticks: [[0, "no link"], [0.2, "0.2"], [0.4, "0.4"], [0.6, "0.6"]] }} spans={[{ from: -0.15, to: 3.15, low: -0.15, high: 0.15, color: "#eff8fa" }]}
        series={ONLINE.map((c) => ({ name: c, color: COLOR[c], dots: true, points: d.carry_over[c].slice(0, 4).map((v, i) => [i, v]) }))}
        marks={[{ x: 0, y: d.carry_over.Shopping[0], text: `Shopping: ${num(d.carry_over.Shopping[0], 2)}`, at: "start", dx: 12, dy: 0, dot: false }, { x: 2, y: d.carry_over.Instagram[2], text: `Instagram: still ${num(d.carry_over.Instagram[2], 2)}`, at: phone ? "middle" : "start", dx: 10, dy: -8, dot: false }]}
        xName={(i) => ["Same week as the ad", "1 week later", "2 weeks later", "3 weeks later"][i]} fmt={(v) => num(v, 2)} />
    </Panel>

    <Panel id="saturation" title="Saturation (Spend vs Sales)" lead="Facebook, Instagram and YouTube: weeks with more ad spend sell more. But sales and ad spend both grew over the years, so this is not proof that the ads did it." why="growth and the Diwali season get their own inputs, and each channel gets a curve that flattens when it is full." note={`The weeks are sorted by the ad spend of each channel and cut into 5 equal groups. ${NOT}`}
      numbers={<Table head={["Channel", ...GROUPS, "Top weeks in Oct–Nov"]} rows={sat.map((r) => [<Swatch key="c" name={r.name} />, ...FIVE.map((k) => cr(r[`group ${k}`])), r["top weeks in Oct–Nov"]])} />}>
      <LineChart label="Average weekly sales by spend group" height={380} x={{ min: 0.75, max: 5.5, ticks: GROUPS.map((t, i) => [i + 1, t, false, ["Lowest", "Low", "Middle", "High", "Highest"][i]]) }} y={{ min: 0, max: 42, ticks: [[0, "0"], [10, "₹10 cr"], [20, "₹20 cr"], [30, "₹30 cr"], [40, "₹40 cr"]] }} spans={[{ from: 4.5, to: 5.5, color: "#dff2f8" }]}
        series={sat.map((r) => ({ name: r.name, color: COLOR[r.name], dots: true, points: FIVE.map((k) => [k, r[`group ${k}`]]) }))} marks={[{ x: 2.5, y: 11, dot: false, text: `most weeks: ₹${num(Math.min(...lows), 0)}–${num(Math.max(...lows), 0)} crore`, wide: true, dy: 0 }]} xName={(k) => GROUPS[k - 1]} fmt={(v) => cr(v)} />
    </Panel>

    <Panel id="split" title="Budget Split" lead={`Shopping fell from ${num(split.Shopping[0], 0)}% to ${num(split.Shopping[3], 0)}% of the budget, and PMax grew from 0 to ${num(split[PMAX][3], 0)}%. Together they stay at about half.`} why="the last 52 weeks are the current plan that the planner has to beat." note={`PMax (Google Performance Max) is a campaign type, shown in grey. It started in April 2022. ${SYN}`}
      numbers={<Table head={["Media input", ...d.budget_split.years]} rows={Object.entries(split).map(([k, v]) => [<Swatch key="c" name={k} />, ...v.map((x) => `${num(x)}%`)])} />}>
      <ShareChart label="Share of ad spend by year" rows={d.budget_split.years} parts={Object.entries(split).map(([name, values]) => ({ name, values, color: COLOR[name], dark: name === "Search" }))} />
    </Panel>

    <Panel id="growth" title="Sales Growth" lead={`The business grows about ${num((Math.sqrt(g[2023].net_sales_cr / g[2021].net_sales_cr) - 1) * 100, 0)}% a year: ${cr(g[2021].net_sales_cr)}, then ${cr(g[2022].net_sales_cr)}, then ${cr(g[2023].net_sales_cr)}.`} why="a trend input, so growth is not counted as an effect of ads."
      numbers={<Table head={["Year", "Weeks", "Sales", "Ad spend", "Ads as a share of sales"]} rows={d.sales_growth.map((r) => [r.year, r.weeks, cr(r.net_sales_cr), cr(r.ad_spend_cr), `${num(r.ad_to_sales_pct)}%`])} />}>
      <LineChart {...weekly} label="Sales of every week in ₹ crore" height={390} x={{ min: 0, max: n - 1, ticks: [...YEARS.map((s, i): Tick => [(s.from + s.to) / 2, String(2021 + i)]), [172, "2024"]] }} spans={YEARS} series={[{ name: "Sales", color: "#257de0", points: W.sales.map((v, i) => [i, v]) }]}
        marks={tops.map((p, k) => ({ x: p.i, y: W.sales[p.i], text: `${k === 2 ? "Before Diwali: " : ""}₹${num(W.sales[p.i], 0)} cr`, at: "end", dx: -8, dy: -4, wide: k < 1 }))} />
    </Panel>

    <Panel id="together" title="Channel Correlation" lead={`${pair.a} and ${pair.b} spend rise together the most (${num(pair.v, 2)}), but no two channels move exactly together.`} why="the channels can be separated, so all of them stay in the model." note={`1 (red) = the two spends rise and fall together, 0 (grey) = no link, −1 (blue) = one rises when the other falls. ${SYN} ${NOT}`}>
      <PairChart label="Correlation of ad spend between channels" {...d.correlation} />
    </Panel>

    <Panel id="festivals" title="Festivals" lead="The week before Diwali lifts sales the most. Most other festivals are near a normal week." why="the Diwali season and the small festivals are inputs of the model." note="Average of 3–4 years (Maha Shivratri: 1 year). The pale band is within 6% of a normal week. Diwali and the small festivals follow the assumed Indian season pattern."
      numbers={<Table head={["Festival", "Compared with a normal week", "Years"]} rows={d.festivals.map((f) => [f.name, `${signed(f.uplift_pct)}%`, f.count])} />}>
      <RowChart label="Sales in festival weeks compared with a normal week" min={phone ? -34 : -24} max={phone ? 54 : 66} band={6} left={[196, 162]} right={[10, 0]} ticks={[[-20, "20% less", true], [0, "normal"], [20, "20% more", true], [40, "40% more"]]} fmt={(v) => `${signed(v)}%`} rows={d.festivals.map((f) => ({ name: f.name, value: f.uplift_pct, color: f.uplift_pct < 0 ? "#e34948" : "#257de0", note: MOVES[f.name] }))} />
    </Panel>

    <Panel id="price" title="Price and Promotions" lead={`Weeks with large discounts sell ${num(big.sales_vs_normal_pct, 0)}% more than a normal week. Without the Diwali season it is only ${signed(big.without_oct_nov_pct)}%.`} why="the discount is an input next to the Diwali weeks, so the two are not mixed up." note="The weeks are cut into 3 equal groups by the discount on the price."
      numbers={<Table head={["Discount", "Weeks", "All weeks", "Without Oct–Nov"]} rows={d.discounts.map((r) => [discount(r), r.weeks, `${signed(r.sales_vs_normal_pct, 1)}%`, `${signed(r.without_oct_nov_pct, 1)}%`])} />}>
      <BarChart label="Sales compared with a normal week by size of the discount" groups={d.discounts.map(discount)} series={[{ name: "All weeks", color: "#257de0", values: d.discounts.map((r) => r.sales_vs_normal_pct) }, { name: "Without October and November", color: "#9dc8f7", values: d.discounts.map((r) => r.without_oct_nov_pct) }]} y={{ min: -1, max: 20, ticks: [[0, phone ? "normal" : "normal week"], [10, "10% more"], [20, "20% more"]] }} fmt={(v) => `${signed(v)}%`} height={350} bottom={62} />
    </Panel>

    <Panel id="test" title="Test Period (Holdout)" lead={`The model is tested on ${d.holdout_weeks} weeks without Diwali (${cr(Math.min(...test), 0)} to ${cr(Math.max(...test), 0)}). A fair test for usual sales, but not for the peak.`} why="a separate test on 5 earlier periods also covers a Diwali season (see Can we trust it?).">
      <LineChart {...weekly} label="Sales in the last 40 weeks with the 12 test weeks marked" height={380} x={{ min: from, max: n - 1, ticks: W.date.map((x, i): Tick => [i, new Date(x).toLocaleDateString("en-GB", { month: "short" }), +x.slice(5, 7) % 2 === 0]).filter(([i]) => i >= from && W.date[i].slice(8) <= "07") }}
        spans={[{ from: cut - 0.5, to: n - 1, color: "#d3f0f7", text: "Test: last 12 weeks", short: "Test" }, { from, to: cut - 0.5, color: "transparent", text: `Learning: the first ${cut} weeks (${cut - from} shown)`, wide: true }]} series={[{ name: "Sales", color: "#257de0", points: W.sales.map((v, i): [number, number] => [i, v]).slice(from) }]}
        marks={[{ x: lastTop.i, y: W.sales[lastTop.i], text: `Before Diwali: ₹${num(W.sales[lastTop.i], 0)} cr`, at: "start", dx: 12, dy: 5 }]} />
    </Panel>
  </>;
}
