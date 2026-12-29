// Soap bubbles in the header of a page: they rise slowly, and a pointer pops them.
import { still } from "../motion";

/** Returns a function that stops them. */
export function bubbles(canvas) {
  const g = canvas.getContext("2d"), host = canvas.parentElement;
  let w = 0, h = 0, raf = 0, last = 0, seen = true, list = [], bits = [];
  const make = (any) => { const r = 9 + Math.random() ** 2 * 34; return { r, x: w * (0.5 + Math.random() * 0.5), y: any ? Math.random() * h : h + r, s: 9 + 260 / (r + 14), p: Math.random() * 6 }; };
  const paint = (t) => {
    g.clearRect(0, 0, w, h);
    for (const b of list) {
      const x = b.x + Math.sin(t / 1400 + b.p) * 9;
      b.sx = x;
      g.beginPath(); g.arc(x, b.y, b.r, 0, 7); g.fillStyle = "rgb(255 255 255 / .2)"; g.fill();
      g.lineWidth = 2; g.strokeStyle = "rgb(255 255 255 / .85)"; g.stroke();
      g.beginPath(); g.arc(x, b.y, b.r * 0.7, 3.5, 4.5); g.lineWidth = Math.max(2, b.r * 0.12); g.lineCap = "round"; g.stroke();
    }
    g.fillStyle = "#fff";
    for (const b of bits) { g.globalAlpha = Math.max(0, b.l); g.beginPath(); g.arc(b.x, b.y, 2.2, 0, 7); g.fill(); }
    g.globalAlpha = 1;
  };
  const tick = (t) => {
    if (!canvas.isConnected) return stop();
    const dt = Math.min(0.05, (t - last) / 1000); last = t;
    for (const b of list) { b.y -= b.s * dt; if (b.y < -b.r) Object.assign(b, make()); }
    bits = bits.filter((b) => { b.x += b.vx * dt; b.y += b.vy * dt; b.vy += 240 * dt; b.l -= 2.4 * dt; return b.l > 0; });
    paint(t);
    raf = seen ? requestAnimationFrame(tick) : 0;
  };
  const ro = new ResizeObserver(() => {
    const d = Math.min(2, devicePixelRatio), first = !w;
    w = host.clientWidth; h = host.clientHeight; canvas.width = w * d; canvas.height = h * d; g.setTransform(d, 0, 0, d, 0, 0);
    if (first) list = Array.from({ length: w < 600 ? 7 : 15 }, () => make(true));
    paint(0);
  });
  const io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen && !raf && !still()) { last = performance.now(); raf = requestAnimationFrame(tick); } });
  const stop = () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); };
  ro.observe(host); io.observe(host);
  host.addEventListener("pointermove", (e) => {
    if (still()) return;
    const r = host.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    for (const b of list) if (Math.hypot(b.sx - x, b.y - y) < b.r) {
      for (let i = 0; i < 9; i++) bits.push({ x: b.sx + Math.cos(i * 0.7) * b.r, y: b.y + Math.sin(i * 0.7) * b.r, vx: Math.cos(i * 0.7) * 70, vy: Math.sin(i * 0.7) * 70 - 40, l: 1 });
      Object.assign(b, make());
    }
  });
  return stop;
}
