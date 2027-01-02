"use client";
// Try your own split: type an amount for each channel and see what the model expects.
// The money of Google Ads is divided inside as in the current split, or as in the recommended split when that one is filled in.
// It only judges the typed split. The one plan is still the planner's, shown next to it for the same total.
import { useEffect, useMemo, useRef, useState } from "react";
import { RangeChart } from "@/components/charts";
import { Go } from "@/components/Go";
import { Loaded } from "@/components/Loaded";
import { Bottles } from "@/components/scenes";
import { Panel, Roll, Swatch, Table, Wall } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { colorOf, GOOGLE, googleOf, MAIN, nameOf, SECOND } from "@/lib/media";
import { clamp } from "@/lib/motion";
import { chance, cr, list, num, signed, ticksTo } from "@/lib/numbers";
import type { CurrentPlan, Plan } from "@/lib/types";

const TOP = 3;                                       // the API accepts up to 3 times the current spend of an input
const FULL = { max: 120, step: 20 };
const one = (v: number) => Math.round(v * 10) / 10, sumOf = (v: number[]) => one(v.reduce((a, b) => a + b, 0));
const load = () => Promise.all([api.currentPlan(), api.plan()]);
/** One line of the table: my amount, the recommended one, and the move between them. */
const line = (name: string, mine: number, best: number) => { const move = one(best - mine); return [<Swatch key="m" name={name} />, num(mine), <strong key="p">{num(best)}</strong>, Math.abs(move) < 0.05 ? "same" : <span key="v" className={move > 0 ? "up" : "down"}>{signed(move, 1)}</span>]; };

function Desk({ now, first }: { now: CurrentPlan; first: Plan }) {
  const parts = useMemo(() => googleOf(first.media), [first]);
  /** The share of each ad type in the money of Google Ads. */
  const mixes = useMemo(() => { const of = (v: number[]) => { const s = v.reduce((a, b) => a + b, 0); return v.map((x) => x / s); }; return { now: of(parts.map((m) => m.current_spend_cr)), best: of(parts.map((m) => m.plan_spend_cr)) }; }, [parts]);
  const [mix, setMix] = useState<"now" | "best">("now");
  const media = useMemo(() => first.channels.map((m) => ({ id: m.media, name: nameOf(m.media), color: colorOf(m.media), now: one(m.current_spend_cr), best: one(m.plan_spend_cr),
    max: Math.floor((m.media === "google_ads" ? Math.min(...parts.map((p, i) => (p.current_spend_cr * TOP) / mixes[mix][i])) : m.current_spend_cr * TOP) * 10) / 10 })), [first, parts, mixes, mix]);
  const lo = now.smallest_budget_cr, hi = now.largest_budget_cr;
  const [values, setValues] = useState(() => media.map((m) => m.now)), [typed, setTyped] = useState<{ i: number; text: string } | null>(null);
  const [asked, setAsked] = useState(values), [answer, setAnswer] = useState<{ own: Plan; best: Plan; values: number[] } | null>(null), [error, setError] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined), total = sumOf(values);

  const change = (i: number, v: number) => { const next = values.with(i, one(clamp(Number.isFinite(v) ? v : 0, 0, media[i].max))); setValues(next); clearTimeout(timer.current); timer.current = setTimeout(() => setAsked(next), 160); };
  const fill = (key: "now" | "best") => { const next = media.map((m) => m[key]); clearTimeout(timer.current); setMix(key); setTyped(null); setValues(next); setAsked(next); };
  useEffect(() => () => clearTimeout(timer.current), []);

  const sum = sumOf(asked), outside = sum < lo ? `Add ${cr(lo - sum, 1)}: the model knows totals from ${cr(lo, 1)}.` : sum > hi ? `Take away ${cr(sum - hi, 1)}: the model knows totals up to ${cr(hi, 1)}.` : "";
  useEffect(() => {
    if (outside) return;
    let on = true;
    setError("");
    const spend = media.flatMap((m, i) => (m.id === "google_ads" ? GOOGLE.map((g, k) => [g, asked[i] * mixes[mix][k]] as const) : [[m.id, asked[i]] as const]));
    Promise.all([api.simulate(Object.fromEntries(spend)), api.plan(sumOf(asked))])
      .then(([own, best]) => on && setAnswer({ own, best, values: asked }), (e) => on && setError(e instanceof ApiError ? e.message : "The result could not be calculated."));
    return () => { on = false; };
  }, [asked, outside, media, mix, mixes]);

  const stop = outside || error, busy = !!stop, t = answer?.own.totals, b = answer?.best.totals, g = t?.gain_cr, same = !!g && Math.abs(g.mean) < 0.5;
  const say = stop || (!g ? "" : same ? "About the same as the current split." : g.mean > 0 ? "Better than the current split, best estimate." : "Below the current split, best estimate.");
  const far = answer?.own.channels.filter((m) => Math.abs(m.change_pct) > 50.5 && !m.synthetic).map((m) => nameOf(m.media)) ?? [], judged = answer ? sumOf(answer.values) : 0, more = t && b ? b.plan_sales_cr.mean - t.plan_sales_cr.mean : 0;
  return <>
    <div className={`budget mine on-ink${stop ? " bad" : ""}`}><span className="lab">Your total</span><output><Roll value={total} write={(v) => cr(v, 1)} ms={250} /></output><p aria-live="polite">{say}</p>
      <div className="live"><span>Sales from ads</span><Roll as="b" value={stop || !t ? null : t.plan_sales_cr.mean} write={(v) => cr(v, 0)} /></div><div className="live"><span>Against current split</span><Roll as="b" value={stop || !g ? null : g.mean} write={(v) => `${signed(v)} crore`} /></div></div>

    <Panel id="amounts" title="Your amounts" lead="Spend for 52 weeks, in ₹ crore. Move a slider or type a number." note={`Each channel can go up to 3 times its spend of the last 52 weeks, and the total from ${cr(lo, 1)} to ${cr(hi, 1)}. A full bottle is ₹120 crore.`}>
      <div className="caps" style={{ marginBottom: 16 }}><button className="cap plain" type="button" onClick={() => fill("now")}>Fill in the last 52 weeks</button><button className="cap plain" type="button" onClick={() => fill("best")}>Fill in the recommended split</button></div>
      <div className="own"><div className="rows">{media.map((m, i) => <div className="own-row" key={m.id}><label htmlFor={`a${i}`}><Swatch name={m.name} /></label>
        <input type="range" min={0} max={m.max} step={0.1} value={values[i]} aria-label={`${m.name}, slider`} aria-valuetext={cr(values[i], 1)} style={{ "--at": `${(values[i] / m.max) * 100}%` }} onChange={(e) => change(i, +e.target.value)} />
        <input type="number" id={`a${i}`} min={0} max={m.max} step={0.1} inputMode="decimal" value={typed?.i === i ? typed.text : values[i].toFixed(1)} onFocus={(e) => e.target.select()} onBlur={() => setTyped(null)} onChange={(e) => { setTyped({ i, text: e.target.value }); change(i, parseFloat(e.target.value)); }} /></div>)}</div>
        <div className="stage"><Bottles items={media.map((m) => ({ name: m.name, color: m.color }))} values={asked} scale={FULL} /></div></div>
    </Panel>

      <Panel id="result" busy={busy} title="What your split should bring" note="The dot is the best estimate and the bar is the 90% range. Sales from ads in 52 weeks. Net sales, not profit."
        lead={t && g && <>Your {cr(judged, 1)} should bring about <strong>{cr(t.plan_sales_cr.mean, 0)}</strong> of sales. {same ? "That is about the same as the current split at this total." : <>That is <strong>{cr(Math.abs(g.mean), 0)} {g.mean > 0 ? "more" : "less"}</strong> than the current split at this total (90%: {signed(g.low_90)} to {signed(g.high_90)}). Chance that yours is better: {chance(t.chance_plan_is_better)}%.</>}</>}>
        {t && b ? <RangeChart label="Sales from ads: current split, your split and recommended split" max={1.05 * b.plan_sales_cr.high_90} row={74} ticks={ticksTo(b.plan_sales_cr.high_90, (v) => (v ? `₹${num(v, 0)} cr` : "0"))} fmt={(v) => cr(v, 0)}
          rows={([["Current split", "#5f7f8b", t.current_sales_cr], ["Your split", SECOND, t.plan_sales_cr], ["Recommended", MAIN, b.plan_sales_cr]] as const).map(([name, color, v]) => ({ name, color, mid: v.mean, low: v.low_90, high: v.high_90 }))} /> : <p className="wait" role="status">Calculating</p>}
        {far.length > 0 && <p className="note"><strong>Be careful:</strong> {list(far)} change{far.length > 1 ? "" : "s"} by more than 50% from the current split. The model has seen little of such spend, so the result is less sure.</p>}
      </Panel>
      <Panel id="compare" busy={busy} title="Your split and the recommended split" note="The recommended split comes from the same planner as on the Plan next year page. It changes no input by more than 50% from the current split."
        lead={!answer ? null : more > 0.5 ? <>For the same {cr(judged, 1)}, the recommended split should sell about <strong>{cr(more, 0)} more</strong> than yours.</> : more < -0.5 ? `The estimate for your split is ${cr(-more, 0)} higher, but it goes outside the 50% limit of the planner, so it is less sure.` : "Your split and the recommended split should sell about the same."}>
        {answer && b && <Table head={["₹ crore", "Yours", "Recom\u00ADmended", "Move"]} rows={[...media.map((x, i) => line(x.name, answer.values[i], one(answer.best.channels.find((b) => b.media === x.id)!.plan_spend_cr))), ["Total", num(judged), <strong key="p">{num(b.budget_cr)}</strong>, "same"]]} />}
        <p style={{ marginTop: 18 }}><Go className="cap" href={`/planner?budget=${clamp(Math.round(total), Math.ceil(lo), Math.floor(hi))}`}>Open this total in the planner</Go></p>
      </Panel>
  </>;
}

export default function OwnSplit() {
  return <>
    <Wall title="Try your own split" lead="Type what you spend on each channel. See what it should sell, and the best split of the same total." ground="lavender" />
    <Loaded load={load}>{([now, first]) => <Desk now={now} first={first} />}</Loaded>
  </>;
}
