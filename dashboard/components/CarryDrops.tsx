"use client";
// One ad, eight weeks: how much of its effect arrives in each week.
import { useEffect, useRef, useState } from "react";
import { nameOf } from "@/lib/media";
import { whenSeen } from "@/lib/motion";
import { num } from "@/lib/numbers";
import type { Behaviour } from "@/lib/types";
import { Choice } from "./ui";

export function CarryDrops({ media }: { media: Behaviour[] }) {
  const box = useRef<HTMLDivElement>(null), [pick, setPick] = useState<number | null>(null), m = pick == null ? null : media[pick];
  useEffect(() => whenSeen(box.current!, () => setPick((p) => p ?? media.findIndex((x) => x.media === "meta_instagram")), 0.4), [media]);
  return <div ref={box}>
    <Choice label="Media input" options={media.map((x, i) => [i, nameOf(x.media)] as const)} value={pick} onPick={setPick} small />
    {/* the key starts the drops again for every media input */}
    <div key={pick} className={`weeks8${m?.synthetic ? " syn" : ""}${m ? " run" : ""}`}>{Array.from({ length: 8 }, (_, i) => {
      const v = m?.effect_by_week_pct[i] ?? 0;
      return <div key={i} style={m ? { "--h": v / 100, "--d": `${i * 170}ms` } : undefined}><b>{v < 0.5 ? "" : `${num(v, 0)}%`}</b><i /><span>{i ? `${i} week${i > 1 ? "s" : ""} later` : "the week of the ad"}</span></div>;
    })}</div>
    <p className="lead" aria-live="polite">{m && <>{nameOf(m.media)}: <strong>{num(m.after_first_week_pct, 0)}%</strong> of the effect comes after the first week (90%: {num(m.after_first_week_pct_low_90, 0)}–{num(m.after_first_week_pct_high_90, 0)}%).</>}</p>
  </div>;
}
