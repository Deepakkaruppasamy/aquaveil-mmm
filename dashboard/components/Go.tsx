"use client";
// Links between the pages. A wave of foam goes over the screen while the page changes.
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ComponentProps } from "react";
import { still } from "@/lib/motion";

let lift: (() => void) | null = null;
function foam() {
  const el = document.createElement("div");
  el.className = "foam"; el.setAttribute("aria-hidden", "true"); document.body.append(el);
  const up = el.animate([{ transform: "translateY(104%)" }, { transform: "translateY(0)" }], { duration: 300, easing: "cubic-bezier(.5, 0, .3, 1)", fill: "forwards" }).finished;
  const off = () => { if (lift !== off) return; lift = null; clearTimeout(late); el.animate([{ transform: "translateY(0)" }, { transform: "translateY(-112%)" }], { duration: 440, easing: "cubic-bezier(.6, 0, .4, 1)", fill: "forwards" }).finished.finally(() => el.remove()); };
  const late = setTimeout(off, 5000);        // never leave the screen covered
  lift = off;
  return up;
}
const path = (href: string) => href.split(/[?#]/)[0].replace(/\/$/, "");

export function Go({ href, onClick, ...rest }: Omit<ComponentProps<typeof Link>, "href"> & { href: string }) {
  const router = useRouter(), here = usePathname();
  return <Link href={href} {...rest} onClick={(e) => {
    onClick?.(e);
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || still() || path(href) === path(here)) return;
    e.preventDefault();
    if (!lift) foam().then(() => router.push(href));
  }} />;
}

/** After a change of page: the foam goes away, and the keyboard starts at the content. */
export function Arrival() {
  const here = usePathname();
  useEffect(() => {
    if (!lift) return;
    const t = setTimeout(() => lift?.(), 120);
    document.getElementById("main")?.focus({ preventScroll: true });
    return () => clearTimeout(t);
  }, [here]);
  return null;
}
