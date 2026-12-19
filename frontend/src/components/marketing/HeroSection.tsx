"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowRight,
  Cpu,
  Database,
  Gauge,
  Lock,
  Play,
  RefreshCw,
  ShieldCheck,
  Terminal,
} from "lucide-react";

const PIPELINE_NODES = [
  { id: "client", label: "Client App", sub: "OpenAI SDK", icon: Terminal },
  { id: "security", label: "Security & PII", sub: "Stage 1", icon: Lock },
  { id: "bucket", label: "Token Bucket", sub: "Redis Lua", icon: Gauge },
  { id: "loop", label: "Loop Detector", sub: "<= 3 turns", icon: RefreshCw },
  { id: "cache", label: "HNSW Cache", sub: "Intent Check", icon: Database },
  { id: "router", label: "LLM Router", sub: "Failover", icon: Cpu },
];

interface HeroScenario {
  id: string;
  badge: string;
  tone: "success" | "error" | "primary";
  stopStageIndex: number;
  prompt: string;
  metricLeft: string;
  metricRight: string;
}

const HERO_SCENARIOS: HeroScenario[] = [
  {
    id: "hit",
    badge: "CACHE HIT • 34ms • $0.00",
    tone: "success",
    stopStageIndex: 4,
    prompt: '"How do I open a Stripe billing portal session in Node.js?"',
    metricLeft: "Tier-2 HNSW + Intent Verified (sim 0.95)",
    metricRight: "Saved $0.0042 • Upstream skipped",
  },
  {
    id: "loop",
    badge: "LOOP HALTED • 3/3",
    tone: "error",
    stopStageIndex: 3,
    prompt: 'tool_call: fetch_invoice(id="inv_9921") — attempt 3',
    metricLeft: "Semantic Loop Circuit Breaker Tripped (4.1ms)",
    metricRight: "Prevented runaway billing burst",
  },
  {
    id: "failover",
    badge: "429 FAILOVER • Ollama",
    tone: "primary",
    stopStageIndex: 5,
    prompt: '"Generate concurrent PostgreSQL index migration SQL"',
    metricLeft: "Primary HTTP 429 -> Circuit OPEN -> Fallback Healthy",
    metricRight: "Zero dropped requests • 640ms",
  },
];

export function HeroSection() {
  const prefersReduced = useReducedMotion();
  const [scenarioIdx, setScenarioIdx] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setScenarioIdx((prev) => (prev + 1) % HERO_SCENARIOS.length);
    }, 3400);
    return () => clearInterval(timer);
  }, []);

  const active = HERO_SCENARIOS[scenarioIdx];

  const badgeClass =
    active.tone === "success"
      ? "bg-success-container text-on-success-container border-success/40"
      : active.tone === "error"
        ? "bg-error-container text-on-error-container border-error/40"
        : "bg-primary-container text-on-primary-container border-primary/40";

  const dotClass =
    active.tone === "success"
      ? "bg-success"
      : active.tone === "error"
        ? "bg-error"
        : "bg-primary";

  return (
    <section
      id="how-it-works"
      className="relative overflow-hidden border-b border-border bg-canvas pt-16 pb-20 sm:pt-20 sm:pb-24"
    >
      {/* Animated Dark Grid & Ambient Glow */}
      <div
        className="pointer-events-none absolute inset-0 opacity-25"
        style={{
          backgroundImage:
            "linear-gradient(to right, #27272A 1px, transparent 1px), linear-gradient(to bottom, #27272A 1px, transparent 1px)",
          backgroundSize: "48px 48px",
        }}
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute top-0 left-1/2 -translate-x-1/2 w-[780px] h-[360px] rounded-full bg-primary/15 blur-[110px]"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute bottom-0 right-1/4 w-[460px] h-[260px] rounded-full bg-success/10 blur-[100px]"
        aria-hidden="true"
      />

      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col items-center text-center gap-8">
        {/* Status Pill */}
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 10 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-surface border border-border font-mono text-mono-sm text-on-surface-muted"
        >
          <ShieldCheck className="w-4 h-4 text-success shrink-0" aria-hidden="true" />
          <span>OWASP LLM06 Ready • Sub-45ms Semantic Cache</span>
        </motion.div>

        {/* Headline + Subheadline */}
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 14 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.05 }}
          className="max-w-4xl space-y-5"
        >
          <h1 className="font-display text-4xl sm:text-5xl lg:text-[56px] font-bold tracking-tight leading-[1.08] text-on-surface">
            Stop Paying Twice for the{" "}
            <span className="bg-gradient-to-r from-primary via-success to-on-primary-container bg-clip-text text-transparent">
              Same AI Thought.
            </span>
          </h1>
          <p className="font-body text-base sm:text-lg text-on-surface-muted max-w-2xl mx-auto leading-relaxed">
            TokenShield is the 1-line-of-code LLM API Gateway that cuts redundant token bills with
            intent-verified semantic caching, halts runaway agent loops in &lt;= 3 iterations,
            redacts PII before egress, and survives HTTP 429 provider outages.
          </p>
        </motion.div>

        {/* Primary CTAs */}
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 12 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.12 }}
          className="flex flex-wrap items-center justify-center gap-3"
        >
          <Link
            href="/signup"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-primary text-on-primary font-label text-label-lg shadow-[0_0_28px_rgba(59,130,246,0.4)] hover:opacity-95 transition-opacity"
          >
            <span>Start Free</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
          <Link
            href="/docs"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-surface border border-border text-on-surface font-label text-label-lg hover:bg-surface-elevated hover:border-primary/50 transition-colors"
          >
            <span>Explore Docs</span>
          </Link>
          <Link
            href="/dashboard/playground"
            className="inline-flex items-center gap-1.5 px-3 py-2 font-label text-label-lg text-on-surface-muted hover:text-success transition-colors"
          >
            <Play className="w-3.5 h-3.5 text-success" aria-hidden="true" />
            <span>Launch Live Playground</span>
          </Link>
        </motion.div>

        {/* Interactive Pipeline Visualization Card */}
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 20 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.18 }}
          className="w-full max-w-5xl mt-4 bg-surface/95 border border-border rounded-lg p-5 sm:p-6 text-left shadow-2xl"
        >
          {/* Top Scenario Switcher Strip */}
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border">
            <div className="flex flex-wrap items-center gap-2">
              {HERO_SCENARIOS.map((sc, idx) => {
                const selected = idx === scenarioIdx;
                return (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => setScenarioIdx(idx)}
                    className={`px-2.5 py-1 rounded font-mono text-mono-sm border transition-colors ${
                      selected
                        ? "bg-surface-elevated border-primary/60 text-on-surface"
                        : "bg-canvas border-border text-on-surface-muted hover:text-on-surface"
                    }`}
                  >
                    {sc.badge}
                  </button>
                );
              })}
            </div>

            <div
              role="status"
              className={`inline-flex items-center gap-2 px-3 py-1 rounded-full border font-mono text-mono-sm font-semibold tabular-nums ${badgeClass}`}
            >
              <span className={`w-2 h-2 rounded-full ${dotClass}`} aria-hidden="true" />
              <span>{active.badge}</span>
            </div>
          </div>

          {/* Pipeline Nodes + Moving Packet Dots */}
          <div className="relative py-6">
            {/* Horizontal Connector Track with Glowing Animated Packet */}
            <div
              className="hidden lg:block absolute left-10 right-10 top-1/2 -translate-y-4 h-0.5 bg-border overflow-hidden rounded-full"
              aria-hidden="true"
            >
              {!prefersReduced && (
                <motion.div
                  key={active.id}
                  initial={{ x: "0%" }}
                  animate={{ x: `${Math.min(100, (active.stopStageIndex / 5) * 100)}%` }}
                  transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
                  className="w-16 h-full bg-gradient-to-r from-transparent via-success to-primary shadow-[0_0_12px_#10B981]"
                />
              )}
            </div>

            <div className="relative z-10 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {PIPELINE_NODES.map((node, idx) => {
                const Icon = node.icon;
                const reached = idx <= active.stopStageIndex;
                const isDecisionNode = idx === active.stopStageIndex;
                const highlightRing = isDecisionNode
                  ? active.tone === "success"
                    ? "border-success bg-success-container/30 shadow-[0_0_18px_rgba(16,185,129,0.2)]"
                    : active.tone === "error"
                      ? "border-error bg-error-container/30 shadow-[0_0_18px_rgba(239,68,68,0.2)]"
                      : "border-primary bg-primary-container/30 shadow-[0_0_18px_rgba(59,130,246,0.2)]"
                  : reached
                    ? "border-border bg-surface-elevated"
                    : "border-border-subtle bg-canvas opacity-55";

                return (
                  <div
                    key={node.id}
                    className={`rounded-md border p-3 flex flex-col items-center text-center gap-2 transition-all duration-300 ${highlightRing}`}
                  >
                    <div
                      className={`w-8 h-8 rounded flex items-center justify-center border border-border ${
                        isDecisionNode
                          ? active.tone === "error"
                            ? "bg-error-container text-error"
                            : active.tone === "success"
                              ? "bg-success-container text-success"
                              : "bg-primary-container text-primary"
                          : "bg-canvas text-on-surface-muted"
                      }`}
                    >
                      <Icon className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div className="flex flex-col">
                      <span className="font-title text-label-lg text-on-surface">{node.label}</span>
                      <span className="font-mono text-[11px] text-on-surface-muted">
                        {node.sub}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Live Scenario Payload Footer */}
          <div className="bg-canvas border border-border rounded p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="font-mono text-mono-sm text-on-surface truncate">{active.prompt}</p>
              <p className="font-body text-body-sm text-on-surface-muted">{active.metricLeft}</p>
            </div>
            <span className="font-mono text-mono-sm text-success shrink-0 tabular-nums">
              {active.metricRight}
            </span>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
