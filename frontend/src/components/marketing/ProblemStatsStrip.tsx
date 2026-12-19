"use client";

import { motion, useReducedMotion } from "framer-motion";
import { AlertOctagon, Flame, Layers } from "lucide-react";

const PROBLEM_STATS = [
  {
    value: "60%",
    label: "of production LLM failures stem from HTTP 429 rate-limit bursts & upstream stalls",
    tone: "text-warning",
    icon: AlertOctagon,
  },
  {
    value: "$47,200",
    label: "burned by a single documented multi-agent infinite retry loop left unguarded for 11 days",
    tone: "text-error",
    icon: Flame,
  },
  {
    value: "~18% vs 60%+",
    label: "exact SHA-256 cache hit ceiling compared to TokenShield two-stage semantic caching",
    tone: "text-success",
    icon: Layers,
  },
];

export function ProblemStatsStrip() {
  const prefersReduced = useReducedMotion();

  return (
    <section aria-label="Production AI Cost and Reliability Statistics" className="bg-surface/60 border-b border-border py-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
        {PROBLEM_STATS.map((stat, idx) => {
          const Icon = stat.icon;
          return (
            <motion.article
              key={stat.value}
              initial={prefersReduced ? false : { opacity: 0, y: 16 }}
              whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.35, delay: idx * 0.08 }}
              className="bg-canvas border border-border rounded-md p-5 flex flex-col justify-between gap-3"
            >
              <div className="flex items-center justify-between">
                <span className={`font-mono text-3xl font-bold tracking-tight tabular-nums ${stat.tone}`}>
                  {stat.value}
                </span>
                <Icon className={`w-5 h-5 ${stat.tone}`} aria-hidden="true" />
              </div>
              <p className="font-body text-body-sm text-on-surface-muted leading-relaxed">
                {stat.label}
              </p>
            </motion.article>
          );
        })}
      </div>
    </section>
  );
}
