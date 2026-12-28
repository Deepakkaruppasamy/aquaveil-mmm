"use client";
// The architecture as water pipes: press "Follow the data" to fill them step by step, or a box to read about it.
// The same file (data/architecture.json) makes the diagram in docs/architecture.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Go } from "@/components/Go";
import { Panel, Wall } from "@/components/ui";
import plan from "@/data/architecture.json";
import { still, whenSeen } from "@/lib/motion";
import { REPO } from "@/lib/pages";

type Part = { id: string; name: string; short: string; group: keyof typeof GROUND; at: (number | string)[]; phone: (number | string)[]; does: string; facts: string[]; links: [string, string][] };
type XY = [number, number];
const GROUND = { data: ["var(--mint)", "#6fbf9e"], synthetic: ["#fff", "#9cc6d2"], model: ["var(--lavender)", "#9a8edb"], service: ["var(--water)", "#2b98b1"], user: ["var(--petal)", "#dc90a6"], next: ["#fff", "#fff"] };
const parts = plan.parts as unknown as Part[], pipes = plan.pipes.map(([from, to, way]) => ({ id: `${from}-${to}`, from, to, up: way === "up" }));
const EVERY = pipes.map((p) => p.id);
// the order of the tour: a box is reached when the pipes before it are full
const ORDER = ["real", "synthetic", "dataset", "eda", "features", "lift", "model", "files", "planner", "api", "dashboard", "head"];

/** A line with round corners. */
const elbow = (pts: XY[]) => pts.reduce((d, [x, y], i) => {
  if (!i) return `M${x} ${y}`;
  if (i === pts.length - 1) return `${d}L${x} ${y}`;
  const cut = ([ax, ay]: XY) => { const n = Math.hypot(ax - x, ay - y) || 1, k = Math.min(14, n / 2); return [x + ((ax - x) / n) * k, y + ((ay - y) / n) * k]; }, p = cut(pts[i - 1]), q = cut(pts[i + 1]);
  return `${d}L${p[0]} ${p[1]}Q${x} ${y} ${q[0]} ${q[1]}`;
}, "");
/** The arrow at the end: the direction of the water. */
const head = ([x0, y0]: XY, [x, y]: XY) => { const n = Math.hypot(x - x0, y - y0), ux = (x - x0) / n, uy = (y - y0) / n, p = (b: number, s: number) => `${(x - ux * b - uy * s).toFixed(1)} ${(y - uy * b + ux * s).toFixed(1)}`; return `M${p(1, 0)}L${p(17, 11)}L${p(17, -11)}Z`; };

/** The way of every pipe, measured from the boxes on the screen. */
function route(plant: HTMLElement) {
  const r0 = plant.getBoundingClientRect(), wide = innerWidth > 1100;
  const at = (id: string) => { const e = plant.querySelector(`[data-id="${id}"]`)!.parentElement!.getBoundingClientRect(); return { l: e.left - r0.left, r: e.right - r0.left, t: e.top - r0.top, b: e.bottom - r0.top, x: (e.left + e.right) / 2 - r0.left, y: (e.top + e.bottom) / 2 - r0.top }; };
  return pipes.map(({ from, to, up }) => {
    const p = at(from), q = at(to); let pts: XY[];
    if (Math.abs(p.y - q.y) < 12) pts = p.x < q.x ? [[p.r, p.y], [q.l, q.y]] : [[p.l, p.y], [q.r, q.y]];
    else if (Math.abs(p.x - q.x) < 12) pts = p.y < q.y ? [[p.x, p.b + 6], [q.x, q.t]] : [[p.x, p.t], [q.x, q.b + 6]];
    else if (wide && up) { const x = q.l + 26, m = x - (q.l - p.r) - 4; pts = [[p.r, p.y], [m, p.y], [m, q.b + 23], [x, q.b + 23], [x, q.b + 6]]; }
    else { const m = (p.b + 6 + q.t) / 2; pts = [[p.x, p.b + 6], [p.x, m], [q.x, m], [q.x, q.t]]; }
    return { d: elbow(pts), head: head(pts.at(-2)!, pts.at(-1)!) };
  });
}

export default function Architecture() {
  const plant = useRef<HTMLDivElement>(null), about = useRef<HTMLDivElement>(null), tour = useRef(0);
  const [ways, setWays] = useState<{ d: string; head: string }[]>([]), [full, setFull] = useState<string[]>([]), [open, setOpen] = useState("real"), part = parts.find((p) => p.id === open)!;

  const follow = useCallback(async () => {
    const mine = ++tour.current, wait = (ms: number) => new Promise((r) => setTimeout(r, still() ? 0 : ms));
    setFull([]); await wait(30);
    for (const id of ORDER) {
      if (mine !== tour.current) return;
      setFull((l) => [...l, ...pipes.filter((p) => p.to === id).map((p) => p.id)]);
      await wait(id === "real" || id === "synthetic" ? 250 : 520);
      if (mine !== tour.current) return;
      setOpen(id);
      await wait(620);
    }
  }, []);
  useLayoutEffect(() => {
    const ro = new ResizeObserver(() => setWays(route(plant.current!)));
    ro.observe(plant.current!);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    if (still()) { setFull(EVERY); return; }
    const off = whenSeen(plant.current!, () => { if (!tour.current) follow(); }, 0.3);
    return () => { off(); tour.current = 0; };
  }, [follow]);
  const pick = (id: string) => { tour.current++; setFull(EVERY); setOpen(id); requestAnimationFrame(() => about.current?.scrollIntoView({ block: "nearest" })); };

  return <>
    <Wall title="Architecture" lead="How the data becomes a spend plan, and which part does what." ground="lavender" />
    <Panel id="map" title="From the data to the plan" lead="Press a box to read about it, or follow the data from the start." note={<>Striped = synthetic data. Dashed = not finished yet. The same diagram as a picture: <a href={`${REPO}docs/architecture/architecture_diagram.png`}>architecture_diagram.png</a>.</>}>
      <div className="caps" style={{ marginBottom: 24 }}><button className="cap" type="button" onClick={follow}>Follow the data</button></div>
      <div className="plant" ref={plant}>
        <svg className="pipes" aria-hidden="true">{ways.map((w, i) => <g key={EVERY[i]}><path className="tube" d={w.d} /><path className={`water${full.includes(EVERY[i]) ? " full" : ""}`} pathLength={1} d={w.d} /><path className="head" d={w.head} /></g>)}</svg>
        <ol>{parts.map((p) => <li key={p.id} style={{ "--c": p.at[0], "--r": p.at[1], "--pc": p.phone[0], "--pr": p.phone[1] }}><button type="button" data-id={p.id} className={`part${p.group === "synthetic" ? " syn" : p.group === "next" ? " next" : ""}`} aria-pressed={p.id === open} style={{ "--ground": GROUND[p.group][0], "--edge": GROUND[p.group][1] }} onClick={() => pick(p.id)}><b>{p.name}</b><span>{p.short}</span></button></li>)}</ol>
      </div>
      <div className="about" ref={about} aria-live="polite"><h3>{part.name}</h3><p>{part.does}</p><div><ul>{part.facts.map((f) => <li key={f}>{f}</li>)}</ul>
        {part.links.length > 0 && <p style={{ marginTop: 8 }}>{part.links.map(([name, to], i) => <span key={to}>{i > 0 && ", "}{to.startsWith("/") ? <Go href={to}>{name}</Go> : <a href={REPO + to}>{name}</a>}</span>)}</p>}</div></div>
    </Panel>
    <Panel id="flow" title="What happens when you move the slider" note="Nothing is trained while you use the site. The model is trained once, and again only when new data comes.">
      <ol className="plain-list"><li>The dashboard sends the total budget to the API.</li><li>The API checks that the model knows such a budget.</li><li>The planner finds the split that should sell the most, using the saved model.</li><li>It calculates the gain 4,000 times, once for each possible answer of the model.</li><li>The API sends back the split, the gain and its range, and the bottles are poured again.</li></ol>
    </Panel>
  </>;
}
