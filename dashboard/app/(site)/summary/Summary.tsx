"use client";
// The six questions of the case study, each with its answer and a way in.
import { useEffect, type ReactNode } from "react";
import { Go } from "@/components/Go";
import { Loaded } from "@/components/Loaded";
import { useSeen, Wall } from "@/components/ui";
import { api } from "@/lib/api";
import { adShare, adShareHigh, adShareLow, insights, lift, rhat } from "@/lib/insights";
import { colorOf, googleOf, nameOf, type MediaId } from "@/lib/media";
import { still } from "@/lib/motion";
import { chance, cr, num, signed } from "@/lib/numbers";

const load = () => Promise.all([api.plan(), api.model(), api.channels(), api.behaviour()]);

/** A question that leads to its page. The card leans towards a mouse pointer. */
function Question({ wide, href, ground, edge, q, a, children }: { wide?: boolean; href: string; ground: string; edge: string; q: string; a: ReactNode; children: ReactNode }) {
  const [ref, seen] = useSeen<HTMLAnchorElement>(0.3);
  useEffect(() => {
    const el = ref.current!;
    if (still()) return;
    const move = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      const r = el.getBoundingClientRect();
      el.classList.add("lean");
      el.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - 0.5) * 12}deg`);
      el.style.setProperty("--rx", `${(0.5 - (e.clientY - r.top) / r.height) * 12}deg`);
    };
    const leave = () => { el.classList.remove("lean"); el.style.removeProperty("--rx"); el.style.removeProperty("--ry"); };
    el.addEventListener("pointermove", move); el.addEventListener("pointerleave", leave);
    return () => { el.removeEventListener("pointermove", move); el.removeEventListener("pointerleave", leave); };
  }, [ref]);
  return <Go ref={ref} href={href} className={`door q${wide ? " wide" : ""}${seen ? " in" : ""}`} style={{ "--ground": ground, "--edge": edge }}><h2>{q}</h2><p className="a">{a}</p>{children}</Go>;
}
const Bar = ({ media, share, text }: { media: MediaId; share: number; text: string }) =>
  <div className="mini"><span>{nameOf(media)}</span><div><i style={{ "--w": `${share}%`, "--c": colorOf(media) }} /></div><b>{text}</b></div>;

export default function Summary() {
  return <>
    <Wall title="Six questions, six answers" lead="What the marketing head of Aquaveil asked, and what the model says." ground="water" />
    <Loaded load={load}>{([plan, model, channels, behaviour]) => {
      const t = plan.totals, real = channels.filter((m) => !m.synthetic), roi = real.toSorted((a, b) => b.roi - a.roi), most = real.toSorted((a, b) => b.sales_cr - a.sales_cr);
      const works = behaviour.filter((m) => !m.synthetic), full = works.toSorted((a, b) => b.full_pct - a.full_pct), late = works.toSorted((a, b) => b.after_first_week_pct - a.after_first_week_pct);
      const top = Math.max(...plan.channels.map((m) => Math.max(m.plan_spend_cr, m.current_spend_cr))), checks = insights.model_checks.length;
      return <>
        <div className="board6">
          <Question wide href="/planner" ground="var(--water)" edge="#2b98b1" q="What should we spend next year?" a={`The same ${cr(t.budget_cr)}, split differently: about ${cr(t.gain_cr.mean, 0)} more sales (90%: ${signed(t.gain_cr.low_90)} to ${signed(t.gain_cr.high_90)}).`}>
            <div className="shift">{plan.channels.filter((m) => !m.synthetic).map((m) => <div key={m.media}><i className="was" style={{ "--h": `${(m.current_spend_cr / top) * 100}%` }} /><i style={{ "--h": `${(m.plan_spend_cr / top) * 100}%`, "--c": colorOf(m.media) }} /><span>{nameOf(m.media)}</span><b>{signed(m.change_pct)}%</b></div>)}</div>
            <p className="small">White = now, colour = recommended. Inside Google Ads: {googleOf(plan.media).map((m) => `${nameOf(m.media)} ${signed(m.change_pct)}%`).join(", ")}.</p>
          </Question>
          <Question href="/contribution" ground="var(--mint)" edge="#6fbf9e" q="How much does each channel add?" a={`Ads add about ${num(adShare, 0)}% of all sales (90%: ${num(adShareLow, 0)}–${num(adShareHigh, 0)}%). ${nameOf(most[0].media)} adds the most.`}>
            <div className="tub"><i style={{ "--w": `${adShare}%` }} /></div><div className="tub-key"><span>ads</span><span>would have come anyway</span></div>
          </Question>
          <Question href="/returns" ground="var(--lavender)" edge="#9a8edb" q="What does ₹1 bring back?" a={`The best estimate is highest for ${nameOf(roi[0].media)}, but the ranges overlap.`}>
            {[roi[0], roi[1], roi.at(-1)!].map((m) => <Bar key={m.media} media={m.media} share={(m.roi / roi[0].roi) * 100} text={`₹${num(m.roi, 1)}`} />)}
          </Question>
          <Question href="/response" ground="var(--petal)" edge="#dc90a6" q="How long does an ad work?" a={`Mostly in its first week. ${nameOf(late[0].media)} works longest: ${num(late[0].after_first_week_pct, 0)}% of its effect comes later.`}>
            {[late[0], late.at(-1)!].map((m) => <div className="drip" key={m.media}><span>{nameOf(m.media)}</span>{m.effect_by_week_pct.slice(0, 4).map((v, i) => <i key={i} style={{ "--s": Math.sqrt(v / 100), "--c": colorOf(m.media), "--d": `${i * 0.12}s` }} />)}</div>)}
            <p className="small">One circle for each week after the ad.</p>
          </Question>
          <Question href="/response" ground="var(--pale)" edge="#8cc4d3" q="Where does extra spend stop paying?" a={`${nameOf(full[0].media)} is closest to its limit, and ${nameOf(full.at(-1)!.media)} has the most room.`}>
            {[full[0], full.at(-1)!].map((m) => <Bar key={m.media} media={m.media} share={m.full_pct} text={`${num(m.full_pct, 0)}% full`} />)}
          </Question>
          <Question wide href="/proof" ground="#fff" edge="#c3d6dd" q="Can we trust it?" a={`All four goals of the case study are met, and ${insights.model_checks.filter((c) => c.result === "Pass").length} of ${checks} model checks passed.`}>
            <ul className="four"><li><b>{num(model.test_mape_pct)}%</b>forecast error, goal 10% or less</li><li><b>{rhat}</b>convergence, goal 1.01 or less</li><li><b>₹{num(lift.model.mid, 2)}</b>Meta return, lift test ₹{num(lift.test.mid, 2)}</li><li><b>{chance(t.chance_plan_is_better)}%</b>chance that the new split sells more</li></ul>
          </Question>
        </div>
        <p className="note">Best estimates from the model. Sales are net sales, not profit. TV, Outdoor and Sampling keep their budget in the plan, so they are not in these answers.</p>
      </>;
    }}</Loaded>
  </>;
}
