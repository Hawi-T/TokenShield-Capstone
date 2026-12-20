"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, CheckCircle2, FlaskConical } from "lucide-react";
import { BenchmarkComparisonChart } from "@/components/BenchmarkComparisonChart";
import { BENCHMARK_MATRIX_ROWS, BENCHMARK_SYSTEMS } from "@/lib/mockData";

export default function PublicBenchmarksPage() {
  const prefersReduced = useReducedMotion();

  return (
    <div className="py-16 bg-transparent">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-8">
        {/* Header */}
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl space-y-2">
            <span className="font-mono text-mono-sm uppercase text-primary">
              Empirical Evaluation (n = 1,000 Prompt Pairs)
            </span>
            <h1 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
              3-Baseline Benchmark Report
            </h1>
            <p className="font-body text-body-md text-on-surface-muted">
              Evaluated across exact repeats, paraphrases, and negated/adversarial traps comparing
              Pass-Through, Exact-Match SHA-256, Flat Cosine, and Kella | ኬላ.
            </p>
          </div>

          <Link
            href="/dashboard/benchmarks"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-95 transition-opacity"
          >
            <FlaskConical className="w-4 h-4" aria-hidden="true" />
            <span>Open Console Benchmarks</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>

        {/* Chart Card */}
        <motion.section
          initial={prefersReduced ? false : { opacity: 0, y: 14 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg p-5 sm:p-6 flex flex-col gap-5"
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
                  Kella | ኬላ Hit Rate (68.4%)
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
        </motion.section>

        {/* Comparison Table */}
        <section className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-lg overflow-hidden">
          <header className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-headline text-headline-md text-on-surface">
                Targets vs. Measured Gates
              </h2>
              <p className="font-body text-body-sm text-on-surface-muted">
                Non-Functional Requirements NFR-01 through NFR-04 verified across all baselines
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-success-container text-on-success-container font-mono text-mono-sm">
              <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
              5/5 Gates Passing
            </span>
          </header>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-border bg-surface-elevated">
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                    Metric
                  </th>
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                    Target
                  </th>
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                    Pass-Through
                  </th>
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                    Exact-Match
                  </th>
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                    Flat Cosine
                  </th>
                  <th className="px-4 py-2.5 font-label text-label-sm uppercase text-success">
                    Kella | ኬላ
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {BENCHMARK_MATRIX_ROWS.map((row) => (
                  <tr key={row.metric} className="hover:bg-surface-elevated transition-colors">
                    <td className="px-4 py-3 font-title text-title-sm text-on-surface">
                      {row.metric}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm text-primary tabular-nums">
                      {row.target}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm text-on-surface-muted tabular-nums">
                      {row.passThrough}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm text-on-surface-muted tabular-nums">
                      {row.exactMatch}
                    </td>
                    <td
                      className={`px-4 py-3 font-mono text-mono-sm tabular-nums ${
                        row.flatCosine.includes("FAIL") ? "text-error" : "text-on-surface-muted"
                      }`}
                    >
                      {row.flatCosine}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm font-semibold text-success tabular-nums">
                      {row.tokenShield}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
