"use client";
// The case study as one story: the bottles stay on the screen while the text moves, and their meaning changes with it.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Hundred } from "@/components/charts";
import { Brand } from "@/components/Brand";
import { Go } from "@/components/Go";
import { Trouble } from "@/components/Loaded";
import { Bottles, type Scale } from "@/components/scenes";
import { useNarrow } from "@/components/ui";
import { api, useLoad } from "@/lib/api";
import { adShare, adShareHigh, adShareLow, claimed, insights as d, lift, rhat } from "@/lib/insights";
import { colorOf, nameOf, type MediaId } from "@/lib/media";
import { swing } from "@/lib/motion";
import { cr, list, num, signed } from "@/lib/numbers";
import { page, PAGES } from "@/lib/pages";
import type { Channel, Model, Plan } from "@/lib/types";

const load = () => Promise.all([api.plan(), api.model(), api.channels()]);
const claimOf = Object.fromEntries(d.agency_claims.map((c) => [c.name, c.claimed_share_of_sales_pct])), allSales = d.week_parts.model.reduce((a, b) => a + b, 0);
const PERCENT: Scale = { max: 25, step: 5, write: (v) => `${num(v, 1)}%` }, RETURN: Scale = { max: 10, step: 2, write: (v) => `₹${num(v, 1)}` };

function First() {
  return <><h1>Pour the ad budget where it sells more</h1>
    <p className="lead">Aquaveil sells detergents, dishwash and cleaners across India. Every year it copies last year&apos;s ad split. This project finds a better one.</p>
    <div className="caps"><Go className="cap big" href="/planner">Plan next year</Go><Go className="cap big plain" href="/summary">See the answers</Go></div></>;
}

type Beat = { ground: string; caption: string; text: ReactNode; values: (number | null)[]; scale: Scale };

/** The story. A beat is a piece of text with its own values in the bottles. */
function Story({ plan, channels }: { plan: Plan; channels: Channel[] }) {
  const phone = useNarrow(900), story = useRef<HTMLElement>(null), beats = useRef<(HTMLElement | null)[]>([]), [here, setHere] = useState(0), [poured, setPoured] = useState(false);
  const media = plan.media.filter((m) => !phone || !m.synthetic), roi = (id: MediaId) => channels.find((c) => c.media === id)!.roi, of = (key: "sales_cr" | "roi") => media.map((m) => channels.find((c) => c.media === m.media)![key]);
  const t = plan.totals, now = media.map((m) => m.current_spend_cr), best = media.map((m) => m.plan_spend_cr), unit = phone ? ", ₹ crore" : "";
  const money: Scale = { max: 50, step: 10, ...(phone && { write: (v: number) => `₹${num(v, v < 9.95 ? 1 : 0)}` }) };
  const names = (sign: number) => list(plan.media.filter((m) => !m.synthetic && Math.sign(m.plan_spend_cr - m.current_spend_cr) === sign).toSorted((a, b) => b.plan_spend_cr - a.plan_spend_cr).map((m) => nameOf(m.media)));
  const BEATS: Beat[] = [
    { ground: "water", caption: `Ad spend of the last 52 weeks${unit}`, text: <First />, values: now, scale: money },
    { ground: "petal", caption: "Share of all sales that each channel claims", values: media.map((m) => (m.media === "google_pmax" ? null : claimOf[nameOf(m.media)])), scale: PERCENT,
      text: <><h2>Every channel counts for itself</h2><p>Each channel compares its busy weeks with its quiet weeks and takes all the difference, even when the whole business was growing. Together they claim <strong>{num(claimed, 0)}%</strong> of all sales. PMax is a campaign type, not a channel, so it is not counted here.</p></> },
    { ground: "mint", caption: "Share of all sales that ads added (model estimate)", values: of("sales_cr").map((v) => (v / allSales) * 100), scale: PERCENT,
      text: <><h2>Measured together, the credit moves</h2><p>The model looks at all channels at once, next to price, promotions, shops, season, festivals and competitors. Ads added about <strong>{num(adShare, 0)}%</strong> of the sales (90%: {num(adShareLow, 0)}–{num(adShareHigh, 0)}%).</p><Go className="cap" href="/contribution">See what each channel adds</Go></> },
    { ground: "lavender", caption: "Sales for each ₹1 of ads", values: of("roi"), scale: RETURN,
      text: <><h2>Not every rupee works the same</h2><p>₹1 on {nameOf("google_shopping")} brings about ₹{num(roi("google_shopping"), 1)} of sales, and ₹1 on {nameOf("meta_instagram")} about ₹{num(roi("meta_instagram"), 1)}. These are best estimates with wide ranges, and the planner uses the full range.</p><Go className="cap" href="/returns">See the return of each channel</Go></> },
    { ground: "water", caption: `Recommended split for next year${unit}`, values: poured ? best : now, scale: money,
      text: <><h2>So pour it again</h2><p>The same {cr(t.budget_cr)}, split better, should sell about <strong>{cr(t.gain_cr.mean, 0)}</strong> more. {names(1)} get more. {names(-1)} get less.</p><Go className="cap" href="/planner">Plan next year</Go></> },
  ];
  useEffect(() => {
    const scroll = () => {
      const line = innerHeight * (innerWidth < 900 ? 0.78 : 0.55); let i = 0;
      beats.current.forEach((b, k) => { if (b && b.getBoundingClientRect().top < line) i = k; });
      const r = story.current!.getBoundingClientRect(); story.current!.style.setProperty("--done", Math.min(1, Math.max(0, -r.top / (r.height - innerHeight))).toFixed(3));
      setHere(i);
    };
    addEventListener("scroll", scroll, { passive: true }); scroll();
    return () => removeEventListener("scroll", scroll);
  }, []);
  const last = here === BEATS.length - 1;
  useEffect(() => {          // the last beat starts with the current split, and then the money is poured
    if (!last) return;
    const timer = setTimeout(() => setPoured(true), 1100);
    return () => { clearTimeout(timer); setPoured(false); };
  }, [last]);
  const beat = BEATS[here];
  return <section className="story" ref={story} style={{ "--ground": `var(--${beat.ground})` }}>
    <div className="pipe" aria-hidden="true"><i />{BEATS.map((_, k) => <b key={k} className={k <= here ? "on" : undefined} />)}</div>
    <div className="beats">{BEATS.map((b, k) => <article key={k} ref={(el) => { beats.current[k] = el; }} className={`beat${k ? "" : " first"}${k === here ? " now" : ""}`}>{b.text}</article>)}</div>
    <div className="pin"><Bottles className="hero-stage" items={media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic }))} values={beat.values} scale={beat.scale} rows={phone ? 1 : 2} />
      <p className="caption">{beat.caption}{!phone && <span className="tag stripes">Striped = synthetic data</span>}</p></div>
  </section>;
}

function Pegged({ name, value, ground, children }: { name: string; value: string; ground: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => swing(ref.current!), []);
  return <div className="pegged" ref={ref} style={{ "--ground2": ground }}><span>{name}</span><b>{value}</b><p>{children}</p></div>;
}

function Rest({ plan, model }: { plan: Plan; model: Model }) {
  const t = plan.totals, g = t.gain_cr, better = t.gain_100_cr.filter((x) => x > 0).length, range = `${signed(g.low_90)} to ${signed(g.high_90)}`;
  return <>
    <section className="band" style={{ "--ground": "#fff" }}><div className="hundred-head"><h2>In {better} of 100 possible results, it sells more</h2><p>The model does not give one number. It gives thousands of possible answers that fit the data. Here are 100 of them for the recommended split, compared with the current split at the same budget. The middle is about {signed(g.mean)} crore, and it can go from {range} crore.</p></div><Hundred gains={t.gain_100_cr} /></section>
    <section className="band" style={{ "--ground": "var(--pale)" }}><h2>Can a marketing head trust it?</h2><p className="under">The four goals of the case study, hung out to dry. All four are met.</p>
      <div className="lines">
        <Pegged name="Forecast error, last 12 weeks" value={`${num(model.test_mape_pct)}%`} ground="var(--mint)">Goal: 10% or less, on weeks the model had never seen.</Pegged>
        <Pegged name="Convergence (R-hat)" value={rhat} ground="#fff">Goal: 1.01 or less. All chains of the model reached the same answer.</Pegged>
        <Pegged name="Meta sales for ₹1" value={`₹${num(lift.model.mid, 2)}`} ground="var(--petal)">Goal: agree with the lift test, which measured ₹{num(lift.test.mid, 2)}.</Pegged>
        <Pegged name="Plan against today" value={`${signed(g.mean)} crore`} ground="var(--lavender)">Goal: show the extra sales at the same budget, with a range: {range}.</Pegged>
      </div><p style={{ marginTop: 44 }}><Go className="cap" href="/proof">See every test</Go></p></section>
    <section className="band" style={{ "--ground": "#fff" }}><h2>How the parts connect</h2><ol className="flow">
      <li><h3>Data</h3><p>12 tables, one row for each of {d.facts.weeks} weeks. {d.quality.checks} checks, {d.quality.failed} failed.</p></li><li><h3>Features</h3><p>19 inputs besides ads: trend, season, festivals, price, shops and competitors.</p></li>
      <li><h3>Model</h3><p>A Bayesian media mix model in PyMC-Marketing with 9 media inputs.</p></li><li><h3>API</h3><p>FastAPI gives the results and makes a plan in under a second.</p></li><li><h3>Dashboard</h3><p>This Next.js site asks the API and draws the answers.</p></li></ol><p style={{ marginTop: 36 }}><Go className="cap" href="/architecture">See the architecture</Go></p></section>
    <footer className="foot on-ink"><div><p>Aquaveil is a fictional brand. The sales and online ad data come from the public Conjura MMM dataset (CC BY 4.0), with the season adjusted to India. TV, Outdoor and Sampling are synthetic.</p><Go className="cap" href="/summary">Open dashboard</Go></div></footer>
  </>;
}

export default function Home() {
  const { data, error, again } = useLoad(load);
  useEffect(() => {          // links to the old site: /#planner is now /planner
    const old = location.hash.slice(1);
    if (PAGES.some((p) => p.id === old)) location.replace(`/${old}/`);
  }, []);
  return <>
    <header className="top"><Brand /><nav aria-label="Pages">{["contribution", "planner", "proof", "project"].map((id) => <Go key={id} href={`/${id}`}>{page(id).title}</Go>)}</nav><Go className="cap small" href="/summary">Open dashboard</Go></header>
    <main id="main" tabIndex={-1} style={{ padding: 0, maxWidth: "none" }}>
      {data ? <><Story plan={data[0]} channels={data[2]} /><Rest plan={data[0]} model={data[1]} /></>
        : <section className="story" style={{ "--ground": "var(--water)" }}><div className="beats"><article className="beat first now"><First /></article></div><div className="pin"><div className="hero-stage">{error && <Trouble error={error} again={again} />}</div><p className="caption" /></div></section>}
    </main>
  </>;
}
