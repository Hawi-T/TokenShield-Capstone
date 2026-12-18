"use client";

import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SpendComparisonPoint } from "@/lib/mockData";

interface SpendSavingsChartProps {
  data: SpendComparisonPoint[];
  savedUsdTotal: number;
}

export function SpendSavingsChart({ data, savedUsdTotal }: SpendSavingsChartProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="w-full h-56 rounded bg-canvas border border-border-subtle flex items-center justify-center font-mono text-mono-sm text-on-surface-muted">
        Loading cumulative spend chart...
      </div>
    );
  }

  return (
    <div className="relative w-full h-56 bg-canvas border border-border-subtle rounded p-3">
      <div className="pointer-events-none absolute right-6 top-16 z-10 px-2.5 py-1 rounded bg-success-container text-on-success-container font-mono text-mono-sm font-semibold tabular-nums border border-border">
        ${savedUsdTotal.toFixed(2)} saved
      </div>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="tokenshieldSavingsFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#10B981" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#10B981" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#27272A" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="timeLabel"
            stroke="#A1A1AA"
            tick={{ fill: "#A1A1AA", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
            tickLine={false}
            axisLine={{ stroke: "#27272A" }}
          />
          <YAxis
            stroke="#A1A1AA"
            tickFormatter={(v: number) => `$${v.toFixed(0)}`}
            tick={{ fill: "#A1A1AA", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
            tickLine={false}
            axisLine={false}
            width={48}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#18181B",
              border: "1px solid #27272A",
              borderRadius: "6px",
              color: "#FAFAFA",
              fontFamily: "JetBrains Mono, monospace",
              fontSize: "12px",
            }}
            formatter={(value: unknown, name: unknown) => {
              const num = typeof value === "number" ? value : Number(value ?? 0);
              const label =
                name === "uncachedSpend" ? "Uncached Baseline" : "TokenShield Actual";
              return [`$${num.toFixed(2)}`, label];
            }}
          />
          <Area
            type="monotone"
            dataKey="uncachedSpend"
            stroke="#A1A1AA"
            strokeWidth={2}
            strokeDasharray="6 4"
            fill="transparent"
            dot={false}
            activeDot={{ r: 4, fill: "#A1A1AA" }}
          />
          <Area
            type="monotone"
            dataKey="tokenshieldSpend"
            stroke="#10B981"
            strokeWidth={2.5}
            fill="url(#tokenshieldSavingsFill)"
            dot={false}
            activeDot={{ r: 4, fill: "#10B981" }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
