"use client";

import { useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  FastForward,
  Minus,
  Play,
  Zap,
} from "lucide-react";

type FlowMode = "cache_hit" | "negated_trap" | "loop_halted" | "failover_429";

interface StageState {
  id: string;
  name: string;
  module: string;
  status: "pass" | "hit" | "miss" | "warn" | "block" | "skip";
  note: string;
  latency: string;
}

const FLOW_MODES: Array<{
  id: FlowMode;
  label: string;
  summary: string;
  badge: string;
  badgeClass: string;
  stages: StageState[];
}> = [
  {
    id: "cache_hit",
    label: "Cache Hit",
    summary: "Paraphrased prompt passes Stage-2 IntentVerifier and returns in 34ms at $0.00.",
    badge: "TIER-2 HIT • 34ms • $0.0000",
    badgeClass: "bg-success-container text-on-success-container",
    stages: [
      { id: "1", name: "1. Auth (SHA-256)", module: "security/auth.py", status: "pass", note: "Valid ts_live_ key digest", latency: "1.1ms" },
      { id: "2", name: "2. PII & Injection Guard", module: "security/pii_redactor.py", status: "pass", note: "Clean prompt payload", latency: "2.0ms" },
      { id: "3", name: "3. Token Bucket Limiter", module: "gateway/rate_limiter.py", status: "pass", note: "Atomic Redis Lua allow", latency: "0.7ms" },
      { id: "4", name: "4. Semantic Loop Detector", module: "resilience/loop_detector.py", status: "pass", note: "No repetitive turns", latency: "3.6ms" },
      { id: "5", name: "5. Tier-1 Exact Cache", module: "cache/exact_cache.py", status: "miss", note: "SHA-256 miss (paraphrase)", latency: "0.4ms" },
      { id: "6", name: "6. Tier-2 HNSW + Intent Verifier", module: "cache/intent_verifier.py", status: "hit", note: "HIT (sim 0.95, entities match)", latency: "25.9ms" },
      { id: "7", name: "7. Circuit Breaker & Router", module: "gateway/providers.py", status: "skip", note: "Upstream skipped", latency: "0ms" },
      { id: "8", name: "8. Async Telemetry Log", module: "saas/database.py", status: "pass", note: "Logged saved_usd=$0.0042", latency: "0.3ms" },
    ],
  },
  {
    id: "negated_trap",
    label: "Negated Trap",
    summary: "'Close session' scores 0.93 cosine to 'Open session', but IntentVerifier rejects polarity mismatch.",
    badge: "VERIFIER REJECTED -> UPSTREAM PASS",
    badgeClass: "bg-warning-container text-on-warning-container",
    stages: [
      { id: "1", name: "1. Auth (SHA-256)", module: "security/auth.py", status: "pass", note: "Valid ts_live_ key digest", latency: "1.1ms" },
      { id: "2", name: "2. PII & Injection Guard", module: "security/pii_redactor.py", status: "pass", note: "Clean prompt payload", latency: "2.0ms" },
      { id: "3", name: "3. Token Bucket Limiter", module: "gateway/rate_limiter.py", status: "pass", note: "Atomic Redis Lua allow", latency: "0.7ms" },
      { id: "4", name: "4. Semantic Loop Detector", module: "resilience/loop_detector.py", status: "pass", note: "No repetitive turns", latency: "3.8ms" },
      { id: "5", name: "5. Tier-1 Exact Cache", module: "cache/exact_cache.py", status: "miss", note: "Exact hash miss", latency: "0.4ms" },
      { id: "6", name: "6. Tier-2 HNSW + Intent Verifier", module: "cache/intent_verifier.py", status: "warn", note: "REJECTED: 'close' != 'open'", latency: "24.2ms" },
      { id: "7", name: "7. Circuit Breaker & Router", module: "gateway/providers.py", status: "pass", note: "Routed to healthy upstream", latency: "947ms" },
      { id: "8", name: "8. Async Telemetry Log", module: "saas/database.py", status: "pass", note: "Stored new cache entry", latency: "0.3ms" },
    ],
  },
  {
    id: "loop_halted",
    label: "Loop Halted (3/3)",
    summary: "Runaway autonomous agent repeats identical tool-call intent 3 times and is stopped with HTTP 429.",
    badge: "BLOCKED • LOOP HALTED (3/3)",
    badgeClass: "bg-error-container text-on-error-container",
    stages: [
      { id: "1", name: "1. Auth (SHA-256)", module: "security/auth.py", status: "pass", note: "Valid ts_live_ key digest", latency: "1.0ms" },
      { id: "2", name: "2. PII & Injection Guard", module: "security/pii_redactor.py", status: "pass", note: "Clean prompt payload", latency: "1.7ms" },
      { id: "3", name: "3. Token Bucket Limiter", module: "gateway/rate_limiter.py", status: "pass", note: "Tokens available", latency: "0.6ms" },
      { id: "4", name: "4. Semantic Loop Detector", module: "resilience/loop_detector.py", status: "block", note: "HALTED (3/3 turns, sim 0.99)", latency: "4.1ms" },
      { id: "5", name: "5. Tier-1 Exact Cache", module: "cache/exact_cache.py", status: "skip", note: "Short-circuited", latency: "0ms" },
      { id: "6", name: "6. Tier-2 HNSW + Intent Verifier", module: "cache/intent_verifier.py", status: "skip", note: "Short-circuited", latency: "0ms" },
      { id: "7", name: "7. Circuit Breaker & Router", module: "gateway/providers.py", status: "skip", note: "Zero upstream billing", latency: "0ms" },
      { id: "8", name: "8. Async Telemetry Log", module: "saas/database.py", status: "pass", note: "Logged semantic_loop_detected", latency: "0.3ms" },
    ],
  },
  {
    id: "failover_429",
    label: "HTTP 429 Failover",
    summary: "Primary provider returns HTTP 429; CircuitBreaker trips OPEN and fails over to local Ollama.",
    badge: "FAILOVER -> OLLAMA • 640ms",
    badgeClass: "bg-primary-container text-on-primary-container",
    stages: [
      { id: "1", name: "1. Auth (SHA-256)", module: "security/auth.py", status: "pass", note: "Valid ts_live_ key digest", latency: "1.1ms" },
      { id: "2", name: "2. PII & Injection Guard", module: "security/pii_redactor.py", status: "pass", note: "Clean prompt payload", latency: "1.8ms" },
      { id: "3", name: "3. Token Bucket Limiter", module: "gateway/rate_limiter.py", status: "pass", note: "Atomic Redis Lua allow", latency: "0.7ms" },
      { id: "4", name: "4. Semantic Loop Detector", module: "resilience/loop_detector.py", status: "pass", note: "No loop detected", latency: "3.3ms" },
      { id: "5", name: "5. Tier-1 Exact Cache", module: "cache/exact_cache.py", status: "miss", note: "Exact hash miss", latency: "0.4ms" },
      { id: "6", name: "6. Tier-2 HNSW + Intent Verifier", module: "cache/intent_verifier.py", status: "miss", note: "Semantic miss (sim 0.58)", latency: "18.1ms" },
      { id: "7", name: "7. Circuit Breaker & Router", module: "gateway/providers.py", status: "warn", note: "Primary 429 -> Fallback Ollama", latency: "614ms" },
      { id: "8", name: "8. Async Telemetry Log", module: "saas/database.py", status: "pass", note: "Recorded failover event", latency: "0.3ms" },
    ],
  },
];

export default function HowItWorksPage() {
  const prefersReduced = useReducedMotion();
  const [activeMode, setActiveMode] = useState<FlowMode>("cache_hit");
  const flow = FLOW_MODES.find((m) => m.id === activeMode) ?? FLOW_MODES[0];

  return (
    <div className="py-16 bg-transparent">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-10">
        {/* Header */}
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl space-y-2">
            <span className="font-mono text-mono-sm uppercase text-primary">
              Frozen Middleware Pipeline
            </span>
            <h1 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
              How Kella | ኬላ Protects Every Request
            </h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Select a runtime scenario below to trace how requests move through the deterministic
              8-stage pipeline.
            </p>
          </div>

          <Link
            href="/dashboard/playground"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-95 transition-opacity"
          >
            <Play className="w-4 h-4" aria-hidden="true" />
            <span>Try in Live Playground</span>
          </Link>
        </div>

        {/* Interactive Mode Tabs */}
        <div className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg p-5 sm:p-6 flex flex-col gap-6">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border">
            <div role="tablist" aria-label="Pipeline scenarios" className="flex flex-wrap gap-2">
              {FLOW_MODES.map((mode) => {
                const selected = mode.id === activeMode;
                return (
                  <button
                    key={mode.id}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    onClick={() => setActiveMode(mode.id)}
                    className={`px-3.5 py-1.5 rounded font-label text-label-lg border transition-colors ${
                      selected
                        ? "bg-primary-container border-primary text-on-primary-container"
                        : "bg-canvas border-border text-on-surface-muted hover:text-on-surface"
                    }`}
                  >
                    {mode.label}
                  </button>
                );
              })}
            </div>

            <span className={`font-mono text-mono-sm px-3 py-1 rounded-full ${flow.badgeClass}`}>
              {flow.badge}
            </span>
          </div>

          <p className="font-body text-body-md text-on-surface">{flow.summary}</p>

          {/* 8-Stage Vertical / Grid Walkthrough */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {flow.stages.map((st, idx) => {
              const iconWrap =
                st.status === "pass" || st.status === "hit"
                  ? "bg-success-container text-success"
                  : st.status === "warn"
                    ? "bg-warning-container text-warning"
                    : st.status === "block"
                      ? "bg-error-container text-error"
                      : "bg-surface-elevated text-on-surface-muted";

              const cardBorder =
                st.status === "hit"
                  ? "border-success/60"
                  : st.status === "block"
                    ? "border-error/60"
                    : st.status === "warn"
                      ? "border-warning/60"
                      : "border-border";

              return (
                <motion.div
                  key={`${flow.id}-${st.id}`}
                  initial={prefersReduced ? false : { opacity: 0, y: 8 }}
                  animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
                  transition={{ duration: 0.2, delay: idx * 0.03 }}
                  className={`bg-canvas border rounded-md p-4 flex items-start justify-between gap-3 ${cardBorder} ${
                    st.status === "skip" ? "opacity-55" : ""
                  }`}
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <span
                      className={`w-7 h-7 rounded-full border border-border flex items-center justify-center shrink-0 ${iconWrap}`}
                    >
                      {st.status === "hit" ? (
                        <Zap className="w-3.5 h-3.5" />
                      ) : st.status === "skip" ? (
                        <FastForward className="w-3.5 h-3.5" />
                      ) : st.status === "miss" ? (
                        <Minus className="w-3.5 h-3.5" />
                      ) : st.status === "warn" || st.status === "block" ? (
                        <AlertTriangle className="w-3.5 h-3.5" />
                      ) : (
                        <Check className="w-3.5 h-3.5" />
                      )}
                    </span>
                    <div className="min-w-0">
                      <h2 className="font-title text-title-sm text-on-surface">{st.name}</h2>
                      <p className="font-body text-body-sm text-on-surface-muted">{st.note}</p>
                      <code className="font-mono text-[11px] text-on-surface-disabled">
                        {st.module}
                      </code>
                    </div>
                  </div>
                  <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums shrink-0">
                    {st.latency}
                  </span>
                </motion.div>
              );
            })}
          </div>
        </div>

        <div className="flex justify-end">
          <Link
            href="/benchmarks"
            className="inline-flex items-center gap-1.5 font-label text-label-lg text-primary hover:underline"
          >
            <span>See 3-Baseline Benchmark Results</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </div>
  );
}
