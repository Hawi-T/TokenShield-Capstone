"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, FlaskConical, ShieldAlert, SlidersHorizontal } from "lucide-react";
import { BenchmarkComparisonChart } from "@/components/BenchmarkComparisonChart";
import { SimulatedBadge } from "@/components/SimulatedBadge";
import { useTokenShield } from "@/components/TokenShieldContext";
import { fetchBlockedBreakdown, fetchProviderBreakdown, timeRangeToHours } from "@/lib/api";
import {
  BENCHMARK_MATRIX_ROWS,
  BENCHMARK_SYSTEMS,
  FALLBACK_CIRCUIT_BREAKERS,
  POLICY_THRESHOLD_CONFIGS,
} from "@/lib/mockData";
import type { BlockedReasonBreakdown, ProviderUsageBreakdown } from "@/lib/types";

function ResilienceBenchmarksContent({
  defaultTab = "policies",
}: {
  defaultTab?: "policies" | "benchmarks";
}) {
  const searchParams = useSearchParams();
  const paramTab = searchParams.get("tab");
  const initialTab =
    paramTab === "policies" || paramTab === "benchmarks" ? paramTab : defaultTab;

  const [activeTab, setActiveTab] = useState<"policies" | "benchmarks">(initialTab);
  const { selectedProjectId, projectsLive, timeRange } = useTokenShield();

  const [blockedLive, setBlockedLive] = useState<boolean>(false);
  const [blockedItems, setBlockedItems] = useState<BlockedReasonBreakdown[]>([]);
  const [providersLive, setProvidersLive] = useState<boolean>(false);
  const [providers, setProviders] = useState<ProviderUsageBreakdown[]>([]);

  useEffect(() => {
    const tabParam = searchParams.get("tab");
    if (tabParam === "policies" || tabParam === "benchmarks") {
      setActiveTab(tabParam);
    }
  }, [searchParams]);

  useEffect(() => {
    let active = true;
    const hours = timeRangeToHours(timeRange);
    const projectFilter = projectsLive ? selectedProjectId : null;

    async function load() {
      const [blkRes, prvRes] = await Promise.all([
        fetchBlockedBreakdown(projectFilter, hours),
        fetchProviderBreakdown(projectFilter),
      ]);
      if (!active) return;

      if (blkRes.live && blkRes.data.length > 0) {
        setBlockedItems(blkRes.data);
        setBlockedLive(true);
      } else {
        setBlockedItems([]);
        setBlockedLive(false);
      }

      if (prvRes.live && prvRes.data.length > 0) {
        setProviders(prvRes.data);
        setProvidersLive(true);
      } else {
        setProviders([]);
        setProvidersLive(false);
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, [selectedProjectId, projectsLive, timeRange]);

  return (
    <div className="flex flex-col gap-gutter-md">
      {/* 2-Tab Navigation Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Resilience and Benchmark Views"
          className="inline-flex items-center gap-1 p-1 rounded-md bg-surface border border-border self-start"
        >
          <button
            id="tab-resilience"
            role="tab"
            type="button"
            aria-selected={activeTab === "policies"}
            onClick={() => setActiveTab("policies")}
            className={`px-3.5 py-1.5 rounded font-label text-label-lg transition-colors duration-state-change whitespace-nowrap ${
              activeTab === "policies"
                ? "bg-surface-elevated border border-border text-on-surface"
                : "text-on-surface-muted hover:text-on-surface"
            }`}
          >
            Resilience &amp; Security Policies
          </button>
          <button
            id="tab-benchmarks"
            role="tab"
            type="button"
            aria-selected={activeTab === "benchmarks"}
            onClick={() => setActiveTab("benchmarks")}
            className={`px-3.5 py-1.5 rounded font-label text-label-lg transition-colors duration-state-change whitespace-nowrap ${
              activeTab === "benchmarks"
                ? "bg-surface-elevated border border-border text-on-surface"
                : "text-on-surface-muted hover:text-on-surface"
            }`}
          >
            3-Baseline Benchmark Report
          </button>
        </div>

        <SimulatedBadge label="Simulated / Preview Benchmark Suite" />
      </div>

      {activeTab === "policies" ? (
        <div role="tabpanel" aria-labelledby="tab-resilience" className="flex flex-col gap-gutter-md">
          {/* Live Threshold Configuration Cards */}
          <section aria-label="Live Threshold Policies" className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-md">
            {POLICY_THRESHOLD_CONFIGS.map((cfg) => (
              <article
                key={cfg.id}
                className="bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-3"
              >
                <div className="flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="font-title text-title-sm text-on-surface">{cfg.title}</h2>
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-success-container text-on-success-container font-mono text-mono-sm uppercase">
                      {cfg.status}
                    </span>
                  </div>
                  <p className="font-mono text-mono-lg text-primary tabular-nums">
                    {cfg.valueLabel}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-muted">{cfg.description}</p>
                </div>
                <div className="pt-2 border-t border-border-subtle flex items-center gap-2 text-on-surface-muted">
                  <SlidersHorizontal className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <code className="font-mono text-mono-sm truncate">{cfg.moduleRef}</code>
                </div>
              </article>
            ))}
          </section>

          {/* Circuit Breaker & Blocked Reason Diagnostics */}
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md">
            <article className="bg-surface border border-border rounded-md p-5 flex flex-col gap-4">
              <header className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h2 className="font-headline text-headline-md text-on-surface">
                    Upstream Circuit Breakers
                  </h2>
                  {!providersLive && <SimulatedBadge label="Preview" />}
                </div>
                <span className="font-mono text-mono-sm text-on-surface-muted">
                  Failover Ready
                </span>
              </header>

              <div className="divide-y divide-border-subtle border border-border rounded bg-canvas">
                {providersLive
                  ? providers.map((p, idx) => (
                      <div
                        key={`${p.provider_used}-${p.model}-${idx}`}
                        className="px-4 py-3 flex items-center justify-between gap-2"
                      >
                        <span className="font-title text-title-sm text-on-surface">
                          {p.provider_used} ({p.model})
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-mono-sm px-2 py-0.5 rounded-full bg-success-container text-on-success-container">
                            CLOSED
                          </span>
                          <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
                            {Math.round(p.avg_latency_ms)} ms
                          </span>
                        </div>
                      </div>
                    ))
                  : FALLBACK_CIRCUIT_BREAKERS.map((cb) => (
                      <div
                        key={cb.name}
                        className="px-4 py-3 flex items-center justify-between gap-2"
                      >
                        <span className="font-title text-title-sm text-on-surface">{cb.name}</span>
                        <span
                          className={`font-mono text-mono-sm px-2 py-0.5 rounded-full ${
                            cb.state === "HALF-OPEN"
                              ? "bg-warning-container text-on-warning-container"
                              : "bg-success-container text-on-success-container"
                          }`}
                        >
                          {cb.state}
                        </span>
                      </div>
                    ))}
              </div>
            </article>

            <article className="bg-surface border border-border rounded-md p-5 flex flex-col gap-4">
              <header className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h2 className="font-headline text-headline-md text-on-surface">
                    Enforced Security &amp; Guardrail Triggers
                  </h2>
                  {!blockedLive && <SimulatedBadge label="Preview" />}
                </div>
                <ShieldAlert className="w-4 h-4 text-on-surface-muted" aria-hidden="true" />
              </header>

              <div className="divide-y divide-border-subtle border border-border rounded bg-canvas">
                {blockedLive ? (
                  blockedItems.map((item) => (
                    <div
                      key={item.blocked_reason}
                      className="px-4 py-3 flex items-center justify-between gap-2"
                    >
                      <span className="font-mono text-mono-sm text-on-surface">
                        {item.blocked_reason}
                      </span>
                      <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container tabular-nums">
                        {item.count} blocked
                      </span>
                    </div>
                  ))
                ) : (
                  <>
                    <div className="px-4 py-3 flex items-center justify-between gap-2">
                      <span className="font-mono text-mono-sm text-on-surface">
                        semantic_loop_detected
                      </span>
                      <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container tabular-nums">
                        14 halted (&lt;= 3 turns)
                      </span>
                    </div>
                    <div className="px-4 py-3 flex items-center justify-between gap-2">
                      <span className="font-mono text-mono-sm text-on-surface">
                        prompt_injection_detected
                      </span>
                      <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container tabular-nums">
                        23 blocked
                      </span>
                    </div>
                    <div className="px-4 py-3 flex items-center justify-between gap-2">
                      <span className="font-mono text-mono-sm text-on-surface">
                        rate_limit_exceeded
                      </span>
                      <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-warning-container text-on-warning-container tabular-nums">
                        0 token leaks @ 200 threads
                      </span>
                    </div>
                  </>
                )}
              </div>
            </article>
          </section>
        </div>
      ) : (
        <div role="tabpanel" aria-labelledby="tab-benchmarks" className="flex flex-col gap-gutter-md">
          {/* 1. Evaluation Dataset Header Banner */}
          <section
            aria-label="Evaluation Dataset"
            className="bg-surface border border-primary rounded-md px-4 py-3 flex flex-wrap items-center justify-between gap-3"
          >
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-8 h-8 rounded bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                <FlaskConical className="w-[18px] h-[18px]" aria-hidden="true" />
              </div>
              <p className="font-body text-body-sm text-on-surface">
                Evaluation Dataset: 1,000 Curated Prompt Pairs (Paraphrases + Negated Adversarial
                Traps + Runaway Agent Traces)
              </p>
            </div>
            <span className="font-mono text-mono-sm px-2.5 py-1 rounded-full bg-primary-container text-on-primary-container shrink-0">
              n = 1,000 • 200 threads
            </span>
          </section>

          {/* 2. Recharts Grouped Bar Chart + 4-System Cards (System 4 highlighted in Emerald #10B981) */}
          <section
            aria-label="Grouped Benchmark Chart"
            className="bg-surface border border-border rounded-md p-5 flex flex-col gap-4"
          >
            <header className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-col gap-0.5">
                <h2 className="font-headline text-headline-md text-on-surface">
                  Cache Hit Rate vs. False-Positive Error Rate
                </h2>
                <p className="font-body text-body-sm text-on-surface-muted">
                  Higher hit rate and lower false-positive rate indicate stronger semantic precision
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-on-surface-muted shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-sm text-on-surface-muted">
                    Baseline Hit Rate (%)
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-success shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-sm text-on-surface">
                    TokenShield Hit Rate (%)
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-error shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-sm text-on-surface-muted">
                    False-Positive Error Rate (%)
                  </span>
                </div>
              </div>
            </header>

            <BenchmarkComparisonChart systems={BENCHMARK_SYSTEMS} />

            {/* 4 System Summary Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
              {BENCHMARK_SYSTEMS.map((sys) => (
                <article
                  key={sys.id}
                  className={`p-3.5 rounded flex flex-col justify-between gap-3 border ${
                    sys.highlightEmerald
                      ? "bg-surface-elevated border-success"
                      : "bg-canvas border-border"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-col gap-0.5">
                      <span className="font-title text-title-sm text-on-surface">{sys.name}</span>
                      <span className="font-body text-body-sm text-on-surface-muted">
                        {sys.subtitle}
                      </span>
                    </div>
                    {sys.highlightEmerald && (
                      <span className="px-2 py-0.5 rounded-full bg-success-container text-on-success-container font-mono text-mono-sm">
                        PROPOSED
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-2 gap-2 pt-2 border-t border-border-subtle">
                    <div className="flex flex-col">
                      <span className="font-label text-label-sm text-on-surface-muted">
                        Hit Rate
                      </span>
                      <span
                        className={`font-mono text-mono-md font-semibold tabular-nums ${
                          sys.highlightEmerald ? "text-success" : "text-on-surface"
                        }`}
                      >
                        {sys.hitRatePct.toFixed(1)}%
                      </span>
                    </div>
                    <div className="flex flex-col">
                      <span className="font-label text-label-sm text-on-surface-muted">
                        FP Error
                      </span>
                      <span
                        className={`font-mono text-mono-md font-semibold tabular-nums ${
                          sys.falsePositivePct >= 2
                            ? "text-error"
                            : sys.highlightEmerald
                              ? "text-success"
                              : "text-on-surface-muted"
                        }`}
                      >
                        {sys.falsePositivePct.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </section>

          {/* 3. Compact Comparison Matrix Table */}
          <section
            aria-label="Targets vs Measured Benchmark Matrix"
            className="bg-surface border border-border rounded-md overflow-hidden"
          >
            <header className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-col gap-0.5">
                <h2 className="font-headline text-headline-md text-on-surface">
                  3-Baseline Comparison Matrix (Targets vs. Measured)
                </h2>
                <p className="font-body text-body-sm text-on-surface-muted">
                  Acceptance gates aligned with SRS Non-Functional Requirements (NFR-01 through NFR-04)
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
                      Evaluation Metric
                    </th>
                    <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                      Target Gate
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
                      TokenShield (Measured)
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

          {/* 4. Live Threshold Configuration Summary Cards */}
          <section aria-label="Active Benchmark Threshold Configuration" className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-md">
            {POLICY_THRESHOLD_CONFIGS.map((cfg) => (
              <article
                key={cfg.id}
                className="bg-surface border border-border rounded-md p-4 flex flex-col justify-between gap-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm uppercase text-on-surface-muted">
                    {cfg.title}
                  </span>
                  <span className="w-2 h-2 rounded-full bg-success shrink-0" aria-hidden="true" />
                </div>
                <p className="font-mono text-mono-lg text-on-surface tabular-nums">
                  {cfg.valueLabel}
                </p>
                <p className="font-body text-body-sm text-on-surface-muted">{cfg.description}</p>
              </article>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}

export function ResilienceBenchmarksView({
  defaultTab = "policies",
}: {
  defaultTab?: "policies" | "benchmarks";
}) {
  return (
    <Suspense
      fallback={
        <div className="bg-surface border border-border rounded-md p-6 font-mono text-mono-sm text-on-surface-muted">
          Loading Resilience &amp; Benchmarks console...
        </div>
      }
    >
      <ResilienceBenchmarksContent defaultTab={defaultTab} />
    </Suspense>
  );
}
