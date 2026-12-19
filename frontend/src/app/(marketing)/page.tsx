import { HeroSection } from "@/components/marketing/HeroSection";
import { ProblemStatsStrip } from "@/components/marketing/ProblemStatsStrip";
import { RoutePreviewStrip } from "@/components/marketing/RoutePreviewStrip";

export default function MarketingHomePage() {
  return (
    <>
      <HeroSection />
      <ProblemStatsStrip />
      <RoutePreviewStrip />
    </>
  );
}
