const PIPELINE_STAGES = [
  { step: "01", name: "Auth & Security Guardrails", owner: "Sub-Group 4" },
  { step: "02", name: "Atomic Token-Bucket Rate Limiter", owner: "Sub-Group 1" },
  { step: "03", name: "Semantic Loop Detector", owner: "Sub-Group 3" },
  { step: "04", name: "Tier-1 Exact Cache (Redis)", owner: "Sub-Group 2" },
  { step: "05", name: "Tier-2 HNSW Semantic Cache & Intent Verifier", owner: "Sub-Group 2" },
  { step: "06", name: "Circuit Breaker & Provider Failover", owner: "Sub-Group 3 & 1" },
  { step: "07", name: "Async PostgreSQL Telemetry Log", owner: "Sub-Group 5" },
];

export default function HomePage() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  return (
    <main className="mx-auto max-w-6xl px-6 py-12">
      <header className="mb-10 flex flex-col gap-2 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="inline-flex items-center rounded-full bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400 ring-1 ring-emerald-500/30">
            Walking Skeleton v0.1
          </span>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-white">
            TokenShield Gateway Console
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Intent-Verified Semantic Caching, Loop Detection & Cost-Anomaly Circuit Breaking
          </p>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-900/70 px-4 py-3 text-xs text-slate-300">
          <div className="text-slate-400">Gateway Endpoint</div>
          <code className="font-mono text-emerald-400">{apiUrl}</code>
        </div>
      </header>

      <section className="mb-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "p95 Cache Target", value: "< 50 ms", sub: "NFR-01" },
          { label: "False-Positive Ceiling", value: "< 2.0%", sub: "NFR-02" },
          { label: "Concurrency Safety", value: "0 Leaked", sub: "NFR-03 (200 threads)" },
          { label: "Coverage Target", value: ">= 85%", sub: "NFR-04" },
        ].map((metric) => (
          <div
            key={metric.label}
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-5"
          >
            <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
              {metric.label}
            </div>
            <div className="mt-2 text-2xl font-semibold text-white">{metric.value}</div>
            <div className="mt-1 text-xs text-slate-500">{metric.sub}</div>
          </div>
        ))}
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <h2 className="text-lg font-semibold text-white">Frozen Middleware Pipeline</h2>
        <p className="mt-1 text-sm text-slate-400">
          Every request to <code className="text-emerald-400">POST /v1/chat/completions</code>{" "}
          traverses these stages in order.
        </p>
        <ol className="mt-5 space-y-3">
          {PIPELINE_STAGES.map((stage) => (
            <li
              key={stage.step}
              className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-4 py-3"
            >
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs font-semibold text-emerald-400">
                  {stage.step}
                </span>
                <span className="text-sm font-medium text-slate-200">{stage.name}</span>
              </div>
              <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs text-slate-300">
                {stage.owner}
              </span>
            </li>
          ))}
        </ol>
      </section>
    </main>
  );
}
