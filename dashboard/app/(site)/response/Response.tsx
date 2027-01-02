"use client";
import { useEffect, useState } from "react";
import { CarryDrops } from "@/components/CarryDrops";
import { LineChart } from "@/components/charts";
import { Loaded, Trouble } from "@/components/Loaded";
import { Bottles } from "@/components/scenes";
import { Choice, Panel, Swatch, Table, useSeen, Wall } from "@/components/ui";
import { api } from "@/lib/api";
import { colorOf, CREATED, nameOf, type MediaId } from "@/lib/media";
import { num, type Tick } from "@/lib/numbers";
import type { Behaviour, ResponseCurve } from "@/lib/types";

const PERCENT = { max: 100, step: 20, write: (v: number) => `${num(v, 0)}%` };

/** The bottles fill up when they are first seen. */
function Fullness({ media }: { media: Behaviour[] }) {
  const [ref, seen] = useSeen<HTMLDivElement>(0.5);
  return <div className="stage" ref={ref}><Bottles items={media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media) }))} values={media.map((m) => (seen ? m.full_pct : 0))} scale={PERCENT} /></div>;
}

/** The sales at any spend, and what the next rupee brings there. */
function read(r: ResponseCurve, spend: number) {
  const c = r.curve, k = Math.min(c.length - 1, Math.max(1, c.findIndex((p) => p.weekly_spend >= spend))), a = c[k - 1], b = c[k], next = (b.weekly_sales - a.weekly_sales) / (b.weekly_spend - a.weekly_spend);
  return { sales: a.weekly_sales + (spend - a.weekly_spend) * next, next };
}
/** A distance between ticks that gives at most five of them. */
const nice = (most: number) => { const p = 10 ** Math.floor(Math.log10(most)); return [1, 2, 2.5, 5, 10].map((q) => q * p).find((q) => most / q <= 5) ?? p * 10; };
const lakh = (v: number) => (v === 0 ? "0" : `₹${num(v, v < 10 && v % 1 ? 1 : 0)} L`);
const ticks = (step: number, most: number): Tick[] => Array.from({ length: Math.floor(most / step) + 1 }, (_, i) => [i * step, lakh(i * step)]);

function Curves({ media }: { media: Behaviour[] }) {
  const [id, setId] = useState<MediaId>(media[0].media), [r, setCurve] = useState<ResponseCurve | null>(null), [spend, setSpend] = useState(0), [error, setError] = useState<Error | null>(null), [tries, setTries] = useState(0);
  useEffect(() => {
    let on = true;
    setError(null);
    api.responseCurve(id).then((x) => { if (on) { setCurve(x); setSpend(x.current_weekly_spend); } }, (e) => on && setError(e));
    return () => { on = false; };
  }, [id, tries]);
  const choice = <Choice label="Channel" options={media.map((m) => [m.media, nameOf(m.media)] as const)} value={id} onPick={setId} small />;
  if (error) return <>{choice}<Trouble error={error} again={() => setTries(tries + 1)} /></>;
  if (!r) return <>{choice}<p className="wait" role="status">Loading the curve</p></>;
  const c = r.curve, now = r.current_weekly_spend, last = c.at(-1)!.weekly_spend, end = c.findLast((p) => p.seen_in_training)?.weekly_spend ?? 0, { sales, next } = read(r, spend), color = colorOf(r.media), moved = Math.abs(spend - now) > last * 0.004, right = spend > last * 0.7, top = Math.max(...c.map((p) => p.high_90));
  return <>
    <div style={{ marginBottom: 18 }}>{choice}</div>
    <LineChart label={`Weekly sales for each weekly spend, ${nameOf(r.media)}`} height={380}
      x={{ min: 0, max: last, ticks: ticks(nice(last), last * 0.98).map(([v, t], i) => [v, t, i % 2 === 1]) }} y={{ min: 0, max: top * 1.04, ticks: ticks(nice(top), top * 1.04) }}
      spans={end < last ? [{ from: end, to: last, color: "#eff8fa", text: "never seen", wide: true }] : []}
      areas={[{ name: "90% range", color: `${color}2e`, points: c.map((p) => [p.weekly_spend, p.low_90, p.high_90]) }]}
      series={[{ name: "Sales added in a week", color, width: 4, points: c.map((p) => [p.weekly_spend, p.weekly_sales]) }]}
      marks={[...(moved ? [{ x: now, y: read(r, now).sales, text: "now", color: "#8aa6b0", at: "start" as const, dx: 9, dy: 20 }] : []), { x: spend, y: sales, text: moved ? "your spend" : "average week now", at: right ? "end" : "start", dx: right ? -10 : 12, dy: right ? -14 : 20 }]}
      xName={(v) => `Weekly spend ₹${num(v, 1)} lakh`} fmt={(v) => `₹${num(v, 1)} lakh`} />
    <div className="spend on-ink"><label htmlFor="spend">Weekly spend</label>
      <input id="spend" type="range" min={0} max={1000} value={Math.round((spend / last) * 1000)} aria-valuetext={`₹${num(spend, 1)} lakh`} style={{ "--at": `${(spend / last) * 100}%` }} onChange={(e) => setSpend((+e.target.value / 1000) * last)} />
      <p aria-live="polite">₹{num(spend, 1)} lakh a week brings about ₹{num(sales, 1)} lakh. The next ₹1 brings <strong>₹{num(next, 2)}</strong>.</p></div>
  </>;
}

export default function Response() {
  return <>
    <Wall title="How long do ads work, and when is it enough?" lead="Carry-over is the effect that comes late. Saturation is the point where more money adds little." ground="petal" />
    <Loaded load={api.behaviour}>{(media) => {
      const real = media.filter((m) => !m.synthetic), full = real.toSorted((a, b) => b.full_pct - a.full_pct), late = real.toSorted((a, b) => b.after_first_week_pct - a.after_first_week_pct);
      return <>
        <Panel id="carry" title="Carry-over (Adstock)" lead="One ad runs for one week. How much of its effect comes in that week, and how much later?" note={`The data says little about this, so the result stays close to our starting assumption for each channel. Google Ads = Shopping ads, Search ads and the PMax campaign together. ${CREATED}`}
          numbers={<Table head={["Channel", "Effect after the first week", "90% range"]} rows={[...late, ...media.filter((m) => m.synthetic)].map((m) => [<Swatch key="m" name={nameOf(m.media)} />, `${num(m.after_first_week_pct, 0)}%`, `${num(m.after_first_week_pct_low_90, 0)} to ${num(m.after_first_week_pct_high_90, 0)}%`])} />}>
          <CarryDrops media={media} />
        </Panel>
        <Panel id="saturation" title="Saturation: how full is each channel?" lead={`A full bottle means that more money adds nothing. ${nameOf(full[0].media)} is the fullest at ${num(full[0].full_pct, 0)}%, so more money brings little there. ${nameOf(full.at(-1)!.media)} has the most room. The planner looks at the room and the return together.`}
          note={`Effect in an average week of the last 52 weeks, as a share of the largest effect that the input can reach. The marks are 20% steps. The ranges are wide. ${CREATED}`}
          numbers={<Table head={["Channel", "How full", "90% range"]} rows={media.map((m) => [<Swatch key="m" name={nameOf(m.media)} />, `${num(m.full_pct, 0)}%`, `${num(m.full_pct_low_90, 0)} to ${num(m.full_pct_high_90, 0)}%`])} />}>
          <Fullness media={media} />
        </Panel>
        <Panel id="curves" title="Response curves" lead="Move the weekly spend of one channel and see what the next rupee brings." note="For Google Ads, the three ad types keep their share. Average week with steady spend, 1 crore = 100 lakh. In the pale zone the model never saw such a high spend, so the curve is a guess there.">
          <Curves media={media} />
        </Panel>
      </>;
    }}</Loaded>
  </>;
}
