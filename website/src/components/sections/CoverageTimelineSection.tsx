"use client";

import { CoverageTimelineChart } from "@/components/charts/CoverageTimelineChart";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { useExploreStore } from "@/lib/store/explore-store";

export function CoverageTimelineSection() {
  const coverage = useExploreStore((s) => s.datasets?.coverage ?? []);

  return (
    <section id="coverage" aria-labelledby="coverage-heading" className="scroll-mt-8">
      <SectionHeader
        id="coverage-heading"
        kicker="01 · Coverage Timeline"
        title="When coverage accelerated"
        description="Monthly volume of retained headlines linking AI to jobs and work. The rise after 2022 reflects both real news interest and corpus sampling."
      />
      <div className="mt-8">
        <CoverageTimelineChart data={coverage} />
      </div>
    </section>
  );
}
