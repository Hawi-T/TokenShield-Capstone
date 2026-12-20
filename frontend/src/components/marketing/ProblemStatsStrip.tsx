"use client";

import { motion, useReducedMotion } from "framer-motion";

export function ProblemStatsStrip() {
  const prefersReduced = useReducedMotion();

  const segments = 28;
  const filledSegments = Math.round(0.64 * segments);

  return (
    <section
      aria-label="The Cost of Unguarded AI"
      className="py-16 bg-transparent border-b border-border/80"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col items-center gap-8">
        <span className="inline-flex items-center px-3.5 py-1 rounded-full bg-surface border border-border font-mono text-[11px] uppercase tracking-widest text-on-surface-muted">
          The Cost of Unguarded AI
        </span>

        <div className="w-full grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
          {/* Card 1: 60% Radial Ring */}
          <motion.article
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35 }}
            className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg p-6 flex flex-col items-center text-center justify-between gap-4 hover:border-warning/40 transition-colors"
          >
            <div className="relative w-32 h-32 flex items-center justify-center">
              <svg viewBox="0 0 120 120" className="w-full h-full -rotate-90" aria-hidden="true">
                <defs>
                  <linearGradient id="ring60Grad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#F59E0B" />
                    <stop offset="100%" stopColor="#EC4899" />
                  </linearGradient>
                </defs>
                <circle
                  cx="60"
                  cy="60"
                  r="46"
                  fill="none"
                  stroke="#1E1E22"
                  strokeWidth="10"
                />
                <circle
                  cx="60"
                  cy="60"
                  r="46"
                  fill="none"
                  stroke="url(#ring60Grad)"
                  strokeWidth="10"
                  strokeLinecap="round"
                  strokeDasharray={2 * Math.PI * 46}
                  strokeDashoffset={2 * Math.PI * 46 * (1 - 0.6)}
                />
              </svg>
              <span className="absolute font-mono text-2xl font-bold text-on-surface tabular-nums">
                60%
              </span>
            </div>

            <div className="space-y-2">
              <p className="font-body text-body-md text-on-surface-muted">
                HTTP 429 rate-limit failures
              </p>
              <span className="inline-block font-mono text-[11px] px-2.5 py-0.5 rounded-full bg-warning-container/70 text-on-warning-container border border-warning/30">
                +12% peak burst
              </span>
            </div>
          </motion.article>

          {/* Card 2: $47,200 Semi-Circular Gauge */}
          <motion.article
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35, delay: 0.08 }}
            className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg p-6 flex flex-col items-center text-center justify-between gap-4 hover:border-error/40 transition-colors"
          >
            <div className="relative w-44 h-32 flex flex-col items-center justify-end pb-2">
              <svg viewBox="0 0 180 100" className="w-full h-24 overflow-visible" aria-hidden="true">
                <defs>
                  <linearGradient id="arc47kGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#EF4444" />
                    <stop offset="100%" stopColor="#FB7185" />
                  </linearGradient>
                </defs>
                <path
                  d="M 18 88 A 72 72 0 0 1 162 88"
                  fill="none"
                  stroke="#1E1E22"
                  strokeWidth="11"
                  strokeLinecap="round"
                />
                <path
                  d="M 18 88 A 72 72 0 0 1 142 38"
                  fill="none"
                  stroke="url(#arc47kGrad)"
                  strokeWidth="11"
                  strokeLinecap="round"
                />
              </svg>
              <span className="font-mono text-3xl font-bold text-error tabular-nums -mt-7">
                $47,200
              </span>
            </div>

            <div className="space-y-1">
              <p className="font-body text-body-md text-on-surface-muted">
                burned by one unguarded agent loop
              </p>
              <p className="font-mono text-[11px] text-on-surface-disabled">
                1.8M tokens across 11 days
              </p>
            </div>
          </motion.article>

          {/* Card 3: 64% Segmented Ring + Mini Sparkline */}
          <motion.article
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35, delay: 0.16 }}
            className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg p-6 flex flex-col items-center text-center justify-between gap-4 hover:border-primary/40 transition-colors"
          >
            <div className="relative w-32 h-32 flex items-center justify-center">
              <svg viewBox="0 0 120 120" className="w-full h-full" aria-hidden="true">
                {Array.from({ length: segments }).map((_, i) => {
                  const angle = (i / segments) * 360 - 90;
                  const rad = (angle * Math.PI) / 180;
                  const x1 = 60 + Math.cos(rad) * 41;
                  const y1 = 60 + Math.sin(rad) * 41;
                  const x2 = 60 + Math.cos(rad) * 51;
                  const y2 = 60 + Math.sin(rad) * 51;
                  const active = i < filledSegments;
                  const strokeColor = active
                    ? i < 10
                      ? "#38BDF8"
                      : "#6366F1"
                    : "#27272A";
                  return (
                    <line
                      key={i}
                      x1={x1}
                      y1={y1}
                      x2={x2}
                      y2={y2}
                      stroke={strokeColor}
                      strokeWidth="3.2"
                      strokeLinecap="round"
                    />
                  );
                })}
              </svg>
              <span className="absolute font-mono text-2xl font-bold text-on-surface tabular-nums">
                64%
              </span>
            </div>

            <div className="space-y-2 w-full flex flex-col items-center">
              <p className="font-body text-body-md text-on-surface-muted">
                cache hit rate vs ~18% exact
              </p>
              <svg viewBox="0 0 120 22" className="w-28 h-5" aria-hidden="true">
                <path
                  d="M 2 18 L 22 14 L 38 16 L 56 8 L 76 11 L 96 4 L 118 6"
                  fill="none"
                  stroke="#3B82F6"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
          </motion.article>
        </div>
      </div>
    </section>
  );
}
