// The shelf of bottles: one bottle for each media input, filled to its share of the ad budget.
// When the plan changes, the budget is poured from the bottles that give to the bottles that receive.
import * as T from "../vendor/three.js";
import { $$, clamp, esc, icon, roll, still } from "./lib.js";

const WALL = 2.9, FLOOR = 0.1;            // the straight part of a bottle: its height is the scale
const LIGHT = new T.Vector3(-0.5, 0.8, 0.75).normalize();

const LIQUID = {
  vertexShader: `varying vec3 vP; varying vec3 vN;
    void main(){ vP = position; vN = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
  fragmentShader: `uniform vec3 uColor, uLight; uniform vec2 uTilt; uniform float uLevel, uTime, uWave, uStripe; varying vec3 vP; varying vec3 vN;
    void main(){
      float top = uLevel + dot(vP.xz, uTilt) + uWave * (sin(vP.x * 7. + uTime * 9.) + sin(vP.z * 6. - uTime * 7.)) * .03;
      if (vP.y > top) discard;
      vec3 c;
      if (!gl_FrontFacing) c = mix(uColor, vec3(1.), .42);              // the inside, seen from above, is the surface
      else {
        float d = dot(normalize(vN), uLight);
        c = uColor * (.66 + .5 * max(d, 0.)) ;
        c = mix(c, vec3(1.), .16 * smoothstep(top - .14, top, vP.y));
        if (uStripe > .5) c = mix(c, vec3(.86, .97, .99), step(.5, fract((vP.x + vP.y) * 2.2)) * .72);
      }
      gl_FragColor = vec4(c, 1.);
      #include <colorspace_fragment>
    }`,
};
const GLASS = {
  vertexShader: `varying vec3 vP; varying vec3 vN; varying vec3 vV;
    void main(){ vP = position; vN = normalize(normalMatrix * normal); vec4 m = modelViewMatrix * vec4(position, 1.); vV = normalize(-m.xyz); gl_Position = projectionMatrix * m; }`,
  fragmentShader: `uniform float uStep; varying vec3 vP; varying vec3 vN; varying vec3 vV;
    void main(){
      vec3 n = normalize(vN);
      float rim = pow(1. - max(dot(n, vV), 0.), 2.2);
      float a = .13 + .62 * rim;
      a += .5 * smoothstep(-.74, -.68, n.x) * (1. - smoothstep(-.56, -.5, n.x)) * smoothstep(.3, .5, vP.y) * (1. - smoothstep(2.7, 2.9, vP.y));   // a window on the glass
      a += .22 * smoothstep(.6, .64, n.x) * (1. - smoothstep(.7, .74, n.x));
      float y = (vP.y - ${FLOOR.toFixed(2)}) / uStep;                      // a mark every ₹10 crore
      float t = abs(fract(y + .5) - .5) * uStep;
      if (vP.y < ${(WALL + 0.05).toFixed(2)} && y > .5 && n.x > .05 && n.x < .5 && n.z > 0.) a += .8 * (1. - smoothstep(.010, .022, t));
      gl_FragColor = vec4(1., 1., 1., min(a, .95));
    }`,
};
const profile = (r, top) => [[0, 0], [r - 0.12, 0], [r - 0.03, 0.035], [r, 0.12], ...Array.from({ length: 12 }, (_, i) => [r, 0.12 + ((i + 1) / 12) * (WALL - 0.12)]), ...(top ? [[r - 0.02, WALL + 0.12], [r - 0.12, WALL + 0.3], [r - 0.3, WALL + 0.44], [0.24, WALL + 0.54], [0.24, WALL + 0.72]] : [])].map(([x, y]) => new T.Vector2(x, y));

function capOf(kind, plastic, white) {
  const g = new T.Group(), add = (geo, m, x, y, z = 0, rz = 0) => { const o = new T.Mesh(geo, m); o.position.set(x, y, z); o.rotation.z = rz; g.add(o); return o; };
  const ribbed = (r, h) => { const geo = new T.CylinderGeometry(r, r, h, 72, 1), p = geo.attributes.position; for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)), k = Math.hypot(p.getX(i), p.getZ(i)); if (k > 0.05) { const q = r * (1 + 0.055 * Math.sign(Math.sin(a * 18))); p.setX(i, Math.cos(a) * q); p.setZ(i, Math.sin(a) * q); } } geo.computeVertexNormals(); return geo; };
  if (kind === "screw") add(ribbed(0.33, 0.42), plastic, 0, 0.16);
  if (kind === "dome") { add(ribbed(0.31, 0.2), plastic, 0, 0.06); add(new T.SphereGeometry(0.3, 28, 14, 0, 7, 0, 1.6), plastic, 0, 0.16); }
  if (kind === "pump") { add(ribbed(0.3, 0.22), plastic, 0, 0.06); add(new T.CylinderGeometry(0.075, 0.075, 0.42, 18), white, 0, 0.36); add(new T.CapsuleGeometry(0.11, 0.52, 6, 14), plastic, 0.14, 0.62, 0, Math.PI / 2); add(new T.CapsuleGeometry(0.06, 0.12, 5, 10), plastic, 0.5, 0.55, 0, 0.35); }
  if (kind === "spray") {
    add(ribbed(0.28, 0.2), plastic, 0, 0.05);
    const s = new T.Shape(); s.moveTo(-0.34, 0); s.lineTo(0.12, 0); s.lineTo(0.16, 0.22); s.lineTo(0.58, 0.28); s.lineTo(0.58, 0.46); s.quadraticCurveTo(0.1, 0.6, -0.3, 0.46); s.quadraticCurveTo(-0.46, 0.3, -0.34, 0);
    add(new T.ExtrudeGeometry(s, { depth: 0.24, bevelSize: 0.04, bevelThickness: 0.04, bevelSegments: 3 }), white, 0, 0.15, -0.12);
    add(new T.CapsuleGeometry(0.06, 0.38, 5, 10), plastic, 0.4, 0.18, 0, 0.45); add(new T.CylinderGeometry(0.1, 0.1, 0.12, 16), plastic, 0.68, 0.52, 0, Math.PI / 2);
  }
  g.position.y = WALL + 0.68;
  return g;
}
const CAPS = ["screw", "spray", "dome", "pump", "screw", "dome", "spray", "screw", "pump"];

function webgl() { try { return !!document.createElement("canvas").getContext("webgl2"); } catch { return false; } }

/** A small studio of light panels: it shows in the caps as a shine. */
function studio(renderer) {
  const s = new T.Scene(), panel = (c, x, y, z, w, h) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: c, side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
  s.add(new T.Mesh(new T.SphereGeometry(20, 16, 12), new T.MeshBasicMaterial({ color: "#8fd8e8", side: T.BackSide })));
  panel("#ffffff", -7, 7, 6, 7, 5); panel("#ffffff", 8, 3, 5, 2, 8); panel("#dff6fb", 0, 9, -4, 12, 4);
  const pm = new T.PMREMGenerator(renderer), map = pm.fromScene(s, 0.03).texture; pm.dispose(); return map;
}
const crore = (v) => `₹${v.toFixed(1)} cr`;

/**
 * items: [{ name, color, synthetic, value }]; view: { max: a full bottle, step: one mark on the glass, write: text of a value, rows }.
 * Returns { set(values, quiet), show(values, view), stop() }. A value of null means: this bottle does not take part.
 * Without 3D graphics it draws plain bars.
 */
export function shelf(host, items, view) {
  let { max, step = 10, write = crore } = view;
  const values = items.map((i) => i.value);
  host.classList.add("scene");
  if (!webgl()) {
    host.innerHTML = `<div class="flatshelf">${items.map((i) => `<div><i style="--c:${i.color};--h:${i.value / max}"></i><span>${esc(i.name)}<br><b>${write(i.value)}</b></span></div>`).join("")}</div>`;
    const set = (v) => $$(".flatshelf > div", host).forEach((d, k) => { d.firstChild.style.setProperty("--h", (v[k] ?? 0) / max); d.querySelector("b").textContent = v[k] == null ? "–" : write(v[k]); });
    return { set, show(v, to) { ({ max, step = 10, write = crore } = to); set(v); }, stop() {} };
  }
  host.innerHTML = `${items.map((i) => `<div class="price${i.synthetic ? " syn" : ""}">${esc(i.name)}<b></b></div>`).join("")}<button class="cap plain pause" type="button" aria-label="Pause the movement">${icon("pause")}</button>`;
  const tags = $$(".price", host), pause = host.querySelector(".pause"), calm = still();
  if (calm) pause.hidden = true;
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.domElement.setAttribute("aria-hidden", "true");
  host.prepend(renderer.domElement);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(24, 1, 0.1, 200);
  const sun = new T.DirectionalLight(0xffffff, 2.6); sun.position.copy(LIGHT).multiplyScalar(10);
  scene.environment = studio(renderer); scene.environmentIntensity = 0.75;
  sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.radius = 5; sun.shadow.bias = -0.0008; sun.shadow.normalBias = 0.04;
  scene.add(new T.HemisphereLight(0xffffff, 0x9fd8e4, 1.1), sun, sun.target);

  const geoOut = new T.LatheGeometry(profile(0.62, true), 48), geoIn = new T.LatheGeometry([...profile(0.575, false).map((p) => p.setY(p.y + 0.035)), new T.Vector2(0, WALL + 0.036)], 48);
  const lemon = new T.MeshPhysicalMaterial({ color: "#d3ea2f", roughness: 0.34, clearcoat: 0.8, clearcoatRoughness: 0.18 }), white = new T.MeshPhysicalMaterial({ color: "#f7fbfc", roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.15 }), china = new T.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.5, clearcoat: 0.35, clearcoatRoughness: 0.4 });
  const dark = document.createElement("canvas"); dark.width = dark.height = 64;
  { const g = dark.getContext("2d"), r = g.createRadialGradient(32, 32, 4, 32, 32, 32); r.addColorStop(0, "rgba(7,54,74,.55)"); r.addColorStop(1, "rgba(7,54,74,0)"); g.fillStyle = r; g.fillRect(0, 0, 64, 64); }
  const shade = new T.MeshBasicMaterial({ map: new T.CanvasTexture(dark), transparent: true, depthWrite: false });
  const bottles = items.map((it, i) => {
    const g = new T.Group(), body = new T.Group();
    const liquid = new T.Mesh(geoIn, new T.ShaderMaterial({ ...LIQUID, side: T.DoubleSide, uniforms: { uColor: { value: new T.Color(it.color) }, uLight: { value: LIGHT }, uTilt: { value: new T.Vector2() }, uLevel: { value: FLOOR }, uTime: { value: 0 }, uWave: { value: 0 }, uStripe: { value: it.synthetic ? 1 : 0 } } }));
    const glass = new T.Mesh(geoOut, new T.ShaderMaterial({ ...GLASS, transparent: true, depthWrite: false, uniforms: { uStep: { value: (step / max) * (WALL - FLOOR) } } }));
    glass.renderOrder = 2;
    const cap = capOf(CAPS[i % CAPS.length], lemon, white); cap.traverse((o) => { o.castShadow = true; }); liquid.castShadow = true;
    body.add(liquid, glass, cap);
    const blot = new T.Mesh(new T.PlaneGeometry(2.1, 1.7), shade); blot.rotation.x = -Math.PI / 2; blot.position.y = 0.012;
    g.add(blot, body); scene.add(g);
    return { g, body, u: liquid.material.uniforms, glass: glass.material.uniforms, color: new T.Color(it.color), level: 0, speed: 0, goal: 0, wait: 0, ax: 0, az: 0, vx: 0, vz: 0, sx: 0, sz: 0, wx: 0, wz: 0, y: 0, vy: 0 };
  });
  const boards = [0, 1, 2].map(() => { const b = new T.Mesh(new T.BoxGeometry(1, 1.02, 2.1), china); b.receiveShadow = true; scene.add(b); return b; });

  // drops that carry the budget, and bubbles inside the bottles
  const N = 220, drops = new T.InstancedMesh(new T.SphereGeometry(0.085, 12, 8), new T.MeshStandardMaterial({ roughness: 0.25 }), N), fly = [];
  drops.instanceMatrix.setUsage(T.DynamicDrawUsage); drops.frustumCulled = false; drops.setColorAt(0, new T.Color()); scene.add(drops);
  const M = 60, fizz = new T.InstancedMesh(new T.SphereGeometry(0.05, 10, 8), new T.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.75 }), M), up = [];
  fizz.instanceMatrix.setUsage(T.DynamicDrawUsage); fizz.frustumCulled = false; fizz.renderOrder = 1; scene.add(fizz);
  const mat = new T.Matrix4(), at = new T.Vector3(), one = new T.Quaternion(), size = new T.Vector3();
  const height = (v) => FLOOR + clamp(v / max, 0, 1) * (WALL - FLOOR);

  let raf = 0, last = 0, seen = false, paused = false, W = 0, H = 0, busyUntil = 0;
  const layout = () => {
    W = host.clientWidth; H = host.clientHeight;
    if (!W || !H) return;
    renderer.setSize(W, H, false);
    const rows = view.rows ?? (W / H > 1.75 ? 1 : W < 480 ? 3 : 2), per = Math.ceil(items.length / rows), gapX = rows === 1 ? 1.66 : rows === 2 ? 1.78 : 2.35, gapY = 5.95;
    bottles.forEach((b, i) => {
      const r = Math.floor(i / per), n = Math.min(per, items.length - r * per), k = i - r * per;
      b.g.position.set((k - (n - 1) / 2) * gapX, (rows - 1 - r) * gapY, 0);
    });
    const wide = per * gapX + 0.5;
    boards.forEach((b, i) => { b.visible = i < rows; b.scale.x = wide; b.position.set(0, i * gapY - 0.51, 0.05); });
    const tall = (rows - 1) * gapY + 6.7, t = Math.tan((camera.fov * Math.PI) / 360), pad = 1.04;
    camera.aspect = W / H;
    const d = Math.max((tall / 2 / t) * pad, (wide / 2 / t / camera.aspect) * pad) + 1;
    const mid = (rows - 1) * gapY / 2 + 1.95;
    camera.position.set(0, mid + d * 0.13, d); camera.lookAt(0, mid, 0); camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    tags.forEach((el, i) => {
      at.copy(bottles[i].g.position); at.y -= 0.51; at.z += 1.1; at.project(camera);
      el.style.transform = `translate(calc(${((at.x + 1) / 2) * W}px - 50%), ${((1 - at.y) / 2) * H}px) translateY(-50%)`;
    });
    // tags must not be wider than the space of a bottle
    const a = at.set(0, 0, 1.1).project(camera).x, space = ((at.set(gapX, 0, 1.1).project(camera).x - a) / 2) * W;
    tags.forEach((el) => { el.style.maxWidth = `${space - 5}px`; el.style.fontSize = space < 66 ? ".68rem" : space < 96 ? ".78rem" : ""; el.classList.toggle("tight", space < 66); el.classList.toggle("snug", space < 96); el.style.padding = space < 96 ? "1px 3px 0" : ""; el.style.whiteSpace = "normal"; });
    const half = Math.max(wide, tall) / 2 + 1, c = sun.shadow.camera;
    sun.target.position.set(0, mid, 0); sun.position.copy(LIGHT).multiplyScalar(18).add(sun.target.position); Object.assign(c, { left: -half, right: half, top: half, bottom: -half, near: 1, far: 40 }); c.updateProjectionMatrix();
    draw();
  };
  const draw = () => renderer.render(scene, camera);

  const tick = (now) => {
    if (!host.isConnected) return stop();
    const dt = Math.min(0.033, (now - last) / 1000 || 0.016), time = now / 1000;
    last = now;
    for (const b of bottles) {
      b.wait -= dt;
      if (b.wait <= 0) { b.speed += ((b.goal - b.level) * 46 - b.speed * 8.5) * dt; b.level += b.speed * dt; }
      b.vx += (-170 * b.ax - 5.5 * b.vx) * dt; b.ax += b.vx * dt; b.vz += (-170 * b.az - 5.5 * b.vz) * dt; b.az += b.vz * dt;
      b.wx += (-85 * (b.sx + b.az * 1.5) - 2.6 * b.wx) * dt; b.sx += b.wx * dt; b.wz += (-85 * (b.sz - b.ax * 1.5) - 2.6 * b.wz) * dt; b.sz += b.wz * dt;
      if (b.y > 0 || b.vy > 0) { b.vy -= 22 * dt; b.y += b.vy * dt; if (b.y < 0) { b.y = 0; b.vy = b.vy < -1.4 ? -b.vy * 0.32 : 0; b.wx += 2.4; } }
      b.body.rotation.set(b.ax, 0, b.az); b.body.position.y = b.y;
      b.u.uLevel.value = b.level; b.u.uTilt.value.set(clamp(b.sx, -0.5, 0.5), clamp(b.sz, -0.5, 0.5)); b.u.uTime.value = time;
      b.u.uWave.value = clamp(Math.abs(b.speed) * 0.55 + Math.abs(b.wx) * 0.06, 0.12, 1);
    }
    let n = 0;
    for (let i = fly.length - 1; i >= 0; i--) {
      const p = fly[i]; p.t += dt / p.life;
      if (p.t >= 1) { if (p.to) p.to.wx += (Math.random() - 0.5) * 0.7; fly.splice(i, 1); continue; }
      if (p.t < 0 || n >= N) continue;
      at.lerpVectors(p.a, p.b, p.t); at.y += p.high * 4 * p.t * (1 - p.t); at.z += Math.sin(p.t * 3.14) * 0.9;
      size.setScalar(p.s); mat.compose(at, one, size); drops.setMatrixAt(n, mat); drops.setColorAt(n, p.color); n++;
    }
    drops.count = n; drops.instanceMatrix.needsUpdate = true; drops.instanceColor.needsUpdate = true;
    if (up.length < M && Math.random() < 0.1) { const b = bottles[Math.floor(Math.random() * bottles.length)]; if (b.level > 0.5) puff(b, 1); }
    let k = 0;
    for (let i = up.length - 1; i >= 0; i--) {
      const p = up[i]; p.y += p.v * dt;
      if (p.y > p.b.level - 0.05) { up.splice(i, 1); continue; }
      at.set(p.x + Math.sin(time * 5 + p.v * 9) * 0.02, p.y, p.z).applyEuler(p.b.body.rotation).add(p.b.g.position); at.y += p.b.y;
      size.setScalar(p.s); mat.compose(at, one, size); fizz.setMatrixAt(k++, mat);
    }
    fizz.count = k; fizz.instanceMatrix.needsUpdate = true;
    draw();
    raf = seen && (!paused || now < busyUntil) ? requestAnimationFrame(tick) : 0;
  };
  const puff = (b, n) => { for (let i = 0; i < n && up.length < M; i++) { const a = Math.random() * 2.4 + 0.4, r = 0.56; up.push({ b, x: Math.cos(a) * r, z: Math.sin(a) * r + 0.04, y: FLOOR + Math.random() * 0.2, v: 0.5 + Math.random() * 0.7, s: 0.5 + Math.random() * 0.9 }); } };
  const wake = () => { if (!raf && seen && !calm) { last = performance.now(); raf = requestAnimationFrame(tick); } };

  /** Pour: what one bottle loses goes to the bottles that gain. */
  const pour = (from, to) => {
    const give = [], take = [];
    bottles.forEach((b, i) => { const d = to[i] - from[i]; if (d < -0.02) give.push([b, -d]); if (d > 0.02) take.push([b, d]); });
    const out = give.reduce((s, x) => s + x[1], 0), into = take.reduce((s, x) => s + x[1], 0);
    for (const [b] of take) b.wait = give.length ? 0.45 : 0;
    const spill = (list, total, make) => { for (const [b, d] of list) { b.wx += 2.5; const n = Math.round(clamp((d / max) * 260, 6, 60)); for (let i = 0; i < n; i++) { const [a, z] = make(b); fly.push({ t: -Math.random() * 0.9, life: 0.55 + Math.random() * 0.3, a, b: z, high: 0.15, s: 0.6 + Math.random() * 0.9, color: b.color, to: list === take ? b : null }); } } };
    const spread = () => (Math.random() - 0.5) * 0.5;
    if (into > out * 3) for (const [b] of take) b.wait = 0.4;
    if (!into || out > into * 3) spill(give, out, (b) => [new T.Vector3(spread(), 0.5, 0.6).add(b.g.position), new T.Vector3(spread() * 2, -5, 2).add(b.g.position)]);          // nothing takes it: it runs out over the shelf
    else if (!out || into > out * 3) spill(take, into, (b) => [new T.Vector3(spread(), WALL + 5, 0).add(b.g.position), new T.Vector3(spread() * 0.4, WALL + 0.7, 0).add(b.g.position)]);   // it comes from above
    if (!out || !into || out > into * 3 || into > out * 3) return;
    for (const [b, d] of give) {
      b.vz += (Math.random() - 0.5) * 1.6; b.wx += 3;
      for (const [c, e] of take) {
        const count = Math.round(clamp(Math.min(out, into) * 7, 12, 190) * (d / out) * (e / into));
        for (let i = 0; i < count; i++) fly.push({ t: -Math.random() * 1.1, life: 0.62 + Math.random() * 0.25, a: new T.Vector3((Math.random() - 0.5) * 0.3, WALL + 1, 0).add(b.g.position), b: new T.Vector3((Math.random() - 0.5) * 0.3, WALL + 0.7, 0).add(c.g.position), high: 0.9 + Math.random() * 0.7, s: 0.6 + Math.random() * 0.9, color: b.color, to: c });
      }
    }
  };
  const set = (next, quiet = false) => {
    if (!quiet && !calm) pour(values.map((v) => v ?? 0), next.map((v) => v ?? 0));
    next.forEach((raw, i) => {
      const v = raw ?? 0, tag = tags[i].querySelector("b");
      const b = bottles[i];
      b.goal = height(v);
      if (calm) { b.level = b.goal; b.u.uLevel.value = b.goal; }
      else if (!quiet && v > values[i] + 0.02) puff(b, 6);
      values[i] = v;
      tags[i].classList.toggle("off", raw == null);
      if (raw == null) { cancelAnimationFrame(tag._r); tag._v = 0; tag.textContent = tags[i].classList.contains("tight") ? "–" : "not counted"; } else roll(tag, v, write, 900);
    });
    busyUntil = performance.now() + 3500;
    if (calm) draw(); else wake();
  };

  // the pointer pushes the bottles; a press makes one hop
  const near = (e) => {
    const r = renderer.domElement.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let best = null, gap = 1e9;
    for (const b of bottles) { at.copy(b.g.position); at.y += 1.7; at.project(camera); const dx = ((at.x + 1) / 2) * W - x, dy = ((1 - at.y) / 2) * H - y, d = Math.hypot(dx, dy * 0.45); if (d < gap) { gap = d; best = b; } }
    return gap < (W / bottles.length) * 0.8 ? best : null;
  };
  renderer.domElement.addEventListener("pointermove", (e) => { const b = near(e); if (b) { b.vz = clamp(b.vz - e.movementX * 0.045, -2.6, 2.6); b.vx = clamp(b.vx + e.movementY * 0.03, -1.6, 1.6); b.wx -= e.movementX * 0.02; busyUntil = performance.now() + 1500; wake(); } });
  renderer.domElement.addEventListener("pointerdown", (e) => { const b = near(e); if (b && b.y === 0) { b.vy = 4.4; b.vz += (Math.random() - 0.5) * 2; puff(b, 10); busyUntil = performance.now() + 2500; wake(); } });
  pause.addEventListener("click", () => { paused = !paused; busyUntil = 0; pause.innerHTML = icon(paused ? "play" : "pause"); pause.setAttribute("aria-label", paused ? "Play the movement" : "Pause the movement"); wake(); });

  const ro = new ResizeObserver(layout), io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }, { rootMargin: "80px" });
  const stop = () => { cancelAnimationFrame(raf); raf = 0; seen = false; ro.disconnect(); io.disconnect(); scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose?.(); }); renderer.dispose(); renderer.forceContextLoss(); };
  bottles.forEach((b) => { b.level = calm ? 0 : FLOOR; });
  set(values.slice(), true);
  layout(); ro.observe(host); io.observe(host); document.fonts?.ready.then(() => host.isConnected && layout());
  /** The same bottles with another meaning: other values, another scale and other words. */
  const show = (next, to) => {
    const old = max;
    ({ max, step = 10, write = crore } = to);
    if (old !== max) values.forEach((v, i) => { values[i] = ((v ?? 0) / old) * max; tags[i].querySelector("b")._v = undefined; });
    bottles.forEach((b) => { b.glass.uStep.value = (step / max) * (WALL - FLOOR); });
    set(next);
  };
  return { set, show, stop };
}
