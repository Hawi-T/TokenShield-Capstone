"use client";

import { useMemo, useState } from "react";
import { Download, Search, ShieldCheck, X } from "lucide-react";
import { SimulatedBadge } from "@/components/SimulatedBadge";
import { FALLBACK_AUDIT_LOGS } from "@/lib/mockData";
import type { AuditLogEntry, LogOutcomeFilter } from "@/lib/types";

const FILTER_PILLS: Array<{ id: LogOutcomeFilter; label: string }> = [
  { id: "all", label: "All" },
  { id: "hit", label: "Cache Hits" },
  { id: "miss", label: "Cache Miss" },
  { id: "loop", label: "Loop Halted" },
  { id: "inject", label: "Injection Blocked" },
  { id: "pii", label: "PII Redacted" },
  { id: "failover", label: "429 Failover" },
];

export default function RequestLogsPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [dateFilter, setDateFilter] = useState("2026-12-19");
  const [outcomeFilter, setOutcomeFilter] = useState<LogOutcomeFilter>("all");
  const [selectedId, setSelectedId] = useState<string>(FALLBACK_AUDIT_LOGS[0].id);
  const [inspectorOpen, setInspectorOpen] = useState<boolean>(true);

  const filteredLogs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return FALLBACK_AUDIT_LOGS.filter((row) => {
      const matchesOutcome = outcomeFilter === "all" || row.filterTags.includes(outcomeFilter);
      const matchesQuery =
        !q ||
        row.sessionId.toLowerCase().includes(q) ||
        row.promptSnippet.toLowerCase().includes(q) ||
        row.fullPrompt.toLowerCase().includes(q);
      return matchesOutcome && matchesQuery;
    });
  }, [outcomeFilter, searchQuery]);

  const selectedEntry: AuditLogEntry | undefined =
    filteredLogs.find((r) => r.id === selectedId) ?? filteredLogs[0] ?? FALLBACK_AUDIT_LOGS[0];

  const handleExportCsv = () => {
    const headers = [
      "timestamp",
      "session_id",
      "prompt_snippet",
      "outcome",
      "similarity",
      "latency_ms",
      "cost_usd",
      "saved_usd",
      "provider",
    ];
    const lines = [
      headers.join(","),
      ...filteredLogs.map((r) =>
        [
          r.timestamp,
          r.sessionId,
          `"${r.promptSnippet.replace(/"/g, '""')}"`,
          r.outcomeBadge,
          r.similarity ?? "",
          r.latencyMs,
          r.costUsd.toFixed(4),
          r.savedUsd.toFixed(4),
          r.provider,
        ].join(",")
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `tokenshield-audit-logs-${dateFilter}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const badgeToneClass = (badge: AuditLogEntry["outcomeBadge"]) => {
    switch (badge) {
      case "HIT-T1":
      case "HIT-T2":
        return "bg-success-container text-on-success-container";
      case "LOOP":
      case "INJECT":
        return "bg-error-container text-on-error-container";
      case "FAILOVER":
        return "bg-primary-container text-on-primary-container";
      default:
        return "bg-surface-elevated text-on-surface-muted border border-border";
    }
  };

  return (
    <>
      {/* 1. Filter Toolbar */}
      <section
        aria-label="Log Filters"
        className="bg-surface border border-border rounded-md p-3.5 flex flex-col gap-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="relative flex-1 min-w-[220px] max-w-md">
            <Search
              className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="log-search"
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by prompt or session ID..."
              aria-label="Search by prompt or session ID"
              className="w-full pl-9 pr-3 py-1.5 rounded bg-canvas border border-border font-mono text-mono-sm text-on-surface placeholder:text-on-surface-muted focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <SimulatedBadge label="Simulated / Preview Data" />
            <label htmlFor="date-picker" className="sr-only">
              Filter date
            </label>
            <input
              id="date-picker"
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="rounded bg-canvas border border-border px-2.5 py-1.5 font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />

            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded bg-canvas border border-border text-on-surface font-label text-label-lg transition-colors duration-state-change hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <Download className="w-4 h-4" aria-hidden="true" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Outcome filters">
          {FILTER_PILLS.map((pill) => {
            const pressed = outcomeFilter === pill.id;
            return (
              <button
                key={pill.id}
                type="button"
                aria-pressed={pressed}
                onClick={() => setOutcomeFilter(pill.id)}
                className={`px-2.5 py-1 rounded-full border font-label text-label-sm transition-colors ${
                  pressed
                    ? "bg-primary-container border-primary text-on-primary-container"
                    : "bg-canvas border-border text-on-surface-muted hover:bg-surface-elevated hover:text-on-surface"
                }`}
              >
                {pill.label}
              </button>
            );
          })}
        </div>
      </section>

      {/* 2 & 3. High-Density Data Table + Right Inspector Drawer */}
      <div
        className={`grid grid-cols-1 ${
          inspectorOpen ? "lg:grid-cols-[1fr_320px]" : ""
        } gap-gutter-md items-start min-w-0`}
      >
        <section
          aria-label="Audit Log Entries"
          className="w-full min-w-0 overflow-x-auto bg-surface border border-border rounded-md"
        >
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-border bg-surface-elevated">
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted whitespace-nowrap">
                  Timestamp
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted whitespace-nowrap">
                  Session ID
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                  Prompt Snippet
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted whitespace-nowrap">
                  Outcome
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted text-right whitespace-nowrap">
                  Sim
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted text-right whitespace-nowrap">
                  Latency
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted text-right whitespace-nowrap">
                  Cost / Saved
                </th>
                <th className="px-2.5 py-2.5 font-label text-label-sm uppercase text-on-surface-muted whitespace-nowrap">
                  Provider
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {filteredLogs.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-8 text-center font-body text-body-sm text-on-surface-muted"
                  >
                    No audit logs match the active search or outcome filter.
                  </td>
                </tr>
              ) : (
                filteredLogs.map((row) => {
                  const isSelected = selectedEntry?.id === row.id && inspectorOpen;
                  return (
                    <tr
                      key={row.id}
                      aria-selected={isSelected}
                      onClick={() => {
                        setSelectedId(row.id);
                        setInspectorOpen(true);
                      }}
                      className={`cursor-pointer transition-colors duration-state-change ${
                        isSelected ? "bg-surface-elevated" : "hover:bg-surface-elevated"
                      }`}
                    >
                      <td className="px-2.5 py-2.5 whitespace-nowrap font-mono text-mono-sm text-on-surface-muted tabular-nums">
                        {row.timestamp}
                      </td>
                      <td className="px-2.5 py-2.5 whitespace-nowrap font-mono text-mono-sm text-on-surface">
                        {row.sessionId}
                      </td>
                      <td className="px-2.5 py-2.5 max-w-[200px]">
                        <p className="font-body text-body-sm text-on-surface truncate">
                          {row.promptSnippet}
                        </p>
                      </td>
                      <td className="px-2.5 py-2.5 whitespace-nowrap">
                        <span
                          className={`font-mono text-mono-sm px-2 py-0.5 rounded-full ${badgeToneClass(
                            row.outcomeBadge
                          )}`}
                        >
                          {row.outcomeBadge}
                        </span>
                      </td>
                      <td className="px-2.5 py-2.5 text-right whitespace-nowrap font-mono text-mono-sm tabular-nums text-success">
                        {row.similarity !== null ? row.similarity.toFixed(2) : "—"}
                      </td>
                      <td className="px-2.5 py-2.5 text-right whitespace-nowrap font-mono text-mono-sm text-on-surface tabular-nums">
                        {row.latencyMs.toLocaleString()} ms
                      </td>
                      <td className="px-2.5 py-2.5 text-right whitespace-nowrap font-mono text-mono-sm tabular-nums text-success">
                        ${row.costUsd.toFixed(2)} / +${row.savedUsd.toFixed(4)}
                      </td>
                      <td className="px-2.5 py-2.5 whitespace-nowrap font-body text-body-sm text-on-surface-muted">
                        {row.provider}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </section>

        {inspectorOpen && selectedEntry && (
          <aside
            aria-label="Selected Request Inspector"
            className="bg-surface border border-border rounded-md p-4 flex flex-col gap-4"
          >
            <header className="flex items-start justify-between gap-2 pb-3 border-b border-border">
              <div className="flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-mono-md text-on-surface">
                    {selectedEntry.sessionId}
                  </span>
                  <span
                    className={`font-mono text-mono-sm px-2 py-0.5 rounded-full ${badgeToneClass(
                      selectedEntry.outcomeBadge
                    )}`}
                  >
                    {selectedEntry.outcomeBadge}
                  </span>
                </div>
                <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
                  {selectedEntry.timestamp} UTC • {selectedEntry.latencyMs} ms
                </span>
              </div>
              <button
                type="button"
                aria-label="Close inspector"
                onClick={() => setInspectorOpen(false)}
                className="inline-flex items-center justify-center w-8 h-8 rounded bg-canvas border border-border text-on-surface-muted hover:bg-surface-elevated hover:text-on-surface transition-colors"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </header>

            <div className="flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-sm uppercase text-on-surface-muted truncate">
                  Similarity &amp; Intent Check
                </span>
                <span className="font-mono text-mono-sm text-success tabular-nums shrink-0">
                  Score: {selectedEntry.similarity !== null ? selectedEntry.similarity.toFixed(2) : "N/A"}
                </span>
              </div>
              <div
                className={`px-3 py-2 rounded border border-border flex items-center gap-2 ${
                  selectedEntry.intentPassed
                    ? "bg-success-container text-on-success-container"
                    : "bg-error-container text-on-error-container"
                }`}
              >
                <ShieldCheck className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="font-mono text-mono-sm">{selectedEntry.intentVerdict}</span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="bg-canvas border border-border rounded p-2.5 flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">PII Redacted</span>
                <span className="font-mono text-mono-sm text-warning">
                  {selectedEntry.piiRedactedLabel}
                </span>
              </div>
              <div className="bg-canvas border border-border rounded p-2.5 flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">USD Saved</span>
                <span className="font-mono text-mono-sm text-success tabular-nums">
                  +${selectedEntry.savedUsd.toFixed(4)}
                </span>
              </div>
              <div className="bg-canvas border border-border rounded p-2.5 flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">Input Tokens</span>
                <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                  {selectedEntry.inputTokens} tok
                </span>
              </div>
              <div className="bg-canvas border border-border rounded p-2.5 flex flex-col gap-1">
                <span className="font-label text-label-sm text-on-surface-muted">
                  Output Tokens
                </span>
                <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                  {selectedEntry.outputTokens} tok
                </span>
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <span className="font-label text-label-sm uppercase text-on-surface-muted">
                Request &amp; Response JSON
              </span>
              <pre className="bg-canvas border border-border rounded p-3 font-mono text-mono-sm text-on-surface overflow-x-auto whitespace-pre-wrap">
                <code>
                  {JSON.stringify(
                    {
                      request: {
                        session_id: selectedEntry.sessionId,
                        model: selectedEntry.model,
                        prompt: selectedEntry.fullPrompt,
                      },
                      response: {
                        cache_tier: selectedEntry.cacheTierLabel,
                        similarity: selectedEntry.similarity,
                        intent_verdict: selectedEntry.intentPassed ? "PASS" : "BLOCKED",
                        latency_ms: selectedEntry.latencyMs,
                        cost_usd: selectedEntry.costUsd,
                        saved_usd: selectedEntry.savedUsd,
                      },
                    },
                    null,
                    2
                  )}
                </code>
              </pre>
            </div>
          </aside>
        )}
      </div>
    </>
  );
}
