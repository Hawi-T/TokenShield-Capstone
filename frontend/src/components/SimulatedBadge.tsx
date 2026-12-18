"use client";

import { Sparkles } from "lucide-react";

interface SimulatedBadgeProps {
  label?: string;
  className?: string;
}

export function SimulatedBadge({
  label = "Simulated / Preview Data",
  className = "",
}: SimulatedBadgeProps) {
  return (
    <span
      role="status"
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-elevated border border-border font-mono text-mono-sm text-on-surface-muted whitespace-nowrap ${className}`}
      title="Fallback preview values shown until live backend telemetry is available"
    >
      <Sparkles className="w-3 h-3 text-warning shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
