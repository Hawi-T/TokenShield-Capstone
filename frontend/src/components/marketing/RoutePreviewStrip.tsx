"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Check } from "lucide-react";

const CAPABILITY_BARS = [
  {
    label: "Semantic Cache",
    pct: 92,
    gradient: "from-blue-500 via-indigo-500 to-purple-500",
  },
  {
    label: "Loop Guard",
    pct: 78,
    gradient: "from-indigo-500 via-purple-500 to-rose-500",
  },
  {
    label: "PII Shield",
    pct: 94,
    gradient: "from-cyan-400 via-blue-500 to-indigo-500",
  },
  {
    label: "Auto Failover",
    pct: 65,
    gradient: "from-amber-400 via-orange-500 to-rose-400",
  },
];

const PIPELINE_STAGES = [
  { label: "Auth", x: 18, y: 76, color: "#F59E0B" },
  { label: "Filter", x: 64, y: 58, color: "#F59E0B" },
  { label: "Cache", x: 112, y: 68, color: "#EC4899" },
  { label: "Guard", x: 160, y: 82, color: "#F59E0B" },
  { label: "PII", x: 208, y: 50, color: "#EC4899" },
  { label: "Route", x: 256, y: 24, color: "#F43F5E" },
  { label: "Eval", x: 304, y: 42, color: "#EC4899" },
  { label: "Resp", x: 350, y: 26, color: "#10B981" },
];

const BENCHMARK_GROUPS = [
  { label: "Latency", exact: 68, kella: 42 },
  { label: "Token Cost", exact: 52, kella: 96 },
  { label: "Safety", exact: 24, kella: 54 },
  { label: "Cache Hits", exact: 84, kella: 68 },
];

const MINI_PLANS = [
  {
    name: "Indie",
    price: "$0",
    sub: "free tier",
    bullets: ["Tier-1 cache", "Mock & Ollama"],
  },
  {
    name: "Startup",
    price: "$49",
    sub: "per month",
    bullets: ["HNSW + Intent", "Loop breaker"],
  },
  {
    name: "Enterprise",
    price: "$199",
    sub: "custom caps",
    bullets: ["RBAC & audit", "SLA failover"],
  },
];

export function RoutePreviewStrip() {
  const prefersReduced = useReducedMotion();

  return (
    <section className="py-16 bg-transparent">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-10">
        {/* Section Heading */}
        <div className="flex flex-col items-start gap-2">
          <span className="inline-flex items-center px-3 py-0.5 rounded-full bg-surface border border-border font-mono text-[11px] uppercase tracking-widest text-on-surface-muted">
            Capabilities
          </span>
          <h2 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
            Explore the platform
          </h2>
        </div>

        {/* 2x2 Visual Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Card 1: Core Capabilities -> /features */}
          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35 }}
          >
            <Link
              href="/features"
              className="group h-full bg-[#111114]/80 backdrop-blur-md border border-border hover:border-primary/60 rounded-lg p-6 flex flex-col justify-between gap-5 transition-colors hover:bg-surface-elevated/80"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-headline text-headline-md text-on-surface">
                  Core Capabilities
                </h3>
                <ArrowRight
                  className="w-4 h-4 text-on-surface-muted group-hover:text-primary group-hover:translate-x-0.5 transition-all"
                  aria-hidden="true"
                />
              </div>

              <div className="flex flex-col gap-3.5">
                {CAPABILITY_BARS.map((bar) => (
                  <div key={bar.label} className="space-y-1.5">
                    <div className="flex items-center justify-between font-mono text-mono-sm">
                      <span className="text-on-surface-muted">{bar.label}</span>
                      <span className="text-on-surface tabular-nums">{bar.pct}%</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-canvas overflow-hidden border border-border-subtle">
                      <div
                        className={`h-full rounded-full bg-gradient-to-r ${bar.gradient}`}
                        style={{ width: `${bar.pct}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </Link>
          </motion.div>

          {/* Card 2: 8-Stage Pipeline -> /how-it-works */}
          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35, delay: 0.06 }}
          >
            <Link
              href="/how-it-works"
              className="group h-full bg-[#111114]/80 backdrop-blur-md border border-border hover:border-success/60 rounded-lg p-6 flex flex-col justify-between gap-5 transition-colors hover:bg-surface-elevated/80"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-headline text-headline-md text-on-surface">
                  8-Stage Pipeline
                </h3>
                <ArrowRight
                  className="w-4 h-4 text-on-surface-muted group-hover:text-success group-hover:translate-x-0.5 transition-all"
                  aria-hidden="true"
                />
              </div>

              <div className="bg-canvas border border-border-subtle rounded-md p-3">
                <svg viewBox="0 0 368 112" className="w-full h-36 overflow-visible" aria-hidden="true">
                  <defs>
                    <linearGradient id="pipeStroke" x1="0%" y1="0%" x2="100%" y2="0%">
                      <stop offset="0%" stopColor="#F59E0B" />
                      <stop offset="50%" stopColor="#EC4899" />
                      <stop offset="100%" stopColor="#10B981" />
                    </linearGradient>
                    <linearGradient id="pipeFill" x1="0%" y1="0%" x2="0%" y2="100%">
                      <stop offset="0%" stopColor="#EC4899" stopOpacity="0.28" />
                      <stop offset="100%" stopColor="#09090B" stopOpacity="0.0" />
                    </linearGradient>
                  </defs>

                  <line x1="12" y1="94" x2="356" y2="94" stroke="#27272A" strokeWidth="1" />

                  <path
                    d="M 18 76 C 40 66, 44 58, 64 58 C 88 58, 92 68, 112 68 C 136 68, 140 82, 160 82 C 184 82, 188 50, 208 50 C 232 50, 236 24, 256 24 C 280 24, 284 42, 304 42 C 324 42, 336 26, 350 26 L 350 94 L 18 94 Z"
                    fill="url(#pipeFill)"
                  />
                  <path
                    d="M 18 76 C 40 66, 44 58, 64 58 C 88 58, 92 68, 112 68 C 136 68, 140 82, 160 82 C 184 82, 188 50, 208 50 C 232 50, 236 24, 256 24 C 280 24, 284 42, 304 42 C 324 42, 336 26, 350 26"
                    fill="none"
                    stroke="url(#pipeStroke)"
                    strokeWidth="2.5"
                  />

                  {PIPELINE_STAGES.map((st) => (
                    <g key={st.label}>
                      <circle cx={st.x} cy={st.y} r="4" fill={st.color} />
                      <text
                        x={st.x}
                        y="108"
                        textAnchor="middle"
                        fill="#A1A1AA"
                        style={{ fontSize: "9px", fontFamily: "var(--font-jetbrains-mono), monospace" }}
                      >
                        {st.label}
                      </text>
                    </g>
                  ))}
                </svg>
              </div>
            </Link>
          </motion.div>

          {/* Card 3: Benchmarks -> /benchmarks */}
          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35, delay: 0.1 }}
          >
            <Link
              href="/benchmarks"
              className="group h-full bg-[#111114]/80 backdrop-blur-md border border-border hover:border-primary/60 rounded-lg p-6 flex flex-col justify-between gap-5 transition-colors hover:bg-surface-elevated/80"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-headline text-headline-md text-on-surface">Benchmarks</h3>
                <div className="flex items-center gap-3 font-mono text-[11px] text-on-surface-muted">
                  <span className="inline-flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full bg-blue-500" aria-hidden="true" />
                    Exact
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full bg-rose-500" aria-hidden="true" />
                    Kella | ኬላ
                  </span>
                  <ArrowRight
                    className="w-4 h-4 text-on-surface-muted group-hover:text-primary group-hover:translate-x-0.5 transition-all"
                    aria-hidden="true"
                  />
                </div>
              </div>

              <div className="bg-canvas border border-border-subtle rounded-md p-4">
                <div className="h-32 grid grid-cols-4 gap-3 items-end border-b border-border pb-2">
                  {BENCHMARK_GROUPS.map((grp) => (
                    <div key={grp.label} className="h-full flex items-end justify-center gap-2">
                      <div
                        className="w-4 rounded-t bg-gradient-to-t from-indigo-600 to-blue-400"
                        style={{ height: `${grp.exact}%` }}
                      />
                      <div
                        className="w-4 rounded-t bg-gradient-to-t from-amber-500 to-pink-500"
                        style={{ height: `${grp.kella}%` }}
                      />
                    </div>
                  ))}
                </div>
                <div className="grid grid-cols-4 gap-3 pt-2 text-center font-mono text-[11px] text-on-surface-muted">
                  {BENCHMARK_GROUPS.map((grp) => (
                    <span key={grp.label}>{grp.label}</span>
                  ))}
                </div>
              </div>
            </Link>
          </motion.div>

          {/* Card 4: Pricing & FAQ -> /pricing */}
          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 16 }}
            whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.35, delay: 0.16 }}
          >
            <Link
              href="/pricing"
              className="group h-full bg-surface border border-border hover:border-primary/60 rounded-lg p-6 flex flex-col justify-between gap-4 transition-colors hover:bg-surface-elevated/60"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-headline text-headline-md text-on-surface">
                  Pricing &amp; FAQ
                </h3>
                <ArrowRight
                  className="w-4 h-4 text-on-surface-muted group-hover:text-primary group-hover:translate-x-0.5 transition-all"
                  aria-hidden="true"
                />
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between font-mono text-[11px] text-on-surface-muted">
                  <span>Volume: 500K requests/mo</span>
                  <span className="text-primary">Simulated Tiers</span>
                </div>
                <div className="relative h-1.5 rounded-full bg-canvas border border-border-subtle">
                  <div className="h-full w-1/2 rounded-full bg-gradient-to-r from-indigo-500 to-rose-500" />
                  <span className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-3 h-3 rounded-full bg-on-surface border-2 border-rose-500" />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2.5">
                {MINI_PLANS.map((tier) => (
                  <div
                    key={tier.name}
                    className="bg-canvas border border-border-subtle rounded p-3 flex flex-col gap-1.5"
                  >
                    <span className="font-title text-body-sm font-semibold text-on-surface">
                      {tier.name}
                    </span>
                    <div className="flex items-baseline gap-1">
                      <span className="font-mono text-lg font-bold text-on-surface tabular-nums">
                        {tier.price}
                      </span>
                      <span className="font-mono text-[10px] text-on-surface-muted">
                        {tier.sub}
                      </span>
                    </div>
                    <ul className="space-y-1 pt-1">
                      {tier.bullets.map((b) => (
                        <li
                          key={b}
                          className="flex items-center gap-1 font-body text-[11px] text-on-surface-muted truncate"
                        >
                          <Check className="w-3 h-3 text-success shrink-0" aria-hidden="true" />
                          <span className="truncate">{b}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </Link>
          </motion.div>
        </div>

        {/* Final Gradient-Bordered CTA Banner */}
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 16 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.4 }}
          className="relative rounded-xl p-[1px] bg-gradient-to-r from-indigo-500/40 via-purple-500/35 to-amber-500/40"
        >
          <div className="rounded-[11px] bg-[#111114]/85 backdrop-blur-md px-6 py-7 sm:px-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
            <div className="space-y-2.5">
              <h2 className="font-headline text-2xl sm:text-3xl font-semibold text-on-surface">
                Ready to cut your LLM bill?
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">
                Swap one <code className="font-mono text-primary">base_url</code> line and protect
                every request in under 60 seconds.
              </p>
              <div className="inline-block px-3 py-1.5 rounded bg-canvas border border-border font-mono text-mono-sm text-on-surface-muted">
                base_url=&quot;http://localhost:8000/v1&quot;
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <Link
                href="/docs"
                className="px-4 py-2.5 rounded bg-surface-elevated border border-border font-label text-label-lg text-on-surface hover:bg-canvas transition-colors"
              >
                Read Quickstart
              </Link>
              <Link
                href="/signup"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded bg-gradient-to-r from-blue-500 via-indigo-500 to-rose-500 text-white font-label text-label-lg shadow-[0_0_26px_rgba(99,102,241,0.35)] hover:opacity-95 transition-opacity"
              >
                <span>Start Free</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
