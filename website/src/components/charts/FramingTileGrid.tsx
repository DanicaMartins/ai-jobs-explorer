"use client";

import clsx from "clsx";

import { useExploreStore } from "@/lib/store/explore-store";
import type { NarrativeFrame } from "@/lib/types";

const FRAME_COLORS: Record<string, string> = {
  job_loss: "bg-frame-jobloss",
  ai_industry: "bg-frame-industry",
  skills: "bg-frame-skills",
  hiring: "bg-frame-hiring",
  future_of_work: "bg-frame-future",
  other: "bg-frame-other",
};

interface Props {
  frames: NarrativeFrame[];
  articlesByFrame: Record<string, string[]>;
  totalArticles: number;
}

export function FramingTileGrid({ frames, articlesByFrame, totalArticles }: Props) {
  const selectedFrameId = useExploreStore((s) => s.filters.selectedFrameId);
  const selectFrame = useExploreStore((s) => s.selectFrame);

  const maxCount = Math.max(...frames.map((f) => f.total_count), 1);

  return (
    <div
      className="grid auto-rows-[minmax(88px,auto)] gap-2 sm:grid-cols-2 lg:grid-cols-3"
      role="list"
      aria-label="Narrative framing tiles"
    >
      {frames.map((frame) => {
        const pct = ((frame.total_count / totalArticles) * 100).toFixed(1);
        const spanClass =
          frame.total_count >= maxCount * 0.7
            ? "sm:col-span-2 lg:row-span-2"
            : frame.total_count >= maxCount * 0.35
              ? "sm:col-span-1"
              : "";
        const ids = articlesByFrame[frame.id] ?? [];

        return (
          <button
            key={frame.id}
            type="button"
            role="listitem"
            onClick={() =>
              selectFrame(frame.id, ids, `${frame.label} · ${frame.total_count} articles`)
            }
            className={clsx(
              "article-card flex flex-col justify-between border p-5 text-left transition-colors duration-200",
              FRAME_COLORS[frame.id] ?? "bg-paper-muted",
              spanClass,
              selectedFrameId === frame.id
                ? "border-ink ring-1 ring-ink"
                : "border-line hover:border-line-strong",
            )}
          >
            <div>
              <p className="ui-label">{pct}% of corpus</p>
              <p className="mt-2 font-serif text-lg leading-snug text-ink">{frame.label}</p>
              <p className="mt-2 font-serif text-sm text-ink-muted">{frame.description}</p>
            </div>
            <p className="mt-4 font-sans text-sm tabular-nums text-ink">
              {frame.total_count.toLocaleString()} articles
            </p>
          </button>
        );
      })}
    </div>
  );
}
