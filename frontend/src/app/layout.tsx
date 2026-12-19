import type { Metadata } from "next";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

export const metadata: Metadata = {
  title: "TokenShield | High-Concurrency LLM API Gateway",
  description:
    "Intent-Verified Semantic Caching, Loop Detection, PII Redaction, and Cost-Anomaly Circuit Breaking in one drop-in gateway.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark scroll-smooth">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen bg-canvas text-on-surface font-body antialiased selection:bg-primary/30 selection:text-on-surface">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
