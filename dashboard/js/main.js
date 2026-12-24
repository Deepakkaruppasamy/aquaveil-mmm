// The app: chooses the page from the address (#/planner), draws the frame around it and shows the state of the API.
import { $, $$, ApiError, ICON, api, esc, icon, tip } from "./lib.js";
import { bubbles } from "./bubbles.js";
import * as home from "./pages/home.js";
import * as overview from "./pages/overview.js";
import * as sales from "./pages/sales.js";
import * as channels from "./pages/channels.js";
import * as planner from "./pages/planner.js";
import * as how from "./pages/how.js";

const PAGES = [
  ["overview", "Overview", "home", overview], ["sales", "Sales data", "chart", sales], ["channels", "Channel results", "coins", channels],
  ["planner", "Plan a budget", "bottle", planner], ["how", "How it works", "book", how],
];
const app = $("#app");
let leave = [];
const brand = `<a class="brand" href="#/">${ICON.drop}<span>Aquaveil<small>Media mix and spend planner</small></span></a>`;

function frame(id) {
  if ($(".space")) return;
  app.innerHTML = `<div class="space">
    <aside class="side on-ink" aria-label="Menu">${brand}<nav aria-label="Pages">${PAGES.map(([k, t, i]) => `<a href="#/${k}">${icon(i)}${t}</a>`).join("")}</nav><div class="toc" hidden></div></aside>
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

let turn = 0;
async function go(first) {
  const mine = ++turn, id = location.hash.replace(/^#\/?/, "").split("?")[0], page = PAGES.find((p) => p[0] === id);
  leave.forEach((f) => f()); leave = []; tip();
  document.title = page ? `${page[1]}, Aquaveil` : "Aquaveil spend planner";
  scrollTo({ top: 0, behavior: "instant" });
  let root;
  if (page) {
    frame(id); root = $("#main");
    $$(".side nav a").forEach((a) => (a.hash === `#/${id}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    $(".bar b").textContent = page[1]; health();
  } else { app.innerHTML = `<header class="top">${brand}<nav aria-label="Pages">${PAGES.slice(1).map(([k, t]) => `<a href="#/${k}">${t}</a>`).join("")}</nav><a class="cap small" href="#/overview">Open dashboard</a></header><main id="main" tabindex="-1" style="padding:0;max-width:none"></main>`; root = $("#main"); }
  const done = (f) => leave.push(f), alive = () => mine === turn;
  try { await (page?.[3] ?? home).show(root, { done, alive }); } catch (e) { if (alive()) { console.error(e); if (page) root.innerHTML = trouble(e); else ($(".hero-stage:empty", root) ?? root).insertAdjacentHTML("beforeend", trouble(e)); $("[data-again]", root).onclick = () => go(); } }
  if (!alive()) return;
  $$(".wall > canvas", root).forEach(bubbles);
  if (page) contents(root);
  if (!first) root.focus({ preventScroll: true });
}
addEventListener("hashchange", () => (location.hash.startsWith("#/") || !location.hash) && go());
$("#skip").onclick = (e) => { e.preventDefault(); $("#main").focus(); };
go(true);
