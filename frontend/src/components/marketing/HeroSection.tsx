"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowRight,
  Pause,
  Play,
  ShieldCheck,
  Volume2,
  VolumeX,
} from "lucide-react";

export function HeroSection() {
  const prefersReduced = useReducedMotion();
  const desktopVideoRef = useRef<HTMLVideoElement | null>(null);
  const mobileVideoRef = useRef<HTMLVideoElement | null>(null);

  const [isPaused, setIsPaused] = useState(false);
  const [isMuted, setIsMuted] = useState(true);
  const [desktopFailed, setDesktopFailed] = useState(false);
  const [mobileFailed, setMobileFailed] = useState(false);

  useEffect(() => {
    if (prefersReduced) {
      setIsPaused(true);
      desktopVideoRef.current?.pause();
      mobileVideoRef.current?.pause();
    }
  }, [prefersReduced]);

  const togglePlayPause = () => {
    const nextPaused = !isPaused;
    setIsPaused(nextPaused);
    const videos = [desktopVideoRef.current, mobileVideoRef.current];
    videos.forEach((v) => {
      if (!v) return;
      if (nextPaused) {
        v.pause();
      } else {
        void v.play().catch(() => {});
      }
    });
  };

  const toggleMute = () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (desktopVideoRef.current) desktopVideoRef.current.muted = nextMuted;
    if (mobileVideoRef.current) mobileVideoRef.current.muted = nextMuted;
  };

  const showFallback = Boolean(prefersReduced) || (desktopFailed && mobileFailed);

  return (
    <section
      id="how-it-works"
      className="relative overflow-hidden border-b border-border bg-[#09090B] min-h-[88vh] flex items-center justify-center"
    >
      {/* Obsidian Ambient Fallback / Backdrop */}
      <div
        className="pointer-events-none absolute inset-0 bg-[#09090B]"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute inset-0 opacity-60 bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.16)_0%,rgba(16,185,129,0.08)_38%,rgba(9,9,11,0)_72%)]"
        aria-hidden="true"
      />

      {/* Responsive Looping Background Videos */}
      {!showFallback && (
        <div className="absolute inset-0 z-0 overflow-hidden bg-[#09090B]">
          {!desktopFailed && (
            <video
              ref={desktopVideoRef}
              src="/videos/hero-desktop.mp4"
              autoPlay
              loop
              muted={isMuted}
              playsInline
              preload="auto"
              onError={() => setDesktopFailed(true)}
              aria-hidden="true"
              className="hidden md:block w-full h-full object-cover object-center pointer-events-none"
            />
          )}
          {!mobileFailed && (
            <video
              ref={mobileVideoRef}
              src="/videos/hero-mobile.mp4"
              autoPlay
              loop
              muted={isMuted}
              playsInline
              preload="auto"
              onError={() => setMobileFailed(true)}
              aria-hidden="true"
              className="block md:hidden w-full h-full object-cover object-center pointer-events-none"
            />
          )}
        </div>
      )}

      {/* Dark Vignette Overlay for Contrast & Seamless Canvas Blend */}
      <div
        className="pointer-events-none absolute inset-0 z-10 bg-gradient-to-b from-[#09090B]/55 via-[#09090B]/35 to-[#09090B]"
        aria-hidden="true"
      />

      {/* Minimal Centered Hero Copy & CTAs */}
      <div className="relative z-20 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-20 flex flex-col items-center text-center gap-7">
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 10 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-surface/85 backdrop-blur-md border border-border font-mono text-mono-sm text-on-surface-muted"
        >
          <ShieldCheck className="w-4 h-4 text-success shrink-0" aria-hidden="true" />
          <span>OWASP LLM06 Ready • Sub-45ms Semantic Cache</span>
        </motion.div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 14 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.06 }}
          className="space-y-4"
        >
          <h1 className="font-display text-4xl sm:text-5xl lg:text-[58px] font-bold tracking-tight leading-[1.08] text-on-surface drop-shadow-[0_4px_24px_rgba(9,9,11,0.85)]">
            Stop Paying Twice for the{" "}
            <span className="bg-gradient-to-r from-primary via-success to-on-primary-container bg-clip-text text-transparent">
              Same AI Thought.
            </span>
          </h1>
          <p className="font-body text-base sm:text-lg text-on-surface/85 max-w-2xl mx-auto leading-relaxed drop-shadow-[0_2px_12px_rgba(9,9,11,0.9)]">
            One drop-in LLM API Gateway for intent-verified semantic caching, runaway loop
            halting, PII redaction, and HTTP 429 failover.
          </p>
        </motion.div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 12 }}
          animate={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.12 }}
          className="flex flex-wrap items-center justify-center gap-3 pt-1"
        >
          <Link
            href="/signup"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-primary text-on-primary font-label text-label-lg shadow-[0_0_28px_rgba(59,130,246,0.45)] hover:opacity-95 transition-opacity"
          >
            <span>Start Free</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
          <Link
            href="/docs"
            className="inline-flex items-center gap-2 px-5 py-3 rounded bg-surface/85 backdrop-blur-md border border-border text-on-surface font-label text-label-lg hover:bg-surface-elevated hover:border-primary/50 transition-colors"
          >
            <span>Explore Docs</span>
          </Link>
          <Link
            href="/dashboard/playground"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded font-label text-label-lg text-on-surface/85 hover:text-success transition-colors"
          >
            <Play className="w-3.5 h-3.5 text-success" aria-hidden="true" />
            <span>Launch Live Playground</span>
          </Link>
        </motion.div>
      </div>

      {/* Subtle Accessibility Video Controls (Bottom-Right) */}
      {!showFallback && (
        <div className="absolute bottom-5 right-5 z-20 flex items-center gap-1.5">
          <button
            type="button"
            onClick={togglePlayPause}
            aria-label={isPaused ? "Play background video" : "Pause background video"}
            title={isPaused ? "Play background video" : "Pause background video"}
            className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-surface/80 backdrop-blur-md border border-border text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {isPaused ? (
              <Play className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Pause className="w-4 h-4" aria-hidden="true" />
            )}
          </button>
          <button
            type="button"
            onClick={toggleMute}
            aria-label={isMuted ? "Unmute background video" : "Mute background video"}
            title={isMuted ? "Unmute background video" : "Mute background video"}
            className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-surface/80 backdrop-blur-md border border-border text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {isMuted ? (
              <VolumeX className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Volume2 className="w-4 h-4" aria-hidden="true" />
            )}
          </button>
        </div>
      )}
    </section>
  );
}
