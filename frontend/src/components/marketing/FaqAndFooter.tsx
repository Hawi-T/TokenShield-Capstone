"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown } from "lucide-react";
import { TokenShieldLogo } from "./TokenShieldLogo";

const FAQS = [
  {
    q: "How much latency does TokenShield add to requests?",
    a: "On Tier-1 exact hits and Tier-2 HNSW semantic hits, p95 latency stays under 45ms (measured at 38ms avg) versus 1,420ms+ on live upstream LLM inference. On cache misses, middleware checks add ~6-8ms.",
  },
  {
    q: "How does Stage-2 verification stop false-positive cache hits on negated prompts?",
    a: "Flat cosine similarity often scores 'How do I open...' vs 'How do I close...' above 0.90. TokenShield runs a fast Stage-2 IntentVerifier inspecting negation polarity and entity tokens so contradictory meanings trigger an upstream pass instead of serving wrong answers (< 2% FP target).",
  },
  {
    q: "Are plaintext API keys stored in PostgreSQL?",
    a: "Never. TokenShield generates ts_live_... credentials once upon issuance, displays the secret once in the UI, and persists only a peppered/salted SHA-256 hex digest + key prefix checked via constant-time comparison.",
  },
  {
    q: "Can we test everything locally with zero paid OpenAI or cloud billing?",
    a: "Yes. TokenShield runs on a 100% open-source stack (FastAPI, PostgreSQL 16, Redis 7, local sentence-transformers + hnswlib, and a deterministic Mock LLM server supporting normal, 429, and 500 failover simulation).",
  },
];

export function FaqAndFooter() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <>
      {/* FAQ Accordion */}
      <section className="py-20 bg-canvas border-b border-border">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-6">
          <div className="text-center space-y-2">
            <span className="font-mono text-mono-sm uppercase text-primary">FAQ</span>
            <h2 className="font-headline text-3xl font-semibold tracking-tight text-on-surface">
              Architecture &amp; Security Questions
            </h2>
          </div>

          <div className="divide-y divide-border border border-border rounded-lg bg-surface overflow-hidden">
            {FAQS.map((item, idx) => {
              const isOpen = openIndex === idx;
              return (
                <div key={item.q}>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenIndex(isOpen ? null : idx)}
                    className="w-full px-5 py-4 flex items-center justify-between gap-4 text-left hover:bg-surface-elevated transition-colors"
                  >
                    <span className="font-title text-title-sm text-on-surface">{item.q}</span>
                    <ChevronDown
                      className={`w-4 h-4 text-on-surface-muted shrink-0 transition-transform duration-200 ${
                        isOpen ? "rotate-180 text-primary" : ""
                      }`}
                      aria-hidden="true"
                    />
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-4 font-body text-body-sm text-on-surface-muted leading-relaxed">
                      {item.a}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Branded Footer */}
      <footer className="bg-surface py-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2">
            <TokenShieldLogo href="/" />
            <p className="font-body text-body-sm text-on-surface-muted">
              Capstone SE-1-030 • Open-Source High-Concurrency LLM API Gateway
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-5 font-label text-label-sm text-on-surface-muted">
            <Link href="/dashboard" className="hover:text-on-surface transition-colors">
              FinOps Console
            </Link>
            <Link href="/dashboard/playground" className="hover:text-on-surface transition-colors">
              Live Playground
            </Link>
            <Link href="/dashboard/benchmarks" className="hover:text-on-surface transition-colors">
              Benchmarks
            </Link>
            <Link href="/login" className="hover:text-on-surface transition-colors">
              Sign In
            </Link>
            <Link href="/signup" className="hover:text-on-surface transition-colors">
              Get Started
            </Link>
          </div>
        </div>
      </footer>
    </>
  );
}
