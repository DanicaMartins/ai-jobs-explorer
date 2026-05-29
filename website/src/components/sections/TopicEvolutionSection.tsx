"use client";

import { KeywordEvolutionChart } from "@/components/charts/KeywordEvolutionChart";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { useExploreStore } from "@/lib/store/explore-store";

export function TopicEvolutionSection() {
  const keywords = useExploreStore((s) => s.datasets?.keywords);

  return (
    <section id="topics" aria-labelledby="topics-heading" className="scroll-mt-8">
      <SectionHeader
        id="topics-heading"
        kicker="02 · Keyword Evolution"
        title="Language that traveled together"
        description="Toggle keywords to compare how often they appear in retained headlines over time. Click a point to inspect matching articles."
      />
      <div className="mt-8">
        {keywords ? (
          <KeywordEvolutionChart terms={keywords.terms} series={keywords.series} />
        ) : null}
      </div>
    </section>
  );
}
