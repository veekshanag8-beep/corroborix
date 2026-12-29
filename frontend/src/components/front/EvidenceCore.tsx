import { useEffect, useRef } from 'react';
import { still } from '../common/Motion';

/*
 * The front-page artwork, drawn live: a light inside faceted armour, fed by four kinds of evidence.
 * It leans towards the pointer, and a click breaks it open for a moment. It carries no data.
 */
type V = [number, number, number];
type RGB = readonly [number, number, number];

const DARK: RGB = [22, 19, 14];
const GOLD: RGB = [220, 171, 79];
const PALE: RGB = [255, 236, 184];
const mix = (a: RGB, b: RGB, t: number): RGB => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const css = (c: RGB, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = (v: V): V => { const l = Math.hypot(...v); return [v[0] / l, v[1] / l, v[2] / l]; };
const mid = (a: V, b: V): V => unit([a[0] + b[0], a[1] + b[1], a[2] + b[2]]);
/** Turn around the upright axis, then tilt towards the viewer. */
function turn([x, y, z]: V, ry: number, rx: number): V {
  const x1 = x * Math.cos(ry) + z * Math.sin(ry);
  const z1 = z * Math.cos(ry) - x * Math.sin(ry);
  return [x1, y * Math.cos(rx) - z1 * Math.sin(rx), y * Math.sin(rx) + z1 * Math.cos(rx)];
}

/** An icosahedron with every face split in four: 80 plates. */
const PLATES = (() => {
  const p = (1 + Math.sqrt(5)) / 2;
  const v = ([[-1, p, 0], [1, p, 0], [-1, -p, 0], [1, -p, 0], [0, -1, p], [0, 1, p], [0, -1, -p], [0, 1, -p], [p, 0, -1], [p, 0, 1], [-p, 0, -1], [-p, 0, 1]] as V[]).map(unit);
  const f = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  return f.flatMap(([i, j, k]) => {
    const [a, b, c] = [v[i], v[j], v[k]];
    const [ab, bc, ca] = [mid(a, b), mid(b, c), mid(c, a)];
    return [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]];
  }).map((tri, i) => ({ tri, n: unit([0, 1, 2].map((d) => tri[0][d] + tri[1][d] + tri[2][d]) as V), seed: (Math.sin(i * 127.1) * 43758.5) % 1 }));
})();

/** Boxes as [centre, half size, how golden]. */
type Box = [V, V, number];
const SOURCES: { name: string; side: -1 | 1; row: -1 | 1; boxes: Box[] }[] = [
  { name: 'Logs', side: -1, row: -1, boxes: [0, 1, 2, 3].map((i): Box => [[0, -27 + i * 18, 0], [30, 6, 22], i === 3 ? 1 : 0.15]) },
  { name: 'Metrics', side: 1, row: -1, boxes: [16, 30, 22, 40].map((h, i): Box => [[-30 + i * 20, h - 36, 0], [7, h, 9], i === 3 ? 1 : 0.2]) },
  { name: 'Traces', side: -1, row: 1, boxes: [[-8, 24, 30, 0.2], [6, 4, 22, 0.2], [16, -16, 14, 1]].map(([x, y, w, g]): Box => [[x, y, 0], [w, 7, 12], g]) },
  { name: 'Changes', side: 1, row: 1, boxes: [[[-9, -8, 0], [24, 24, 24], 0.12], [[26, 24, 10], [11, 11, 11], 1]] },
];
const SIDES: V[] = [[0, 1, 0], [0, -1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1]];
const LIGHT = unit([-0.45, 0.75, 0.6]);
const SHINE = unit([-0.25, 0.42, 0.95]);

export function EvidenceCore({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const g = canvas?.getContext?.('2d');
    if (!canvas || !g) return;
    const fixed = still();
    const font = getComputedStyle(canvas).fontFamily;
    let W = 0;
    let H = 0;
    let frame = 0;
    let shown = true;
    let clock = 2;
    let last = 0;
    let burst = 0; // how far the plates are thrown out
    let force = 0;
    const lean = { x: 0, y: 0, toX: 0, toY: 0 };
    const pointer = { x: -999, y: -999 };

    function path(points: [number, number][]) {
      g!.beginPath();
      points.forEach(([x, y], i) => (i ? g!.lineTo(x, y) : g!.moveTo(x, y)));
      g!.closePath();
    }
    function glow(x: number, y: number, r: number, c: RGB, a: number) {
      const fill = g!.createRadialGradient(x, y, 0, x, y, r);
      fill.addColorStop(0, css(c, a));
      fill.addColorStop(0.35, css(c, a * 0.38));
      fill.addColorStop(1, css(c, 0));
      g!.fillStyle = fill;
      g!.fillRect(x - r, y - r, r * 2, r * 2);
    }

    function draw() {
      const k = H / 400;
      const cx = W / 2;
      const cy = H * 0.5;
      const R = Math.min(118 * k, W * 0.24);
      const wide = Math.min(W * 0.385, 420 * k);
      const small = Math.min(1, W / (720 * k));
      g!.setTransform(canvas!.width / W, 0, 0, canvas!.height / H, 0, 0);
      g!.clearRect(0, 0, W, H);

      g!.globalCompositeOperation = 'lighter';
      glow(cx, cy, Math.min(H * 0.5, R * 1.7), GOLD, 0.45 + burst * 0.25);

      // Light running from each source into the core.
      SOURCES.forEach((s, i) => {
        const x = cx + s.side * wide;
        const y = cy + s.row * 98 * k;
        const near = Math.hypot(pointer.x - x, pointer.y - y) < 70 * k;
        const from = x - s.side * 46 * k * small;
        const bend = cx + s.side * wide * 0.48;
        const end = cx + s.side * R * 0.55;
        for (let line = -1; line <= 1; line++) {
          const y0 = y + line * 9 * k;
          const y1 = cy + s.row * 26 * k + line * 5 * k;
          g!.beginPath();
          g!.moveTo(from, y0);
          g!.bezierCurveTo(bend, y0, bend, y1, end, y1);
          g!.strokeStyle = css(GOLD, near ? 0.5 : 0.17);
          g!.lineWidth = line ? 0.8 : 1.3;
          g!.stroke();
          for (let n = 0; n < 3; n++) {
            const t = (clock * (near ? 0.42 : 0.24) + n / 3 + i * 0.13 + line * 0.11 + 1) % 1;
            for (let tail = 0; tail < 7; tail++) {
              const q = Math.max(0, t - tail * 0.012);
              const m = 1 - q;
              const px = m ** 3 * from + 3 * m * m * q * bend + 3 * m * q * q * bend + q ** 3 * end;
              const py = m ** 3 * y0 + 3 * m * m * q * y0 + 3 * m * q * q * y1 + q ** 3 * y1;
              g!.fillStyle = css(PALE, (1 - tail / 7) * 0.85 * Math.min(1, q * 8));
              g!.beginPath();
              g!.arc(px, py, (2.3 - tail * 0.24) * k, 0, 7);
              g!.fill();
            }
          }
        }
      });
      g!.globalCompositeOperation = 'source-over';

      // The evidence itself.
      SOURCES.forEach((s, i) => {
        const x = cx + s.side * wide;
        const y = cy + s.row * 98 * k + (fixed ? 0 : Math.sin(clock * 0.9 + i * 1.7) * 5 * k);
        const near = Math.hypot(pointer.x - x, pointer.y - y) < 70 * k;
        const size = k * small * (near ? 1.14 : 1);
        const ry = -s.side * 0.6 + lean.x * 0.5 + Math.sin(clock * 0.5 + i) * 0.12;
        const rx = 0.5 + lean.y * 0.3;
        glow(x, y + 4 * k, 72 * size, GOLD, near ? 0.3 : 0.12);
        const placed = s.boxes.map((b) => ({ b, at: turn(b[0], ry, rx) })).sort((a, b) => a.at[2] - b.at[2]);
        for (const { b: [c, h, gold] } of placed) {
          for (const n of SIDES) {
            const facing = turn(n, ry, rx);
            if (facing[2] <= 0.01) continue;
            const axis = n.findIndex((v) => v !== 0);
            const [u, v] = [0, 1, 2].filter((d) => d !== axis);
            const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]): [number, number] => {
              const p: V = [...c];
              p[axis] += n[axis] * h[axis];
              p[u] += a * h[u];
              p[v] += b * h[v];
              const q = turn(p, ry, rx);
              return [x + q[0] * size, y - q[1] * size];
            });
            const lit = Math.max(0, dot(facing, LIGHT));
            path(corners);
            g!.fillStyle = css(mix(DARK, mix(GOLD, PALE, lit * lit * 0.5), 0.08 + lit * (0.18 + gold * 0.72) + gold * 0.16));
            g!.fill();
            g!.strokeStyle = css(PALE, 0.22 + gold * 0.3 + (near ? 0.25 : 0));
            g!.lineWidth = 0.8;
            g!.stroke();
          }
        }
        g!.font = `600 ${Math.max(11, 14 * k)}px ${font}`;
        g!.textAlign = 'center';
        g!.fillStyle = near ? css(PALE) : 'rgba(200,194,183,1)';
        g!.fillText(s.name, x, y + 66 * k * Math.max(small, 0.8));
      });

      // The core: far plates, the light, then near plates with light in the gaps.
      const ry = clock * 0.22 + lean.x * 0.7;
      const rx = 0.32 + lean.y * 0.5;
      const plates = PLATES.map((p) => ({ p, n: turn(p.n, ry, rx) })).sort((a, b) => a.n[2] - b.n[2]);
      let lamp = false;
      const light = () => {
        lamp = true;
        g!.globalCompositeOperation = 'lighter';
        const beat = 1 + Math.sin(clock * 2.1) * 0.06;
        glow(cx, cy, R * 1.12 * beat, GOLD, 0.95);
        glow(cx, cy, R * 0.6 * beat, PALE, 1);
        g!.globalCompositeOperation = 'source-over';
      };
      for (const { p, n } of plates) {
        if (!lamp && n[2] > 0) light();
        const out = 1.03 + Math.sin(clock * 1.1 + p.seed * 9) * 0.025 + burst * (0.5 + Math.abs(p.seed) * 0.9);
        const points = p.tri.map((v): [number, number] => {
          const q: V = [0, 1, 2].map((d) => p.n[d] * out + (v[d] - p.n[d]) * 0.9) as V;
          const r = turn(q, ry, rx);
          const far = 3.6 / (3.6 - r[2]);
          return [cx + r[0] * R * far, cy - r[1] * R * far];
        });
        path(points);
        const lit = Math.max(0, dot(n, LIGHT));
        const shine = Math.max(0, dot(n, SHINE)) ** 22;
        const live = Math.max(0, Math.sin(clock * 0.8 + p.seed * 40)) ** 14; // a plate lights up now and then
        if (n[2] > 0) {
          const rim = (1 - n[2]) ** 2.5;
          g!.fillStyle = css(mix(mix(DARK, GOLD, Math.min(1, 0.05 + lit ** 1.8 * 0.55 + rim * 0.4 + live * 0.6)), PALE, Math.min(1, shine * 0.75 + live * 0.25)), 0.93);
        } else g!.fillStyle = css(mix(DARK, GOLD, 0.35 + -n[2] * 0.35), 0.9);
        g!.fill();
        g!.strokeStyle = css(PALE, n[2] > 0 ? 0.3 + shine * 0.6 : 0.15);
        g!.lineWidth = 0.9;
        g!.stroke();
      }

      // Sparks around it.
      g!.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 34; i++) {
        const a = i * 2.4 + clock * (0.1 + (i % 5) * 0.03);
        const d = R * (1.25 + (i % 7) * 0.11 + burst * 0.8);
        const z = Math.sin(a);
        g!.fillStyle = css(PALE, 0.18 + 0.4 * ((z + 1) / 2) * (0.6 + 0.4 * Math.sin(clock * 2 + i)));
        g!.beginPath();
        g!.arc(cx + Math.cos(a) * d, cy + Math.sin(i * 5.1) * R * 1.05 + z * 14 * k, (0.7 + (z + 1) * 0.6) * k, 0, 7);
        g!.fill();
      }
      g!.globalCompositeOperation = 'source-over';
    }

    function tick(now: number) {
      const dt = Math.min(0.05, (now - last) / 1000 || 0);
      last = now;
      clock += dt;
      lean.x += (lean.toX - lean.x) * Math.min(1, dt * 4);
      lean.y += (lean.toY - lean.y) * Math.min(1, dt * 4);
      force += (-burst * 34 - force * 6.5) * dt; // a spring pulls the plates back
      burst = Math.max(-0.04, burst + force * dt);
      draw();
      frame = requestAnimationFrame(tick);
    }
    const run = () => {
      cancelAnimationFrame(frame);
      if (!fixed && shown) { last = performance.now(); frame = requestAnimationFrame(tick); }
    };
    const size = () => {
      const box = canvas.getBoundingClientRect();
      if (!box.width || !box.height) return;
      [W, H] = [box.width, box.height];
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      draw();
    };
    const move = (e: PointerEvent) => {
      const box = canvas.getBoundingClientRect();
      pointer.x = e.clientX - box.left;
      pointer.y = e.clientY - box.top;
      lean.toX = Math.max(-1, Math.min(1, (pointer.x - box.width / 2) / (window.innerWidth / 2)));
      lean.toY = Math.max(-1, Math.min(1, (pointer.y - box.height / 2) / 400));
    };
    const hit = () => { if (Math.hypot(pointer.x - W / 2, pointer.y - H / 2) < H * 0.36) force = 9; };
    size();
    run();
    const resized = new ResizeObserver(size);
    resized.observe(canvas);
    const seen = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([e]) => { shown = e.isIntersecting; run(); }) : null;
    seen?.observe(canvas);
    if (!fixed) {
      window.addEventListener('pointermove', move, { passive: true });
      canvas.addEventListener('pointerdown', move);
      canvas.addEventListener('click', hit);
    }
    return () => {
      cancelAnimationFrame(frame);
      resized.disconnect();
      seen?.disconnect();
      window.removeEventListener('pointermove', move);
      canvas.removeEventListener('pointerdown', move);
      canvas.removeEventListener('click', hit);
    };
  }, []);
  return <canvas ref={ref} role="img" aria-label="A glowing gold core in dark armour, fed by logs, metrics, traces and changes" className={className} />;
}
