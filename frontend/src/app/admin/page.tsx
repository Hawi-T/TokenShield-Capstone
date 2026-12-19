"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, LayoutDashboard, LogOut, ShieldCheck } from "lucide-react";
import { TokenShieldLogo } from "@/components/marketing/TokenShieldLogo";
import { useAuth } from "@/lib/auth";

export default function AdminPlaceholderPage() {
  const router = useRouter();
  const { session, signOut } = useAuth();

  return (
    <div className="min-h-screen bg-canvas text-on-surface flex flex-col">
      <header className="border-b border-border bg-surface px-6 py-4 flex items-center justify-between">
        <TokenShieldLogo href="/" />
        <div className="flex items-center gap-3">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-canvas border border-border font-label text-label-sm text-on-surface hover:bg-surface-elevated transition-colors"
          >
            <LayoutDashboard className="w-4 h-4 text-primary" aria-hidden="true" />
            <span>Open Dashboard</span>
          </Link>
          {session && (
            <button
              type="button"
              onClick={() => {
                signOut();
                router.push("/login");
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-canvas border border-border font-label text-label-sm text-on-surface-muted hover:text-error hover:bg-error-container/40 transition-colors"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
              <span>Sign Out</span>
            </button>
          )}
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-surface border border-border rounded-md p-6 flex flex-col items-center text-center gap-4">
          <div className="w-12 h-12 rounded-full bg-primary-container border border-primary/40 flex items-center justify-center text-primary">
            <ShieldCheck className="w-6 h-6" aria-hidden="true" />
          </div>
          <div className="space-y-1.5">
            <span className="font-mono text-mono-sm uppercase px-2.5 py-0.5 rounded-full bg-surface-elevated border border-border text-on-surface-muted">
              Role: {session?.role || "admin"}
            </span>
            <h1 className="font-headline text-headline-lg text-on-surface pt-1">
              Admin Console coming next
            </h1>
            <p className="font-body text-body-sm text-on-surface-muted">
              Tenant-wide policy overrides, organization quotas, and global audit controls will be
              wired here in the upcoming admin module.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-2 pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 transition-opacity"
            >
              <LayoutDashboard className="w-4 h-4" aria-hidden="true" />
              <span>Go to Developer Console</span>
            </Link>
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-canvas border border-border font-label text-label-lg text-on-surface hover:bg-surface-elevated transition-colors"
            >
              <ArrowLeft className="w-4 h-4" aria-hidden="true" />
              <span>Public Home</span>
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
