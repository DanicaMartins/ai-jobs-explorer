"use client";

import clsx from "clsx";
import { useEffect } from "react";

import { formatMonthLabel } from "@/lib/data/select-articles";
import { useExploreStore } from "@/lib/store/explore-store";
import type { ExploreSectionId } from "@/lib/types";

const NAV_ITEMS: { id: ExploreSectionId; number: string; label: string }[] = [
  { id: "coverage", number: "01", label: "Coverage Timeline" },
  { id: "topics", number: "02", label: "Keyword Evolution" },
  { id: "narrative", number: "03", label: "Narrative Framing" },
  { id: "network", number: "04", label: "Language Network" },
];

export function ExploreSidebar() {
  const activeSection = useExploreStore((s) => s.activeSection);
  const setActiveSection = useExploreStore((s) => s.setActiveSection);
  const selectionLabel = useExploreStore((s) => s.filters.selectionLabel);
  const selectedMonth = useExploreStore((s) => s.filters.selectedMonth);
  const resetExploration = useExploreStore((s) => s.resetExploration);
  const meta = useExploreStore((s) => s.datasets?.meta);

  useEffect(() => {
    const sections = NAV_ITEMS.map((item) => document.getElementById(item.id)).filter(Boolean);
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible?.target.id) {
          setActiveSection(visible.target.id as ExploreSectionId);
        }
      },
      { rootMargin: "-20% 0px -55% 0px", threshold: [0, 0.25, 0.5] },
    );
    sections.forEach((el) => observer.observe(el!));
    return () => observer.disconnect();
  }, [setActiveSection]);

  return (
    <aside className="border-r border-line px-6 py-10 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto">
      <p className="ui-label mb-4">AI & Jobs News · 2020–2026</p>
      <h1 className="font-serif text-story-title leading-tight text-ink">
        When AI Became a Jobs Story
      </h1>
      <p className="mt-4 font-serif text-sm leading-relaxed text-ink-muted">
        An editorial exploration of {meta?.total_articles.toLocaleString() ?? "…"} U.S. news
        headlines linking artificial intelligence to work, hiring, and labor — analyzed from title
        and metadata only.
      </p>

      <div className="section-rule my-8" />

      <nav aria-label="Explore sections">
        <ul className="space-y-1" role="list">
          {NAV_ITEMS.map((item) => (
            <li key={item.id}>
              <a
                href={`#${item.id}`}
                onClick={() => setActiveSection(item.id)}
                className={clsx(
                  "flex items-baseline gap-3 py-2 font-sans text-sm transition-colors",
                  activeSection === item.id ? "text-ink" : "text-ink-muted hover:text-ink",
                )}
              >
                <span className="section-kicker-num">{item.number}</span>
                <span>{item.label}</span>
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <div className="section-rule my-8" />

      <div className="space-y-3 font-sans text-xs text-ink-muted">
        <p>
          <span className="ui-label block mb-1">Corpus range</span>
          {meta
            ? `${formatMonthLabel(meta.date_range.start.slice(0, 7))} – ${formatMonthLabel(meta.date_range.end.slice(0, 7))}`
            : "Loading…"}
        </p>
        {(selectionLabel || selectedMonth) && (
          <p>
            <span className="ui-label block mb-1">Active filter</span>
            <span className="text-ink">{selectionLabel ?? selectedMonth}</span>
          </p>
        )}
        <button
          type="button"
          onClick={resetExploration}
          className="mt-2 border border-line px-3 py-2 text-ink transition hover:border-line-strong"
        >
          Reset exploration
        </button>
      </div>
    </aside>
  );
}
