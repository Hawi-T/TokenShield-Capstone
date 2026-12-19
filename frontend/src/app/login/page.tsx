"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Lock, Mail, ShieldCheck, Terminal } from "lucide-react";
import { AuthShell } from "@/components/auth/AuthShell";
import { useAuth, type UserRole } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { signIn } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleanEmail = email.trim();
    if (!cleanEmail || !cleanEmail.includes("@")) {
      setError("Please enter a valid work email address.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setError(null);

    const displayName = cleanEmail
      .split("@")[0]
      .replace(/[._-]+/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase());

    signIn({
      name: displayName || "Developer User",
      email: cleanEmail,
      role: "developer",
      organization: "Production-Bot",
      plan: "startup",
      createdAt: new Date().toISOString(),
    });
    router.push("/dashboard");
  };

  const handleQuickDemo = (role: UserRole) => {
    signIn({
      name: role === "admin" ? "Samuel G. (Admin)" : "Fiteh Dev",
      email: role === "admin" ? "admin@tokenshield.dev" : "dev@tokenshield.dev",
      role,
      organization: "Production-Bot",
      plan: "startup",
      createdAt: new Date().toISOString(),
    });
    router.push(role === "admin" ? "/admin" : "/dashboard");
  };

  return (
    <AuthShell
      title="Sign in to TokenShield"
      subtitle="Access your FinOps analytics, semantic cache telemetry, and API key guardrails."
    >
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        {error && (
          <div
            role="alert"
            className="px-3 py-2 rounded bg-error-container border border-error/40 font-body text-body-sm text-on-error-container"
          >
            {error}
          </div>
        )}

        <div className="flex flex-col gap-1.5">
          <label htmlFor="login-email" className="font-label text-label-sm text-on-surface-muted">
            Email Address
          </label>
          <div className="relative">
            <Mail
              className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.dev"
              className="w-full pl-9 pr-3 py-2 rounded bg-canvas border border-border font-body text-body-md text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        </div>

        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="login-password"
            className="font-label text-label-sm text-on-surface-muted"
          >
            Password
          </label>
          <div className="relative">
            <Lock
              className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full pl-9 pr-10 py-2 rounded bg-canvas border border-border font-body text-body-md text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
            <button
              type="button"
              aria-label={showPassword ? "Hide password" : "Show password"}
              onClick={() => setShowPassword((prev) => !prev)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-on-surface-muted hover:text-on-surface"
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="rounded border-border bg-canvas text-primary focus:ring-primary"
            />
            <span className="font-body text-body-sm text-on-surface-muted">Remember me</span>
          </label>
          <Link href="/signup" className="font-label text-label-sm text-primary hover:underline">
            Create an account
          </Link>
        </div>

        <button
          type="submit"
          className="w-full py-2.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          Sign In
        </button>
      </form>

      {/* Quick Demo Access */}
      <div className="pt-4 border-t border-border flex flex-col gap-2.5">
        <div className="flex items-center justify-between">
          <span className="font-mono text-mono-sm uppercase text-on-surface-muted">
            Quick Demo Access
          </span>
          <span className="font-mono text-[11px] text-on-surface-disabled">Capstone Review</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => handleQuickDemo("developer")}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded bg-surface-elevated border border-border font-label text-label-sm text-on-surface hover:border-primary/60 hover:bg-canvas transition-colors"
          >
            <Terminal className="w-3.5 h-3.5 text-success" aria-hidden="true" />
            <span>Continue as Developer</span>
          </button>
          <button
            type="button"
            onClick={() => handleQuickDemo("admin")}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded bg-surface-elevated border border-border font-label text-label-sm text-on-surface hover:border-primary/60 hover:bg-canvas transition-colors"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
            <span>Continue as Admin</span>
          </button>
        </div>
      </div>
    </AuthShell>
  );
}
