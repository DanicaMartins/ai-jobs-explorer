"use client";

import { FramingTileGrid } from "@/components/charts/FramingTileGrid";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { useExploreStore } from "@/lib/store/explore-store";

export function NarrativeFramingSection() {
  const framing = useExploreStore((s) => s.datasets?.framing);
  const total = useExploreStore((s) => s.datasets?.meta.total_articles ?? 0);

  return (
    <section id="narrative" aria-labelledby="narrative-heading" className="scroll-mt-8">
      <SectionHeader
        id="narrative-heading"
        kicker="03 · Narrative Framing"
        title="How headlines frame the story"
        description="Rule-based frames from title language. Articles can match multiple frames. Click a tile to read supporting headlines."
      />
      <div className="mt-8">
        {framing ? (
          <FramingTileGrid
            frames={framing.frames}
            articlesByFrame={framing.articles_by_frame}
            totalArticles={total}
          />
        ) : null}
      </div>
    </section>
  );
}
