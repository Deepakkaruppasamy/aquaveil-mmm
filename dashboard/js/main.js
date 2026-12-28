// The app: chooses the page from the address (#planner), draws the frame around it and shows the state of the API.
import { $, $$, ApiError, ICON, api, esc, icon, still, tip } from "./lib.js";
import { bubbles } from "./bubbles.js";
import * as home from "./pages/home.js";
import * as summary from "./pages/summary.js";
import * as contribution from "./pages/contribution.js";
import * as returns from "./pages/returns.js";
import * as response from "./pages/response.js";
import * as planner from "./pages/planner.js";
import * as own from "./pages/try.js";
import * as proof from "./pages/proof.js";
import * as sales from "./pages/sales.js";
import * as architecture from "./pages/architecture.js";
import * as project from "./pages/project.js";

const PAGES = [   // address, name, icon, page
  ["summary", "Summary", "home", summary], ["contribution", "What each channel adds", "layers", contribution], ["returns", "Return on ₹1", "coins", returns],
  ["response", "Carry-over and saturation", "drop2", response], ["planner", "Plan next year", "bottle", planner],
  ["try", "Try your own split", "sliders", own], ["proof", "Can we trust it?", "check", proof],
  ["sales", "Sales data (EDA)", "chart", sales], ["architecture", "Architecture", "pipes", architecture], ["project", "How it was built", "book", project],
];
const GROUPS = [["The decision", 0, 7], ["Behind it", 7, 10]];
const app = $("#app");
let leave = [];
const brand = `<a class="brand" href="#home">${ICON.drop}<span>Aquaveil<small>Media mix and spend planner</small></span></a>`;

function frame(id) {
  if ($(".space")) return;
  app.innerHTML = `<div class="space">
    <aside class="side on-ink" aria-label="Menu">${brand}${GROUPS.map(([g, a, b]) => `<nav aria-label="${g}"><span>${g}</span>${PAGES.slice(a, b).map(([k, t, i]) => `<a href="#${k}">${icon(i)}${t}</a>`).join("")}</nav>`).join("")}<div class="toc" hidden></div></aside>
    <div><div class="bar"><button class="cap plain small menu" type="button" aria-label="Open the menu" aria-expanded="false">${icon("menu")}</button><b></b><div class="api" role="status"><i></i><span>Checking the API</span></div></div>
    <main id="main" tabindex="-1"></main></div></div>`;
  const side = $(".side"), button = $(".menu");
  const close = () => { side.classList.remove("open"); button.setAttribute("aria-expanded", "false"); $(".shade")?.remove(); };
  button.onclick = () => { side.classList.add("open"); button.setAttribute("aria-expanded", "true"); const s = document.createElement("button"); s.className = "shade"; s.setAttribute("aria-label", "Close the menu"); s.onclick = close; side.after(s); $("a", side).focus(); };
  side.addEventListener("click", (e) => e.target.closest("a") && close());
  side.addEventListener("keydown", (e) => { if (e.key === "Escape") { close(); button.focus(); } });
}
async function health() {
  const el = $(".api");
  if (!el) return;
  try { const h = await api("/health"); el.className = "api ok"; $("span", el).textContent = `API ready, ${h.media_inputs} media inputs`; } catch { el.className = "api bad"; $("span", el).textContent = "API not reachable"; }
}
/** Links to the topics of this page, and which one is being read. */
function contents(main) {
  const toc = $(".toc"), topics = $$(".panel[id]", main);
  toc.hidden = topics.length < 2;
  if (toc.hidden) return;
  toc.innerHTML = `<span>On this page</span>${topics.map((p) => `<a href="#${p.id}" data-to="${p.id}">${$("h2", p).dataset.short ?? $("h2", p).textContent}</a>`).join("")}`;
  toc.onclick = (e) => { const a = e.target.closest("a"); if (!a) return; e.preventDefault(); const p = document.getElementById(a.dataset.to); p.scrollIntoView(); const h = $("h2", p); h.tabIndex = -1; h.focus({ preventScroll: true }); };
  const mark = () => { const y = innerHeight * 0.35; let here = topics[0]; for (const p of topics) if (p.getBoundingClientRect().top < y) here = p; $$("a", toc).forEach((a) => a.classList.toggle("here", a.dataset.to === here.id)); };
  addEventListener("scroll", mark, { passive: true }); leave.push(() => removeEventListener("scroll", mark)); mark();
}
const trouble = (e) => `<div class="trouble"><h2>${e instanceof ApiError ? "The numbers could not be loaded" : "This page could not be shown"}</h2><p>${esc(e.message)}</p>${e instanceof ApiError ? "<p>Start the API in the project folder, then try again:</p><code>python -m uvicorn api.main:app</code>" : ""}<button class="cap" type="button" data-again>Try again</button></div>`;

/** A wave of foam goes over the screen while the page changes. */
function foam() {
  if (still()) return { up: Promise.resolve(), off() {} };
  const el = document.createElement("div"); el.className = "foam"; el.setAttribute("aria-hidden", "true"); document.body.append(el);
  const up = el.animate([{ transform: "translateY(104%)" }, { transform: "translateY(0)" }], { duration: 300, easing: "cubic-bezier(.5, 0, .3, 1)", fill: "forwards" }).finished;
  return { up, off() { el.animate([{ transform: "translateY(0)" }, { transform: "translateY(-112%)" }], { duration: 440, easing: "cubic-bezier(.6, 0, .4, 1)", fill: "forwards" }).finished.finally(() => el.remove()); } };
}
let turn = 0;
async function go(first) {
  const mine = ++turn, id = location.hash.slice(1), page = PAGES.find((p) => p[0] === id);
  const wave = first ? null : foam();
  await wave?.up;
  if (mine !== turn) return wave?.off();
  leave.forEach((f) => f()); leave = []; tip();
  document.title = page ? `${page[1]}, Aquaveil` : "Aquaveil spend planner";
  scrollTo({ top: 0, behavior: "instant" });
  let root;
  if (page) {
    frame(id); root = $("#main");
    $$(".side nav a").forEach((a) => (a.hash === `#${id}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    $(".bar b").textContent = page[1]; health();
  } else { app.innerHTML = `<header class="top">${brand}<nav aria-label="Pages">${["contribution", "planner", "proof", "project"].map((k) => PAGES.find((p) => p[0] === k)).map(([k, t]) => `<a href="#${k}">${t}</a>`).join("")}</nav><a class="cap small" href="#summary">Open dashboard</a></header><main id="main" tabindex="-1" style="padding:0;max-width:none"></main>`; root = $("#main"); }
  const done = (f) => leave.push(f), alive = () => mine === turn;
  try { await (page?.[3] ?? home).show(root, { done, alive }); } catch (e) { if (alive()) { console.error(e); if (page) root.innerHTML = trouble(e); else ($(".hero-stage:empty", root) ?? root).insertAdjacentHTML("beforeend", trouble(e)); $("[data-again]", root).onclick = () => go(); } }
  wave?.off();
  if (!alive()) return;
  $$(".wall > canvas", root).forEach(bubbles);
  if (page) contents(root);
  if (!first) root.focus({ preventScroll: true });
}
addEventListener("hashchange", () => go());
$("#skip").onclick = (e) => { e.preventDefault(); $("#main").focus(); };
go(true);
