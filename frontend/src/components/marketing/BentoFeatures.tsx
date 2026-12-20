"use client";

import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  Database,
  Gauge,
  RefreshCw,
  ServerCrash,
  ShieldCheck,
} from "lucide-react";

const FEATURES = [
  {
    title: "Two-Stage Intent-Verified Semantic Cache",
    badge: "< 2% FP Rate",
    badgeClass: "bg-success-container text-on-success-container",
    description:
      "Combines Tier-1 Redis SHA-256 exact lookup with per-tenant HNSW vector similarity and a Stage-2 negation & entity verifier so 'open' never matches 'close'.",
    icon: Database,
    span: "md:col-span-2",
  },
  {
    title: "In-Flight Semantic Loop Circuit Breaker",
    badge: "<= 3 Iterations",
    badgeClass: "bg-error-container text-on-error-container",
    description:
      "Detects repetitive autonomous agent retries in real time using rolling session turn similarity (> 0.90) and terminates runaway loops cleanly.",
    icon: RefreshCw,
    span: "md:col-span-1",
  },
  {
    title: "Atomic Token-Bucket Concurrency",
    badge: "0 Leaked Tokens",
    badgeClass: "bg-primary-container text-on-primary-container",
    description:
      "Single-roundtrip Redis Lua rate limiter verified lock-free with zero leaked capacity under 200 concurrent worker threads.",
    icon: Gauge,
    span: "md:col-span-1",
  },
  {
    title: "Pre-Flight PII Redaction & Injection Shield",
    badge: "OWASP LLM01 / LLM06",
    badgeClass: "bg-warning-container text-on-warning-container",
    description:
      "Scrubs emails, API secrets, and phone/SSN patterns before egress while blocking instruction-override prompt injection attempts in under 3ms.",
    icon: ShieldCheck,
    span: "md:col-span-2",
  },
  {
    title: "Multi-Provider Auto-Failover",
    badge: "Closed / Open / Half-Open",
    badgeClass: "bg-primary-container text-on-primary-container",
    description:
      "Resilient state-machine router across Gemini, local Ollama, OpenAI, and Mock LLM endpoints so HTTP 429 or 5xx outages never drop user traffic.",
    icon: ServerCrash,
    span: "md:col-span-1",
  },
  {
    title: "Real-Time FinOps Analytics",
    badge: "Per-Project Telemetry",
    badgeClass: "bg-success-container text-on-success-container",
    description:
      "Async PostgreSQL telemetry logs track net USD saved, tier hit ratios, p95 latency, Z-score cost anomalies, and monthly hard budget caps.",
    icon: Activity,
    span: "md:col-span-2",
  },
];

export function BentoFeatures() {
  const prefersReduced = useReducedMotion();

  return (
    <section id="features" className="py-20 bg-transparent border-b border-border/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-10">
        <div className="max-w-2xl space-y-2">
          <span className="font-mono text-mono-sm uppercase text-primary">
            Gateway Middleware Stack
          </span>
          <h2 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
            Built for Production AI
          </h2>
          <p className="font-body text-body-md text-on-surface-muted">
            Every request flows deterministically through seven isolated security, caching, and
            resilience stages with sub-millisecond middleware overhead.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
          {FEATURES.map((feat, idx) => {
            const Icon = feat.icon;
            return (
              <motion.article
                key={feat.title}
                initial={prefersReduced ? false : { opacity: 0, y: 18 }}
                whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.35, delay: idx * 0.05 }}
                whileHover={prefersReduced ? undefined : { y: -3 }}
                className={`group relative bg-[#111114]/80 backdrop-blur-md border border-border hover:border-primary/60 rounded-md p-6 flex flex-col justify-between gap-4 transition-colors duration-200 hover:shadow-[0_0_28px_rgba(59,130,246,0.12)] ${feat.span}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="w-10 h-10 rounded-md bg-canvas border border-border flex items-center justify-center text-primary group-hover:border-primary/50 transition-colors">
                    <Icon className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <span
                    className={`font-mono text-mono-sm px-2.5 py-0.5 rounded-full shrink-0 ${feat.badgeClass}`}
                  >
                    {feat.badge}
                  </span>
                </div>
                <div className="space-y-1.5">
                  <h3 className="font-headline text-headline-md text-on-surface">{feat.title}</h3>
                  <p className="font-body text-body-sm text-on-surface-muted leading-relaxed">
                    {feat.description}
                  </p>
                </div>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
