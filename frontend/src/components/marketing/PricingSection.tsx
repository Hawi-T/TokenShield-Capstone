"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { CheckCircle2 } from "lucide-react";

const PLANS = [
  {
    id: "indie",
    name: "Indie / Student",
    price: "$0",
    period: "/mo",
    description: "Ideal for solo prototypes, mock LLM testing, and local Ollama routing.",
    popular: false,
    features: [
      "10,000 gateway requests / mo",
      "Tier-1 SHA-256 Exact Redis Cache",
      "Mock LLM + Local Ollama routing",
      "Salted SHA-256 project API keys",
    ],
  },
  {
    id: "startup",
    name: "Startup",
    price: "$49",
    period: "/mo",
    description: "Full semantic precision caching and autonomous agent loop protection.",
    popular: true,
    features: [
      "500,000 gateway requests / mo",
      "Two-Stage HNSW + Intent Verifier (< 2% FP)",
      "In-flight Loop Circuit Breaker (<= 3 turns)",
      "Pre-flight PII Redactor & Injection Shield",
    ],
  },
  {
    id: "enterprise",
    name: "Enterprise",
    price: "$199",
    period: "/mo",
    description: "Multi-tenant FinOps governance, Z-score anomaly alerts, and dedicated SLA.",
    popular: false,
    features: [
      "Custom monthly hard budget caps",
      "Project RBAC & key-level telemetry",
      "STRIDE security audit log exports",
      "Multi-region circuit breaker failover",
    ],
  },
];

export function PricingSection() {
  const prefersReduced = useReducedMotion();

  return (
    <section id="pricing" className="py-20 bg-transparent border-b border-border/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-10">
        <div className="text-center max-w-2xl mx-auto space-y-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-elevated border border-border font-mono text-mono-sm text-warning">
            Simulated Billing Tiers (100% Free Open-Source Capstone Stack)
          </span>
          <h2 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
            Predictable FinOps Guardrails
          </h2>
          <p className="font-body text-body-md text-on-surface-muted">
            Select a simulated SaaS tier to prefill your developer workspace provisioning.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md items-stretch">
          {PLANS.map((plan, idx) => (
            <motion.article
              key={plan.id}
              initial={prefersReduced ? false : { opacity: 0, y: 18 }}
              whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.35, delay: idx * 0.08 }}
              className={`rounded-lg p-6 flex flex-col justify-between gap-6 border ${
                plan.popular
                  ? "bg-surface-elevated/85 backdrop-blur-md border-primary shadow-[0_0_32px_rgba(59,130,246,0.16)]"
                  : "bg-[#111114]/80 backdrop-blur-md border-border"
              }`}
            >
              <div className="space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-headline text-headline-md text-on-surface">{plan.name}</h3>
                  {plan.popular && (
                    <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container">
                      Most Popular
                    </span>
                  )}
                </div>

                <div className="flex items-baseline gap-1">
                  <span className="font-mono text-4xl font-bold text-on-surface tabular-nums">
                    {plan.price}
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface-muted">{plan.period}</span>
                  <span className="ml-2 font-mono text-[11px] text-on-surface-disabled">
                    simulated
                  </span>
                </div>

                <p className="font-body text-body-sm text-on-surface-muted">{plan.description}</p>

                <ul className="space-y-2.5 pt-2 border-t border-border-subtle">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-start gap-2">
                      <CheckCircle2
                        className={`w-4 h-4 shrink-0 mt-0.5 ${
                          plan.popular ? "text-primary" : "text-success"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="font-body text-body-sm text-on-surface">{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <Link
                href={`/signup?plan=${plan.id}`}
                className={`w-full py-2.5 rounded text-center font-label text-label-lg transition-opacity ${
                  plan.popular
                    ? "bg-primary text-on-primary hover:opacity-95"
                    : "bg-surface border border-border text-on-surface hover:bg-surface-elevated"
                }`}
              >
                Choose {plan.name}
              </Link>
            </motion.article>
          ))}
        </div>
      </div>
    </section>
  );
}
