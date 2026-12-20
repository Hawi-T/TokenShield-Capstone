"use client";

import { useState } from "react";
import { BookOpen, Check, Copy, Lock, Server, ShieldAlert, Terminal } from "lucide-react";

type CodeLang = "python" | "node" | "curl";

const DOC_SECTIONS = [
  { id: "quickstart", label: "Quickstart" },
  { id: "sdk-examples", label: "SDK Examples" },
  { id: "response-metadata", label: "Response Metadata" },
  { id: "error-codes", label: "Error Codes & Limits" },
  { id: "security-local", label: "Security & Local Testing" },
  { id: "api-reference", label: "API Base Reference" },
];

const SDK_SNIPPETS: Record<CodeLang, { label: string; code: string }> = {
  python: {
    label: "Python",
    code: `from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="ts_live_9f4a8e21c07b4a929e31f84b",
)

resp = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "How do I open a Stripe billing portal?"}],
    extra_body={"session_id": "agent-session-42"},
)
print(resp.tokenshield_meta)`,
  },
  node: {
    label: "Node.js",
    code: `import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "http://localhost:8000/v1",
  apiKey: process.env.TOKENSHIELD_API_KEY,
});

const completion = await client.chat.completions.create({
  model: "gpt-4o-mini",
  messages: [{ role: "user", content: "Verify HMAC SHA-256 webhook signature" }],
});`,
  },
  curl: {
    label: "cURL",
    code: `curl -X POST http://localhost:8000/v1/chat/completions \\
  -H "Authorization: Bearer ts_live_9f4a8e21c07b4a929e31f84b" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "gpt-4o-mini",
    "session_id": "s-8842a1",
    "messages": [{"role": "user", "content": "How do I open a Stripe billing portal?"}]
  }'`,
  },
};

const META_FIELDS = [
  { field: "cache_hit", type: "boolean", desc: "True when served from Tier-1 Redis or Tier-2 HNSW cache." },
  { field: "cache_tier", type: '"none" | "exact" | "semantic"', desc: "Exact tier that satisfied the request." },
  { field: "similarity_score", type: "number | null", desc: "Cosine similarity score (0.0–1.0) on Tier-2 lookup." },
  { field: "latency_ms", type: "number", desc: "End-to-end gateway latency in milliseconds." },
  { field: "cost_usd", type: "number", desc: "Actual upstream token cost incurred (0.0 on cache hits)." },
  { field: "saved_usd", type: "number", desc: "Estimated upstream spend avoided by cache or loop halt." },
  { field: "blocked_reason", type: "string | null", desc: "Populated on pre-flight block (injection, loop, rate limit)." },
  { field: "provider_used", type: "string", desc: "Upstream target (primary_mock_llm, fallback_provider, cache, none)." },
];

const ERROR_CODES = [
  { code: "401", title: "Unauthorized", detail: "Missing, malformed, or revoked ts_live_... Bearer API key." },
  { code: "403", title: "Forbidden / Guardrail Block", detail: "Prompt injection pattern detected or monthly project budget cap exceeded." },
  { code: "429", title: "Rate Limit or Loop Halted", detail: "Atomic Redis token bucket exhausted or semantic loop detected in <= 3 turns." },
  { code: "503", title: "Service Unavailable", detail: "All upstream providers tripped OPEN or PostgreSQL/Redis dependency degraded." },
];

const API_ENDPOINTS = [
  { method: "GET", path: "/health", desc: "Checks PostgreSQL & Redis connectivity (returns 200 or 503)." },
  { method: "POST", path: "/v1/chat/completions", desc: "OpenAI-compatible proxy enforcing the 7-stage Kella | ኬላ pipeline." },
  { method: "GET / POST", path: "/api/v1/projects", desc: "List or create isolated tenant projects with budgets & RPM limits." },
  { method: "GET / POST", path: "/api/v1/projects/{id}/keys", desc: "List key metadata or issue new salted SHA-256 ts_live_... keys." },
  { method: "GET", path: "/api/v1/analytics/summary", desc: "Aggregated spend, net savings, hit rate, and p95/avg latency." },
  { method: "GET", path: "/api/v1/analytics/timeseries", desc: "Hourly or daily spend/savings time-series buckets." },
  { method: "GET", path: "/api/v1/analytics/blocked", desc: "Counts grouped by blocked_reason (loops, injections, rate limits)." },
  { method: "GET", path: "/api/v1/analytics/providers", desc: "Usage, latency, and cost breakdown per provider and model." },
];

export default function DocsPage() {
  const [activeSection, setActiveSection] = useState("quickstart");
  const [lang, setLang] = useState<CodeLang>("python");
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(SDK_SNIPPETS[lang].code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="py-14 bg-transparent">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-[240px_1fr] gap-8 items-start">
        {/* Sticky Left Sidebar */}
        <aside className="lg:sticky lg:top-24 bg-[#111114]/80 backdrop-blur-md border border-border rounded-md p-3 flex flex-col gap-1">
          <div className="flex items-center gap-2 px-2.5 py-2 border-b border-border mb-1">
            <BookOpen className="w-4 h-4 text-primary" aria-hidden="true" />
            <span className="font-title text-title-sm text-on-surface">Developer Docs</span>
          </div>
          {DOC_SECTIONS.map((sec) => {
            const active = activeSection === sec.id;
            return (
              <a
                key={sec.id}
                href={`#${sec.id}`}
                onClick={() => setActiveSection(sec.id)}
                className={`px-3 py-2 rounded font-label text-label-sm transition-colors ${
                  active
                    ? "bg-surface-elevated border border-border text-on-surface"
                    : "text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated/50"
                }`}
              >
                {sec.label}
              </a>
            );
          })}
        </aside>

        {/* Main Docs Content */}
        <div className="flex flex-col gap-10 min-w-0">
          {/* 1. Quickstart */}
          <section id="quickstart" className="scroll-mt-24 space-y-3">
            <span className="font-mono text-mono-sm uppercase text-success">Quickstart</span>
            <h1 className="font-headline text-3xl sm:text-4xl font-semibold text-on-surface">
              1-Line Drop-In Integration
            </h1>
            <p className="font-body text-body-md text-on-surface-muted leading-relaxed">
              Kella | ኬላ exposes an OpenAI-compatible{" "}
              <code className="font-mono text-primary">POST /v1/chat/completions</code> endpoint.
              Point your existing client&apos;s <code className="font-mono text-on-surface">base_url</code>{" "}
              to <code className="font-mono text-on-surface">http://localhost:8000/v1</code> and pass
              your <code className="font-mono text-success">ts_live_...</code> project key.
            </p>
          </section>

          {/* 2. SDK Examples */}
          <section id="sdk-examples" className="scroll-mt-24 space-y-4">
            <h2 className="font-headline text-headline-lg text-on-surface">SDK Examples</h2>
            <div className="bg-surface border border-border rounded-lg overflow-hidden">
              <div className="flex items-center justify-between px-4 py-2.5 bg-surface-elevated border-b border-border">
                <div className="flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-primary" aria-hidden="true" />
                  <div role="tablist" aria-label="SDK Language" className="flex gap-1">
                    {(Object.keys(SDK_SNIPPETS) as CodeLang[]).map((key) => (
                      <button
                        key={key}
                        type="button"
                        role="tab"
                        aria-selected={lang === key}
                        onClick={() => setLang(key)}
                        className={`px-2.5 py-1 rounded font-mono text-mono-sm transition-colors ${
                          lang === key
                            ? "bg-surface border border-border text-on-surface"
                            : "text-on-surface-muted hover:text-on-surface"
                        }`}
                      >
                        {SDK_SNIPPETS[key].label}
                      </button>
                    ))}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleCopy}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-canvas border border-border font-label text-label-sm text-on-surface hover:bg-surface"
                >
                  {copied ? (
                    <Check className="w-3.5 h-3.5 text-success" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                  <span>{copied ? "Copied" : "Copy"}</span>
                </button>
              </div>
              <pre className="p-4 sm:p-5 bg-canvas font-mono text-mono-sm text-on-surface overflow-x-auto leading-relaxed">
                <code>{SDK_SNIPPETS[lang].code}</code>
              </pre>
            </div>
          </section>

          {/* 3. Response Metadata */}
          <section id="response-metadata" className="scroll-mt-24 space-y-4">
            <h2 className="font-headline text-headline-lg text-on-surface">
              Response Metadata (<code className="font-mono text-primary">tokenshield_meta</code>)
            </h2>
            <div className="bg-surface border border-border rounded-md overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-border bg-surface-elevated">
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Field
                      </th>
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Type
                      </th>
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Description
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {META_FIELDS.map((row) => (
                      <tr key={row.field}>
                        <td className="px-4 py-2.5 font-mono text-mono-sm text-primary">
                          {row.field}
                        </td>
                        <td className="px-4 py-2.5 font-mono text-mono-sm text-on-surface-muted">
                          {row.type}
                        </td>
                        <td className="px-4 py-2.5 font-body text-body-sm text-on-surface">
                          {row.desc}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <pre className="bg-surface border border-border rounded-md p-4 font-mono text-mono-sm text-on-surface overflow-x-auto">
              <code>{`{
  "id": "chatcmpl-ts-8f2a9c10",
  "object": "chat.completion",
  "model": "gpt-4o-mini",
  "tokenshield_meta": {
    "cache_hit": true,
    "cache_tier": "semantic",
    "similarity_score": 0.952,
    "latency_ms": 34.3,
    "cost_usd": 0.0,
    "saved_usd": 0.0042,
    "blocked_reason": null,
    "provider_used": "cache"
  }
}`}</code>
            </pre>
          </section>

          {/* 4. Error Codes & Rate Limits */}
          <section id="error-codes" className="scroll-mt-24 space-y-4">
            <h2 className="font-headline text-headline-lg text-on-surface">
              Error Codes &amp; Rate Limits
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {ERROR_CODES.map((err) => (
                <article
                  key={err.code}
                  className="bg-surface border border-border rounded-md p-4 flex flex-col gap-1.5"
                >
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-error" aria-hidden="true" />
                    <span className="font-mono text-mono-md font-semibold text-on-surface">
                      HTTP {err.code} — {err.title}
                    </span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-muted">{err.detail}</p>
                </article>
              ))}
            </div>
          </section>

          {/* 5. Security & Local Testing */}
          <section id="security-local" className="scroll-mt-24 space-y-4">
            <h2 className="font-headline text-headline-lg text-on-surface">
              Security &amp; Local Testing
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <article className="bg-surface border border-border rounded-md p-5 space-y-2">
                <div className="flex items-center gap-2 text-primary">
                  <Lock className="w-4 h-4" aria-hidden="true" />
                  <h3 className="font-title text-title-sm text-on-surface">
                    Salted SHA-256 Keys &amp; PII Redaction
                  </h3>
                </div>
                <p className="font-body text-body-sm text-on-surface-muted leading-relaxed">
                  API keys are peppered + SHA-256 hashed before storage and verified in constant
                  time. Emails, phone numbers, and secret tokens are redacted in Stage 1 before any
                  embedding or upstream provider call.
                </p>
              </article>

              <article className="bg-surface border border-border rounded-md p-5 space-y-2">
                <div className="flex items-center gap-2 text-success">
                  <Server className="w-4 h-4" aria-hidden="true" />
                  <h3 className="font-title text-title-sm text-on-surface">
                    Zero-Cost Mock LLM &amp; Ollama
                  </h3>
                </div>
                <p className="font-body text-body-sm text-on-surface-muted leading-relaxed">
                  Run PostgreSQL 16 + Redis 7 via <code className="font-mono">docker compose up -d</code>,
                  launch <code className="font-mono">mock_llm/server.py</code> on port{" "}
                  <code className="font-mono">8001</code>, and test normal, HTTP 429, and HTTP 500
                  failover with zero paid API keys.
                </p>
              </article>
            </div>
          </section>

          {/* 6. API Base Reference */}
          <section id="api-reference" className="scroll-mt-24 space-y-4">
            <h2 className="font-headline text-headline-lg text-on-surface">API Base Reference</h2>
            <div className="bg-surface border border-border rounded-md overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-border bg-surface-elevated">
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Method
                      </th>
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Endpoint
                      </th>
                      <th className="px-4 py-2.5 font-label text-label-sm uppercase text-on-surface-muted">
                        Purpose
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {API_ENDPOINTS.map((ep) => (
                      <tr key={ep.path}>
                        <td className="px-4 py-2.5 font-mono text-mono-sm text-success whitespace-nowrap">
                          {ep.method}
                        </td>
                        <td className="px-4 py-2.5 font-mono text-mono-sm text-primary whitespace-nowrap">
                          {ep.path}
                        </td>
                        <td className="px-4 py-2.5 font-body text-body-sm text-on-surface-muted">
                          {ep.desc}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
