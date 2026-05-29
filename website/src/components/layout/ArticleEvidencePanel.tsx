"use client";

import clsx from "clsx";

import {
  formatRelevanceLabel,
  formatSource,
  selectEvidenceArticles,
} from "@/lib/data/select-articles";
import { selectEvidenceArticle, useExploreStore } from "@/lib/store/explore-store";

export function ArticleEvidencePanel() {
  const datasets = useExploreStore((s) => s.datasets);
  const loading = useExploreStore((s) => s.loading);
  const highlighted = useExploreStore((s) => s.filters.highlightedArticleIds);
  const selectionLabel = useExploreStore((s) => s.filters.selectionLabel);
  const evidenceArticleId = useExploreStore((s) => s.evidenceArticleId);
  const openEvidence = useExploreStore((s) => s.openEvidence);
  const resetExploration = useExploreStore((s) => s.resetExploration);

  const articles = selectEvidenceArticles(datasets, highlighted, 50);
  const activeArticle = selectEvidenceArticle(datasets, evidenceArticleId);

  return (
    <aside
      className="flex h-full min-h-[50vh] flex-col border-l border-line bg-paper lg:sticky lg:top-0 lg:h-screen"
      aria-label="Article evidence"
    >
      <div className="border-b border-line px-5 py-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="ui-label">Article evidence</p>
            <p className="mt-1 font-serif text-lg text-ink">Source headlines</p>
          </div>
        </div>

        <div className="filter-chip mt-4 flex items-center justify-between gap-2">
          <span className="truncate">
            {selectionLabel ? `Selected: ${selectionLabel}` : "Recent headlines"}
          </span>
          {selectionLabel && (
            <button
              type="button"
              onClick={resetExploration}
              className="shrink-0 font-sans text-[10px] uppercase tracking-wider text-ink-muted underline-offset-2 hover:underline"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-5 py-4">
        {loading ? (
          <p className="font-serif text-sm text-ink-muted">Loading corpus…</p>
        ) : articles.length === 0 ? (
          <p className="font-serif text-sm leading-relaxed text-ink-muted">
            Select a month, keyword, frame, or network connection to inspect matching headlines.
          </p>
        ) : (
          <ul className="space-y-3" role="list">
            {articles.map((article) => {
              const isActive = article.article_id === evidenceArticleId;
              return (
                <li key={article.article_id}>
                  <button
                    type="button"
                    onClick={() => openEvidence(article.article_id)}
                    className={clsx(
                      "article-card w-full border p-4 text-left transition-colors duration-200",
                      isActive
                        ? "border-ink bg-paper-muted"
                        : "border-line bg-paper hover:border-line-strong",
                    )}
                  >
                    <p className="font-sans text-[11px] text-ink-muted">
                      {formatSource(article)} · {article.publication_date}
                    </p>
                    <p className="mt-2 font-serif text-base leading-snug text-ink">
                      {article.title}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      <span className="signal-pill">{formatRelevanceLabel(article.relevance_label)}</span>
                      {article.ai_signals?.slice(0, 3).map((s) => (
                        <span key={`ai-${s}`} className="signal-pill signal-pill-ai">
                          {s}
                        </span>
                      ))}
                      {article.work_signals?.slice(0, 3).map((s) => (
                        <span key={`work-${s}`} className="signal-pill signal-pill-work">
                          {s}
                        </span>
                      ))}
                    </div>
                    {isActive && activeArticle && (
                      <a
                        href={activeArticle.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="mt-3 inline-block font-sans text-xs text-ink underline decoration-line-strong underline-offset-4"
                      >
                        Read original →
                      </a>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {!loading && articles.length > 0 && (
        <div className="border-t border-line px-5 py-3 font-sans text-xs text-ink-faint">
          Showing {articles.length} article{articles.length === 1 ? "" : "s"}
        </div>
      )}
    </aside>
  );
}
