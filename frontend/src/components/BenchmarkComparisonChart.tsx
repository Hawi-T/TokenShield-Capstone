"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BenchmarkSystemResult } from "@/lib/types";

interface BenchmarkComparisonChartProps {
  systems: BenchmarkSystemResult[];
}

export function BenchmarkComparisonChart({ systems }: BenchmarkComparisonChartProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="w-full h-64 rounded bg-canvas border border-border-subtle flex items-center justify-center font-mono text-mono-sm text-on-surface-muted">
        Loading 3-baseline benchmark chart...
      </div>
    );
  }

  return (
    <div className="w-full h-64 bg-canvas border border-border-subtle rounded p-3">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={systems} margin={{ top: 12, right: 16, left: 0, bottom: 4 }} barGap={8}>
          <CartesianGrid stroke="#27272A" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="name"
            stroke="#A1A1AA"
            tick={{ fill: "#A1A1AA", fontSize: 11, fontFamily: "Inter, sans-serif" }}
            tickLine={false}
            axisLine={{ stroke: "#27272A" }}
          />
          <YAxis
            domain={[0, 80]}
            tickFormatter={(v: number) => `${v}%`}
            tick={{ fill: "#A1A1AA", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
            tickLine={false}
            axisLine={false}
            width={42}
          />
          <Tooltip
            cursor={{ fill: "rgba(39, 39, 42, 0.35)" }}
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
                name === "hitRatePct" ? "Cache Hit Rate" : "False-Positive Error Rate";
              return [`${num.toFixed(1)}%`, label];
            }}
          />
          <Bar dataKey="hitRatePct" name="hitRatePct" radius={[4, 4, 0, 0]} maxBarSize={42}>
            {systems.map((sys) => (
              <Cell
                key={`hit-${sys.id}`}
                fill={sys.highlightEmerald ? "#10B981" : "#A1A1AA"}
              />
            ))}
          </Bar>
          <Bar
            dataKey="falsePositivePct"
            name="falsePositivePct"
            radius={[4, 4, 0, 0]}
            maxBarSize={42}
            fill="#EF4444"
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
