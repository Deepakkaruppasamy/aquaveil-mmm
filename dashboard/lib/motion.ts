// Numbers and small movements. The drawing files (lib/drawing) and the pages both use them.
import { ICON, type IconName } from "./icons";

export { cr, day, num, signed } from "./numbers";
export { isSyn } from "./media";

export const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const esc = (s: unknown) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const $ = <T extends Element = HTMLElement>(q: string, el: ParentNode = document) => el.querySelector<T>(q) as T;
export const $$ = <T extends Element = HTMLElement>(q: string, el: ParentNode = document) => [...el.querySelectorAll<T>(q)];
export const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
export const icon = (n: IconName) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`;

/** Roll a number to its new value. */
type Rolling = HTMLElement & { _v?: number; _r?: number };
export function roll(node: HTMLElement, to: number, write: (v: number) => string, ms = 600) {
  const el = node as Rolling, from = el._v ?? to;
  el._v = to;
  cancelAnimationFrame(el._r ?? 0);
  if (still() || from === to) { el.textContent = write(to); return; }
  const t0 = performance.now();
  const step = (t: number) => {
    const k = clamp((t - t0) / ms, 0, 1), e = 1 - (1 - k) ** 3;
    el.textContent = write(from + (to - from) * e);
    if (k < 1) el._r = requestAnimationFrame(step);
  };
  el._r = requestAnimationFrame(step);
}

/** Run something once, when the element is first seen. Returns a function that cancels it. */
export function whenSeen(el: Element, fn: () => void, threshold = 0.2) {
  const io = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) { io.disconnect(); fn(); } }, { threshold });
  io.observe(el);
  return () => io.disconnect();
}

/** Something hanging from a peg: the pointer and scrolling make it swing, and it comes to rest. */
export function swing(el: HTMLElement) {
  if (still()) return () => {};
  let a = 0, v = 0, raf = 0, last = 0, y = scrollY;
  const tick = (t: number) => {
    const dt = Math.min(0.03, (t - last) / 1000 || 0.016);
    last = t;
    v += (-70 * a - 1.5 * v) * dt; a += v * dt;
    el.style.setProperty("--swing", `${a.toFixed(2)}deg`);
    raf = Math.abs(a) + Math.abs(v) > 0.08 && el.isConnected ? requestAnimationFrame(tick) : 0;
  };
  const push = (p: number) => { v = clamp(v + p, -70, 70); if (!raf) { last = performance.now(); raf = requestAnimationFrame(tick); } };
  const onMove = (e: PointerEvent) => push(clamp(-e.movementX, -20, 20)), onDown = () => push(45);
  const onScroll = () => { push(clamp((scrollY - y) * 0.12, -8, 8)); y = scrollY; };
  el.addEventListener("pointermove", onMove); el.addEventListener("pointerdown", onDown);
  addEventListener("scroll", onScroll, { passive: true });
  const off = whenSeen(el, () => push(34));
  return () => { off(); cancelAnimationFrame(raf); el.removeEventListener("pointermove", onMove); el.removeEventListener("pointerdown", onDown); removeEventListener("scroll", onScroll); };
}

/** The dark bubble next to the pointer. Without text it goes away. */
export function tip(html?: string, x = 0, y = 0) {
  const b = document.getElementById("bubble") as (HTMLElement & { _h?: string }) | null;
  if (!b) return;
  if (!html) { b.hidden = true; return; }
  if (b._h !== html) b.innerHTML = b._h = html;
  b.hidden = false;
  const { offsetWidth: w, offsetHeight: h } = b;
  b.style.transform = `translate(${clamp(x + 14, 8, innerWidth - w - 8)}px, ${y - h - 14 < 8 ? y + 18 : y - h - 14}px)`;
}
