import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TokenShield | LLM API Gateway Console",
  description:
    "High-Concurrency LLM API Gateway with Intent-Verified Semantic Caching, Loop Detection, and Cost-Anomaly Circuit Breaking.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
