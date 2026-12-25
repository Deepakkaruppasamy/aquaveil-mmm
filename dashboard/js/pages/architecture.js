// The architecture as water pipes: press "Follow the data" to fill them step by step, or a box to read about it.
// The same file (data/architecture.json) makes the diagram in docs/architecture.
import { $, $$, esc, panel, still, wall, whenSeen } from "../lib.js";

const REPO = "https://github.com/Deepakkaruppasamy/aquaveil-mmm/blob/main/";
const GROUND = { data: ["var(--mint)", "#6fbf9e"], synthetic: ["#fff", "#9cc6d2"], model: ["var(--lavender)", "#9a8edb"], service: ["var(--water)", "#2b98b1"], user: ["var(--petal)", "#dc90a6"], next: ["#fff", "#fff"] };

export async function show(root, { done, alive }) {
  const answer = await fetch("data/architecture.json");
  if (!answer.ok) throw new Error("data/architecture.json is missing.");
  const a = await answer.json();
  if (!alive()) return;
  root.innerHTML = wall("Architecture", "How the data becomes a spend plan, and which part does what.", "lavender")
    + panel({ id: "map", title: "From the data to the plan", lead: "Press a box to read about it, or follow the data from the start.", before: `<div class="caps" style="margin-bottom:24px"><button class="cap" type="button" id="follow">Follow the data</button></div>`,
        after: `<div class="plant"><svg class="pipes" aria-hidden="true"></svg><ol>${a.parts.map((p) => `<li style="--c:${p.at[0]};--r:${p.at[1]};--pc:${p.phone[0]};--pr:${p.phone[1]}"><button type="button" class="part${p.group === "synthetic" ? " syn" : p.group === "next" ? " next" : ""}" data-id="${p.id}" aria-pressed="false" style="--ground:${GROUND[p.group][0]};--edge:${GROUND[p.group][1]}"><b>${esc(p.name)}</b><span>${esc(p.short)}</span></button></li>`).join("")}</ol></div><div class="about" aria-live="polite"></div>`,
        note: `Striped = synthetic data. Dashed = not finished yet. The same diagram as a picture: <a href="${REPO}docs/architecture/architecture_diagram.png">architecture_diagram.png</a>.` })
    + panel({ id: "flow", title: "What happens when you move the slider", after: `<ol class="plain-list"><li>The dashboard sends the total budget to the API.</li><li>The API checks that the model knows such a budget.</li><li>The planner finds the split that should sell the most, using the saved model.</li><li>It calculates the gain 4,000 times, once for each possible answer of the model.</li><li>The API sends back the split, the gain and its range, and the bottles are poured again.</li></ol>`, note: "Nothing is trained while you use the site. The model is trained once, and again only when new data comes." });

  const plant = $(".plant", root), svg = $(".pipes", root), box = Object.fromEntries($$(".part", root).map((b) => [b.dataset.id, b])), part = Object.fromEntries(a.parts.map((p) => [p.id, p]));
  const filled = new Set();
  const draw = () => {
    const r0 = plant.getBoundingClientRect(), wide = innerWidth > 1100, at = (id) => { const e = box[id].parentElement.getBoundingClientRect(); return { l: e.left - r0.left, r: e.right - r0.left, t: e.top - r0.top, b: e.bottom - r0.top, x: (e.left + e.right) / 2 - r0.left, y: (e.top + e.bottom) / 2 - r0.top }; };
    const elbow = (pts) => pts.reduce((d, [x, y], i) => {              // corners of a pipe are round
      if (!i) return `M${x} ${y}`;
      if (i === pts.length - 1) return `${d}L${x} ${y}`;
      const [px, py] = pts[i - 1], [nx, ny] = pts[i + 1], cut = (ax, ay) => { const n = Math.hypot(ax - x, ay - y) || 1, k = Math.min(14, n / 2); return [x + ((ax - x) / n) * k, y + ((ay - y) / n) * k]; }, p = cut(px, py), q = cut(nx, ny);
      return `${d}L${p[0]} ${p[1]}Q${x} ${y} ${q[0]} ${q[1]}`;
    }, "");
    const head = ([x0, y0], [x, y]) => { const n = Math.hypot(x - x0, y - y0), ux = (x - x0) / n, uy = (y - y0) / n, p = (b, s) => `${(x - ux * b - uy * s).toFixed(1)} ${(y - uy * b + ux * s).toFixed(1)}`; return `<path class="head" d="M${p(1, 0)}L${p(17, 11)}L${p(17, -11)}Z"/>`; };       // the direction of the water
    svg.innerHTML = a.pipes.map(([f, t, way]) => {
      const p = at(f), q = at(t); let pts;
      if (Math.abs(p.y - q.y) < 12) pts = p.x < q.x ? [[p.r, p.y], [q.l, q.y]] : [[p.l, p.y], [q.r, q.y]];
      else if (Math.abs(p.x - q.x) < 12) pts = p.y < q.y ? [[p.x, p.b + 6], [q.x, q.t]] : [[p.x, p.t], [q.x, q.b + 6]];
      else if (wide && way === "up") { const x = q.l + 26; pts = [[p.r, p.y], [x - (q.l - p.r) - 4, p.y], [x - (q.l - p.r) - 4, q.b + 23], [x, q.b + 23], [x, q.b + 6]]; }
      else { const m = (p.b + 6 + q.t) / 2; pts = [[p.x, p.b + 6], [p.x, m], [q.x, m], [q.x, q.t]]; }
      const d = elbow(pts), id = `${f}-${t}`;
      return `<path class="tube" d="${d}"/><path class="water${filled.has(id) ? " full" : ""}" data-pipe="${id}" pathLength="1" d="${d}"/>${head(pts.at(-2), pts.at(-1))}`;
    }).join("");
  };
  const pick = (id) => {
    const p = part[id];
    for (const b of Object.values(box)) b.setAttribute("aria-pressed", b.dataset.id === id);
    $(".about", root).innerHTML = `<h3>${esc(p.name)}</h3><p>${esc(p.does)}</p><div><ul>${p.facts.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>${p.links.length ? `<p style="margin-top:8px">${p.links.map(([n, u]) => `<a href="${u.startsWith("#") ? u : REPO + u}">${esc(n)}</a>`).join(", ")}</p>` : ""}</div>`;
  };
  // the order of the tour: a box is reached when the pipes before it are full
  const ORDER = ["real", "synthetic", "dataset", "eda", "features", "lift", "model", "files", "planner", "api", "dashboard", "head"];
  let tour = 0;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const follow = async () => {
    const mine = ++tour;
    filled.clear(); draw();
    for (const id of ORDER) {
      for (const [f, t] of a.pipes.filter((x) => x[1] === id)) { filled.add(`${f}-${t}`); const w = $(`[data-pipe="${f}-${t}"]`, svg); void w.getBoundingClientRect(); w.classList.add("full"); }
      if (!still()) await wait(id === "real" || id === "synthetic" ? 250 : 520);
      if (mine !== tour || !alive()) return;
      pick(id);
      if (!still()) await wait(620);
      if (mine !== tour || !alive()) return;
    }
  };
  const all = () => { a.pipes.forEach(([f, t]) => filled.add(`${f}-${t}`)); draw(); };
  $("#follow").onclick = follow;
  for (const b of Object.values(box)) b.onclick = () => { tour++; all(); pick(b.dataset.id); $(".about", root).scrollIntoView({ block: "nearest" }); };
  const ro = new ResizeObserver(draw); ro.observe(plant); done(() => { tour++; ro.disconnect(); });
  pick("real");
  if (still()) all(); else whenSeen(plant, () => { if (!tour) follow(); }, 0.3);
}
