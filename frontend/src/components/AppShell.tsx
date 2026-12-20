"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Activity,
  Check,
  ChevronsUpDown,
  Copy,
  Gauge,
  KeyRound,
  LogOut,
  Plus,
  ReceiptText,
  Shield,
  ShieldCheck,
  Terminal,
  TriangleAlert,
  X,
} from "lucide-react";
import { createApiKey } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { TimeRange } from "@/lib/types";
import { SimulatedBadge } from "./SimulatedBadge";
import { useTokenShield } from "./TokenShieldContext";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "FinOps Overview",
  "/dashboard/playground": "Live Demo Playground",
  "/dashboard/logs": "Request & Security Audit Logs",
  "/dashboard/keys": "API Keys & Budget Guardrails",
  "/dashboard/resilience": "Resilience & Security Policies",
  "/dashboard/benchmarks": "Benchmarks (3-Baseline)",
};

const TIME_RANGES: TimeRange[] = ["1h", "24h", "7d", "30d"];

const NAV_LINKS = [
  { href: "/dashboard", label: "FinOps Overview", icon: Activity, key: "overview" },
  { href: "/dashboard/playground", label: "Live Playground", icon: Terminal, key: "playground" },
  { href: "/dashboard/logs", label: "Request Logs", icon: ReceiptText, key: "logs" },
  { href: "/dashboard/keys", label: "API Keys & Budgets", icon: KeyRound, key: "keys" },
  {
    href: "/dashboard/resilience",
    label: "Resilience & Security",
    icon: Shield,
    key: "policies",
  },
  {
    href: "/dashboard/benchmarks",
    label: "Benchmarks (3-Baseline)",
    icon: Gauge,
    key: "benchmarks",
  },
] as const;

function SidebarNav({ pathname }: { pathname: string }) {
  const searchParams = useSearchParams();
  const tab = searchParams.get("tab");

  const isNavActive = (key: string) => {
    if (key === "overview") return pathname === "/dashboard";
    if (key === "playground") return pathname.startsWith("/dashboard/playground");
    if (key === "logs") return pathname.startsWith("/dashboard/logs");
    if (key === "keys") return pathname.startsWith("/dashboard/keys");
    if (key === "policies")
      return pathname === "/dashboard/resilience" && tab !== "benchmarks";
    if (key === "benchmarks")
      return (
        pathname.startsWith("/dashboard/benchmarks") ||
        (pathname === "/dashboard/resilience" && tab === "benchmarks")
      );
    return false;
  };

  return (
    <nav aria-label="Primary" className="flex flex-col gap-1">
      {NAV_LINKS.map((item) => {
        const Icon = item.icon;
        const isActive = isNavActive(item.key);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={isActive ? "page" : undefined}
            className={`flex items-center gap-2.5 px-3 py-2 rounded border transition-colors duration-state-change ease-state-change ${
              isActive
                ? "bg-surface-elevated border-border text-on-surface"
                : "border-transparent text-on-surface-muted hover:bg-surface-elevated hover:text-on-surface"
            }`}
          >
            <Icon
              className={`w-[18px] h-[18px] shrink-0 ${isActive ? "text-primary" : ""}`}
              aria-hidden="true"
            />
            <span className="font-label text-label-lg">{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, signOut } = useAuth();
  const {
    projects,
    selectedProject,
    setSelectedProjectId,
    projectsLive,
    timeRange,
    setTimeRange,
    health,
    healthLive,
    isCreateKeyModalOpen,
    openCreateKeyModal,
    closeCreateKeyModal,
    lastIssuedKey,
    setLastIssuedKey,
  } = useTokenShield();

  const [projectMenuOpen, setProjectMenuOpen] = useState(false);
  const [newKeyName, setNewKeyName] = useState("Production-Service-Key");
  const [creatingKey, setCreatingKey] = useState(false);
  const [issuedSecret, setIssuedSecret] = useState<string | null>(null);
  const [issuedPreviewMode, setIssuedPreviewMode] = useState(false);
  const [copied, setCopied] = useState(false);

  const pageTitle = PAGE_TITLES[pathname] ?? "FinOps Overview";

  const handleIssueKey = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newKeyName.trim();
    if (!trimmed) return;
    setCreatingKey(true);
    const res = await createApiKey(selectedProject.id, trimmed);
    setCreatingKey(false);

    if (res.live && res.data) {
      setIssuedSecret(res.data.plaintext_key);
      setIssuedPreviewMode(false);
      setLastIssuedKey(res.data);
    } else {
      const randomHex = Array.from({ length: 24 }, () =>
        Math.floor(Math.random() * 16).toString(16)
      ).join("");
      const previewPlaintext = `ts_live_${randomHex}`;
      const previewIssued = {
        id: `preview-${Date.now()}`,
        project_id: selectedProject.id,
        name: trimmed,
        key_prefix: previewPlaintext.slice(0, 14),
        plaintext_key: previewPlaintext,
      };
      setIssuedSecret(previewPlaintext);
      setIssuedPreviewMode(true);
      setLastIssuedKey(previewIssued);
    }
  };

  const handleCloseModal = () => {
    setIssuedSecret(null);
    setIssuedPreviewMode(false);
    setCopied(false);
    closeCreateKeyModal();
  };

  const handleCopy = async () => {
    const val = issuedSecret ?? lastIssuedKey?.plaintext_key;
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard unsupported in non-https contexts
    }
  };

  const isHealthy = healthLive && health?.status === "ok";

  return (
    <div className="min-h-screen bg-canvas text-on-surface flex flex-col lg:flex-row">
      {/* Fixed Left Sidebar (240px on desktop) */}
      <aside className="w-full lg:w-sidebar-width shrink-0 bg-surface border-b lg:border-b-0 lg:border-r border-border flex flex-col justify-between lg:min-h-screen">
        <div className="p-4 flex flex-col gap-gutter-md">
          {/* Brand Logo */}
          <Link href="/" className="flex items-center gap-2.5 px-2 py-1 rounded hover:bg-surface-elevated transition-colors">
            <div className="w-7 h-7 rounded bg-[#091224] border border-primary/40 flex items-center justify-center overflow-hidden shrink-0">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/images/tokenshield-icon.png"
                alt="Kella | ኬላ"
                width={24}
                height={24}
                className="w-6 h-6 object-contain"
              />
            </div>
            <span className="font-title text-title-sm tracking-tight font-bold whitespace-nowrap">
              <span className="text-on-surface">Kella</span>
              <span className="text-amber-400/90 mx-1 font-normal">|</span>
              <span className="text-cyan-400">ኬላ</span>
            </span>
          </Link>

          {/* Project Switcher Dropdown */}
          <div className="relative">
            <button
              type="button"
              aria-haspopup="listbox"
              aria-expanded={projectMenuOpen}
              onClick={() => setProjectMenuOpen((prev) => !prev)}
              className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded bg-canvas border border-border text-on-surface hover:bg-surface-elevated transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className={`w-2 h-2 rounded-full shrink-0 ${projectsLive ? "bg-success" : "bg-warning"}`}
                  aria-hidden="true"
                />
                <span className="font-label text-label-lg text-on-surface truncate">
                  {selectedProject.name}
                </span>
              </div>
              <ChevronsUpDown className="w-4 h-4 text-on-surface-muted shrink-0" aria-hidden="true" />
            </button>

            {projectMenuOpen && (
              <div
                role="listbox"
                aria-label="Select Project"
                className="absolute left-0 right-0 mt-1 z-30 rounded bg-surface-elevated border border-border shadow-lg py-1"
              >
                {projects.map((proj) => {
                  const active = proj.id === selectedProject.id;
                  return (
                    <button
                      key={proj.id}
                      type="button"
                      role="option"
                      aria-selected={active}
                      onClick={() => {
                        setSelectedProjectId(proj.id);
                        setProjectMenuOpen(false);
                      }}
                      className={`w-full px-3 py-1.5 text-left flex items-center justify-between font-label text-label-lg transition-colors ${
                        active
                          ? "bg-primary-container text-on-primary-container"
                          : "text-on-surface-muted hover:bg-surface hover:text-on-surface"
                      }`}
                    >
                      <span className="truncate">{proj.name}</span>
                      {active && <Check className="w-3.5 h-3.5 shrink-0" />}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Primary Navigation */}
          <Suspense fallback={<div className="h-60" />}>
            <SidebarNav pathname={pathname} />
          </Suspense>
        </div>

        {/* Sidebar Footer */}
        <div className="p-4 border-t border-border flex flex-col gap-2.5">
          {/* System Health Pill */}
          <div
            role="status"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-full border border-border w-full ${
              isHealthy
                ? "bg-success-container text-on-success-container"
                : "bg-warning-container text-on-warning-container"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${isHealthy ? "bg-success" : "bg-warning"}`}
              aria-hidden="true"
            />
            <span className="font-body text-body-sm font-medium whitespace-nowrap truncate">
              {isHealthy
                ? "Gateway Online • DB + Redis"
                : healthLive
                  ? "Gateway Degraded • Check Deps"
                  : "Preview Mode • Backend Offline"}
            </span>
          </div>

          {/* Org Tier Badge */}
          <div
            role="status"
            className="inline-flex items-center justify-between px-2.5 py-1 rounded bg-surface-elevated text-on-surface-muted border border-border w-full"
          >
            <span className="font-label text-label-sm">
              {projectsLive ? "Live SaaS Control Plane" : "Startup Tier - Simulated"}
            </span>
          </div>

          {/* User Profile & Session Controls */}
          <div className="flex flex-col gap-2 pt-1 px-1">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-full bg-surface-elevated border border-border flex items-center justify-center shrink-0">
                <span className="font-mono text-mono-sm text-on-surface">
                  {(session?.name || "SG")
                    .split(" ")
                    .map((n) => n[0])
                    .join("")
                    .slice(0, 2)
                    .toUpperCase()}
                </span>
              </div>
              <div className="min-w-0 flex-1">
                <p className="font-title text-title-sm text-on-surface truncate">
                  {session?.name || "Samuel G."}
                </p>
                <div className="flex items-center gap-1.5">
                  <span
                    className={`font-mono text-[10px] uppercase px-1.5 py-0.2 rounded ${
                      session?.role === "admin"
                        ? "bg-primary-container text-on-primary-container"
                        : "bg-surface-elevated text-on-surface-muted border border-border"
                    }`}
                  >
                    {session?.role || "developer"}
                  </span>
                </div>
              </div>
              <button
                type="button"
                title="Sign Out"
                aria-label="Sign Out"
                onClick={() => {
                  signOut();
                  router.push("/login");
                }}
                className="p-1.5 rounded text-on-surface-muted hover:text-error hover:bg-error-container/50 transition-colors"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            {session?.role === "admin" && (
              <Link
                href="/admin"
                className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-primary-container/60 border border-primary/40 font-label text-label-sm text-on-primary-container hover:bg-primary-container transition-colors"
              >
                <ShieldCheck className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
                <span>Switch to Admin</span>
              </Link>
            )}
          </div>
        </div>
      </aside>

      {/* Main Viewport */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Header Bar (60px) */}
        <header className="min-h-topbar-height border-b border-border bg-canvas px-page-margin py-2.5 flex flex-wrap items-center justify-between gap-gutter-md shrink-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-body text-body-sm text-on-surface-muted">
              {selectedProject.name}
            </span>
            <span className="font-body text-body-sm text-on-surface-disabled">/</span>
            <h1 className="font-headline text-headline-md text-on-surface">{pageTitle}</h1>
            {!healthLive && <SimulatedBadge className="ml-1" />}
          </div>

          <div className="flex items-center gap-gutter-sm">
            <div
              role="group"
              aria-label="Time range"
              className="inline-flex items-center p-0.5 rounded bg-surface border border-border"
            >
              {TIME_RANGES.map((range) => {
                const active = timeRange === range;
                return (
                  <button
                    key={range}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setTimeRange(range)}
                    className={`px-2.5 py-1 rounded-sm font-mono text-mono-sm transition-colors duration-state-change ${
                      active
                        ? "bg-surface-elevated border border-border text-on-surface"
                        : "text-on-surface-muted hover:text-on-surface"
                    }`}
                  >
                    {range}
                  </button>
                );
              })}
            </div>

            <button
              type="button"
              onClick={openCreateKeyModal}
              className="inline-flex items-center justify-center gap-1.5 px-3.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas whitespace-nowrap"
            >
              <Plus className="w-4 h-4" aria-hidden="true" />
              <span>Create API Key</span>
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-page-margin flex flex-col gap-gutter-md min-w-0">{children}</main>
      </div>

      {/* Create API Key Modal */}
      {isCreateKeyModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
          className="fixed inset-0 z-50 bg-canvas/80 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <div className="w-full max-w-md bg-surface border border-border rounded-md p-5 flex flex-col gap-4">
            <header className="flex items-center justify-between gap-2 pb-3 border-b border-border">
              <div className="flex items-center gap-2">
                <h3 id="modal-title" className="font-headline text-headline-md text-on-surface">
                  {issuedSecret ? "New API Key Created" : "Issue Project API Key"}
                </h3>
                {issuedPreviewMode && <SimulatedBadge label="Simulated" />}
              </div>
              <button
                type="button"
                aria-label="Close modal"
                onClick={handleCloseModal}
                className="p-1 rounded text-on-surface-muted hover:text-on-surface hover:bg-surface-elevated transition-colors"
              >
                <X className="w-[18px] h-[18px]" aria-hidden="true" />
              </button>
            </header>

            {!issuedSecret ? (
              <form onSubmit={handleIssueKey} className="flex flex-col gap-4">
                <div className="flex flex-col gap-1.5">
                  <label
                    htmlFor="issue-key-name"
                    className="font-label text-label-sm uppercase text-on-surface-muted"
                  >
                    Key Label ({selectedProject.name})
                  </label>
                  <input
                    id="issue-key-name"
                    type="text"
                    required
                    value={newKeyName}
                    onChange={(e) => setNewKeyName(e.target.value)}
                    placeholder="e.g. Production Web App"
                    className="w-full rounded bg-canvas border border-border px-3 py-2 font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </div>
                <p className="font-body text-body-sm text-on-surface-muted">
                  Keys are stored on the server as salted SHA-256 digests only. The plaintext secret
                  will be displayed once upon creation.
                </p>
                <footer className="flex justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={handleCloseModal}
                    className="px-3.5 py-2 rounded bg-canvas border border-border font-label text-label-lg text-on-surface hover:bg-surface-elevated"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={creatingKey}
                    className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-60"
                  >
                    {creatingKey ? "Issuing..." : "Generate Secret Key"}
                  </button>
                </footer>
              </form>
            ) : (
              <>
                <div className="px-3 py-2.5 rounded bg-warning-container border border-border flex items-start gap-2">
                  <TriangleAlert
                    className="w-[18px] h-[18px] text-warning shrink-0 mt-0.5"
                    aria-hidden="true"
                  />
                  <p className="font-body text-body-sm text-on-warning-container">
                    Copy this plaintext key now. It is stored as a salted SHA-256 hash and will not
                    be shown again.
                  </p>
                </div>

                <div className="flex flex-col gap-1.5">
                  <span className="font-label text-label-sm uppercase text-on-surface-muted">
                    Plaintext Secret Key
                  </span>
                  <div className="flex items-center gap-2 p-2.5 rounded bg-canvas border border-border">
                    <code className="flex-1 font-mono text-mono-sm text-on-surface truncate">
                      {issuedSecret}
                    </code>
                    <button
                      type="button"
                      onClick={handleCopy}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-surface-elevated border border-border font-label text-label-sm text-on-surface hover:bg-surface transition-colors shrink-0"
                    >
                      {copied ? (
                        <Check className="w-3.5 h-3.5 text-success" />
                      ) : (
                        <Copy className="w-3.5 h-3.5" />
                      )}
                      <span>{copied ? "Copied" : "Copy"}</span>
                    </button>
                  </div>
                </div>

                <footer className="flex justify-end pt-2">
                  <button
                    type="button"
                    onClick={handleCloseModal}
                    className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 transition-colors"
                  >
                    Done, I saved this key
                  </button>
                </footer>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
