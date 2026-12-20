import Link from "next/link";
import { TokenShieldLogo } from "./TokenShieldLogo";

export function MarketingFooter() {
  return (
    <footer className="relative z-10 bg-[#111114]/80 backdrop-blur-md border-t border-border py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div className="space-y-2">
          <TokenShieldLogo href="/" />
          <p className="font-body text-body-sm text-on-surface-muted">
            Capstone SE-1-030 • Open-Source High-Concurrency LLM API Gateway
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 font-label text-label-sm text-on-surface-muted">
          <Link href="/features" className="hover:text-on-surface transition-colors">
            Features
          </Link>
          <Link href="/how-it-works" className="hover:text-on-surface transition-colors">
            How It Works
          </Link>
          <Link href="/benchmarks" className="hover:text-on-surface transition-colors">
            Benchmarks
          </Link>
          <Link href="/pricing" className="hover:text-on-surface transition-colors">
            Pricing
          </Link>
          <Link href="/docs" className="hover:text-on-surface transition-colors">
            Docs
          </Link>
          <Link href="/dashboard" className="hover:text-on-surface transition-colors">
            FinOps Console
          </Link>
          <Link href="/login" className="hover:text-on-surface transition-colors">
            Sign In
          </Link>
          <Link href="/signup" className="text-primary hover:underline transition-colors">
            Get Started
          </Link>
        </div>
      </div>
    </footer>
  );
}
