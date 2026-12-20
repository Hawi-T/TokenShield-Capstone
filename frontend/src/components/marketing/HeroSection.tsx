"use client";

import { useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, BookOpen, Cpu } from "lucide-react";

export function HeroSection() {
  const prefersReduced = useReducedMotion();
  const [desktopFailed, setDesktopFailed] = useState(false);
  const [mobileFailed, setMobileFailed] = useState(false);

  const showFallback = Boolean(prefersReduced) || (desktopFailed && mobileFailed);

  return (
    <section id="how-it-works" className="relative border-b border-border/80">
      {/* Full-Screen Unobstructed Looping Video Frame */}
      <div className="relative z-10 w-full h-screen min-h-[640px] overflow-hidden bg-[#09090B]">
        {/* Obsidian Ambient Fallback */}
        <div
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.16)_0%,rgba(16,185,129,0.08)_38%,rgba(9,9,11,0)_72%)]"
          aria-hidden="true"
        />

        {!showFallback && (
          <div className="absolute inset-0 z-0 overflow-hidden bg-[#09090B]">
            {!desktopFailed && (
              <video
                src="/videos/hero-desktop.mp4"
                autoPlay
                loop
                muted
                playsInline
                preload="auto"
                onError={() => setDesktopFailed(true)}
                aria-hidden="true"
                className="hidden md:block w-full h-full object-cover object-center pointer-events-none"
              />
            )}
            {!mobileFailed && (
              <video
                src="/videos/hero-mobile.mp4"
                autoPlay
                loop
                muted
                playsInline
                preload="auto"
                onError={() => setMobileFailed(true)}
                aria-hidden="true"
                className="block md:hidden w-full h-full object-cover object-center pointer-events-none"
              />
            )}
          </div>
        )}

        {/* Seamless bottom-edge fade into #09090B without obscuring the video */}
        <div
          className="pointer-events-none absolute inset-x-0 bottom-0 h-32 z-10 bg-gradient-to-b from-transparent to-[#09090B]"
          aria-hidden="true"
        />
      </div>

      {/* Clean Hero Copy & CTAs Below the Video */}
      <div className="relative z-20 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 pt-6 pb-16 flex flex-col items-center text-center gap-6">
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 10 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.35 }}
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-surface border border-border font-mono text-mono-sm text-on-surface-muted"
        >
          <Cpu className="w-4 h-4 text-primary shrink-0" aria-hidden="true" />
          <span>OpenAI, Gemini &amp; Ollama Compatible</span>
        </motion.div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 14 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.4, delay: 0.05 }}
          className="space-y-4"
        >
          <h1 className="font-display text-4xl sm:text-5xl lg:text-[56px] font-bold tracking-tight leading-[1.08] text-on-surface">
            One Line of Code.{" "}
            <span className="bg-gradient-to-r from-primary via-cyan-400 to-success bg-clip-text text-transparent">
              Total AI Control.
            </span>
          </h1>
          <p className="font-body text-base sm:text-lg text-on-surface-muted max-w-2xl mx-auto leading-relaxed">
            Swap your base URL to unlock intent-verified semantic caching, PII redaction, atomic
            rate limiting, and automatic model failover.
          </p>
        </motion.div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 10 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          className="flex flex-wrap items-center justify-center gap-3 pt-1"
        >
          <Link
            href="/signup"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-primary text-on-primary font-label text-label-lg shadow-[0_0_28px_rgba(59,130,246,0.4)] hover:opacity-95 transition-opacity"
          >
            <span>Get API Key</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
          <Link
            href="/docs"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-surface border border-border text-on-surface font-label text-label-lg hover:bg-surface-elevated hover:border-primary/50 transition-colors"
          >
            <BookOpen className="w-4 h-4 text-primary" aria-hidden="true" />
            <span>Read the Docs</span>
          </Link>
        </motion.div>
      </div>
    </section>
  );
}
