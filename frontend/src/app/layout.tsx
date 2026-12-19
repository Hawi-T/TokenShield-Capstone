import type { Metadata } from "next";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

export const metadata: Metadata = {
  title: "TokenShield | High-Concurrency LLM API Gateway",
  description:
    "Intent-Verified Semantic Caching, Loop Detection, PII Redaction, and Cost-Anomaly Circuit Breaking in one drop-in gateway.",
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/images/tokenshield-icon.png", type: "image/png" },
    ],
    apple: "/images/tokenshield-icon.png",
  },
  openGraph: {
    title: "TokenShield | Intelligent AI API Gateway",
    description: "Secure • Efficient • Intent-Aware LLM API Gateway",
    images: [
      {
        url: "/images/tokenshield-banner.png",
        width: 1024,
        height: 1024,
        alt: "TokenShield — Kella Intelligent AI API Gateway",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "TokenShield | Intelligent AI API Gateway",
    description: "Secure • Efficient • Intent-Aware LLM API Gateway",
    images: ["/images/tokenshield-banner.png"],
  },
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
