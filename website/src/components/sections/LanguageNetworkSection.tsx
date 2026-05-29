"use client";

import { BipartiteNetworkChart } from "@/components/charts/BipartiteNetworkChart";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { useExploreStore } from "@/lib/store/explore-store";

export function LanguageNetworkSection() {
  const network = useExploreStore((s) => s.datasets?.network);

  return (
    <section id="network" aria-labelledby="network-heading" className="scroll-mt-8">
      <SectionHeader
        id="network-heading"
        kicker="04 · Language Network"
        title="AI × work co-occurrence"
        description="Curated pairs of AI and work terms appearing in the same headline. Click a connection to inspect the underlying articles."
      />
      <div className="mt-8">
        {network ? (
          <BipartiteNetworkChart
            pairs={network.pairs}
            aiTerms={network.ai_terms}
            workTerms={network.work_terms}
          />
        ) : null}
      </div>
    </section>
  );
}
