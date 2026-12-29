"use client";
// The 3D scenes as React components: the shelf of bottles and the towers. The drawing itself is in lib/drawing.
import { useEffect, useRef } from "react";
import { shelf } from "@/lib/drawing/bottles";
import { towers } from "@/lib/drawing/towers";

export type Scale = { max: number; step?: number; write?: (v: number) => string };
type Shelf = { set(v: (number | null)[]): void; show(v: (number | null)[], to: Scale): void; stop(): void };
export type Bottle = { name: string; color: string; synthetic: boolean };

/** One bottle for each item. New values pour the liquid; a new scale changes what a full bottle means. null = not counted. */
export function Bottles({ items, values, scale, rows, className }: { items: Bottle[]; values: (number | null)[]; scale: Scale; rows?: number; className?: string }) {
  const host = useRef<HTMLDivElement>(null), scene = useRef<Shelf | null>(null), latest = useRef({ items, values, scale, rows }), drawn = useRef("");
  latest.current = { items, values, scale, rows };
  const names = items.map((i) => i.name).join(), size = `${scale.max}/${scale.step}`, key = `${size} ${values.join()}`;
  useEffect(() => {
    const n = latest.current;
    const s = shelf(host.current!, n.items.map((i, k) => ({ ...i, value: n.values[k] ?? 0 })), { ...n.scale, rows: n.rows }) as Shelf;
    scene.current = s; drawn.current = key;
    return () => { scene.current = null; s.stop(); };
  }, [names, rows]);
  useEffect(() => {
    if (!scene.current || drawn.current === key) return;
    if (drawn.current.startsWith(`${size} `)) scene.current.set(latest.current.values.slice()); else scene.current.show(latest.current.values.slice(), latest.current.scale);
    drawn.current = key;
  }, [key, size]);
  return <div ref={host} className={className} />;
}

type Grid = { label: string; rows: { name: string; color: string }[]; cols: string[]; full?: string[]; values: (number | null)[][]; dx?: number; dz?: number; up?: number; deep?: number; fmt: (v: number) => string };
/** A table of numbers as 3D towers that can be turned. */
export function Towers(o: Grid) {
  const host = useRef<HTMLDivElement>(null), scene = useRef<{ stop(): void; update(v: (number | null)[][]): void } | null>(null), latest = useRef(o), key = JSON.stringify(o.values), drawn = useRef("");
  latest.current = o;
  useEffect(() => {
    const s = towers(host.current!, latest.current);
    scene.current = s; drawn.current = key;
    return () => { scene.current = null; s.stop(); host.current?.replaceChildren(); };
  }, []);
  useEffect(() => { if (drawn.current !== key) { drawn.current = key; scene.current?.update(latest.current.values); } }, [key]);
  return <div ref={host} />;
}
