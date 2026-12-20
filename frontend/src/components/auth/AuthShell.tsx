"use client";

import React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowLeft, CheckCircle2, ShieldAlert, TrendingDown } from "lucide-react";
import { TokenShieldLogo } from "@/components/marketing/TokenShieldLogo";
import { AntigravityBackground } from "@/components/ui/AntigravityBackground";

interface AuthShellProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}

const TRUST_BULLETS = [
  "Sub-45ms Two-Stage Semantic Cache (<2% false-positive rate)",
  "Halts runaway multi-agent loops in <= 3 iterations",
  "Pre-flight PII redaction & OWASP LLM01/LLM06 guardrails",
];

export function AuthShell({ title, subtitle, children }: AuthShellProps) {
  const prefersReduced = useReducedMotion();

  return (
    <div className="relative min-h-screen text-on-surface grid grid-cols-1 lg:grid-cols-2">
      <AntigravityBackground intensity={0.65} />

      {/* Left Brand Panel (Desktop) */}
      <aside className="hidden lg:flex relative z-10 overflow-hidden flex-col justify-between p-10 bg-[#111114]/70 backdrop-blur-md border-r border-border">
        {/* Subtle Grid + Ambient Radial Glow */}
        <div
          className="pointer-events-none absolute inset-0 opacity-25"
          style={{
            backgroundImage:
              "linear-gradient(to right, #27272A 1px, transparent 1px), linear-gradient(to bottom, #27272A 1px, transparent 1px)",
            backgroundSize: "40px 40px",
          }}
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -top-24 -left-24 w-96 h-96 rounded-full bg-primary/15 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-24 -right-24 w-96 h-96 rounded-full bg-success/15 blur-3xl"
          aria-hidden="true"
        />

        {/* Top Header */}
        <div className="relative z-10 flex items-center justify-between">
          <TokenShieldLogo href="/" pulse />
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-canvas/80 border border-border font-label text-label-sm text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Home</span>
          </Link>
        </div>

        {/* Center Metric Showcase */}
        <div className="relative z-10 flex flex-col gap-6 max-w-lg">
          <div className="space-y-2">
            <span className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-success-container text-on-success-container border border-success/30 font-mono text-mono-sm">
              <span className="w-2 h-2 rounded-full bg-success" aria-hidden="true" />
              Gateway Active • 99.98% Uptime
            </span>
            <h2 className="font-headline text-3xl font-semibold tracking-tight text-on-surface">
              Protect every LLM call with deterministic FinOps guardrails.
            </h2>
            <p className="font-body text-body-md text-on-surface-muted">
              Drop Kella | ኬላ in front of OpenAI, Gemini, or local Ollama in one line of code.
            </p>
          </div>

          {/* Floating Live Metric Cards */}
          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 12 }}
            animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="grid grid-cols-2 gap-3"
          >
            <div className="bg-canvas/90 border border-border rounded-md p-4 flex flex-col gap-1.5 shadow-lg">
              <div className="flex items-center justify-between text-on-surface-muted">
                <span className="font-label text-label-sm uppercase">Weekly Cache Savings</span>
                <TrendingDown className="w-4 h-4 text-success" aria-hidden="true" />
              </div>
              <p className="font-mono text-mono-lg text-success tabular-nums">$270.45 saved</p>
              <span className="font-body text-body-sm text-on-surface-muted">
                68.4% reduction vs baseline
              </span>
            </div>

            <div className="bg-canvas/90 border border-border rounded-md p-4 flex flex-col gap-1.5 shadow-lg">
              <div className="flex items-center justify-between text-on-surface-muted">
                <span className="font-label text-label-sm uppercase">Runaway Protection</span>
                <ShieldAlert className="w-4 h-4 text-error" aria-hidden="true" />
              </div>
              <p className="font-mono text-mono-lg text-on-surface tabular-nums">14 loops halted</p>
              <span className="font-body text-body-sm text-on-surface-muted">
                Stopped &lt;= 3 iterations
              </span>
            </div>
          </motion.div>

          {/* 3 Trust Bullets */}
          <ul className="flex flex-col gap-2.5 pt-2">
            {TRUST_BULLETS.map((bullet) => (
              <li key={bullet} className="flex items-center gap-2.5 text-on-surface-muted">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" aria-hidden="true" />
                <span className="font-body text-body-sm text-on-surface">{bullet}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Bottom Capstone Footer */}
        <div className="relative z-10 flex items-center justify-between border-t border-border pt-4 font-mono text-mono-sm text-on-surface-muted">
          <span>Capstone SE-1-030 • Open-Source Stack</span>
          <span>SHA-256 Auth</span>
        </div>
      </aside>

      {/* Right Auth Form Container */}
      <main className="relative z-10 flex flex-col justify-center items-center px-6 py-10 sm:px-10">
        <div className="w-full max-w-md flex flex-col gap-6">
          <div className="flex items-center justify-between lg:hidden">
            <TokenShieldLogo href="/" pulse />
            <Link
              href="/"
              className="font-label text-label-sm text-on-surface-muted hover:text-on-surface"
            >
              Home
            </Link>
          </div>

          <motion.div
            initial={prefersReduced ? false : { opacity: 0, y: 14 }}
            animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-md p-6 sm:p-7 flex flex-col gap-5 shadow-xl"
          >
            <header className="flex flex-col gap-1">
              <h1 className="font-headline text-headline-lg text-on-surface">{title}</h1>
              <p className="font-body text-body-sm text-on-surface-muted">{subtitle}</p>
            </header>

            {children}
          </motion.div>
        </div>
      </main>
    </div>
  );
}
