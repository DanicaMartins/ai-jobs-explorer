import type { Article, ExploreDatasets } from "@/lib/types";

const DEFAULT_LIST_SIZE = 20;

/** Resolve highlighted IDs to article objects, newest first. */
export function selectHighlightedArticles(
  datasets: ExploreDatasets | null,
  highlightedIds: string[],
  limit = DEFAULT_LIST_SIZE,
): Article[] {
  if (!datasets) return [];
  const articles = highlightedIds
    .map((id) => datasets.indexes.articles_by_id[id])
    .filter(Boolean) as Article[];
  return articles
    .sort((a, b) => b.publication_date.localeCompare(a.publication_date))
    .slice(0, limit);
}

/** Default evidence list when no filter is active. */
export function selectDefaultArticles(
  datasets: ExploreDatasets | null,
  limit = DEFAULT_LIST_SIZE,
): Article[] {
  if (!datasets) return [];
  return [...datasets.articles]
    .sort((a, b) => b.publication_date.localeCompare(a.publication_date))
    .slice(0, limit);
}

/** Articles visible in the evidence panel given current filter state. */
export function selectEvidenceArticles(
  datasets: ExploreDatasets | null,
  highlightedIds: string[],
  limit = 50,
): Article[] {
  if (highlightedIds.length > 0) {
    return selectHighlightedArticles(datasets, highlightedIds, limit);
  }
  return selectDefaultArticles(datasets, limit);
}

export function formatMonthLabel(month: string): string {
  const [year, m] = month.split("-");
  const date = new Date(Number(year), Number(m) - 1, 1);
  return date.toLocaleDateString("en-US", { month: "short", year: "numeric" });
}

export function formatSource(article: Article): string {
  const domain = article.source_domain.replace(/^www\./, "");
  return article.source_name?.replace(/^www\./, "") || domain;
}

export function formatRelevanceLabel(label: string): string {
  return label.replace(/_/g, " ");
}
