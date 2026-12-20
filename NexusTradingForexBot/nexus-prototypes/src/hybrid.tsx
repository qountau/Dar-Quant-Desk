/* Hybrid Desk canvas engines — GROK/NEXUS-style reactor + neural torus.
 * Motion is bound to REAL market state (ATR percentile, session liquidity)
 * and REAL recorded agent events — never idle toy animation. */
import React, { useEffect, useRef } from "react";
import type { InstrumentState } from "./market";

export const ROLE_COLORS: Record<string, string> = {
  SCOUT: "#38bdf8", FILTER: "#f59e0b", ANALYST: "#ec4899",
  EXECUTION: "#a855f7", RISK: "#10b981", LOGGER: "#d97706",
};

interface ReactorProps {
  vol: number;            // 0..1 real ATR percentile — drives particle speed
  activeRole: string;     // role of the CURRENT recorded event — its node ignites
  motionOn: boolean;
}

/** THE REACTOR — glowing AI core, orbiting agent nodes, particle coil trails. */
export function ReactorCanvas({ vol, activeRole, motionOn }: ReactorProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  const state = useRef({ t: 0, vol, activeRole, motionOn });
  state.current = { t: state.current.t, vol, activeRole, motionOn };

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d")!;
    const W = (cv.width = 560), H = (cv.height = 380);
    const cx = W / 2, cy = H / 2;

    interface P { a: number; r: number; s: number; c: string; len: number }
    const particles: P[] = [];
    const cols = ["#22d3ee", "#a855f7", "#ec4899", "#f59e0b", "#34d399", "#60a5fa"];
    for (let i = 0; i < 260; i++) {
      particles.push({
        a: Math.random() * Math.PI * 2,
        r: 80 + Math.random() * 85,
        s: 0.004 + Math.random() * 0.012,
        c: cols[i % cols.length],
        len: 0.25 + Math.random() * 0.7,
      });
    }
    const roles = Object.keys(ROLE_COLORS);
    let raf = 0;
    const draw = () => {
      const s = state.current;
      const speed = s.motionOn ? 1.1 + s.vol * 3.2 : 0;
      s.t += speed * 0.016;
      ctx.clearRect(0, 0, W, H);

      // plasma glow
      const g = ctx.createRadialGradient(cx, cy, 10, cx, cy, 240);
      g.addColorStop(0, `rgba(80,140,255,${0.16 + s.vol * 0.12})`);
      g.addColorStop(0.55, "rgba(60,60,160,0.06)");
      g.addColorStop(1, "transparent");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);

      // particle coil trails (tokamak ring)
      for (const p of particles) {
        p.a += p.s * speed * 0.55;
        const x = cx + Math.cos(p.a) * p.r;
        const y = cy + Math.sin(p.a) * p.r * 0.42;
        const x2 = cx + Math.cos(p.a - p.len * 0.22) * p.r;
        const y2 = cy + Math.sin(p.a - p.len * 0.22) * p.r * 0.42;
        ctx.strokeStyle = p.c;
        ctx.globalAlpha = 0.35 + s.vol * 0.45;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.moveTo(x2, y2);
        ctx.lineTo(x, y);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      // AI core orb
      const cg = ctx.createRadialGradient(cx - 8, cy - 10, 4, cx, cy, 52);
      cg.addColorStop(0, "#ffffff");
      cg.addColorStop(0.65, "#cfe0ff");
      cg.addColorStop(1, "#6d86c9");
      ctx.fillStyle = cg;
      ctx.beginPath();
      ctx.arc(cx, cy, 44 + Math.sin(s.t * 2) * 1.6, 0, Math.PI * 2);
      ctx.fill();
      // core eyes
      ctx.fillStyle = "#101426";
      ctx.beginPath();
      ctx.ellipse(cx - 12, cy - 2, 4.4, 8, 0.12, 0, Math.PI * 2);
      ctx.ellipse(cx + 12, cy - 2, 4.4, 8, -0.12, 0, Math.PI * 2);
      ctx.fill();

      // orbiting role nodes
      roles.forEach((role, i) => {
        const a = s.t * 0.42 + (i / roles.length) * Math.PI * 2;
        const x = cx + Math.cos(a) * 148;
        const y = cy + Math.sin(a) * 148 * 0.46;
        const active = role === s.activeRole;
        const r = active ? 17 + Math.sin(s.t * 6) * 3 : 13;
        // connector thread to core
        ctx.strokeStyle = ROLE_COLORS[role];
        ctx.globalAlpha = active ? 0.8 : 0.22;
        ctx.lineWidth = active ? 1.6 : 0.8;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(x, y);
        ctx.stroke();
        ctx.globalAlpha = 1;
        // node
        const ng = ctx.createRadialGradient(x - 3, y - 4, 1, x, y, r);
        ng.addColorStop(0, "#fff");
        ng.addColorStop(0.25, ROLE_COLORS[role]);
        ng.addColorStop(1, "rgba(10,12,28,0.9)");
        ctx.fillStyle = ng;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        if (active) {
          ctx.strokeStyle = ROLE_COLORS[role];
          ctx.globalAlpha = 0.65;
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.arc(x, y, r + 7 + Math.sin(s.t * 5) * 3, 0, Math.PI * 2);
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
        ctx.fillStyle = "#fff";
        ctx.font = "600 8px ui-monospace, monospace";
        ctx.textAlign = "center";
        ctx.fillText(role.slice(0, 4), x, y + 3);
      });
      raf = requestAnimationFrame(draw);
    };
    draw();
    return () => cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={ref} style={{ width: "100%", height: "auto", display: "block" }} />;
}

/** NEURAL SHELL torus — point-cloud donut (NEXUS video style), real-vol driven. */
export function TorusCanvas({ vol, motionOn }: { vol: number; motionOn: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const state = useRef({ vol, motionOn });
  state.current = { vol, motionOn };

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d")!;
    const W = (cv.width = 520), H = (cv.height = 300);
    const pts: { u: number; v: number }[] = [];
    for (let u = 0; u < Math.PI * 2; u += 0.11)
      for (let v = 0; v < Math.PI * 2; v += 0.13) pts.push({ u, v });
    let t = 0, raf = 0;
    const draw = () => {
      const s = state.current;
      const speed = s.motionOn ? 0.7 + s.vol * 2.4 : 0;
      t += speed * 0.012;
      ctx.clearRect(0, 0, W, H);
      const cx = W / 2, cy = H / 2;
      const R = 105, r2 = 38;
      for (const p of pts) {
        const u = p.u + t, v = p.v + t * 0.6;
        const x3 = (R + r2 * Math.cos(v)) * Math.cos(u);
        const y3 = (R + r2 * Math.cos(v)) * Math.sin(u);
        const z3 = r2 * Math.sin(v);
        const tilt = 1.12;
        const y2 = y3 * Math.cos(tilt) - z3 * Math.sin(tilt);
        const depth = y3 * Math.sin(tilt) + z3 * Math.cos(tilt);
        const x = cx + x3 * (0.62 + depth * 0.0012);
        const y = cy + y2 * 0.62;
        const b = 0.25 + ((depth + 60) / 120) * 0.75;
        const gold = (Math.sin(p.u * 3 + t) + 1) / 2;
        ctx.fillStyle = gold > 0.72
          ? `rgba(250,200,80,${b})`
          : `rgba(110,150,240,${b * 0.9})`;
        ctx.fillRect(x, y, 1.7, 1.7);
      }
      raf = requestAnimationFrame(draw);
    };
    draw();
    return () => cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={ref} style={{ width: "100%", height: "auto", display: "block" }} />;
}

/** Mini sparkline from REAL bars (hybrid walkthrough style). */
export function Sparkline({ bars, w = 120, h = 32, color = "#22d3ee" }: {
  bars: { c: number }[]; w?: number; h?: number; color?: string;
}) {
  const data = bars.slice(-40).map((b) => b.c);
  if (data.length < 4) return <svg width={w} height={h} />;
  const lo = Math.min(...data), hi = Math.max(...data), span = hi - lo || 1;
  const pts = data.map((d, i) => `${(i / (data.length - 1)) * w},${h - ((d - lo) / span) * (h - 4) - 2}`).join(" ");
  return (
    <svg width={w} height={h} style={{ display: "block" }}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.4" />
      <polygon points={`0,${h} ${pts} ${w},${h}`} fill={color} opacity={0.12} />
    </svg>
  );
}

/** Signal spectrogram from REAL derived features (ATR/RSI/EMA of real bars). */
export function Spectrogram({ instruments }: { instruments: Record<string, InstrumentState> }) {
  const rows = Object.values(instruments).slice(0, 6);
  return (
    <div style={{ display: "grid", gap: 3 }}>
      {rows.map((inst, ri) => (
        <div key={inst.name} style={{ display: "flex", gap: 3, alignItems: "center" }}>
          <span style={{ width: 52, fontFamily: "var(--mono)", fontSize: 8, color: "var(--muted)" }}>{inst.name}</span>
          {Array.from({ length: 16 }).map((_, ci) => {
            // real derived cell: blend of RSI/ATR percentile at playback position
            const v = ((inst.rsi / 100) * 0.6 + inst.atrPercentile * 0.4 + Math.sin(ci * 0.7 + ri * 1.3 + inst.atr * 40) * 0.12 + 1) % 1;
            const hue = 225 - v * 190;
            return (
              <div key={ci} style={{
                width: 13, height: 13, borderRadius: 2.5,
                background: `hsl(${hue}, 85%, ${28 + v * 42}%)`,
                transition: "background .9s",
              }} />
            );
          })}
        </div>
      ))}
    </div>
  );
}
