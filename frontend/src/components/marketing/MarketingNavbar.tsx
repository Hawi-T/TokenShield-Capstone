"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Sparkles, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { TokenShieldLogo } from "./TokenShieldLogo";

const NAV_ROUTES = [
  { href: "/", label: "Home" },
  { href: "/features", label: "Features" },
  { href: "/how-it-works", label: "How It Works" },
  { href: "/benchmarks", label: "Benchmarks" },
  { href: "/pricing", label: "Pricing" },
  { href: "/docs", label: "Docs" },
];

export function MarketingNavbar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isHome = pathname === "/";

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  return (
    <header
      className={cn(
        "z-40 w-full transition-colors",
        isHome
          ? "fixed top-0 left-0 right-0 bg-transparent border-b border-transparent"
          : "sticky top-0 bg-canvas/85 backdrop-blur-md border-b border-border/80"
      )}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <TokenShieldLogo href="/" pulse />

        {/* Desktop Links */}
        <nav aria-label="Main navigation" className="hidden md:flex items-center gap-1.5">
          {NAV_ROUTES.map((route) => {
            const active = isActive(route.href);
            return (
              <Link
                key={route.href}
                href={route.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "px-3 py-1.5 rounded font-label text-label-lg transition-colors",
                  active
                    ? isHome
                      ? "bg-surface/65 backdrop-blur-md border border-border/70 text-on-surface"
                      : "bg-surface-elevated border border-border text-on-surface"
                    : "border border-transparent text-on-surface-muted hover:text-on-surface hover:bg-surface/50"
                )}
              >
                {route.label}
              </Link>
            );
          })}
        </nav>

        {/* Right Actions */}
        <div className="hidden md:flex items-center gap-3">
          <Link
            href="/login"
            className="px-3.5 py-2 rounded font-label text-label-lg text-on-surface-muted hover:text-on-surface hover:bg-surface/60 transition-colors"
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
          className="md:hidden p-2 rounded bg-surface/80 backdrop-blur-md border border-border text-on-surface-muted hover:text-on-surface"
        >
          {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {/* Mobile Menu Drawer */}
      {mobileOpen && (
        <div className="md:hidden border-t border-border bg-surface/95 backdrop-blur-md px-4 py-4 flex flex-col gap-2">
          {NAV_ROUTES.map((route) => {
            const active = isActive(route.href);
            return (
              <Link
                key={route.href}
                href={route.href}
                onClick={() => setMobileOpen(false)}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "px-3 py-2 rounded font-label text-label-lg transition-colors",
                  active
                    ? "bg-surface-elevated border border-border text-on-surface"
                    : "text-on-surface-muted hover:text-on-surface"
                )}
              >
                {route.label}
              </Link>
            );
          })}
          <div className="pt-3 mt-1 border-t border-border flex flex-col gap-2">
            <Link
              href="/login"
              onClick={() => setMobileOpen(false)}
              className="w-full py-2 text-center rounded bg-canvas border border-border font-label text-label-lg text-on-surface"
            >
              Sign In
            </Link>
            <Link
              href="/signup"
              onClick={() => setMobileOpen(false)}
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
