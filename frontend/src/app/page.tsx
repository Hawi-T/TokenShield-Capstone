import { BenchmarkTeaser } from "@/components/marketing/BenchmarkTeaser";
import { BentoFeatures } from "@/components/marketing/BentoFeatures";
import { DropInCodeSection } from "@/components/marketing/DropInCodeSection";
import { FaqAndFooter } from "@/components/marketing/FaqAndFooter";
import { HeroSection } from "@/components/marketing/HeroSection";
import { MarketingNavbar } from "@/components/marketing/MarketingNavbar";
import { PricingSection } from "@/components/marketing/PricingSection";
import { ProblemStatsStrip } from "@/components/marketing/ProblemStatsStrip";

export default function MarketingHomePage() {
  return (
    <div className="min-h-screen bg-canvas text-on-surface flex flex-col">
      <MarketingNavbar />
      <main className="flex-1">
        <HeroSection />
        <ProblemStatsStrip />
        <BentoFeatures />
        <DropInCodeSection />
        <BenchmarkTeaser />
        <PricingSection />
        <FaqAndFooter />
      </main>
    </div>
  );
}
