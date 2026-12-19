"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Building2, Eye, EyeOff, Lock, Mail, User } from "lucide-react";
import { AuthShell } from "@/components/auth/AuthShell";
import { useAuth, type PlanTier } from "@/lib/auth";

function parsePlanParam(value: string | null): PlanTier {
  if (value === "indie" || value === "enterprise" || value === "startup") {
    return value;
  }
  return "startup";
}

function SignupFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { signIn } = useAuth();

  const [fullName, setFullName] = useState("");
  const [organization, setOrganization] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [plan, setPlan] = useState<PlanTier>(() => parsePlanParam(searchParams.get("plan")));
  const [acceptedTerms, setAcceptedTerms] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const paramPlan = searchParams.get("plan");
    if (paramPlan) {
      setPlan(parsePlanParam(paramPlan));
    }
  }, [searchParams]);

  const strength = useMemo(() => {
    let score = 0;
    if (password.length >= 8) score += 1;
    if (/[A-Z]/.test(password)) score += 1;
    if (/[0-9]/.test(password)) score += 1;
    if (/[^A-Za-z0-9]/.test(password)) score += 1;
    return score;
  }, [password]);

  const strengthLabel =
    strength <= 1 ? "Weak" : strength === 2 ? "Fair" : strength === 3 ? "Good" : "Strong";
  const strengthColor =
    strength <= 1
      ? "bg-error"
      : strength === 2
        ? "bg-warning"
        : strength === 3
          ? "bg-primary"
          : "bg-success";

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (fullName.trim().length < 2) {
      setError("Please enter your full name.");
      return;
    }
    if (organization.trim().length < 2) {
      setError("Please enter your organization or project name.");
      return;
    }
    if (!email.trim().includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (!acceptedTerms) {
      setError("Please accept the terms to continue.");
      return;
    }
    setError(null);

    signIn({
      name: fullName.trim(),
      email: email.trim(),
      role: "developer",
      organization: organization.trim(),
      plan,
      createdAt: new Date().toISOString(),
    });
    router.push("/dashboard");
  };

  return (
    <AuthShell
      title="Create your TokenShield workspace"
      subtitle="Start caching prompts in < 45ms and halting runaway agent loops."
    >
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-3.5">
        {error && (
          <div
            role="alert"
            className="px-3 py-2 rounded bg-error-container border border-error/40 font-body text-body-sm text-on-error-container"
          >
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="flex flex-col gap-1">
            <label htmlFor="signup-name" className="font-label text-label-sm text-on-surface-muted">
              Full Name
            </label>
            <div className="relative">
              <User
                className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                id="signup-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Samuel Girma"
                className="w-full pl-9 pr-3 py-2 rounded bg-canvas border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="signup-org" className="font-label text-label-sm text-on-surface-muted">
              Org / Project
            </label>
            <div className="relative">
              <Building2
                className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                id="signup-org"
                type="text"
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                placeholder="Production-Bot"
                className="w-full pl-9 pr-3 py-2 rounded bg-canvas border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="signup-email" className="font-label text-label-sm text-on-surface-muted">
            Work Email
          </label>
          <div className="relative">
            <Mail
              className="w-4 h-4 text-on-surface-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="signup-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="team@tokenshield.dev"
              className="w-full pl-9 pr-3 py-2 rounded bg-canvas border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        </div>

        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="signup-password"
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
              id="signup-password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              className="w-full pl-9 pr-10 py-2 rounded bg-canvas border border-border font-body text-body-sm text-on-surface placeholder:text-on-surface-disabled focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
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
          {/* Password strength meter */}
          <div className="flex items-center gap-2">
            <div className="flex-1 grid grid-cols-4 gap-1">
              {[1, 2, 3, 4].map((step) => (
                <div
                  key={step}
                  className={`h-1 rounded-full ${
                    password.length > 0 && strength >= step ? strengthColor : "bg-border"
                  }`}
                />
              ))}
            </div>
            <span className="font-mono text-[11px] text-on-surface-muted">
              {password.length > 0 ? strengthLabel : "Min 8 chars"}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="signup-plan" className="font-label text-label-sm text-on-surface-muted">
            Simulated Tier
          </label>
          <select
            id="signup-plan"
            value={plan}
            onChange={(e) => setPlan(e.target.value as PlanTier)}
            className="w-full rounded bg-canvas border border-border px-3 py-2 font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <option value="indie">Indie / Student — $0/mo (Simulated)</option>
            <option value="startup">Startup — $49/mo (Simulated • Popular)</option>
            <option value="enterprise">Enterprise — $199/mo (Simulated)</option>
          </select>
        </div>

        <label className="inline-flex items-start gap-2 cursor-pointer pt-1">
          <input
            type="checkbox"
            checked={acceptedTerms}
            onChange={(e) => setAcceptedTerms(e.target.checked)}
            className="mt-0.5 rounded border-border bg-canvas text-primary focus:ring-primary"
          />
          <span className="font-body text-body-sm text-on-surface-muted">
            I understand this capstone SaaS workspace runs on an open-source local gateway stack.
          </span>
        </label>

        <button
          type="submit"
          className="w-full py-2.5 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          Create Workspace &amp; Open Console
        </button>

        <p className="text-center font-body text-body-sm text-on-surface-muted pt-1">
          Already have an account?{" "}
          <Link href="/login" className="text-primary hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}

export default function SignupPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-canvas flex items-center justify-center font-mono text-mono-sm text-on-surface-muted">
          Loading TokenShield signup...
        </div>
      }
    >
      <SignupFormContent />
    </Suspense>
  );
}
