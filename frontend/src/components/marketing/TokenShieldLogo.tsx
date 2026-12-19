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
      <div className="relative w-8 h-8 rounded-md bg-[#091224] border border-primary/40 flex items-center justify-center overflow-hidden shrink-0 shadow-[0_0_18px_rgba(59,130,246,0.22)]">
        {pulse && (
          <span
            className="absolute inset-0 rounded-md border border-cyan-400/40 animate-ping opacity-25 motion-reduce:hidden"
            aria-hidden="true"
          />
        )}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/images/tokenshield-icon.png"
          alt="TokenShield"
          width={28}
          height={28}
          className="w-7 h-7 object-contain relative z-10"
        />
      </div>
      <div className="flex items-center gap-1.5">
        <span className="font-title text-[16px] font-bold tracking-tight">
          <span className="text-on-surface">Token</span>
          <span className="text-cyan-400">Shield</span>
        </span>
        <span className="hidden sm:inline-block font-mono text-[10px] px-1.5 py-0.5 rounded bg-surface-elevated border border-border text-on-surface-muted">
          v1.0
        </span>
      </div>
    </Link>
  );
}
