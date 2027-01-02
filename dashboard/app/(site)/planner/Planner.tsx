"use client";
// The budget planner: choose a total, and the best split comes from the API.
import { useEffect, useRef, useState } from "react";
import { Hundred, LineChart, RangeChart } from "@/components/charts";
import { Go } from "@/components/Go";
import { Loaded } from "@/components/Loaded";
import { Bottles, Towers } from "@/components/scenes";
import { Choice, Fold, Panel, Roll, Swatch, Table, Wall, withGoogle } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { colorOf, CREATED, GOOGLE, googleOf, MAIN, nameOf, type MediaId } from "@/lib/media";
import { clamp } from "@/lib/motion";
import { chance, cr, list, num, signed, ticksTo } from "@/lib/numbers";
import type { BudgetPoint, CurrentPlan, Plan, PlanLine, PlanWeek } from "@/lib/types";

const FULL = { max: 120, step: 20 };           // a full bottle is ₹120 crore
const load = () => Promise.all([api.currentPlan(), api.plan(), api.budgetCurve()]);
const crore = (v: number) => `${signed(v)} crore`, percent = (v: number) => `${num(v, 0)}%`;

const Change = ({ pct }: { pct: number }) => (Math.abs(pct) < 0.5 ? <>same</> : <span className={pct > 0 ? "up" : "down"}>{signed(pct)}%</span>);

function Split({ plan }: { plan: Plan }) {
  const t = plan.totals, note = plan.notes.find((n) => n.startsWith("Some weeks"));
  return <div style={{ marginTop: 14 }}>
    <Table head={["₹ crore", "Current", "Recom\u00ADmended", "Change", "Sales now", "Sales in the plan"]} rows={[
      ...withGoogle(plan.channels, googleOf(plan.media)).map((m) => [<Swatch key="m" name={nameOf(m.media)} />, num(m.current_spend_cr), <strong key="p">{num(m.plan_spend_cr)}</strong>, <Change key="c" pct={m.change_pct} />, num(m.current_sales_cr), num(m.plan_sales_cr)]),
      ["Total", num(t.budget_cr), <strong key="p">{num(t.budget_cr)}</strong>, "same", num(t.current_sales_cr.mean), num(t.plan_sales_cr.mean)]]} />
    {note && <p className="note">{note.replace("Display + Video (YouTube)", "YouTube").replace("Shopping (", "Shopping ads (").replace("Search (", "Search ads (").replace("PMax (campaign)", "PMax campaign")}</p>}
  </div>;
}

function BudgetLines({ points, plan }: { points: BudgetPoint[]; plan: Plan }) {
  const x = plan.totals.budget_cr, y = plan.totals.plan_sales_cr.mean, top = Math.max(...points.map((p) => p.plan_sales_cr)), left = x < 100;
  return <LineChart label="Sales from ads for each total budget, with the recommended split and with the current split" height={380} right={30}
    x={{ min: points[0].budget_cr, max: points.at(-1)!.budget_cr, ticks: [[60, "₹60 cr"], [90, "₹90 cr"], [120, "₹120 cr"], [150, "₹150 cr"]] }} y={{ min: 0, max: 1.1 * top, ticks: ticksTo(top, (v) => (v ? `₹${num(v, 0)} cr` : "0")) }}
    series={[{ name: "Recommended split", color: MAIN, width: 4, points: points.map((p) => [p.budget_cr, p.plan_sales_cr]) }, { name: "Current split", color: "#5f7f8b", dash: true, points: points.map((p) => [p.budget_cr, p.current_split_sales_cr]) }]}
    marks={[{ x, y, text: `At your budget: ${cr(y, 0)}`, at: left ? "start" : "end", dx: left ? 6 : -8, dy: left ? 28 : -14 }]} xName={(b) => `Budget ${cr(b)}`} fmt={(v) => cr(v, 0)} />;
}

/** The plan in blocks of 4 weeks, as towers and as a table. */
function Weeks({ media, weeks }: { media: PlanLine[]; weeks: PlanWeek[] }) {
  const spent = (r: PlanWeek, id: MediaId) => (id === "google_ads" ? GOOGLE.reduce((x, g) => x + r[g], 0) : r[id]);
  const blocks = Array.from({ length: 13 }, (_, i) => weeks.slice(i * 4, i * 4 + 4)), values = media.map((m) => blocks.map((b) => b.reduce((x, r) => x + spent(r, m.media), 0) / 1e7)), most = Math.max(...values.flat());
  const names = blocks.map((b) => new Date(b[0].week_start_date + "T00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "2-digit" }));
  const download = () => {
    const head = Object.keys(weeks[0]) as (keyof PlanWeek)[], a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + [head, ...weeks.map((r) => head.map((h) => r[h]))].map((r) => r.join(",")).join("\r\n")], { type: "text/csv" }));
    a.download = `aquaveil_weekly_plan_${Math.round(weeks.reduce((s, r) => s + r.total, 0) / 1e7)}_crore.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return <>
    <Towers label="Planned spend of each media input in blocks of 4 weeks" rows={media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media) }))} cols={names} full={names.map((l) => `4 weeks from ${l}`)} values={values} dx={1.5} dz={1.5} up={6.4} fmt={(v) => cr(v, 2)} />
    <p style={{ marginTop: 18 }}><button className="cap" type="button" onClick={download}>Download the weekly plan (CSV)</button></p>
    <Fold label="The numbers"><Table kind="heat" head={["₹ crore, 4 weeks from", ...names]} rows={media.map((m, i) => [<Swatch key="m" name={nameOf(m.media)} />, ...values[i].map((v, k) => <span key={k} style={{ background: `rgb(88 203 228 / ${(0.08 + (v / most) * 0.8).toFixed(2)})`, display: "block", borderRadius: 5, padding: "2px 6px" }}>{num(v, 2)}</span>)])} /></Fold>
  </>;
}

function Desk({ now, first, curve }: { now: CurrentPlan; first: Plan; curve: BudgetPoint[] }) {
  const lo = Math.ceil(now.smallest_budget_cr), hi = Math.floor(now.largest_budget_cr), start = now.budget_cr;
  const [budget, setBudget] = useState(start), [plan, setPlan] = useState(first), [side, setSide] = useState<"current" | "plan">("current"), [busy, setBusy] = useState(false), [error, setError] = useState(""), [weeks, setWeeks] = useState<PlanWeek[] | "bad" | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined), ticket = useRef(0), chosen = useRef(false);

  /** Ask for the best split of a total. Without a total: the budget of the last 52 weeks. */
  const ask = async (total?: number) => {
    const mine = ++ticket.current;
    setBusy(true); setError("");
    try {
      const p = await api.plan(total);
      if (mine !== ticket.current) return;
      setPlan(p);
      if (!chosen.current) { chosen.current = true; setSide("plan"); }
      const w = await api.weekly(total);
      if (mine === ticket.current) setWeeks(w);
    } catch (e) {
      if (mine === ticket.current) setError(e instanceof ApiError ? e.message : "The plan could not be made.");
    } finally { if (mine === ticket.current) setBusy(false); }
  };
  const move = (v: number) => { setBudget(v); clearTimeout(timer.current); timer.current = setTimeout(() => ask(v), 140); };

  useEffect(() => {
    const given = Number(new URLSearchParams(location.search).get("budget")), from = given ? clamp(Math.round(given), lo, hi) : null;       // a total that comes from "Try your own split"
    const mine = ticket.current;
    if (from) setBudget(from);
    else api.weekly().then((w) => mine === ticket.current && setWeeks(w), () => mine === ticket.current && setWeeks("bad"));
    const t = setTimeout(() => { if (chosen.current) return; if (from) ask(from); else { chosen.current = true; setSide("plan"); } }, from ? 300 : 1100);      // first the current split, then the money is poured
    return () => { clearTimeout(t); clearTimeout(timer.current); ticket.current++; };
  }, []);

  const t = plan.totals, g = t.gain_cr, up = plan.channels.filter((m) => m.change_pct > 1).sort((a, b) => b.change_pct - a.change_pct), down = plan.channels.filter((m) => m.change_pct < -1).sort((a, b) => a.change_pct - b.change_pct), names = (l: PlanLine[]) => list(l.map((m) => nameOf(m.media))), google = googleOf(plan.media).map((m) => `${nameOf(m.media)} ${signed(m.change_pct)}%`).join(", ");
  const near = curve.reduce((a, b) => (Math.abs(b.budget_cr - t.budget_cr) < Math.abs(a.budget_cr - t.budget_cr) ? b : a));
  return <>
    <div className="budget on-ink"><label htmlFor="total">Total budget</label><output htmlFor="total" id="total-text"><Roll value={budget} write={(v) => cr(v, 1)} ms={250} /></output>
      <div className="slide"><input id="total" type="range" min={lo} max={hi} step={1} value={Math.round(budget)} aria-valuetext={cr(budget)} style={{ "--at": `${((Math.round(budget) - lo) / (hi - lo)) * 100}%` }} onChange={(e) => move(+e.target.value)} /><div aria-hidden="true"><span>₹{lo} crore</span><span>₹{hi} crore</span></div></div>
      <div className="live"><span>Extra sales</span><Roll as="b" value={g.mean} write={crore} /></div><div className="live"><span>Chance it is better</span><Roll as="b" value={chance(t.chance_plan_is_better)} write={percent} /></div></div>
    <p className="back"><button className="cap plain small" type="button" onClick={() => { clearTimeout(timer.current); setBudget(start); ask(); }}>Use the budget of the last 52 weeks</button></p>

    <Panel id="plan" title="The recommended split" lead={`At ${cr(t.budget_cr)}: more for ${names(up)}, less for ${names(down)}. Inside Google Ads: ${google}.`}
      note="A full bottle is ₹120 crore, and each mark on the glass is ₹20 crore. Current split = the last 52 weeks (22 May 2023 to 19 May 2024) at the same total. Google Ads = Shopping ads, Search ads and the PMax campaign together. No input changes by more than 50%, so the plan stays near the spend that the model has seen. TV, Outdoor and Sampling keep their share. * Data created for this project.">
      <div className="stage"><Bottles items={plan.channels.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media) }))} values={plan.channels.map((m) => (side === "plan" ? m.plan_spend_cr : m.current_spend_cr))} scale={FULL} /></div>
      <div className="stage-foot"><Choice label="Which split the bottles show" options={[["current", "Current split"], ["plan", "Recommended split"]] as const} value={side} onPick={(s) => { chosen.current = true; setSide(s); }} /></div>
      <Split plan={plan} />
    </Panel>

    <Panel id="result" title="What it should bring" note="Most of this gain comes from Shopping ads, whose high return is not proven by a test. If it is lower in the real market, the gain is lower too. Each bubble is one of 100 equally likely results. Sales from ads in 52 weeks. Net sales, not profit.">
      <div className={`answer${busy ? " busy" : ""}`} aria-live="polite"><div><p className="big"><Roll value={g.mean} write={signed} /> <small>crore</small></p>
        {error ? <p><strong>{error}</strong> Move the slider to try again.</p> : <p>more sales than the current split at the same total. With 90% probability between <strong>{signed(g.low_90)}</strong> and <strong>{signed(g.high_90)} crore</strong>. Chance that it is better: <strong>{chance(t.chance_plan_is_better)}%</strong>.</p>}</div><Hundred gains={t.gain_100_cr} /></div>
      <div style={{ marginTop: 26 }}><RangeChart label="Sales from ads: current and recommended split" max={1.05 * t.plan_sales_cr.high_90} row={78} ticks={ticksTo(t.plan_sales_cr.high_90, (v) => (v ? `₹${num(v, 0)} cr` : "0"))} fmt={(v) => cr(v, 0)}
        rows={([["Current split", "#5f7f8b", t.current_sales_cr], ["Recommended", MAIN, t.plan_sales_cr]] as const).map(([name, color, v]) => ({ name, color, mid: v.mean, low: v.low_90, high: v.high_90 }))} /></div>
    </Panel>

    <Panel id="budgets" title="More or less money" lead={`At this budget, the next ₹1 of ads should bring about ₹${num(near.extra_sales_per_extra_rupee, 1)} of sales. It falls as the budget grows.`}
      numbers={<Table head={["Budget", "Current split", "Recommended split", "90% range", "Next ₹1 brings"]} rows={curve.map((p) => [cr(p.budget_cr, 0), cr(p.current_split_sales_cr, 0), cr(p.plan_sales_cr, 0), `${num(p.plan_low_90_cr, 0)} to ${num(p.plan_high_90_cr, 0)}`, `₹${num(p.extra_sales_per_extra_rupee, 2)}`])} />}>
      <BudgetLines points={curve} plan={plan} />
    </Panel>

    <Panel id="weeks" title="When to spend it" lead="Each media input keeps the timing of the last year, so the budget still peaks around Diwali." note={`Ad spend in blocks of 4 weeks. The download has every week in rupees. ${CREATED}`}>
      {weeks === "bad" ? <p>The weekly plan could not be loaded. Move the slider to try again.</p> : weeks ? <Weeks media={plan.channels} weeks={weeks} /> : <p className="wait" role="status">Loading the weeks</p>}
    </Panel>

    <Panel id="sure" title="What to do with it">
      <ul className="plain-list"><li><strong>Change the split in steps.</strong> The gain is likely, not certain.</li><li><strong>Start with the cut in the PMax campaign</strong> and measure it with a lift test, because it is the least certain part.</li><li><strong>Do not use the TV, Outdoor and Sampling numbers</strong> for a real budget: their data was created for this project.</li></ul>
      <p style={{ marginTop: 18 }} className="caps"><Go className="cap plain" href="/try">Try your own split</Go><Go className="cap plain" href="/proof">See how the plan was tested</Go></p>
    </Panel>
  </>;
}

export default function Planner() {
  return <>
    <Wall title="What should we spend next year?" lead="Choose the total. The money pours into the split that is expected to sell the most." ground="water" />
    <Loaded load={load}>{([now, first, curve]) => <Desk now={now} first={first} curve={curve} />}</Loaded>
  </>;
}
