import { useEffect, useRef } from "react";

/* Glowing lotus bouquet (canvas 2D, React + TypeScript, no extra packages).
   Look: translucent layered petals with veins, white fuzzy rim light, warm stamens,
   and a multi-level bloom pass (scene is blurred at 1/4, 1/8, 1/16 size and added back). */

type Row = { n: number; len: number; spread: number; wf: number; bend: number; a: string; b: string; c: string };
const LOTUS: Row[] = [
  { n: 8, len: 1.0, spread: 1.38, wf: 0.4, bend: 0.2, a: "#fff1f7", b: "#ff86bd", c: "#dc2c7c" },
  { n: 7, len: 0.93, spread: 1.15, wf: 0.4, bend: 0.08, a: "#fff3f8", b: "#ff97c6", c: "#e5398a" },
  { n: 6, len: 0.84, spread: 0.85, wf: 0.38, bend: -0.04, a: "#fff7fa", b: "#ffadd0", c: "#f0559a" },
  { n: 5, len: 0.72, spread: 0.5, wf: 0.34, bend: -0.14, a: "#fffaf6", b: "#ffc4dc", c: "#f77bb0" },
];
const BUD: Row[] = [{ n: 5, len: 1, spread: 0.3, wf: 0.3, bend: -0.05, a: "#d6ec9c", b: "#ffb2d4", c: "#ee4f98" }];

type Petal = { row: number; th: number; seed: number; hairs: number[][] };
type Flower = {
  x: number; y: number; len: number; rot: number; phase: number;
  rows: Row[]; petals: Petal[]; open: boolean; stamens: number[][];
};
type Mote = { x: number; y: number; v: number; p: number; r: number };

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeFlower(x: number, y: number, len: number, rot: number, rows: Row[], open: boolean, seed: number): Flower {
  const r = rng(seed);
  const petals: Petal[] = [];
  rows.forEach((row, ri) => {
    const rowPetals: Petal[] = [];
    for (let i = 0; i < row.n; i++) {
      const th = row.spread * (((i + 0.5) / row.n) * 2 - 1) + (r() - 0.5) * 0.1;
      const hairs: number[][] = [];
      for (let k = 0; k < 34; k++) hairs.push([0.15 + r() * 0.85, r() < 0.5 ? -1 : 1, 0.01 + r() * 0.025, r() - 0.5]);
      rowPetals.push({ row: ri, th, seed: r() * 10, hairs });
    }
    rowPetals.sort((a, b) => Math.abs(b.th) - Math.abs(a.th)); // outer ones first, centre ones in front
    petals.push(...rowPetals);
  });
  const stamens = Array.from({ length: 30 }, () => [(r() * 2 - 1) * 1.2, 0.1 + r() * 0.1, r() * 6.3]);
  return { x, y, len, rot, phase: r() * 6.3, rows, petals, open, stamens };
}

function drawPetal(ctx: CanvasRenderingContext2D, row: Row, p: Petal, L: number, t: number, open: number) {
  const th = p.th * (0.9 + 0.14 * open) + Math.sin(t * 0.7 + p.seed) * 0.025 + Math.sin(t * 0.31 + p.seed * 3) * 0.015;
  const bend = (row.bend + Math.sin(t * 0.5 + p.seed) * 0.03) * Math.tanh(th * 3);
  const len = L * row.len;
  const hw = (u: number) => row.wf * len * Math.pow(Math.sin(Math.PI * Math.pow(u, 0.8)), 0.85);
  const px = (u: number) => bend * len * u * u;
  const py = (u: number) => -u * len;

  ctx.save();
  ctx.rotate(th);

  const N = 22;
  const path = new Path2D();
  path.moveTo(0, 0);
  for (let i = 1; i <= N; i++) path.lineTo(px(i / N) - hw(i / N), py(i / N));
  for (let i = N - 1; i >= 0; i--) path.lineTo(px(i / N) + hw(i / N), py(i / N));
  path.closePath();

  // body colour: pale base -> pink -> deep tip, slightly translucent so layers show through
  const g = ctx.createLinearGradient(0, 0, px(1), py(1));
  g.addColorStop(0, row.a);
  g.addColorStop(0.45, row.b);
  g.addColorStop(1, row.c);
  ctx.globalAlpha = 0.93;
  ctx.fillStyle = g;
  ctx.fill(path);
  ctx.globalAlpha = 1;

  // soft sheen across the width gives the petal a rounded, curved feel
  const sh = ctx.createLinearGradient(px(0.5) - hw(0.5), 0, px(0.5) + hw(0.5), 0);
  sh.addColorStop(0, "rgba(255,255,255,0)");
  sh.addColorStop(0.5, "rgba(255,255,255,0.2)");
  sh.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = sh;
  ctx.fill(path);

  // fine veins
  for (let pass = 0; pass < 2; pass++) {
    ctx.strokeStyle = pass ? "rgba(255,255,255,0.17)" : "rgba(130,10,70,0.14)";
    ctx.lineWidth = Math.max(0.5, L * 0.0025);
    ctx.beginPath();
    for (let v = -0.75 + pass * 0.1; v <= 0.76; v += 0.2) {
      for (let i = 1; i <= 14; i++) {
        const u = 0.04 + (i / 14) * 0.93;
        const x = px(u) + v * hw(u), y = py(u);
        if (i === 1) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
    }
    ctx.stroke();
  }

  // white rim light (wide faint + thin bright; the bloom pass turns this into a glow)
  ctx.lineJoin = "round";
  ctx.strokeStyle = "rgba(255,200,235,0.14)";
  ctx.lineWidth = L * 0.016;
  ctx.stroke(path);
  ctx.strokeStyle = "rgba(255,238,248,0.8)";
  ctx.lineWidth = Math.max(0.8, L * 0.0045);
  ctx.stroke(path);

  // fuzzy white hairs along the edge, like in the reel
  ctx.strokeStyle = "rgba(255,240,250,0.7)";
  ctx.lineWidth = Math.max(0.5, L * 0.002);
  ctx.beginPath();
  for (const [u, s, hl, d] of p.hairs) {
    const x = px(u) + s * hw(u), y = py(u);
    ctx.moveTo(x, y);
    ctx.lineTo(x + s * hl * len + d * 0.01 * len, y - hl * len * 0.5);
  }
  ctx.stroke();

  ctx.restore();
}

function drawCenter(ctx: CanvasRenderingContext2D, f: Flower, L: number, t: number) {
  const cy = -L * 0.3;
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  for (const [a, l, ph] of f.stamens) {
    const ang = a + Math.sin(t * 1.3 + ph) * 0.05;
    const x0 = Math.sin(a) * L * 0.1;
    const x1 = x0 + Math.sin(ang) * L * l * 1.2;
    const y1 = cy - Math.cos(ang) * L * l * 1.6;
    ctx.strokeStyle = "rgba(255,225,120,0.75)";
    ctx.lineWidth = Math.max(0.8, L * 0.006);
    ctx.beginPath();
    ctx.moveTo(x0, cy);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.fillStyle = "rgba(255,240,170,0.95)";
    ctx.beginPath();
    ctx.arc(x1, y1, L * 0.009, 0, 6.3);
    ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over";

  // seed pod
  const g = ctx.createRadialGradient(0, cy - L * 0.03, 0, 0, cy, L * 0.13);
  g.addColorStop(0, "#e8f08a");
  g.addColorStop(0.7, "#a9c94e");
  g.addColorStop(1, "#5f8a2e");
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.ellipse(0, cy, L * 0.12, L * 0.07, 0, 0, 6.3);
  ctx.fill();
  ctx.fillStyle = "rgba(60,80,20,0.7)";
  ctx.beginPath();
  for (const [dx, dy] of [[0, 0], [-0.5, 0], [0.5, 0], [-0.25, -0.4], [0.25, -0.4], [-0.25, 0.4], [0.25, 0.4]]) {
    const x = dx * L * 0.14, y = cy + dy * L * 0.06;
    ctx.moveTo(x + L * 0.011, y);
    ctx.arc(x, y, L * 0.011, 0, 6.3);
  }
  ctx.fill();
}

function drawFlower(ctx: CanvasRenderingContext2D, f: Flower, X: number, Y: number, W: number, t: number) {
  const L = f.len * W;
  const open = 0.5 + 0.5 * Math.sin(t * 0.45 + f.phase); // slow breathing: petals open/close a little
  ctx.save();
  ctx.translate(X, Y);
  ctx.rotate(f.rot + Math.sin(t * 0.5 + f.phase) * 0.035 + Math.sin(t * 0.23 + f.phase * 2) * 0.02);
  const s = 1 + 0.025 * open;
  ctx.scale(s, s);

  // warm glow behind the whole flower
  ctx.globalCompositeOperation = "lighter";
  const g = ctx.createRadialGradient(0, -L * 0.45, 0, 0, -L * 0.45, L * 1.15);
  g.addColorStop(0, "rgba(255,90,170,0.28)");
  g.addColorStop(1, "rgba(255,90,170,0)");
  ctx.fillStyle = g;
  ctx.fillRect(-L * 1.4, -L * 1.7, L * 2.8, L * 2.4);
  ctx.globalCompositeOperation = "source-over";

  let centreDone = !f.open;
  for (const p of f.petals) {
    if (!centreDone && p.row >= 2) {
      drawCenter(ctx, f, L, t);
      centreDone = true;
    }
    drawPetal(ctx, f.rows[p.row], p, L, t, open);
  }
  ctx.restore();
}

function stem(ctx: CanvasRenderingContext2D, x: number, y: number, W: number, H: number, t: number, ph: number) {
  const sw = Math.sin(t * 0.5 + ph) * W * 0.01;
  ctx.lineCap = "round";
  const line = (lw: number, col: string, dx: number) => {
    ctx.strokeStyle = col;
    ctx.lineWidth = lw;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.bezierCurveTo(x + sw, y + H * 0.2, W * 0.5 + (x - W * 0.5) * 0.4 + sw + dx, H * 0.7, W * 0.5, H * 0.97);
    ctx.stroke();
  };
  line(W * 0.014, "#1c5a2c", 0);
  line(W * 0.005, "rgba(150,220,130,0.55)", -W * 0.002);
}

function render(ctx: CanvasRenderingContext2D, w: number, h: number, t: number, flowers: Flower[], motes: Mote[]) {
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, w, h);

  const W = Math.min(w, h * 0.75), H = h;
  ctx.save();
  ctx.translate(w / 2, h / 2);
  const z = 1 + 0.02 * Math.sin(t * 0.12); // slow camera drift
  ctx.scale(z, z);
  ctx.translate(-W / 2, -H / 2);

  const pos = (f: Flower): [number, number] => [f.x * W + Math.sin(t * 0.7 + f.phase) * 0.006 * W, f.y * H];

  // water ripples at the base of the stems
  ctx.globalCompositeOperation = "lighter";
  for (let i = 0; i < 3; i++) {
    const k = (t * 0.18 + i / 3) % 1;
    ctx.strokeStyle = `rgba(190,220,255,${(1 - k) * 0.35})`;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.ellipse(W * 0.5, H * 0.97, W * (0.05 + 0.35 * k), W * (0.012 + 0.08 * k), 0, 0, 6.3);
    ctx.stroke();
  }
  ctx.globalCompositeOperation = "source-over";

  for (const f of flowers) stem(ctx, ...pos(f), W, H, t, f.phase);
  for (const f of flowers) drawFlower(ctx, f, ...pos(f), W, t);

  // floating light motes
  ctx.globalCompositeOperation = "lighter";
  for (const m of motes) {
    const y = (((m.y - t * m.v) % 1) + 1) % 1;
    const x = m.x + Math.sin(t * 0.6 + m.p) * 0.03;
    const a = 0.25 + 0.5 * Math.abs(Math.sin(t * 1.1 + m.p * 4));
    ctx.fillStyle = `rgba(255,${190 + Math.floor(m.p * 8)},230,${a})`;
    ctx.beginPath();
    ctx.arc(x * W, y * H * 0.95, m.r * W * 0.0025, 0, 6.3);
    ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over";
  ctx.restore();
}

export default function App() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const cv = ref.current;
    const ctx = cv?.getContext("2d");
    if (!cv || !ctx) return;

    // small side lotuses and the bud first, big hero lotus last (in front)
    const flowers = [
      makeFlower(0.24, 0.43, 0.19, -0.3, LOTUS, true, 5),
      makeFlower(0.79, 0.37, 0.17, 0.32, LOTUS, true, 9),
      makeFlower(0.63, 0.18, 0.09, 0.15, BUD, false, 3),
      makeFlower(0.5, 0.64, 0.32, 0, LOTUS, true, 1),
    ];
    const r = rng(7);
    const motes: Mote[] = Array.from({ length: 70 }, () => ({
      x: r(), y: r(), v: 0.01 + r() * 0.03, p: r() * 6.28, r: 0.6 + r() * 1.0,
    }));

    const scene = document.createElement("canvas");
    const sctx = scene.getContext("2d");
    const mips = [1, 2, 3, 4].map(() => document.createElement("canvas"));
    const mctx = mips.map((m) => m.getContext("2d"));
    if (!sctx || mctx.some((c) => !c)) return;

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, dpr = 1, raf = 0;

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      cv.width = scene.width = Math.round(w * dpr);
      cv.height = scene.height = Math.round(h * dpr);
      mips.forEach((m, i) => {
        m.width = Math.max(1, Math.ceil(cv.width / 2 ** (i + 1)));
        m.height = Math.max(1, Math.ceil(cv.height / 2 ** (i + 1)));
      });
    };

    const frame = (ms: number) => {
      const t = still ? 3 : ms / 1000;
      sctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      render(sctx, w, h, t, flowers, motes);

      // bloom: repeatedly halve the scene, then add the small versions back on top, scaled up
      let src: HTMLCanvasElement = scene;
      mips.forEach((m, i) => {
        const c = mctx[i]!;
        c.imageSmoothingEnabled = true;
        c.imageSmoothingQuality = "high";
        c.drawImage(src, 0, 0, m.width, m.height);
        src = m;
      });

      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = "source-over";
      ctx.globalAlpha = 1;
      ctx.drawImage(scene, 0, 0);
      ctx.globalCompositeOperation = "lighter";
      [0.55, 0.5, 0.45].forEach((a, i) => {
        ctx.globalAlpha = a;
        ctx.drawImage(mips[i + 1], 0, 0, cv.width, cv.height);
      });
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";

      raf = requestAnimationFrame(frame);
    };

    resize();
    window.addEventListener("resize", resize);
    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <canvas
      ref={ref}
      style={{ position: "fixed", inset: 0, width: "100%", height: "100%", display: "block", background: "#000" }}
    />
  );
}
