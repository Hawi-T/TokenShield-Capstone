"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

export type UserRole = "developer" | "admin";
export type PlanTier = "indie" | "startup" | "enterprise";

export interface AuthSession {
  name: string;
  email: string;
  role: UserRole;
  organization: string;
  plan: PlanTier;
  createdAt: string;
}

const STORAGE_KEY = "tokenshield.auth.session.v1";

export function getStoredSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<AuthSession>;
    if (!parsed.email || !parsed.role) return null;
    return {
      name: parsed.name || "Developer User",
      email: parsed.email,
      role: parsed.role === "admin" ? "admin" : "developer",
      organization: parsed.organization || "Production-Bot",
      plan:
        parsed.plan === "indie" || parsed.plan === "enterprise" ? parsed.plan : "startup",
      createdAt: parsed.createdAt || new Date().toISOString(),
    };
  } catch {
    return null;
  }
}

export function saveSession(session: AuthSession): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  } catch {
    // ignore storage quota errors
  }
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

interface AuthContextValue {
  session: AuthSession | null;
  hydrated: boolean;
  signIn: (session: AuthSession) => void;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setSession(getStoredSession());
    setHydrated(true);
  }, []);

  const signIn = useCallback((nextSession: AuthSession) => {
    saveSession(nextSession);
    setSession(nextSession);
  }, []);

  const signOut = useCallback(() => {
    clearSession();
    setSession(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ session, hydrated, signIn, signOut }),
    [session, hydrated, signIn, signOut]
  );

  return React.createElement(AuthContext.Provider, { value }, children);
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
