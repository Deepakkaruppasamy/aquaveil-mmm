// How numbers and dates are written, everywhere on the site.
export const num = (v: number, d = 1) => (Number(v.toFixed(d)) || 0).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
export const cr = (v: number, d = Math.abs(v) >= 100 ? 0 : 1) => `₹${num(v, d)} crore`;
export const signed = (v: number, d = 0) => (Number(v.toFixed(d)) > 0 ? "+" : "") + num(v, d);
export const day = (s: string, o: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }) => new Date(s + "T00:00").toLocaleDateString("en-GB", o);
/** "A", "A and B", "A, B and C" */
export const list = (names: string[]) => names.join(", ").replace(/, ([^,]*)$/, " and $1");
/** Round ticks from 0 up to a top value, so that an axis follows the data. Every second label is left out on a phone. */
export function ticksTo(top: number, write: (v: number) => string, parts = 4): Tick[] {
  const raw = top / parts, ten = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * ten).find((s) => s >= raw * 0.99)!, n = Math.floor(top / step + 1e-9);
  return Array.from({ length: n + 1 }, (_, i) => [i * step, write(i * step), i % 2 === 1 && n > 3]);
}
/** The place on an axis, its text, "leave it out on a phone", and a shorter text for a phone. */
export type Tick = [at: number, text: string, wide?: boolean, short?: string];
/** A chance in %, never shown as 0 or 100: a model result is not certain. */
export const chance = (p: number) => Math.min(99, Math.max(1, Math.round(p * 100)));
