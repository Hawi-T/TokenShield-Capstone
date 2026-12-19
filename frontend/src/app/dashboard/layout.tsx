import React from "react";
import { AppShell } from "@/components/AppShell";
import { TokenShieldProvider } from "@/components/TokenShieldContext";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <TokenShieldProvider>
      <AppShell>{children}</AppShell>
    </TokenShieldProvider>
  );
}
