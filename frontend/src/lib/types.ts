export type TimeRange = "1h" | "24h" | "7d" | "30d";

export interface HealthCheckDetail {
  healthy: boolean;
  detail: string;
}

export interface HealthResponse {
  status: "ok" | "degraded" | string;
  service: string;
  checks: {
    postgres: HealthCheckDetail;
    redis: HealthCheckDetail;
  };
}

export interface ProjectResponse {
  id: string;
  org_id: string;
  name: string;
  monthly_budget_usd: number;
  rate_limit_rpm: number;
  created_at: string;
}

export interface ProjectUpdatePayload {
  name?: string;
  monthly_budget_usd?: number;
  rate_limit_rpm?: number;
}

export interface ApiKeySummary {
  id: string;
  project_id: string;
  name: string;
  key_prefix: string;
  is_active: boolean;
  created_at: string;
  last_used_at: string | null;
  role_scope?: string;
  requests_24h?: number;
}

export interface ApiKeyIssued {
  id: string;
  project_id: string;
  name: string;
  key_prefix: string;
  plaintext_key: string;
}

export interface AnalyticsSummary {
  total_requests: number;
  cache_hits: number;
  cache_hit_rate: number;
  total_tokens: number;
  total_cost_usd: number;
  total_saved_usd: number;
  avg_latency_ms: number;
  blocked_requests: number;
}

export interface AnalyticsTimeseriesPoint {
  bucket_start: string;
  requests: number;
  cache_hits: number;
  blocked_requests: number;
  total_tokens: number;
  cost_usd: number;
  saved_usd: number;
  avg_latency_ms: number;
}

export interface BlockedReasonBreakdown {
  blocked_reason: string;
  count: number;
}

export interface ProviderUsageBreakdown {
  provider_used: string;
  model: string;
  requests: number;
  total_tokens: number;
  cost_usd: number;
  saved_usd: number;
  avg_latency_ms: number;
}

export interface ChatMessage {
  role: "system" | "user" | "assistant" | "tool";
  content: string;
  name?: string | null;
}

export interface ChatCompletionRequestPayload {
  model: string;
  messages: ChatMessage[];
  temperature?: number;
  max_tokens?: number | null;
  session_id?: string | null;
  stream?: boolean;
}

export interface TokenShieldMeta {
  cache_hit: boolean;
  cache_tier: "none" | "exact" | "semantic";
  similarity_score: number | null;
  latency_ms: number;
  cost_usd: number;
  saved_usd: number;
  blocked_reason: string | null;
  provider_used: string;
}

export interface ChatCompletionResponsePayload {
  id: string;
  object: "chat.completion";
  created: number;
  model: string;
  choices: Array<{
    index: number;
    message: ChatMessage;
    finish_reason: string | null;
  }>;
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  tokenshield_meta: TokenShieldMeta;
}

export interface CircuitBreakerProviderStatus {
  name: string;
  state: "CLOSED" | "HALF-OPEN" | "OPEN";
  subtitle: string;
  isPrimary?: boolean;
}

export interface HighValueEventItem {
  id: string;
  severity: "error" | "success" | "warning" | "primary";
  message: string;
  relativeTime: string;
}

export type LogOutcomeFilter = "all" | "hit" | "miss" | "loop" | "inject" | "pii" | "failover";

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  sessionId: string;
  promptSnippet: string;
  fullPrompt: string;
  outcomeBadge: "HIT-T2" | "HIT-T1" | "LOOP" | "INJECT" | "MISS" | "FAILOVER";
  filterTags: LogOutcomeFilter[];
  similarity: number | null;
  latencyMs: number;
  costUsd: number;
  savedUsd: number;
  provider: string;
  model: string;
  intentVerdict: string;
  intentPassed: boolean;
  piiRedactedLabel: string;
  inputTokens: number;
  outputTokens: number;
  cacheTierLabel: string;
}

export interface PlaygroundScenario {
  id: "normal" | "paraphrase" | "negated" | "loop" | "injection" | "pii" | "failover";
  label: string;
  prompt: string;
  badgeTone: "success" | "warning" | "error" | "primary";
  badgeText: string;
  requestId: string;
  tokenCount: number;
  completionProse: string;
  completionCode?: string;
  diffTag: string;
  diffRightLabel: string;
  diffOriginalPlain: string;
  diffOriginalHighlight?: string;
  diffMatchText: string;
  diffMatchHighlight?: string;
  rawMeta: {
    cache_tier: string;
    similarity: number | null;
    intent_verified: boolean;
    pii_redacted: boolean;
    latency_ms: number;
    cost_usd: number;
    saved_usd: number;
    blocked_reason: string | null;
    provider_used: string;
  };
  steps: Array<{
    step: string;
    status: "pass" | "hit" | "miss" | "skip" | "warn" | "block";
    detail: string;
  }>;
}

export interface BenchmarkSystemResult {
  id: string;
  name: string;
  subtitle: string;
  hitRatePct: number;
  falsePositivePct: number;
  avgLatencyMs: number;
  loopProtection: string;
  highlightEmerald?: boolean;
}

export interface BenchmarkComparisonRow {
  metric: string;
  target: string;
  passThrough: string;
  exactMatch: string;
  flatCosine: string;
  tokenShield: string;
  passed: boolean;
}

export interface PolicyThresholdConfig {
  id: string;
  title: string;
  valueLabel: string;
  description: string;
  moduleRef: string;
  status: "active" | "enforced";
}
