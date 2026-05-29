"use client";

import { ArticleEvidencePanel } from "@/components/layout/ArticleEvidencePanel";
import { ExploreSidebar } from "@/components/layout/ExploreSidebar";
import { CoverageTimelineSection } from "@/components/sections/CoverageTimelineSection";
import { LanguageNetworkSection } from "@/components/sections/LanguageNetworkSection";
import { NarrativeFramingSection } from "@/components/sections/NarrativeFramingSection";
import { TopicEvolutionSection } from "@/components/sections/TopicEvolutionSection";
import { Divider } from "@/components/ui/Divider";
import { useExploreStore } from "@/lib/store/explore-store";

export function ExploreShell() {
  const loading = useExploreStore((s) => s.loading);
  const error = useExploreStore((s) => s.error);

  if (error) {
    return (
      <div className="px-6 py-16 font-serif text-ink-muted">
        Failed to load data: {error}. Run <code className="font-sans text-sm">npm run data:build</code>.
      </div>
    );
  }

  return (
    <div className="lg:grid lg:grid-cols-[minmax(220px,260px)_1fr_minmax(300px,360px)]">
      <ExploreSidebar />

      <div className="min-w-0 border-r border-line">
        {loading ? (
          <div className="px-8 py-16 font-serif text-ink-muted">Loading exploration…</div>
        ) : (
          <div className="space-y-16 px-6 py-10 md:px-10 md:py-14">
            <CoverageTimelineSection />
            <Divider />
            <TopicEvolutionSection />
            <Divider />
            <NarrativeFramingSection />
            <Divider />
            <LanguageNetworkSection />
          </div>
        )}
      </div>

      <ArticleEvidencePanel />
    </div>
  );
}
