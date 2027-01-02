"use client";
// The small pieces that every page uses: icon, table, topic, header.
import { createContext, useContext, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { bubbles } from "@/lib/drawing/bubbles";
import { ICON, type IconName } from "@/lib/icons";
import { COLOR, GOOGLE, nameOf, type MediaId } from "@/lib/media";
import { roll, whenSeen } from "@/lib/motion";

export function Icon({ name }: { name: IconName }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: ICON[name] }} />;
}

/** True on a narrow screen. The first drawing is for a wide one, because the page is built before the screen is known. */
export function useNarrow(width: number) {
  return useSyncExternalStore((changed) => { const m = matchMedia(`(max-width: ${width - 1}px)`); m.addEventListener("change", changed); return () => m.removeEventListener("change", changed); }, () => innerWidth < width, () => false);
}
/** True after the element was seen once. */
export function useSeen<T extends Element>(threshold = 0.2) {
  const ref = useRef<T>(null), [seen, set] = useState(false);
  useEffect(() => whenSeen(ref.current!, () => set(true), threshold), [threshold]);
  return [ref, seen] as const;
}

/** A number that rolls to its new value. null = nothing to show. */
export function Roll({ value, write, ms, as: Tag = "span" }: { value: number | null; write: (v: number) => string; ms?: number; as?: "span" | "b" }) {
  const ref = useRef<HTMLSpanElement & { _v?: number; _r?: number }>(null), latest = useRef(write);
  latest.current = write;
  useLayoutEffect(() => {
    const el = ref.current!;
    if (value != null) return roll(el, value, (v) => latest.current(v), ms);
    cancelAnimationFrame(el._r ?? 0); el._v = undefined; el.textContent = "–";
  }, [value, ms]);
  return <Tag ref={ref} />;
}

/** The channels in a table, with the three ad types right below Google Ads. */
export const withGoogle = <T extends { media: MediaId }>(channels: T[], google: T[]) => channels.flatMap((c) => (c.media === "google_ads" ? [c, ...google] : [c]));

export function Swatch({ name }: { name: string }) {
  const part = GOOGLE.some((id) => nameOf(id) === name);
  if (part) return <span className="inside"><i className="dot" style={{ "--c": COLOR[name] }} />{name}</span>;
  return <><i className="dot" style={{ "--c": COLOR[name] }} />{name}</>;
}
export function Table({ head, rows, kind = "" }: { head: ReactNode[]; rows: ReactNode[][]; kind?: "" | "words" | "heat" }) {
  return <div className="scroll" tabIndex={0} role="region" aria-label="Table"><table className={kind}>
    <thead><tr>{head.map((h, i) => <th scope="col" key={i}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, k) => <tr key={k}>{r.map((c, i) => (i ? <td key={i}>{c}</td> : <th scope="row" key={i}>{c}</th>))}</tr>)}</tbody>
  </table></div>;
}
export function Fold({ label, children }: { label: string; children: ReactNode }) {
  return <details className="fold"><summary>{label}</summary>{children}</details>;
}

/** The topics of the page that is open, for the list "On this page" in the menu. */
export type Topic = { id: string; title: string };
export const Topics = createContext<(t: Topic) => () => void>(() => () => {});

/** One topic of a page: its name, its finding, a chart, and the numbers folded below. */
export function Panel({ id, title, lead, note, why, numbers, busy, children }: { id: string; title: string; lead?: ReactNode; note?: ReactNode; why?: ReactNode; numbers?: ReactNode; busy?: boolean; children?: ReactNode }) {
  const add = useContext(Topics);
  useEffect(() => add({ id, title }), [add, id, title]);
  return <section className={`panel${busy ? " busy" : ""}`} id={id} aria-labelledby={`${id}-t`}>
    <header><h2 id={`${id}-t`}>{title}</h2>{lead ? <p className="lead">{lead}</p> : null}</header>
    {children}
    {note ? <p className="note">{note}</p> : null}
    {why ? <p className="why"><strong>For the model:</strong> {why}</p> : null}
    {numbers ? <Fold label="The numbers">{numbers}</Fold> : null}
  </section>;
}

/** The coloured header of a page, with soap bubbles. */
export function Wall({ title, lead, ground }: { title: string; lead: ReactNode; ground: "water" | "mint" | "petal" | "lavender" | "pale" }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => bubbles(canvas.current!), []);
  return <div className="wall" style={{ "--ground": `var(--${ground})` }}><canvas aria-hidden="true" ref={canvas} /><h1>{title}</h1><p>{lead}</p></div>;
}
/** A row of buttons of which one is pressed. */
export function Choice<T extends string | number>({ label, options, value, onPick, small }: { label: string; options: (readonly [T, string])[]; value: T | null; onPick: (v: T) => void; small?: boolean }) {
  return <div className="caps" role="group" aria-label={label}>{options.map(([v, text]) => <button key={v} type="button" className={`cap plain${small ? " small" : ""}`} aria-pressed={v === value} onClick={() => onPick(v)}>{text}</button>)}</div>;
}
