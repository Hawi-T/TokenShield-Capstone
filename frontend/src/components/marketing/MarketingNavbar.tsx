"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu, Sparkles, X } from "lucide-react";
import { TokenShieldLogo } from "./TokenShieldLogo";

const ANCHOR_LINKS = [
  { href: "#features", label: "Features" },
  { href: "#how-it-works", label: "How It Works" },
  { href: "#benchmarks", label: "Benchmarks" },
  { href: "#pricing", label: "Pricing" },
  { href: "#docs", label: "Docs" },
];

export function MarketingNavbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 w-full border-b border-border/80 bg-canvas/80 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <TokenShieldLogo href="/" pulse />

        {/* Desktop Links */}
        <nav aria-label="Main navigation" className="hidden md:flex items-center gap-6">
          {ANCHOR_LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="font-label text-label-lg text-on-surface-muted hover:text-on-surface transition-colors"
            >
              {link.label}
            </a>
          ))}
        </nav>

        {/* Right Actions */}
        <div className="hidden md:flex items-center gap-3">
          <Link
            href="/login"
            className="px-3.5 py-2 rounded font-label text-label-lg text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated transition-colors"
          >
            Sign In
          </Link>
          <Link
            href="/signup"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg shadow-[0_0_24px_rgba(59,130,246,0.35)] hover:opacity-95 transition-opacity"
          >
            <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Get Started Free</span>
          </Link>
        </div>

        {/* Mobile Toggle */}
        <button
          type="button"
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((prev) => !prev)}
          className="md:hidden p-2 rounded bg-surface border border-border text-on-surface-muted hover:text-on-surface"
        >
          {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {/* Mobile Menu Drawer */}
      {mobileOpen && (
        <div className="md:hidden border-t border-border bg-surface px-4 py-4 flex flex-col gap-3">
          {ANCHOR_LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              onClick={() => setMobileOpen(false)}
              className="py-1.5 font-label text-label-lg text-on-surface-muted hover:text-on-surface"
            >
              {link.label}
            </a>
          ))}
          <div className="pt-3 border-t border-border flex flex-col gap-2">
            <Link
              href="/login"
              className="w-full py-2 text-center rounded bg-canvas border border-border font-label text-label-lg text-on-surface"
            >
              Sign In
            </Link>
            <Link
              href="/signup"
              className="w-full py-2 text-center rounded bg-primary text-on-primary font-label text-label-lg"
            >
              Get Started Free
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
