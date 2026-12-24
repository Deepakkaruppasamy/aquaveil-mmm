// A grid of numbers as 3D towers on a plate. Drag to turn it; point, tap or use the arrow keys to read a tower.
import * as T from "../vendor/three.js";
import { $, clamp, esc, icon, still } from "./lib.js";

/** o: { label, rows: [{name, color}], cols: [text], values: rows × cols, fmt, read(r, c), hint, every: label every n-th column } */
export function towers(host, o) {
  let renderer;
  try { renderer = new T.WebGLRenderer({ antialias: true, alpha: true }); } catch {
    host.innerHTML = `<p class="note">This browser has no 3D graphics. Every value is in "The numbers" below.</p>`;
    return { stop() {}, update() {} };
  }
  const R = o.rows.length, C = o.cols.length, calm = still(), top = Math.max(...o.values.flat().filter((v) => v != null)), UP = o.up ?? 4.6;
  const dx = o.dx ?? 1, dz = o.dz ?? 1, w = C * dx, d = R * dz;
  host.classList.add("towers"); host.tabIndex = 0; host.setAttribute("role", "application"); host.setAttribute("aria-label", `${o.label}. Use the arrow keys to read the towers.`);
  host.innerHTML = `<p class="read" aria-live="polite">${o.hint ?? "Drag to turn it. Point at a tower to read it."}</p><div class="keys"><button type="button" class="cap plain" aria-label="Turn left">${icon("left")}</button><button type="button" class="cap plain" aria-label="Turn right">${icon("right")}</button></div>`;
  const read = $(".read", host);
  renderer.setPixelRatio(Math.min(2, devicePixelRatio)); host.prepend(renderer.domElement);
  const scene = new T.Scene(), cam = new T.OrthographicCamera(-1, 1, 1, -1, -200, 400), sun = new T.DirectionalLight(0xffffff, 2.4);
  scene.add(new T.HemisphereLight(0xffffff, 0xa9c9d4, 1.9), sun);
  const plate = new T.Mesh(new T.BoxGeometry(w + 0.7, 0.3, d + 0.7), new T.MeshStandardMaterial({ color: "#ffffff", roughness: 0.8 })); plate.position.y = -0.16; scene.add(plate);
  const cells = []; o.values.forEach((row, r) => row.forEach((v, c) => { if (v != null) cells.push({ r, c, v, x: (c + 0.5) * dx - w / 2, z: (r + 0.5) * dz - d / 2 }); }));
  const box = new T.BoxGeometry(dx * 0.84, 1, dz * (o.deep ?? 0.8)); box.translate(0, 0.5, 0);
  const mesh = new T.InstancedMesh(box, new T.MeshStandardMaterial({ roughness: 0.55 }), cells.length), mat = new T.Matrix4(), col = new T.Color(), hot = new T.Color("#d9f03c");
  mesh.frustumCulled = false; scene.add(mesh);
  const labs = [...o.rows.map((x, r) => ({ t: x.name, r })), ...o.cols.map((t, c) => ({ t, c })).filter((l, c) => l.t && !(innerWidth < 640 && C < 20 && c % 3))].map((l) => { const el = document.createElement("span"); el.className = "lab"; el.textContent = l.t; el.setAttribute("aria-hidden", "true"); host.append(el); return { ...l, el }; });

  let turn = o.turn ?? -0.62, goal = turn, spin = 0, grown = calm ? 9 : 0, W = 0, H = 0, raf = 0, last = 0, sel = -1, drag = null, seen = false;
  const v3 = new T.Vector3(), paint = () => cells.forEach((k, i) => { col.set(i === sel ? hot : o.rows[k.r].color); mesh.setColorAt(i, col); });
  const place = () => {
    cells.forEach((k, i) => { const t = clamp(grown * 1.5 - (k.c / C + k.r / R) * 0.7, 0, 1), e = t === 1 ? 1 : 1 - Math.exp(-5 * t) * Math.cos(8 * t); mat.makeScale(1, Math.max(0.02, (k.v / top) * UP * e), 1); mat.setPosition(k.x, 0, k.z); mesh.setMatrixAt(i, mat); });
    mesh.instanceMatrix.needsUpdate = true;
  };
  const draw = () => {
    if (!W) return;
    const tilt = 0.6, a = turn;
    cam.position.set(Math.sin(a) * Math.cos(tilt) * 60, Math.sin(tilt) * 60, Math.cos(a) * Math.cos(tilt) * 60); cam.lookAt(0, 0, 0);
    // the box of the drawing on the screen decides the zoom
    const right = Math.abs(Math.cos(a)) * w + Math.abs(Math.sin(a)) * d, deep = (Math.abs(Math.sin(a)) * w + Math.abs(Math.cos(a)) * d) * Math.sin(tilt), tall = UP * Math.cos(tilt);
    const small = W < 560, need = Math.max(right / (W - (small ? 130 : 230)), (deep + tall) / (H - 100)), y = tall / 2;
    cam.left = (-W / 2) * need; cam.right = (W / 2) * need; cam.top = (H / 2) * need + y; cam.bottom = (-H / 2) * need + y; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    sun.position.set(Math.sin(a - 0.7) * 10, 13, Math.cos(a - 0.7) * 10);
    renderer.render(scene, cam);
    const front = Math.cos(a) >= 0 ? 1 : -1, side = Math.sin(a) >= 0 ? 1 : -1;
    const put = [];
    for (const l of labs) {
      if (l.r != null) v3.set(side * (w / 2 + 0.55), 0, (l.r + 0.5) * dz - d / 2); else v3.set((l.c + 0.5) * dx - w / 2, 0, front * (d / 2 + 0.55));
      v3.project(cam);
      const x = ((v3.x + 1) / 2) * W, yy = ((1 - v3.y) / 2) * H, rightSide = l.r != null ? side * Math.cos(a) > 0 : front * -Math.sin(a) > 0;
      const turnText = l.r != null ? 0 : (rightSide ? 1 : -1) * 28;
      l.el.style.transformOrigin = rightSide ? "0 50%" : "100% 50%";
      l.el.style.transform = `translate(${rightSide ? x : x - l.el.offsetWidth}px, ${yy}px) rotate(${turnText}deg)`;
      const hide = l.r != null && put.some((p) => Math.abs(p[1] - yy) < 13 && Math.abs(p[0] - x) < 60);     // no name on top of another
      l.el.style.visibility = hide ? "hidden" : ""; if (l.r != null && !hide) put.push([x, yy]);
    }
  };
  const tick = (now) => {
    if (!host.isConnected) return stop();
    const dt = Math.min(0.04, (now - last) / 1000 || 0.016); last = now;
    if (grown < 1.7) { grown += dt; place(); }
    if (!drag) { spin += ((goal - turn) * 60 - spin * 11) * dt; turn += spin * dt; }
    draw();
    raf = grown < 1.7 || drag || Math.abs(goal - turn) > 0.001 || Math.abs(spin) > 0.002 ? requestAnimationFrame(tick) : 0;
  };
  const wake = () => { if (!raf && seen) { last = performance.now(); raf = requestAnimationFrame(tick); } };
  const pick = (i) => { if (i === sel) return; sel = i; paint(); mesh.instanceColor.needsUpdate = true; if (i >= 0) read.innerHTML = `<strong>${esc(o.rows[cells[i].r].name)}, ${esc(o.full?.[cells[i].c] ?? o.cols[cells[i].c])}</strong>: ${esc(o.fmt(cells[i].v))}`; if (!raf) draw(); };
  const ray = new T.Raycaster(), find = (e) => { const b = renderer.domElement.getBoundingClientRect(); ray.setFromCamera(new T.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, 1 - ((e.clientY - b.top) / b.height) * 2), cam); mesh.boundingSphere = null; return ray.intersectObject(mesh)[0]?.instanceId ?? -1; };
  const cv = renderer.domElement;
  cv.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, from: turn }; cv.setPointerCapture(e.pointerId); const i = find(e); if (i >= 0) pick(i); wake(); });
  cv.addEventListener("pointermove", (e) => { if (drag) { turn = goal = drag.from - (e.clientX - drag.x) * 0.008; spin = 0; wake(); } else if (e.pointerType === "mouse") { const i = find(e); if (i >= 0) pick(i); } });
  for (const n of ["pointerup", "pointercancel"]) cv.addEventListener(n, () => { drag = null; });
  const [l, r] = host.querySelectorAll(".keys button"), rotate = (by) => { goal += by; if (calm) { turn = goal; draw(); } else wake(); };
  l.onclick = () => rotate(-Math.PI / 6); r.onclick = () => rotate(Math.PI / 6);
  host.addEventListener("keydown", (e) => {
    const s = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
    if (!s || e.target !== host) return;
    e.preventDefault();
    const now = cells[Math.max(0, sel)], want = sel < 0 ? now : { r: now.r + s[0], c: now.c + s[1] }, i = cells.findIndex((k) => k.r === want.r && k.c === want.c);
    if (i >= 0) pick(i);
  });
  const ro = new ResizeObserver(() => { W = host.clientWidth; H = host.clientHeight; if (W) { renderer.setSize(W, H, false); draw(); } }), io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }, { threshold: 0.15 });
  const stop = () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); scene.traverse((x) => { x.geometry?.dispose(); x.material?.dispose?.(); }); renderer.dispose(); renderer.forceContextLoss(); };
  paint(); place(); ro.observe(host); io.observe(host);
  return { stop, update(values) { cells.forEach((k) => { k.v = values[k.r][k.c]; }); place(); if (!raf) draw(); if (sel >= 0) { const i = sel; sel = -1; pick(i); } } };
}
