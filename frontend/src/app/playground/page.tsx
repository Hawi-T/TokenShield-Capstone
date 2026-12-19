"use client";

import { useState } from "react";
import { AlertTriangle, Check, FastForward, Minus, Play, Zap } from "lucide-react";
import { SimulatedBadge } from "@/components/SimulatedBadge";
import { useTokenShield } from "@/components/TokenShieldContext";
import { sendPlaygroundCompletion } from "@/lib/api";
import { PLAYGROUND_SCENARIOS } from "@/lib/mockData";
import type { ChatCompletionResponsePayload, PlaygroundScenario } from "@/lib/types";

function HighlightedText({ text, highlight, tone }: { text: string; highlight?: string; tone: "success" | "error" | "warning" }) {
  if (!highlight || !text.includes(highlight)) {
    return <span>{text}</span>;
  }
  const idx = text.indexOf(highlight);
  const before = text.slice(0, idx);
  const after = text.slice(idx + highlight.length);
  const pillClass =
    tone === "success"
      ? "bg-success-container text-on-success-container"
      : tone === "warning"
        ? "bg-warning-container text-on-warning-container"
        : "bg-error-container text-on-error-container";

  return (
    <span>
      {before}
      <span className={`px-1 rounded-sm ${pillClass}`}>{highlight}</span>
      {after}
    </span>
  );
}

export default function LivePlaygroundPage() {
  const { selectedProject, lastIssuedKey } = useTokenShield();

  const [selectedScenarioId, setSelectedScenarioId] =
    useState<PlaygroundScenario["id"]>("paraphrase");
  const activeScenario =
    PLAYGROUND_SCENARIOS.find((s) => s.id === selectedScenarioId) ?? PLAYGROUND_SCENARIOS[1];

  const [prompt, setPrompt] = useState<string>(activeScenario.prompt);
  const [model, setModel] = useState<string>("gpt-4o-mini");
  const [simThreshold, setSimThreshold] = useState<number>(0.88);
  const [apiKeyInput, setApiKeyInput] = useState<string>(lastIssuedKey?.plaintext_key ?? "");
  const [sessionId, setSessionId] = useState<string>("s-playground-demo");

  const [intentVerifierEnabled, setIntentVerifierEnabled] = useState(true);
  const [piiRedactorEnabled, setPiiRedactorEnabled] = useState(true);
  const [loopBreakerEnabled, setLoopBreakerEnabled] = useState(true);

  const [activeTab, setActiveTab] = useState<"completion" | "json">("completion");
  const [sending, setSending] = useState(false);
  const [liveResult, setLiveResult] = useState<ChatCompletionResponsePayload | null>(null);
  const [liveError, setLiveError] = useState<{ status: number; detail: string } | null>(null);
  const [usedFallbackPreview, setUsedFallbackPreview] = useState<boolean>(true);

  const handleSelectScenario = (scenario: PlaygroundScenario) => {
    setSelectedScenarioId(scenario.id);
    setPrompt(scenario.prompt);
    setLiveResult(null);
    setLiveError(null);
    setUsedFallbackPreview(true);
  };

  const handleSend = async () => {
    if (!prompt.trim()) return;
    setSending(true);
    setLiveError(null);

    const extraHeaders: Record<string, string> = {};
    if (selectedScenarioId === "failover") {
      extraHeaders["X-Mock-Mode"] = "rate_limit";
    }

    const res = await sendPlaygroundCompletion(
      {
        model,
        messages: [{ role: "user", content: prompt.trim() }],
        temperature: 0.2,
        session_id: sessionId || undefined,
      },
      apiKeyInput,
      extraHeaders
    );
    setSending(false);

    if (res.ok && res.data) {
      setLiveResult(res.data);
      setUsedFallbackPreview(false);
    } else if (res.status >= 400) {
      setLiveResult(null);
      setUsedFallbackPreview(false);
      setLiveError({
        status: res.status,
        detail:
          typeof res.errorDetail === "string"
            ? res.errorDetail
            : JSON.stringify(res.errorDetail, null, 2),
      });
    } else {
      setLiveResult(null);
      setUsedFallbackPreview(true);
    }
  };

  const badgeTone = liveError
    ? "error"
    : liveResult
      ? liveResult.tokenshield_meta.cache_hit
        ? "success"
        : "primary"
      : activeScenario.badgeTone;

  const badgeStyles =
    badgeTone === "success"
      ? { wrap: "bg-success-container text-on-success-container", dot: "bg-success" }
      : badgeTone === "warning"
        ? { wrap: "bg-warning-container text-on-warning-container", dot: "bg-warning" }
        : badgeTone === "error"
          ? { wrap: "bg-error-container text-on-error-container", dot: "bg-error" }
          : { wrap: "bg-primary-container text-on-primary-container", dot: "bg-primary" };

  const badgeLabel = liveError
    ? `BLOCKED / HTTP ${liveError.status}`
    : liveResult
      ? `${liveResult.tokenshield_meta.cache_hit ? `CACHE HIT (${liveResult.tokenshield_meta.cache_tier.toUpperCase()})` : `LIVE ${liveResult.tokenshield_meta.provider_used.toUpperCase()}`} • ${liveResult.tokenshield_meta.latency_ms.toFixed(1)}ms • $${liveResult.tokenshield_meta.cost_usd.toFixed(4)}`
      : activeScenario.badgeText;

  const displayedReqId = liveResult ? liveResult.id : activeScenario.requestId;
  const displayedTokens = liveResult ? liveResult.usage.total_tokens : activeScenario.tokenCount;

  const diffTone =
    activeScenario.badgeTone === "success"
      ? "success"
      : activeScenario.badgeTone === "warning"
        ? "warning"
        : "error";

  const jsonPayloadString = liveResult
    ? JSON.stringify(liveResult, null, 2)
    : JSON.stringify(
        {
          id: `chatcmpl-ts-${activeScenario.requestId}`,
          model,
          similarity_threshold: simThreshold,
          guardrails: {
            intent_verifier: intentVerifierEnabled,
            pii_redactor: piiRedactorEnabled,
            loop_breaker: loopBreakerEnabled,
          },
          tokenshield_meta: activeScenario.rawMeta,
        },
        null,
        2
      );

  const traceSteps = liveResult
    ? [
        { step: "1. Auth (SHA-256 Key Check)", status: "pass" as const, detail: "Verified" },
        { step: "2. PII Redactor & Injection Guard", status: "pass" as const, detail: "Inspected" },
        { step: "3. Atomic Token-Bucket Limiter", status: "pass" as const, detail: "Allowed" },
        { step: "4. Semantic Loop Detector", status: "pass" as const, detail: "Clear" },
        {
          step: "5. Tier-1 Exact Cache",
          status:
            liveResult.tokenshield_meta.cache_tier === "exact"
              ? ("hit" as const)
              : ("miss" as const),
          detail: liveResult.tokenshield_meta.cache_tier === "exact" ? "HIT" : "MISS",
        },
        {
          step: "6. Tier-2 HNSW Vector + Intent Verifier",
          status:
            liveResult.tokenshield_meta.cache_tier === "semantic"
              ? ("hit" as const)
              : ("miss" as const),
          detail:
            liveResult.tokenshield_meta.cache_tier === "semantic"
              ? `HIT (sim: ${(liveResult.tokenshield_meta.similarity_score ?? 0).toFixed(2)})`
              : "MISS",
        },
        {
          step: "7. Circuit Breaker & Provider Router",
          status: liveResult.tokenshield_meta.cache_hit ? ("skip" as const) : ("pass" as const),
          detail: liveResult.tokenshield_meta.cache_hit
            ? "SKIPPED"
            : liveResult.tokenshield_meta.provider_used,
        },
        {
          step: "8. Async Telemetry Log",
          status: "pass" as const,
          detail: `${liveResult.tokenshield_meta.latency_ms.toFixed(1)} ms total`,
        },
      ]
    : activeScenario.steps;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[30fr_40fr_30fr] gap-gutter-md items-stretch">
      {/* 1. Left Control Panel (30% width) */}
      <section
        aria-label="Simulation Controls"
        className="bg-surface border border-border rounded-md p-4 flex flex-col justify-between gap-4"
      >
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="playground-api-key"
              className="font-label text-label-sm uppercase text-on-surface-muted"
            >
              Project ({selectedProject.name}) Bearer Key
            </label>
            <input
              id="playground-api-key"
              type="text"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder="Bearer ts_live_... (optional if demo bypass disabled)"
              className="w-full rounded bg-canvas border border-border px-3 py-2 font-mono text-mono-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>

          <div className="flex flex-col gap-2">
            <span className="font-label text-label-sm uppercase text-on-surface-muted">
              Simulation Scenario
            </span>
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Simulation Scenarios">
              {PLAYGROUND_SCENARIOS.map((sc) => {
                const pressed = sc.id === selectedScenarioId;
                return (
                  <button
                    key={sc.id}
                    type="button"
                    aria-pressed={pressed}
                    onClick={() => handleSelectScenario(sc)}
                    className={`px-2.5 py-1 rounded border font-body text-body-sm transition-colors duration-state-change ${
                      pressed
                        ? "bg-primary-container border-primary text-on-primary-container"
                        : "bg-canvas border-border text-on-surface-muted hover:bg-surface-elevated hover:text-on-surface"
                    }`}
                  >
                    {sc.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 pt-2 border-t border-border-subtle">
            <div className="grid grid-cols-2 gap-2">
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="model-select"
                  className="font-label text-label-sm uppercase text-on-surface-muted"
                >
                  Target Model
                </label>
                <select
                  id="model-select"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="w-full rounded bg-canvas border border-border px-2.5 py-2 font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="gpt-4o-mini">gpt-4o-mini</option>
                  <option value="gpt-4o">gpt-4o</option>
                  <option value="llama-3-8b">llama-3-8b</option>
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="session-id-input"
                  className="font-label text-label-sm uppercase text-on-surface-muted"
                >
                  Session ID
                </label>
                <input
                  id="session-id-input"
                  type="text"
                  value={sessionId}
                  onChange={(e) => setSessionId(e.target.value)}
                  className="w-full rounded bg-canvas border border-border px-2.5 py-2 font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="sim-slider"
                  className="font-label text-label-sm uppercase text-on-surface-muted"
                >
                  Semantic Similarity Threshold
                </label>
                <span className="font-mono text-mono-sm text-primary tabular-nums">
                  {simThreshold.toFixed(2)}
                </span>
              </div>
              <input
                id="sim-slider"
                type="range"
                min="0.75"
                max="0.98"
                step="0.01"
                value={simThreshold}
                onChange={(e) => setSimThreshold(Number(e.target.value))}
                className="w-full accent-primary bg-canvas cursor-pointer"
              />
              <div className="flex items-center justify-between font-mono text-mono-sm text-on-surface-muted tabular-nums">
                <span>0.75</span>
                <span>0.98</span>
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-2 pt-2 border-t border-border-subtle">
            <span className="font-label text-label-sm uppercase text-on-surface-muted">
              Active Guardrails
            </span>
            <label className="flex items-center justify-between gap-2 py-1 cursor-pointer">
              <span className="font-body text-body-sm text-on-surface">
                Stage-2 Intent Verifier
              </span>
              <input
                type="checkbox"
                checked={intentVerifierEnabled}
                onChange={(e) => setIntentVerifierEnabled(e.target.checked)}
                className="rounded border-border bg-canvas text-primary focus:ring-primary"
              />
            </label>
            <label className="flex items-center justify-between gap-2 py-1 cursor-pointer">
              <span className="font-body text-body-sm text-on-surface">PII Redactor</span>
              <input
                type="checkbox"
                checked={piiRedactorEnabled}
                onChange={(e) => setPiiRedactorEnabled(e.target.checked)}
                className="rounded border-border bg-canvas text-primary focus:ring-primary"
              />
            </label>
            <label className="flex items-center justify-between gap-2 py-1 cursor-pointer">
              <span className="font-body text-body-sm text-on-surface">Loop Circuit Breaker</span>
              <input
                type="checkbox"
                checked={loopBreakerEnabled}
                onChange={(e) => setLoopBreakerEnabled(e.target.checked)}
                className="rounded border-border bg-canvas text-primary focus:ring-primary"
              />
            </label>
          </div>
        </div>

        <div className="flex flex-col gap-2.5 pt-2 border-t border-border-subtle">
          <label
            htmlFor="prompt-input"
            className="font-label text-label-sm uppercase text-on-surface-muted"
          >
            Prompt Payload
          </label>
          <textarea
            id="prompt-input"
            rows={4}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            className="w-full rounded bg-canvas border border-border p-3 font-mono text-mono-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary resize-none"
          />

          <button
            type="button"
            disabled={sending}
            onClick={handleSend}
            className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg whitespace-nowrap transition-colors duration-state-change ease-state-change hover:opacity-90 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <Play className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{sending ? "Dispatching..." : "Send through TokenShield"}</span>
          </button>
        </div>
      </section>

      {/* 2. Center Response & Diff View (40% width) */}
      <section
        aria-label="Gateway Response and Prompt Diff"
        className="bg-surface border border-border rounded-md p-4 flex flex-col gap-4"
      >
        <header className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-border">
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="status"
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-border ${badgeStyles.wrap}`}
            >
              <span
                className={`w-2 h-2 rounded-full shrink-0 ${badgeStyles.dot}`}
                aria-hidden="true"
              />
              <span className="font-mono text-mono-sm font-semibold tabular-nums">
                {badgeLabel}
              </span>
            </div>
            {usedFallbackPreview && !liveResult && !liveError && (
              <SimulatedBadge label="Preview Trace" />
            )}
          </div>
          <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
            {displayedReqId}
          </span>
        </header>

        <div className="flex-1 flex flex-col bg-canvas border border-border rounded overflow-hidden">
          <div className="flex items-center justify-between px-3 py-2 bg-surface-elevated border-b border-border">
            <div role="tablist" aria-label="Response format" className="flex items-center gap-1">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "completion"}
                onClick={() => setActiveTab("completion")}
                className={`px-2.5 py-1 rounded-sm font-label text-label-sm ${
                  activeTab === "completion"
                    ? "bg-surface border border-border text-on-surface"
                    : "border border-transparent text-on-surface-muted hover:text-on-surface"
                }`}
              >
                Completion
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "json"}
                onClick={() => setActiveTab("json")}
                className={`px-2.5 py-1 rounded-sm font-mono text-mono-sm ${
                  activeTab === "json"
                    ? "bg-surface border border-border text-on-surface"
                    : "border border-transparent text-on-surface-muted hover:text-on-surface"
                }`}
              >
                Raw JSON (tokenshield_meta)
              </button>
            </div>
            <span className="font-mono text-mono-sm text-on-surface-muted tabular-nums">
              {displayedTokens} tokens
            </span>
          </div>

          {activeTab === "completion" ? (
            <div role="tabpanel" className="p-4 flex flex-col gap-3 flex-1">
              {liveError ? (
                <pre className="bg-error-container/40 border border-error/40 rounded-sm p-3 font-mono text-mono-sm text-on-error-container overflow-x-auto whitespace-pre-wrap">
                  {liveError.detail}
                </pre>
              ) : liveResult ? (
                <p className="font-body text-body-md text-on-surface whitespace-pre-wrap">
                  {liveResult.choices[0]?.message?.content ?? "(Empty completion)"}
                </p>
              ) : (
                <>
                  <p className="font-body text-body-md text-on-surface">
                    {activeScenario.completionProse}
                  </p>
                  {activeScenario.completionCode && (
                    <pre className="bg-surface border border-border rounded-sm p-3 font-mono text-mono-sm text-on-surface overflow-x-auto">
                      <code>{activeScenario.completionCode}</code>
                    </pre>
                  )}
                </>
              )}
            </div>
          ) : (
            <div role="tabpanel" className="p-4 flex-1">
              <pre className="font-mono text-mono-sm text-on-surface overflow-x-auto whitespace-pre-wrap">
                <code>{jsonPayloadString}</code>
              </pre>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <h2 className="font-label text-label-sm uppercase text-on-surface-muted">
              Original Prompt vs. Redacted / Matched Prompt
            </h2>
            <span className="font-mono text-mono-sm text-success tabular-nums">
              {activeScenario.diffTag}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div className="bg-canvas border border-border rounded p-3 flex flex-col gap-1.5">
              <span className="font-label text-label-sm text-on-surface-muted">
                Incoming Prompt
              </span>
              <p className="font-mono text-mono-sm text-on-surface break-words">
                <HighlightedText
                  text={liveResult ? prompt : activeScenario.diffOriginalPlain}
                  highlight={liveResult ? undefined : activeScenario.diffOriginalHighlight}
                  tone={diffTone}
                />
              </p>
            </div>
            <div className="bg-canvas border border-border rounded p-3 flex flex-col gap-1.5">
              <span className="font-label text-label-sm text-on-surface-muted">
                {activeScenario.diffRightLabel}
              </span>
              <p className="font-mono text-mono-sm text-on-surface break-words">
                <HighlightedText
                  text={
                    liveResult
                      ? `Provider: ${liveResult.tokenshield_meta.provider_used} | Tier: ${liveResult.tokenshield_meta.cache_tier}`
                      : activeScenario.diffMatchText
                  }
                  highlight={liveResult ? undefined : activeScenario.diffMatchHighlight}
                  tone={diffTone}
                />
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Right Middleware Pipeline Trace (30% width) */}
      <section
        aria-label="Middleware Pipeline Trace"
        className="bg-surface border border-border rounded-md p-4 flex flex-col gap-4"
      >
        <header className="flex items-center justify-between gap-2 pb-3 border-b border-border">
          <h2 className="font-headline text-headline-md text-on-surface">
            Middleware Pipeline Trace
          </h2>
          <span className="font-mono text-mono-sm text-success tabular-nums">
            {liveResult
              ? `${liveResult.tokenshield_meta.latency_ms.toFixed(1)} ms`
              : `${activeScenario.rawMeta.latency_ms.toFixed(1)} ms total`}
          </span>
        </header>

        <ol className="flex flex-col flex-1 justify-between">
          {traceSteps.map((s, index) => {
            const isLast = index === traceSteps.length - 1;
            const badgeStyle =
              s.status === "pass" || s.status === "hit"
                ? "bg-success-container text-success"
                : s.status === "warn"
                  ? "bg-warning-container text-warning"
                  : s.status === "block"
                    ? "bg-error-container text-error"
                    : "bg-surface-elevated text-on-surface-muted";

            return (
              <li key={s.step} className={`relative flex items-start gap-3 ${isLast ? "" : "pb-4"}`}>
                {!isLast && (
                  <span
                    className="absolute left-3 top-6 bottom-0 w-px bg-border"
                    aria-hidden="true"
                  />
                )}
                <span
                  className={`w-6 h-6 rounded-full border border-border flex items-center justify-center shrink-0 z-10 ${badgeStyle}`}
                >
                  {s.status === "hit" ? (
                    <Zap className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : s.status === "skip" ? (
                    <FastForward className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : s.status === "miss" ? (
                    <Minus className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : s.status === "warn" || s.status === "block" ? (
                    <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : (
                    <Check className="w-3.5 h-3.5" aria-hidden="true" />
                  )}
                </span>
                <div className="flex-1 min-w-0 flex items-center justify-between gap-2 pt-0.5">
                  <span
                    className={`font-body text-body-sm ${
                      s.status === "skip" || s.status === "miss"
                        ? "text-on-surface-muted"
                        : "text-on-surface"
                    }`}
                  >
                    {s.step}
                  </span>
                  <span
                    className={`font-mono text-mono-sm tabular-nums shrink-0 ${
                      s.status === "hit"
                        ? "text-success"
                        : s.status === "block"
                          ? "text-error"
                          : s.status === "warn"
                            ? "text-warning"
                            : "text-on-surface-muted"
                    }`}
                  >
                    {s.detail}
                  </span>
                </div>
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}
