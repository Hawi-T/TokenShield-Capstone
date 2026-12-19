import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { AppShell } from "@/components/AppShell";
import { TokenShieldProvider } from "@/components/TokenShieldContext";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "TokenShield | FinOps & Gateway Console",
  description:
    "High-Concurrency LLM API Gateway with Intent-Verified Semantic Caching, Loop Detection, and Cost-Anomaly Circuit Breaking.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-canvas text-on-surface font-body antialiased">
        <TokenShieldProvider>
          <AppShell>{children}</AppShell>
        </TokenShieldProvider>
      </body>
    </html>
  );
}
