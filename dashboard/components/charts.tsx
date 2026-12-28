"use client";
// The charts as React components. The drawing itself is in lib/drawing.
import { useEffect, useRef } from "react";
import * as draw from "@/lib/drawing/charts";
import { hundred } from "@/lib/drawing/hundred";
import type { Tick } from "@/lib/numbers";

type Point = [x: number, y: number | null];
type Axis = { min: number; max: number; ticks: Tick[]; zero?: number };
type Common = { label: string; height?: number };

/** One drawing in one box. It is drawn again only when its numbers have changed. */
function chart<O extends Common>(paint: (el: HTMLElement, o: O) => void) {
  return function Chart(o: O) {
    const ref = useRef<HTMLDivElement & { _stop?: () => void }>(null), latest = useRef(o), key = JSON.stringify(o);
    latest.current = o;
    useEffect(() => { const el = ref.current!; paint(el, latest.current); return () => el._stop?.(); }, [key]);
    return <div className="chart" ref={ref} />;
  };
}

export const LineChart = chart<Common & {
  x: Axis; y: Axis; left?: number; right?: number; bottom?: number; legend?: boolean;
  series: { name: string; color: string; points: Point[]; width?: number; dash?: boolean; dots?: boolean; quiet?: boolean }[];
  areas?: { name?: string; color: string; points: [x: number, low: number, high: number][] }[];
  spans?: { from: number; to: number; low?: number; high?: number; color: string; text?: string; short?: string; wide?: boolean }[];
  marks?: { x: number; y: number; text: string; at?: "start" | "middle" | "end"; dx?: number; dy?: number; color?: string; dot?: boolean; wide?: boolean }[];
  xName: (x: number) => string; fmt: (y: number) => string; more?: (x: number) => string;
}>(draw.lineChart);
export const BarChart = chart<Common & { groups: string[]; series: { name: string; color: string; values: number[] }[]; stripe?: (group: string) => boolean; y: Axis; bottom?: number; fmt: (v: number) => string }>(draw.barChart);
export const RowChart = chart<Common & { rows: { name: string; value: number; color: string; note?: string }[]; min: number; max: number; ticks: Tick[]; row?: number; band?: number; left?: [number, number]; right?: [number, number]; fmt: (v: number) => string }>(draw.rowChart);
export const RangeChart = chart<Common & { rows: { name: string; color: string; mid: number; low: number; high: number }[]; min?: number; max: number; ticks: Tick[]; row?: number; line?: { at: number; text: string }; fmt: (v: number) => string }>(draw.rangeChart);
export const ShareChart = chart<Common & { rows: string[]; parts: { name: string; color: string; values: number[]; dark?: boolean }[] }>(draw.shareChart);
export const PairChart = chart<Common & { names: string[]; values: number[][] }>(draw.pairChart);
export const LayerChart = chart<Common & { x: string[]; base: { name: string; color: string; values: number[] }; layers: { name: string; color: string; values: number[] }[]; max: number; ticks: Tick[]; xName: (i: number) => string; fmt: (v: number) => string }>(draw.layerChart);

/** 100 bubbles, one for each possible result. A new plan moves them. */
export function Hundred({ gains }: { gains: number[] }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => hundred(ref.current!, gains), [gains]);
  return <div ref={ref} />;
}
