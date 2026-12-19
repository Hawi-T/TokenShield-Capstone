import Link from "next/link";
import { cn } from "@/lib/utils";

interface TokenShieldLogoProps {
  href?: string;
  className?: string;
  pulse?: boolean;
}

export function TokenShieldLogo({
  href = "/",
  className,
  pulse = false,
}: TokenShieldLogoProps) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded",
        className
      )}
    >
      <div className="relative w-8 h-8 rounded-md bg-primary-container/80 border border-primary/40 flex items-center justify-center text-primary shrink-0 shadow-[0_0_18px_rgba(59,130,246,0.22)]">
        {pulse && (
          <span
            className="absolute inset-0 rounded-md border border-primary/50 animate-ping opacity-25 motion-reduce:hidden"
            aria-hidden="true"
          />
        )}
        <svg
          className="w-4 h-4 relative z-10"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <path d="M7 12h2.5l1.5-3 2 6 1.5-3H17" />
        </svg>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="font-title text-[15px] font-semibold text-on-surface tracking-tight">
          TokenShield
        </span>
        <span className="hidden sm:inline-block font-mono text-[10px] px-1.5 py-0.5 rounded bg-surface-elevated border border-border text-on-surface-muted">
          v1.0
        </span>
      </div>
    </Link>
  );
}
