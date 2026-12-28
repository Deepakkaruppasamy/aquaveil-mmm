// Flat charts, drawn as SVG at the real width of their box, so text keeps its size on a phone.
import { clamp, esc, isSyn, num, still, tip, whenSeen } from "./lib.js";

let ids = 0;
const line = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
const rounded = (x, y, w, h, r, side) => { // only the end of a bar is rounded
  r = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
  if (side === "top") return `M${x} ${y + h}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + w - r}Q${x + w} ${y} ${x + w} ${y + r}V${y + h}Z`;
  if (side === "left") return `M${x + w} ${y}H${x + r}Q${x} ${y} ${x} ${y + r}V${y + h - r}Q${x} ${y + h} ${x + r} ${y + h}H${x + w}Z`;
  return `M${x} ${y}H${x + w - r}Q${x + w} ${y} ${x + w} ${y + r}V${y + h - r}Q${x + w} ${y + h} ${x + w - r} ${y + h}H${x}Z`;
};
const text = (x, y, s, o = {}) => `<text x="${x}" y="${y}" class="${o.cls ?? ""}" text-anchor="${o.at ?? "middle"}"${o.dy ? ` dy="${o.dy}"` : ""}>${String(s).split("\n").map((t, i) => (i ? `<tspan x="${x}" dy="1.15em">${esc(t)}</tspan>` : esc(t))).join("")}</text>`;

/** Keep a drawing at the width of its box. draw(w) gives { h, svg, hover }. It moves in once, when it is first seen. */
function mount(el, label, draw, legend = "", min = 0) {
  el._stop?.();
  let w = 0, now;
  el.innerHTML = `${legend}<div class="wide"${min ? ` tabindex="0" role="region" aria-label="${esc(label)}"` : ""}><svg role="img" aria-label="${esc(label)}"></svg></div>`;
  const svg = el.querySelector("svg");
  const paint = () => { now = draw(w); svg.setAttribute("viewBox", `0 0 ${w} ${now.h}`); svg.style.height = `${now.h}px`; svg.style.width = min ? `${w}px` : ""; svg.innerHTML = now.svg; };
  const ro = new ResizeObserver(() => { const n = Math.max(Math.round(el.clientWidth), min); if (n > 0 && n !== w) { if (w) el.classList.add("still"); w = n; paint(); } });
  ro.observe(el);
  el._stop = () => { ro.disconnect(); tip(); };
  const show = () => el.classList.add("in");
  if (el.classList.contains("in")) el.classList.add("still"); else if (still()) show(); else whenSeen(el, () => requestAnimationFrame(show));
  const move = (e) => {
    const r = svg.getBoundingClientRect(), html = now?.hover?.(e.clientX - r.left, e.clientY - r.top, svg);
    tip(html, e.clientX, e.clientY);
  };
  svg.onpointermove = move; svg.onpointerdown = move;
  svg.onpointerleave = () => { tip(); now?.leave?.(svg); };
}
const legendOf = (items) => `<ul class="legend">${items.map((i) => `<li><i class="${i.dash ? "dash" : i.syn ? "syn" : ""}" style="--c:${i.color}"></i>${esc(i.name)}</li>`).join("")}</ul>`;
const stripe = (color) => { const id = `st${ids++}`; return [`<pattern id="${id}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#fff"/><rect width="4.5" height="8" fill="${color}"/></pattern>`, `url(#${id})`]; };

/**
 * Lines over a shared x. o: { label, height, x: {min, max, ticks: [[v, text]]}, y: {min, max, ticks, title},
 *   series: [{name, color, points: [[x, y]], width, dash, dots, quiet, end}], areas: [{points: [[x, low, high]], color}],
 *   spans: [{from, to, color, text}], marks: [{x, y, text, at, dx, dy}], xName(x), fmt(y), legend }
 */
/** Round ticks from 0 up to a top value, so that an axis follows the data. small = show every second label on a phone. */
export function ticksTo(top, write, parts = 4) {
  const raw = top / parts, ten = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * ten).find((s) => s >= raw * 0.99), n = Math.floor(top / step + 1e-9);
  return Array.from({ length: n + 1 }, (_, i) => [i * step, write(i * step), i % 2 === 1 && n > 3]);
}

export function lineChart(el, o) {
  const shown = o.series.filter((s) => !s.quiet);
  mount(el, o.label, (w) => {
    const small = w < 560, L = o.left ?? (small ? 44 : 62), R = o.right ?? (small ? 12 : 24), T = 26, B = o.bottom ?? 44, h = small ? Math.min(o.height ?? 360, 330) : o.height ?? 360;
    const X = (v) => L + ((v - o.x.min) / (o.x.max - o.x.min)) * (w - L - R), Y = (v) => h - B - ((v - o.y.min) / (o.y.max - o.y.min)) * (h - T - B);
    let s = "";
    for (const p of o.spans ?? []) {
      const y0 = p.low == null ? T - 8 : Y(p.high), y1 = p.low == null ? h - B : Y(p.low);
      s += `<rect x="${X(p.from)}" y="${y0}" width="${X(p.to) - X(p.from)}" height="${y1 - y0}" fill="${p.color}" rx="6"/>`;
      if (p.text && !(small && p.wide)) s += text((X(p.from) + X(p.to)) / 2, y0 + 18, small && p.short ? p.short : p.text, { cls: "soft" });
    }
    for (const [v, t] of o.y.ticks) s += `<line class="grid" x1="${L}" x2="${w - R}" y1="${Y(v)}" y2="${Y(v)}"/>${text(L - 8, Y(v), t, { at: "end", cls: "soft", dy: ".32em" })}`;
    if (o.y.zero != null) s += `<line class="zero" x1="${L}" x2="${w - R}" y1="${Y(o.y.zero)}" y2="${Y(o.y.zero)}"/>`;
    for (const [v, t, wide, short] of o.x.ticks) if (!(small && wide)) s += text(X(v), h - B + 20, small && short ? short : t, { cls: "soft" });
    for (const a of o.areas ?? []) s += `<path class="late" d="${line(a.points.map((p) => [X(p[0]), Y(p[2])]))}L${line(a.points.toReversed().map((p) => [X(p[0]), Y(p[1])])).slice(1)}Z" fill="${a.color}"/>`;
    for (const q of o.series) {
      s += `<path class="${q.dash ? "late" : "trace"}" ${q.dash ? "" : 'pathLength="1"'} d="${line(q.points.filter((p) => p[1] != null).map((p) => [X(p[0]), Y(p[1])]))}" fill="none" stroke="${q.color}" stroke-width="${q.width ?? 3}" stroke-linejoin="round" stroke-linecap="round" ${q.dash ? 'stroke-dasharray="7 7"' : ""}/>`;
      if (q.dots) for (const p of q.points) s += `<circle class="late" cx="${X(p[0])}" cy="${Y(p[1])}" r="5" fill="${q.color}" stroke="#fff" stroke-width="2"/>`;
    }
    for (const m of o.marks ?? []) if (!(small && m.wide)) s += `<g class="late">${m.dot === false ? "" : `<circle cx="${X(m.x)}" cy="${Y(m.y)}" r="6" fill="${m.color ?? "#07364a"}" stroke="#fff" stroke-width="2"/>`}${text(X(m.x) + (m.dx ?? 0), Y(m.y) + (m.dy ?? -14), m.text, { at: m.at, cls: "strong" })}</g>`;
    s += `<g class="cross" hidden><line class="zero" y1="${T}" y2="${h - B}"/></g>`;
    const xs = [...new Set(shown.flatMap((q) => q.points.map((p) => p[0])))].sort((a, b) => a - b);
    return {
      h, svg: s,
      hover(px, _, svg) {
        const v = o.x.min + ((px - L) / (w - L - R)) * (o.x.max - o.x.min), x = xs.reduce((a, b) => (Math.abs(b - v) < Math.abs(a - v) ? b : a), xs[0]);
        const c = svg.querySelector(".cross"); c.removeAttribute("hidden"); c.firstChild.setAttribute("x1", X(x)); c.firstChild.setAttribute("x2", X(x));
        return `<b>${esc(o.xName(x))}</b>` + shown.map((q) => [q, q.points.find((p) => p[0] === x)?.[1]]).filter((r) => r[1] != null).map(([q, y]) => `<span>${esc(q.name)}<i style="font-style:normal">${esc(o.fmt(y))}</i></span>`).join("") + (o.more?.(x) ?? "");
      },
      leave: (svg) => svg.querySelector(".cross")?.setAttribute("hidden", ""),
    };
  }, o.legend === false || (shown.length < 2 && !o.areas) ? "" : legendOf([...shown, ...(o.areas ?? []).filter((a) => a.name)]));
}

/** Groups of standing bars. o: { label, groups: [text], series: [{name, color, values}], y: {max, min, ticks}, fmt, height } */
export function barChart(el, o) {
  mount(el, o.label, (w) => {
    const small = w < 560, L = o.y.ticks.length ? (small ? 52 : 74) : 4, R = 4, T = 26, B = o.bottom ?? 48, h = o.height ?? 330, min = o.y.min ?? 0;
    const Y = (v) => h - B - ((v - min) / (o.y.max - min)) * (h - T - B), G = (w - L - R) / o.groups.length, bw = Math.min(70, (G * 0.76) / o.series.length);
    let s = "", defs = "";
    for (const [v, t] of o.y.ticks) s += `<line class="grid" x1="${L}" x2="${w - R}" y1="${Y(v)}" y2="${Y(v)}"/>${text(L - 8, Y(v), t, { at: "end", cls: "soft", dy: ".32em" })}`;
    o.groups.forEach((g, i) => {
      const cx = L + G * (i + 0.5);
      s += text(cx, h - B + 20, small ? g.replace(" discount", "").replace(" (", "\n(") : g, { cls: "strong" });
      o.series.forEach((q, k) => {
        const v = q.values[i], x = cx + (k - o.series.length / 2) * bw + 1.5, y = Math.min(Y(v), Y(0));
        let fill = q.color;
        if (o.stripe?.(g)) { const [d, u] = stripe(fill); defs += d; fill = u; }
        s += `<path class="mark rise" style="--d:${(i * 0.05 + k * 0.03).toFixed(2)}s" d="${rounded(x, y, bw - 3, Math.max(1.5, Math.abs(Y(v) - Y(0))), 6, "top")}" fill="${fill}"/>${text(x + bw / 2 - 1.5, y - 7, o.fmt(v), { cls: "strong late" })}`;
      });
    });
    s += `<line class="zero" x1="${L}" x2="${w - R}" y1="${Y(0)}" y2="${Y(0)}"/>`;
    return { h, svg: `<defs>${defs}</defs>${s}`, hover(px, py) {
      const i = Math.floor((px - L) / G);
      return i < 0 || i >= o.groups.length || py > h - B ? "" : `<b>${esc(o.groups[i])}</b>${o.series.map((q) => `<span>${esc(q.name)}<i style="font-style:normal">${esc(o.fmt(q.values[i]))}</i></span>`).join("")}`;
    } };
  }, legendOf(o.series), o.groups.length > 5 ? 600 : 0);
}

/** Lying bars with names, for values below and above zero. o: { label, rows: [{name, value, note, color}], min, max, ticks, fmt, band } */
export function rowChart(el, o) {
  mount(el, o.label, (w) => {
    const small = w < 640, L = o.left?.[small ? 1 : 0] ?? (small ? 130 : 190), R = o.right?.[small ? 1 : 0] ?? 20, row = o.row ?? 31, T = 6, B = 32, h = T + B + row * o.rows.length;
    const X = (v) => L + ((v - o.min) / (o.max - o.min)) * (w - L - R);
    let s = o.band ? `<rect x="${X(-o.band)}" y="${T}" width="${X(o.band) - X(-o.band)}" height="${h - T - B}" fill="#eff8fa"/>` : "", defs = "";
    for (const [v, t, wide] of o.ticks) if (!(small && wide)) s += `<line class="grid" x1="${X(v)}" x2="${X(v)}" y1="${T}" y2="${h - B}"/>${text(X(v), h - B + 20, t, { cls: "soft" })}`;
    o.rows.forEach((r, i) => {
      const y = T + row * i, neg = r.value < 0, x0 = Math.min(X(0), X(r.value)), bw = Math.max(1.5, Math.abs(X(r.value) - X(0)));
      let fill = r.color;
      if (isSyn(r.name)) { const [d, u] = stripe(fill); defs += d; fill = u; }
      s += `${text(L - 12, y + row / 2, r.name, { at: "end", dy: ".34em" })}<path class="mark reach${neg ? " neg" : ""}" style="--d:${(i * 0.035).toFixed(2)}s" d="${rounded(x0, y + 5, bw, row - 10, 6, neg ? "left" : "right")}" fill="${fill}"/>`;
      s += text(X(r.value) + (neg ? -8 : 8), y + row / 2, o.fmt(r.value) + (r.note && !small ? ` ${r.note}` : ""), { at: neg ? "end" : "start", dy: ".34em", cls: "strong late" });
    });
    s += `<line class="zero" x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${h - B}"/>`;
    return { h, svg: `<defs>${defs}</defs>${s}`, hover(_, py) { const r = o.rows[Math.floor((py - T) / row)]; return r ? `<b>${esc(r.name)}</b>${esc(o.fmt(r.value))}${r.note ? `<br>${esc(r.note)}` : ""}` : ""; } };
  });
}

/** One estimate per row with its 90% range. o: { label, rows: [{name, color, mid, low, high}], max, ticks, line: {at, text}, fmt } */
export function rangeChart(el, o) {
  mount(el, o.label, (w) => {
    const small = w < 640, L = small ? 122 : 176, R = 26, row = o.row ?? 46, T = o.line ? 30 : 8, B = 34, h = T + B + row * o.rows.length, min = o.min ?? 0;
    const X = (v) => L + ((clamp(v, min, o.max) - min) / (o.max - min)) * (w - L - R);
    let s = "";
    for (const [v, t, wide] of o.ticks) if (!(small && wide)) s += `<line class="grid" x1="${X(v)}" x2="${X(v)}" y1="${T}" y2="${h - B}"/>${text(X(v), h - B + 21, t, { cls: "soft" })}`;
    if (o.line) s += `<line class="zero" stroke-dasharray="3 5" x1="${X(o.line.at)}" x2="${X(o.line.at)}" y1="${T - 6}" y2="${h - B}"/>${text(X(o.line.at), T - 13, o.line.text, { cls: "strong", at: small ? "middle" : "start" })}`;
    o.rows.forEach((r, i) => {
      const y = T + row * (i + 0.5), syn = isSyn(r.name);
      s += `${text(L - 12, y, r.name, { at: "end", dy: ".34em", cls: "strong" })}<line class="reach mark" style="--d:${i * 0.05}s" x1="${X(r.low)}" x2="${X(r.high)}" y1="${y}" y2="${y}" stroke="${r.color}" stroke-opacity=".38" stroke-width="13" ${syn ? 'stroke-dasharray="5 4"' : 'stroke-linecap="round"'}/>`
        + `<g class="late"><circle cx="${X(r.mid)}" cy="${y}" r="9" fill="${r.color}" stroke="#fff" stroke-width="2.5"/>${text(X(r.mid), y - 15, o.fmt(r.mid), { cls: "strong" })}</g>`;
    });
    return { h, svg: s, hover(_, py) { const r = o.rows[Math.floor((py - T) / row)]; return r ? `<b>${esc(r.name)}</b><span>Estimate<i style="font-style:normal">${esc(o.fmt(r.mid))}</i></span><span>90% range<i style="font-style:normal">${esc(o.fmt(r.low))} to ${esc(o.fmt(r.high))}</i></span>` : ""; } };
  });
}

/** Bars that add up to 100%. o: { label, rows: [text], parts: [{name, color, values}], height } */
export function shareChart(el, o) {
  mount(el, o.label, (w) => {
    const small = w < 640, L = small ? 0 : 122, gap = small ? 26 : 0, row = 62 + gap, h = row * o.rows.length + 28;
    const X = (v) => L + (v / 100) * (w - L);
    let s = "", defs = "";
    o.rows.forEach((name, i) => {
      let at = 0;
      const y = i * row + gap;
      s += small ? text(0, y - 7, name, { at: "start", cls: "strong" }) : text(L - 14, y + 27, name, { at: "end", cls: "strong", dy: ".3em" });
      o.parts.forEach((p) => {
        const v = p.values[i], x = X(at), pw = X(at + v) - X(at);
        at += v;
        if (v <= 0.02) return;
        let fill = p.color;
        if (isSyn(p.name)) { const [d, u] = stripe(fill); defs += d; fill = u; }
        s += `<rect class="mark reach" style="--d:${i * 0.08}s" x="${x + 1}" y="${y}" width="${Math.max(0.5, pw - 2)}" height="50" rx="${Math.min(5, pw / 3)}" fill="${fill}"/>`;
        if (pw > 34 && !isSyn(p.name)) s += `<text class="onfill late" x="${x + pw / 2}" y="${y + 30}" text-anchor="middle" ${p.dark ? 'style="fill:#07364a"' : ""}>${num(v, 0)}%</text>`;
      });
    });
    for (const v of [0, 50, 100]) s += text(X(v), h - 6, v === 50 ? "half of the budget" : v ? "100%" : "0%", { cls: "soft", at: v === 0 ? "start" : v === 100 ? "end" : "middle" });
    return { h, svg: `<defs>${defs}</defs>${s}`, hover(px, py) {
      const i = Math.floor(py / row), v = ((px - L) / (w - L)) * 100;
      if (i < 0 || i >= o.rows.length || v < 0) return "";
      let at = 0;
      for (const p of o.parts) { at += p.values[i]; if (v <= at) return `<b>${esc(p.name)}, ${esc(o.rows[i])}</b>${num(p.values[i])}% of ad spend`; }
      return "";
    } };
  }, legendOf(o.parts.map((p) => ({ ...p, syn: isSyn(p.name) }))));
}

/** Correlation of each pair, once. o: { label, names, values } */
export function pairChart(el, o) {
  const mix = (v) => { const [a, b, t] = v >= 0 ? [[238, 243, 245], [227, 73, 72], v] : [[238, 243, 245], [42, 120, 214], -v]; return `rgb(${a.map((c, i) => Math.round(c + (b[i] - c) * Math.min(1, t * 1.15))).join(" ")})`; };
  mount(el, o.label, (w) => {
    const n = o.names.length - 1, small = w < 640, L = small ? 78 : 110, c = (w - L) / n, r = small ? 38 : 50, h = r * n + (small ? 62 : 30);
    let s = "";
    for (let i = 1; i <= n; i++) {
      s += text(L - 10, r * (i - 0.5), o.names[i], { at: "end", dy: ".34em", cls: "strong" });
      for (let j = 0; j < i; j++) s += `<rect class="mark" x="${L + c * j + 1.5}" y="${r * (i - 1) + 1.5}" width="${c - 3}" height="${r - 3}" rx="7" fill="${mix(o.values[i][j])}"/>${text(L + c * (j + 0.5), r * (i - 0.5), num(o.values[i][j], 2), { dy: ".34em", cls: o.values[i][j] > 0.6 ? "strong" : "" })}`;
    }
    for (let j = 0; j < n; j++) { const x = L + c * (j + 0.5), y = r * n + 20; s += small ? `<g transform="rotate(-42 ${x + 8} ${y - 4})">${text(x + 8, y - 4, o.names[j], { cls: "strong", at: "end" })}</g>` : text(x, y, o.names[j], { cls: "strong" }); }
    return { h, svg: s, hover(px, py) { const i = Math.floor(py / r) + 1, j = Math.floor((px - L) / c); return j >= 0 && j < i && i <= n ? `<b>${esc(o.names[i])} and ${esc(o.names[j])}</b>${num(o.values[i][j], 2)}` : ""; } };
  });
}

/** Weekly sales in layers: what would have come anyway, and on top what each media input added. */
export function layerChart(el, o) {
  mount(el, o.label, (w) => {
    const small = w < 560, L = small ? 44 : 62, R = 8, T = 14, B = 34, h = small ? 300 : 400, n = o.x.length, X = (i) => L + (i / (n - 1)) * (w - L - R), Y = (v) => h - B - (Math.min(v, o.max) / o.max) * (h - T - B);
    let s = "", low = Array(n).fill(0);
    for (const [v, t] of o.ticks) s += `<line class="grid" x1="${L}" x2="${w - R}" y1="${Y(v)}" y2="${Y(v)}"/>${text(L - 8, Y(v), t, { at: "end", cls: "soft", dy: ".32em" })}`;
    [o.base, ...o.layers].forEach((q, k) => {
      const up = low.map((v, i) => v + q.values[i]);
      s += `<path class="mark rise" style="--d:${k * 0.1}s;transform-box:view-box;transform-origin:0 ${Y(0)}px" d="${line(up.map((v, i) => [X(i), Y(v)]))}L${line(low.map((v, i) => [X(i), Y(v)]).toReversed()).slice(1)}Z" fill="${q.color}"/>`;
      low = up;
    });
    for (const y of [2021, 2022, 2023, 2024]) s += text(X(o.x.findIndex((x) => x.startsWith(y))), h - 10, y, { cls: "soft" });
    s += `<g class="cross" hidden><line stroke="#fff" stroke-width="2" y1="${T}" y2="${h - B}"/></g>`;
    return { h, svg: s, hover(px, _, svg) {
      const i = Math.round(Math.min(n - 1, Math.max(0, ((px - L) / (w - L - R)) * (n - 1)))), c = svg.querySelector(".cross"); c.removeAttribute("hidden"); c.firstChild.setAttribute("x1", X(i)); c.firstChild.setAttribute("x2", X(i));
      return `<b>${esc(o.xName(i))}</b>${[o.base, ...o.layers].map((q) => `<span>${esc(q.name)}<i style="font-style:normal">${esc(o.fmt(q.values[i]))}</i></span>`).join("")}`;
    }, leave: (svg) => svg.querySelector(".cross")?.setAttribute("hidden", "") };
  }, legendOf([o.base, ...o.layers].map((q) => ({ ...q, syn: isSyn(q.name) }))));
}
