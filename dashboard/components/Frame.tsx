"use client";
// The frame around every page of the dashboard: menu, topics of the page, and the state of the API.
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { GROUPS, page } from "@/lib/pages";
import type { Health } from "@/lib/types";
import { Brand } from "./Brand";
import { Go } from "./Go";
import { Icon, Topics, type Topic } from "./ui";

function ApiState({ here }: { here: string }) {
  const [state, set] = useState<Health | "bad" | null>(null);
  useEffect(() => { let on = true; api.health().then((h) => on && set(h), () => on && set("bad")); return () => { on = false; }; }, [here]);
  return <div className={`api${state === "bad" ? " bad" : state ? " ok" : ""}`} role="status"><i /><span>{state === "bad" ? "API not reachable" : state ? `API ready, ${state.media_inputs} media inputs` : "Checking the API"}</span></div>;
}

/** Links to the topics of this page, and which one is being read. */
function Contents({ topics }: { topics: Topic[] }) {
  const [here, set] = useState("");
  const sorted = useMemo(() => topics.toSorted((a, b) => { const x = document.getElementById(a.id), y = document.getElementById(b.id); return x && y && x.compareDocumentPosition(y) & Node.DOCUMENT_POSITION_PRECEDING ? 1 : -1; }), [topics]);
  useEffect(() => {
    const mark = () => { let at = sorted[0]?.id ?? ""; for (const t of sorted) if ((document.getElementById(t.id)?.getBoundingClientRect().top ?? Infinity) < innerHeight * 0.35) at = t.id; set(at); };
    mark(); addEventListener("scroll", mark, { passive: true });
    return () => removeEventListener("scroll", mark);
  }, [sorted]);
  if (sorted.length < 2) return null;
  return <div className="toc"><span>On this page</span>{sorted.map((t) => <a key={t.id} href={`#${t.id}`} className={t.id === here ? "here" : undefined} onClick={(e) => {
    e.preventDefault();
    document.getElementById(t.id)?.scrollIntoView();
    const h = document.getElementById(`${t.id}-t`); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
  }}>{t.title}</a>)}</div>;
}

export function Frame({ children }: { children: ReactNode }) {
  const here = usePathname().split("/")[1], [open, setOpen] = useState(false), [topics, setTopics] = useState<Topic[]>([]);
  const side = useRef<HTMLElement>(null), button = useRef<HTMLButtonElement>(null);
  const add = useCallback((t: Topic) => { setTopics((l) => [...l, t]); return () => setTopics((l) => l.filter((x) => x !== t)); }, []);
  useEffect(() => { if (open) side.current?.querySelector("a")?.focus(); }, [open]);
  return <div className="space">
    <aside ref={side} className={`side on-ink${open ? " open" : ""}`} aria-label="Menu" onClick={(e) => (e.target as Element).closest("a") && setOpen(false)} onKeyDown={(e) => { if (e.key === "Escape") { setOpen(false); button.current?.focus(); } }}>
      <Brand />
      {GROUPS.map((g) => <nav key={g.title} aria-label={g.title}><span>{g.title}</span>{g.pages.map((p) => <Go key={p.id} href={`/${p.id}`} aria-current={p.id === here ? "page" : undefined}><Icon name={p.icon} />{p.title}</Go>)}</nav>)}
      <Contents topics={topics} />
    </aside>
    {open && <button className="shade" type="button" aria-label="Close the menu" onClick={() => setOpen(false)} />}
    <div>
      <div className="bar"><button ref={button} className="cap plain small menu" type="button" aria-label="Open the menu" aria-expanded={open} onClick={() => setOpen(true)}><Icon name="menu" /></button><b>{page(here)?.title}</b><ApiState here={here} /></div>
      <main id="main" tabIndex={-1}><Topics value={add}>{children}</Topics></main>
    </div>
  </div>;
}
