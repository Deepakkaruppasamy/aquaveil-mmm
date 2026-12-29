"use client";
// What made the sales of one week: drag along the weeks, or press a named week.
import { useEffect, useRef, useState } from "react";
import { insights } from "@/lib/insights";
import { MEDIA_IDS } from "@/lib/media";
import { still, whenSeen } from "@/lib/motion";
import { cr, day, num, signed } from "@/lib/numbers";
import { Choice, useNarrow } from "./ui";

const d = insights.week_parts, n = d.week_start_date.length, ads = d.week_start_date.map((_, i) => MEDIA_IDS.reduce((s, m) => s + d[m][i], 0));
const PARTS: [name: string, color: string, values: number[], total?: boolean][] = [
  ["Normal sales and growth", "#07364a", d.base], ["Time of the year", "#2b98b1", d.season], ["Diwali season", "#eda100", d.sale_weeks], ["Small festivals", "#d4588a", d.festivals],
  ["Price and promotions", "#8a6fd1", d.price_promotions], ["Shops and stock*", "#0f8aa3", d.distribution], ["Competitors*", "#0f8aa3", d.competitors], ["All ads together", "#2a78d6", ads],
  ["The model's total", "#07364a", d.model, true], ["Real sales", "#5f7f8b", d.actual, true],
];
const NAMED = ([["A normal week", "2023-08-07"], ["Holi 2023", "2023-03-06"], ["Before Diwali 2023", "2023-10-30"], ["Diwali week 2023", "2023-11-06"]] as const).map(([name, date]) => [d.week_start_date.indexOf(date), name] as const).filter(([i]) => i >= 0);
const top = Math.max(...d.actual, ...d.model), hill = `M0 100${d.actual.map((v, i) => `L${i} ${(100 - (v / top) * 94).toFixed(2)}`).join("")}L${n - 1} 100Z`;

export function WeekExplorer() {
  const [week, setWeek] = useState(NAMED[0][0]), touched = useRef(false), box = useRef<HTMLDivElement>(null), narrow = useNarrow(640);
  const pick = (i: number) => { touched.current = true; setWeek(i); };
  useEffect(() => {          // shows once, by itself, what happens before Diwali
    let t: ReturnType<typeof setTimeout>;
    const off = whenSeen(box.current!, () => { if (!still()) t = setTimeout(() => { if (!touched.current) setWeek(NAMED[2][0]); }, 1500); }, 0.6);
    return () => { off(); clearTimeout(t); };
  }, []);
  const pct = (v: number) => (v / (top * (narrow ? 1.28 : 1.08))) * 100, name = `Week of ${day(d.week_start_date[week])}`;
  let sum = 0;
  return <div ref={box} style={{ "--at": week / (n - 1) }}>
    <Choice label="Weeks to look at" options={NAMED} value={week} onPick={pick} small />
    <div className="hill"><svg preserveAspectRatio="none" viewBox={`0 0 ${n - 1} 100`} aria-hidden="true"><path d={hill} /></svg><i className="pin-line" />
      <input id="week" type="range" min={0} max={n - 1} value={week} aria-label="Week" aria-valuetext={name} onChange={(e) => pick(+e.target.value)} /></div>
    <div className="hill-years" aria-hidden="true">{[2021, 2022, 2023, 2024].map((y) => <span key={y} style={{ left: `${(d.week_start_date.findIndex((x) => x.startsWith(String(y))) / (n - 1)) * 100}%` }}>{y}</span>)}</div>
    <h3 className="week-name" aria-live="polite">{name}: {cr(d.actual[week], 1)} of sales</h3>
    <div className="falls">{PARTS.map(([title, color, values, total], k) => {
      const v = values[week], from = total ? 0 : Math.min(sum, sum + v);
      if (!total) sum += v;
      return <div key={title} data-k={values === d.model ? "model" : undefined} className={`fall${total ? " sum" : ""}${title.endsWith("*") ? " syn" : ""}${v < -0.05 ? " minus" : ""}`}><span>{title}</span>
        <div><i style={{ "--c": color, left: `${pct(from)}%`, width: `${Math.max(pct(Math.abs(v)), 0.35)}%` }} /><b style={{ left: `calc(${pct(from + Math.abs(v))}% + 9px)` }}>{total || !k ? num(v) : signed(v, 1)}</b></div></div>;
    })}</div>
  </div>;
}
