"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, FlaskConical } from "lucide-react";
import { BenchmarkComparisonChart } from "@/components/BenchmarkComparisonChart";
import { BENCHMARK_SYSTEMS } from "@/lib/mockData";

export function BenchmarkTeaser() {
  const prefersReduced = useReducedMotion();

  return (
    <section id="benchmarks" className="py-20 bg-canvas border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl space-y-2">
            <span className="font-mono text-mono-sm uppercase text-primary">
              Empirical Evaluation (n = 1,000 Prompts)
            </span>
            <h2 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
              High Cache Hit Rate Without Semantic Hallucinations
            </h2>
            <p className="font-body text-body-md text-on-surface-muted">
              Naive flat-cosine caches achieve 61.4% hits at the cost of a 14.8% false-positive
              error rate on negated prompts. TokenShield delivers 68.4% hits at 0.9% FP error.
            </p>
          </div>

          <Link
            href="/dashboard/benchmarks"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded bg-surface border border-border font-label text-label-lg text-on-surface hover:bg-surface-elevated hover:border-success/60 transition-colors"
          >
            <FlaskConical className="w-4 h-4 text-success" aria-hidden="true" />
            <span>Open Full Benchmark Report</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 18 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.4 }}
          className="bg-surface border border-border rounded-lg p-5 sm:p-6 flex flex-col gap-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-on-surface-muted" aria-hidden="true" />
                <span className="font-label text-label-sm text-on-surface-muted">
                  Baseline Hit Rate (%)
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-success" aria-hidden="true" />
                <span className="font-label text-label-sm text-on-surface">
                  TokenShield Hit Rate (68.4%)
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-error" aria-hidden="true" />
                <span className="font-label text-label-sm text-on-surface-muted">
                  False-Positive Error (%)
                </span>
              </div>
            </div>

            <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-success-container text-on-success-container">
              Target &lt; 2.0% FP Passed (0.9%)
            </span>
          </div>

          <BenchmarkComparisonChart systems={BENCHMARK_SYSTEMS} />
        </motion.div>
      </div>
    </section>
  );
}
