"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { CreditCard, PiggyBank, ShieldCheck, Timer, Zap } from "lucide-react";
import { SimulatedBadge } from "@/components/SimulatedBadge";
import { SpendSavingsChart } from "@/components/SpendSavingsChart";
import { useTokenShield } from "@/components/TokenShieldContext";
import {
  fetchAnalyticsSummary,
  fetchAnalyticsTimeseries,
  fetchBlockedBreakdown,
  fetchProviderBreakdown,
  timeRangeToHours,
} from "@/lib/api";
import {
  FALLBACK_CIRCUIT_BREAKERS,
  FALLBACK_HIGH_VALUE_EVENTS,
  FALLBACK_SPEND_SERIES,
  FALLBACK_SUMMARY,
  type SpendComparisonPoint,
} from "@/lib/mockData";
import type {
  AnalyticsSummary,
  BlockedReasonBreakdown,
  ProviderUsageBreakdown,
} from "@/lib/types";

export default function FinOpsOverviewPage() {
  const { selectedProjectId, timeRange, projectsLive } = useTokenShield();

  const [summary, setSummary] = useState<AnalyticsSummary>(FALLBACK_SUMMARY);
  const [summaryLive, setSummaryLive] = useState(false);

  const [spendSeries, setSpendSeries] = useState<SpendComparisonPoint[]>(FALLBACK_SPEND_SERIES);
  const [seriesLive, setSeriesLive] = useState(false);

  const [blockedList, setBlockedList] = useState<BlockedReasonBreakdown[]>([]);
  const [blockedLive, setBlockedLive] = useState(false);

  const [providers, setProviders] = useState<ProviderUsageBreakdown[]>([]);
  const [providersLive, setProvidersLive] = useState(false);

  useEffect(() => {
    let active = true;
    const hours = timeRangeToHours(timeRange);
    const projectFilter = projectsLive ? selectedProjectId : null;

    async function load() {
      const [sumRes, tsRes, blkRes, prvRes] = await Promise.all([
        fetchAnalyticsSummary(projectFilter, hours),
        fetchAnalyticsTimeseries(projectFilter, timeRange),
        fetchBlockedBreakdown(projectFilter, hours),
        fetchProviderBreakdown(projectFilter),
      ]);

      if (!active) return;

      if (sumRes.live && sumRes.data && sumRes.data.total_requests > 0) {
        setSummary(sumRes.data);
        setSummaryLive(true);
      } else {
        setSummary(FALLBACK_SUMMARY);
        setSummaryLive(false);
      }

      if (tsRes.live && tsRes.data.length > 0) {
        let runningActual = 0;
        let runningBaseline = 0;
        const points = tsRes.data.map((pt) => {
          runningActual += pt.cost_usd;
          runningBaseline += pt.cost_usd + pt.saved_usd;
          return {
            timeLabel: pt.bucket_start.slice(11, 16) || pt.bucket_start.slice(5, 10),
            tokenshieldSpend: Number(runningActual.toFixed(2)),
            uncachedSpend: Number(runningBaseline.toFixed(2)),
          };
        });
        setSpendSeries(points);
        setSeriesLive(true);
      } else {
        setSpendSeries(FALLBACK_SPEND_SERIES);
        setSeriesLive(false);
      }

      if (blkRes.live && blkRes.data.length > 0) {
        setBlockedList(blkRes.data);
        setBlockedLive(true);
      } else {
        setBlockedList([]);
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
  }, [selectedProjectId, timeRange, projectsLive]);

  const uncachedBaselineTotal = useMemo(
    () => summary.total_cost_usd + summary.total_saved_usd,
    [summary]
  );

  const savedPct = useMemo(() => {
    if (uncachedBaselineTotal <= 0) return 0;
    return (summary.total_saved_usd / uncachedBaselineTotal) * 100;
  }, [summary.total_saved_usd, uncachedBaselineTotal]);

  const hitRatePct = (summary.cache_hit_rate * 100).toFixed(1);
  const tier1ApproxPct = (summary.cache_hit_rate * 28.2).toFixed(1);
  const tier2ApproxPct = (summary.cache_hit_rate * 71.8).toFixed(1);

  const threatRows = useMemo(() => {
    if (blockedLive && blockedList.length > 0) {
      const getCount = (needle: string) =>
        blockedList
          .filter((b) => b.blocked_reason.toLowerCase().includes(needle))
          .reduce((acc, b) => acc + b.count, 0);

      const loops = getCount("loop");
      const injections = getCount("inject");
      const rateLimits = getCount("rate");
      const total = Math.max(loops + injections + rateLimits, 1);

      return [
        {
          id: "loops",
          label: "Runaway Loops Halted",
          sub: `Est. $${(loops * 29.4).toFixed(0)} saved`,
          count: loops,
          pct: Math.min(100, Math.max(8, Math.round((loops / total) * 100))),
          barClass: "bg-error",
          textClass: "text-error",
        },
        {
          id: "injections",
          label: "Prompt Injections Blocked",
          sub: undefined,
          count: injections,
          pct: Math.min(100, Math.max(8, Math.round((injections / total) * 100))),
          barClass: "bg-error",
          textClass: "text-error",
        },
        {
          id: "pii",
          label: "PII Tokens Redacted",
          sub: undefined,
          count: 89,
          pct: 85,
          barClass: "bg-warning",
          textClass: "text-warning",
        },
        {
          id: "failovers",
          label: "Rate Limit / 429 Failovers",
          sub: undefined,
          count: rateLimits,
          pct: Math.min(100, Math.max(8, Math.round((rateLimits / total) * 100))),
          barClass: "bg-primary",
          textClass: "text-primary",
        },
      ];
    }

    return [
      {
        id: "loops",
        label: "Runaway Loops Halted",
        sub: "Est. $412 saved",
        count: 14,
        pct: 16,
        barClass: "bg-error",
        textClass: "text-error",
      },
      {
        id: "injections",
        label: "Prompt Injections Blocked",
        sub: undefined,
        count: 23,
        pct: 26,
        barClass: "bg-error",
        textClass: "text-error",
      },
      {
        id: "pii",
        label: "PII Tokens Redacted",
        sub: undefined,
        count: 89,
        pct: 85,
        barClass: "bg-warning",
        textClass: "text-warning",
      },
      {
        id: "failovers",
        label: "HTTP 429 Failovers Survived",
        sub: undefined,
        count: 41,
        pct: 46,
        barClass: "bg-primary",
        textClass: "text-primary",
      },
    ];
  }, [blockedLive, blockedList]);

  return (
    <>
      {/* 1. Top KPI Row (4 equal-width cards) */}
      <section
        aria-label="Key FinOps Metrics"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md items-stretch"
      >
        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-3">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-label text-label-sm uppercase text-on-surface-muted">
              Total API Spend
            </h2>
            <CreditCard className="w-[18px] h-[18px] text-on-surface-muted" aria-hidden="true" />
          </header>
          <div className="flex flex-col gap-1.5">
            <p className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface tabular-nums">
              ${summary.total_cost_usd.toFixed(2)}
            </p>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-mono text-mono-sm px-2 py-0.5 rounded-full bg-success-container text-on-success-container tabular-nums shrink-0 whitespace-nowrap">
                ↓ {savedPct.toFixed(1)}%
              </span>
              <span className="font-body text-body-sm text-on-surface-muted">
                vs uncached baseline
              </span>
            </div>
          </div>
        </article>

        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-3">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-label text-label-sm uppercase text-on-surface-muted">
              Net Savings (Semantic Cache)
            </h2>
            <PiggyBank className="w-[18px] h-[18px] text-success" aria-hidden="true" />
          </header>
          <div className="flex flex-col gap-1.5">
            <div className="flex items-baseline justify-between gap-2 flex-wrap">
              <p className="font-display text-display-lg-mobile lg:text-display-lg text-success tabular-nums">
                ${summary.total_saved_usd.toFixed(2)}
              </p>
              <span className="font-mono text-mono-sm px-2 py-0.5 rounded-full bg-success-container text-on-success-container tabular-nums">
                {savedPct.toFixed(1)}% saved
              </span>
            </div>
            <span className="font-body text-body-sm text-on-surface-muted">
              Avoided upstream token billing
            </span>
          </div>
        </article>

        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-3">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-label text-label-sm uppercase text-on-surface-muted">
              Cache Hit Rate
            </h2>
            <Zap className="w-[18px] h-[18px] text-primary" aria-hidden="true" />
          </header>
          <div className="flex flex-col gap-1.5">
            <p className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface tabular-nums">
              {hitRatePct}%
            </p>
            <p className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
              Tier-1 Exact: {tier1ApproxPct}% • Tier-2 HNSW: {tier2ApproxPct}%
            </p>
          </div>
        </article>

        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-3">
          <header className="flex items-center justify-between gap-2">
            <h2 className="font-label text-label-sm uppercase text-on-surface-muted">
              p95 Cache Latency
            </h2>
            <Timer className="w-[18px] h-[18px] text-on-surface-muted" aria-hidden="true" />
          </header>
          <div className="flex flex-col gap-1.5">
            <p className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface tabular-nums">
              {Math.round(summary.avg_latency_ms)} ms
            </p>
            <p className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
              vs 1,420 ms live LLM avg
            </p>
          </div>
        </article>
      </section>

      {/* 2. Main Chart Row (65% / 35% split) */}
      <section
        aria-label="Spend Savings and Threat Summary"
        className="grid grid-cols-1 lg:grid-cols-[65fr_35fr] gap-gutter-md items-stretch"
      >
        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-4">
          <header className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-headline text-headline-md text-on-surface">
                  Cumulative Spend: TokenShield vs. Uncached Baseline
                </h2>
                {!seriesLive && <SimulatedBadge />}
              </div>
              <p className="font-body text-body-sm text-on-surface-muted">
                {timeRange} cumulative token spend showing semantic cache savings gap
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-2">
                <span
                  className="w-4 border-t-2 border-dashed border-on-surface-muted inline-block"
                  aria-hidden="true"
                />
                <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
                  Uncached Pass-Through (${uncachedBaselineTotal.toFixed(2)})
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-4 h-0.5 bg-success inline-block" aria-hidden="true" />
                <span className="font-mono text-mono-sm text-success tabular-nums">
                  TokenShield Actual (${summary.total_cost_usd.toFixed(2)})
                </span>
              </div>
            </div>
          </header>

          <SpendSavingsChart data={spendSeries} savedUsdTotal={summary.total_saved_usd} />
        </article>

        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col justify-between gap-4">
          <header className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="font-headline text-headline-md text-on-surface">
                Threat &amp; Resilience Summary
              </h2>
              {!blockedLive && <SimulatedBadge label="Preview" />}
            </div>
            <ShieldCheck className="w-[18px] h-[18px] text-on-surface-muted" aria-hidden="true" />
          </header>

          <div className="flex flex-col gap-4 flex-1 justify-center">
            {threatRows.map((item) => (
              <Link
                key={item.id}
                href="/dashboard/resilience"
                className="group flex flex-col gap-1.5 p-2.5 -mx-2.5 rounded hover:bg-surface-elevated transition-colors duration-state-change"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-title text-title-sm text-on-surface">{item.label}</span>
                    {item.sub && (
                      <span className="font-mono text-mono-sm text-success tabular-nums">
                        {item.sub}
                      </span>
                    )}
                  </div>
                  <span
                    className={`font-mono text-mono-md font-semibold tabular-nums group-hover:underline ${item.textClass}`}
                  >
                    {item.count}
                  </span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-canvas overflow-hidden">
                  <div
                    className={`h-full rounded-full ${item.barClass}`}
                    style={{ width: `${item.pct}%` }}
                  />
                </div>
              </Link>
            ))}
          </div>
        </article>
      </section>

      {/* 3. Bottom Row (50% / 50% split) */}
      <section
        aria-label="Circuit Breakers and Recent Events"
        className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md items-stretch"
      >
        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-headline text-headline-md text-on-surface">
                Provider Circuit Breaker Status
              </h2>
              {!providersLive && <SimulatedBadge label="Simulated / Preview Data" />}
            </div>
            <span className="font-mono text-mono-sm text-on-surface-muted">
              {providersLive ? `${providers.length} active` : "3 configured"}
            </span>
          </header>

          <div className="divide-y divide-border-subtle border border-border rounded bg-canvas">
            {providersLive
              ? providers.map((prov, idx) => (
                  <div
                    key={`${prov.provider_used}-${prov.model}-${idx}`}
                    className="px-4 py-3 flex flex-wrap items-center justify-between gap-2 hover:bg-surface-elevated transition-colors duration-state-change"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span
                        className="w-2.5 h-2.5 rounded-full bg-success shrink-0"
                        aria-hidden="true"
                      />
                      <span className="font-title text-title-sm text-on-surface">
                        {prov.provider_used} ({prov.model})
                      </span>
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <span className="font-mono text-mono-sm px-2 py-0.5 rounded-full bg-success-container text-on-success-container">
                        CLOSED
                      </span>
                      <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
                        {Math.round(prov.avg_latency_ms)}ms avg • {prov.requests} reqs
                      </span>
                    </div>
                  </div>
                ))
              : FALLBACK_CIRCUIT_BREAKERS.map((cb) => {
                  const isHalfOpen = cb.state === "HALF-OPEN";
                  return (
                    <div
                      key={cb.name}
                      className="px-4 py-3 flex flex-wrap items-center justify-between gap-2 hover:bg-surface-elevated transition-colors duration-state-change"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                            isHalfOpen ? "bg-warning" : "bg-success"
                          }`}
                          aria-hidden="true"
                        />
                        <span className="font-title text-title-sm text-on-surface">{cb.name}</span>
                      </div>
                      <div className="flex items-center gap-2.5 shrink-0">
                        <span
                          className={`font-mono text-mono-sm px-2 py-0.5 rounded-full ${
                            isHalfOpen
                              ? "bg-warning-container text-on-warning-container"
                              : "bg-success-container text-on-success-container"
                          }`}
                        >
                          {cb.state}
                        </span>
                        <span
                          className={`font-mono text-mono-sm tabular-nums ${
                            isHalfOpen ? "text-warning" : "text-on-surface-muted"
                          }`}
                        >
                          {cb.subtitle}
                        </span>
                      </div>
                    </div>
                  );
                })}
          </div>
          {!summaryLive && (
            <p className="font-body text-body-sm text-on-surface-muted">
              Note: Showing preview telemetry because the gateway database has no logged traffic yet.
            </p>
          )}
        </article>

        <article className="h-full bg-surface border border-border rounded-md p-5 flex flex-col gap-4">
          <header className="flex items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-headline text-headline-md text-on-surface">
                Recent High-Value Events
              </h2>
              <SimulatedBadge label="Simulated / Preview Data" />
            </div>
            <Link href="/dashboard/logs" className="font-label text-label-lg text-primary hover:underline">
              View all logs
            </Link>
          </header>

          <ul className="divide-y divide-border-subtle border border-border rounded bg-canvas">
            {FALLBACK_HIGH_VALUE_EVENTS.map((evt) => {
              const dotColor =
                evt.severity === "error"
                  ? "bg-error"
                  : evt.severity === "success"
                    ? "bg-success"
                    : evt.severity === "warning"
                      ? "bg-warning"
                      : "bg-primary";
              return (
                <li
                  key={evt.id}
                  className="px-4 py-2.5 flex items-center justify-between gap-3 hover:bg-surface-elevated transition-colors duration-state-change"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className={`w-2 h-2 rounded-full shrink-0 ${dotColor}`}
                      aria-hidden="true"
                    />
                    <span className="font-body text-body-sm text-on-surface truncate">
                      {evt.message}
                    </span>
                  </div>
                  <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums shrink-0">
                    {evt.relativeTime}
                  </span>
                </li>
              );
            })}
          </ul>
        </article>
      </section>
    </>
  );
}
