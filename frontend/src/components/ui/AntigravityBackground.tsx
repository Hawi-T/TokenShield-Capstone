"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "framer-motion";
import { cn } from "@/lib/utils";

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  baseVx: number;
  baseVy: number;
  size: number;
  alpha: number;
  depth: number;
  color: string;
  isCapsule: boolean;
  angle: number;
}

const PARTICLE_COLORS = [
  "59, 130, 246", // #3B82F6
  "139, 92, 246", // #8B5CF6
  "236, 72, 153", // #EC4899
  "250, 250, 250", // #FAFAFA
];

interface AntigravityBackgroundProps {
  intensity?: number;
  className?: string;
}

export function AntigravityBackground({
  intensity = 1,
  className,
}: AntigravityBackgroundProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const prefersReduced = useReducedMotion();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let animId = 0;
    let isHidden = document.hidden;

    const isTouchOrSmall =
      width < 768 || window.matchMedia("(pointer: coarse)").matches;
    const count = isTouchOrSmall ? 35 : 78;

    const pointer = { x: -9999, y: -9999, active: false };

    const createParticles = (): Particle[] =>
      Array.from({ length: count }, () => {
        const depth = 0.4 + Math.random() * 0.6;
        const baseVx = (Math.random() - 0.5) * 0.22 * depth;
        const baseVy = -(0.14 + Math.random() * 0.28) * depth;
        return {
          x: Math.random() * width,
          y: Math.random() * height,
          vx: baseVx,
          vy: baseVy,
          baseVx,
          baseVy,
          size: 1 + depth * 2,
          alpha: (0.15 + Math.random() * 0.4) * intensity,
          depth,
          color: PARTICLE_COLORS[Math.floor(Math.random() * PARTICLE_COLORS.length)],
          isCapsule: Math.random() > 0.68,
          angle: Math.random() * Math.PI,
        };
      });

    let particles = createParticles();

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const drawFrame = (stepMotion: boolean) => {
      ctx.clearRect(0, 0, width, height);

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];

        if (stepMotion) {
          if (pointer.active && !isTouchOrSmall) {
            const dx = p.x - pointer.x;
            const dy = p.y - pointer.y;
            const distSq = dx * dx + dy * dy;
            const radius = 145;
            if (distSq > 1 && distSq < radius * radius) {
              const dist = Math.sqrt(distSq);
              const force = ((radius - dist) / radius) * 0.36 * p.depth;
              const nx = dx / dist;
              const ny = dy / dist;
              // Gentle outward repulsion + subtle tangential orbit
              p.vx += nx * force - ny * force * 0.25;
              p.vy += ny * force + nx * force * 0.25;
            }
          }

          // Ease back toward weightless zero-gravity drift
          p.vx += (p.baseVx - p.vx) * 0.04;
          p.vy += (p.baseVy - p.vy) * 0.04;
          p.x += p.vx;
          p.y += p.vy;

          // Seamless screen-edge wrap
          if (p.y < -16) p.y = height + 16;
          if (p.y > height + 16) p.y = -16;
          if (p.x < -16) p.x = width + 16;
          if (p.x > width + 16) p.x = -16;
        }

        // Faint hairline streaks between nearby particles near cursor
        if (!isTouchOrSmall && pointer.active) {
          const pdx = p.x - pointer.x;
          const pdy = p.y - pointer.y;
          if (pdx * pdx + pdy * pdy < 190 * 190) {
            for (let j = i + 1; j < particles.length; j++) {
              const q = particles[j];
              const dx = p.x - q.x;
              const dy = p.y - q.y;
              const d2 = dx * dx + dy * dy;
              if (d2 < 96 * 96) {
                const lineAlpha = (1 - Math.sqrt(d2) / 96) * 0.14 * intensity;
                ctx.beginPath();
                ctx.moveTo(p.x, p.y);
                ctx.lineTo(q.x, q.y);
                ctx.strokeStyle = `rgba(139, 92, 246, ${lineAlpha.toFixed(3)})`;
                ctx.lineWidth = 0.75;
                ctx.stroke();
              }
            }
          }
        }

        ctx.fillStyle = `rgba(${p.color}, ${p.alpha.toFixed(3)})`;
        if (p.isCapsule) {
          ctx.save();
          ctx.translate(p.x, p.y);
          ctx.rotate(p.angle);
          ctx.beginPath();
          ctx.roundRect(-p.size * 1.4, -p.size * 0.45, p.size * 2.8, p.size * 0.9, p.size * 0.45);
          ctx.fill();
          ctx.restore();
        } else {
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.size * 0.7, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    };

    const tick = () => {
      if (!isHidden) {
        drawFrame(true);
        animId = window.requestAnimationFrame(tick);
      }
    };

    const handlePointerMove = (e: PointerEvent) => {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
    };

    const handlePointerLeave = () => {
      pointer.active = false;
    };

    const handleVisibilityChange = () => {
      isHidden = document.hidden;
      if (!isHidden && !prefersReduced) {
        window.cancelAnimationFrame(animId);
        animId = window.requestAnimationFrame(tick);
      }
    };

    const handleResize = () => {
      resize();
      particles = createParticles();
      if (prefersReduced) {
        drawFrame(false);
      }
    };

    resize();

    if (prefersReduced) {
      drawFrame(false);
    } else {
      animId = window.requestAnimationFrame(tick);
      window.addEventListener("pointermove", handlePointerMove, { passive: true });
      window.addEventListener("pointerleave", handlePointerLeave, { passive: true });
      document.addEventListener("visibilitychange", handleVisibilityChange);
    }
    window.addEventListener("resize", handleResize);

    return () => {
      window.cancelAnimationFrame(animId);
      window.removeEventListener("resize", handleResize);
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerleave", handlePointerLeave);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [intensity, prefersReduced]);

  return (
    <div
      aria-hidden="true"
      className={cn(
        "pointer-events-none fixed inset-0 z-0 overflow-hidden",
        className
      )}
      style={{
        background:
          "linear-gradient(180deg, #09090B 0%, #0D0B18 52%, #131024 100%)",
      }}
    >
      {/* Ultra-slow drifting radial ambient glow orbs */}
      <div
        className={cn(
          "absolute -top-32 -left-24 w-[520px] h-[520px] rounded-full bg-[#3B82F6]/10 blur-[120px]",
          !prefersReduced && "animate-pulse"
        )}
      />
      <div
        className={cn(
          "absolute top-1/3 -right-28 w-[560px] h-[560px] rounded-full bg-[#8B5CF6]/10 blur-[130px]",
          !prefersReduced && "animate-pulse"
        )}
      />
      <div
        className="absolute -bottom-32 left-1/3 w-[480px] h-[480px] rounded-full bg-[#EC4899]/[0.06] blur-[130px]"
      />

      <canvas ref={canvasRef} className="absolute inset-0 block w-full h-full" />
    </div>
  );
}
