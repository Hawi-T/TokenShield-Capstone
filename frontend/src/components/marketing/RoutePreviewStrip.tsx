"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, BarChart3, CreditCard, GitBranch, Layers } from "lucide-react";

const ROUTE_CARDS = [
  {
    href: "/features",
    title: "Features",
    subtitle: "Two-stage semantic cache, loop breaker & PII shield",
    icon: Layers,
    accent: "text-primary",
  },
  {
    href: "/how-it-works",
    title: "How It Works",
    subtitle: "Interactive 8-stage middleware pipeline walkthrough",
    icon: GitBranch,
    accent: "text-success",
  },
  {
    href: "/benchmarks",
    title: "Benchmarks",
    subtitle: "1,000-prompt 3-baseline evaluation (<2% FP error)",
    icon: BarChart3,
    accent: "text-warning",
  },
  {
    href: "/pricing",
    title: "Pricing",
    subtitle: "Simulated SaaS tiers & architecture FAQ",
    icon: CreditCard,
    accent: "text-primary",
  },
];

export function RoutePreviewStrip() {
  const prefersReduced = useReducedMotion();

  return (
    <section className="py-16 bg-canvas">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-10">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
          {ROUTE_CARDS.map((card, idx) => {
            const Icon = card.icon;
            return (
              <motion.div
                key={card.href}
                initial={prefersReduced ? false : { opacity: 0, y: 14 }}
                whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.3, delay: idx * 0.05 }}
              >
                <Link
                  href={card.href}
                  className="group h-full bg-surface border border-border hover:border-primary/60 rounded-md p-5 flex flex-col justify-between gap-4 transition-all hover:bg-surface-elevated"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-9 h-9 rounded bg-canvas border border-border flex items-center justify-center">
                      <Icon className={`w-4 h-4 ${card.accent}`} aria-hidden="true" />
                    </div>
                    <ArrowRight
                      className="w-4 h-4 text-on-surface-muted group-hover:text-on-surface group-hover:translate-x-0.5 transition-all"
                      aria-hidden="true"
                    />
                  </div>
                  <div className="space-y-1">
                    <h2 className="font-headline text-headline-md text-on-surface">{card.title}</h2>
                    <p className="font-body text-body-sm text-on-surface-muted">{card.subtitle}</p>
                  </div>
                </Link>
              </motion.div>
            );
          })}
        </div>

        {/* Compact Final CTA Bar */}
        <div className="bg-surface border border-border rounded-lg p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h2 className="font-headline text-2xl font-semibold text-on-surface">
              Ready to cut your LLM bill?
            </h2>
            <p className="font-body text-body-sm text-on-surface-muted">
              Swap one <code className="font-mono text-primary">base_url</code> line and protect
              every request in under 60 seconds.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link
              href="/docs"
              className="px-4 py-2.5 rounded bg-canvas border border-border font-label text-label-lg text-on-surface hover:bg-surface-elevated transition-colors"
            >
              Read Quickstart
            </Link>
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg shadow-[0_0_24px_rgba(59,130,246,0.3)] hover:opacity-95 transition-opacity"
            >
              <span>Start Free</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
