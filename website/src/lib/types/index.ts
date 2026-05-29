/**
 * Data contracts for the explore experience.
 * Populated from data/visualizations/frontend_ready/ via build-explore-data.mjs.
 */

export type ISODate = string;
export type YearMonth = string;

export interface Article {
  article_id: string;
  title: string;
  url: string;
  publication_date: ISODate;
  source_name: string;
  source_domain: string;
  year: number;
  month: YearMonth;
  relevance_label: string;
  ai_signals: string[];
  work_signals: string[];
  frames: string[];
  topic: string | null;
  keywords: string[];
}

export interface CoveragePoint {
  month: YearMonth;
  year: number;
  article_count: number;
  article_ids: string[];
}

export interface KeywordTerm {
  id: string;
  label: string;
  color: string;
}

export interface KeywordSeriesPoint {
  month: YearMonth;
  counts: Record<string, number>;
  article_ids_by_term: Record<string, string[]>;
}

export interface NarrativeFrame {
  id: string;
  label: string;
  description: string;
  total_count: number;
}

export interface FramingMonthPoint {
  month: YearMonth;
  counts: Record<string, number>;
  article_ids_by_frame: Record<string, string[]>;
}

export interface NetworkPair {
  ai_term: string;
  work_term: string;
  weight: number;
  article_ids: string[];
}

export interface ExploreDatasets {
  meta: {
    total_articles: number;
    date_range: { start: ISODate; end: ISODate };
  };
  coverage: CoveragePoint[];
  keywords: {
    terms: KeywordTerm[];
    series: KeywordSeriesPoint[];
  };
  framing: {
    frames: NarrativeFrame[];
    by_month: FramingMonthPoint[];
    articles_by_frame: Record<string, string[]>;
  };
  network: {
    pairs: NetworkPair[];
    ai_terms: string[];
    work_terms: string[];
  };
  articles: Article[];
  indexes: {
    articles_by_month: Record<string, string[]>;
    articles_by_id: Record<string, Article>;
  };
}

export interface ExploreFilters {
  selectedMonth: YearMonth | null;
  activeKeywords: string[];
  selectedFrameId: string | null;
  selectedNetworkPair: { ai: string; work: string } | null;
  highlightedArticleIds: string[];
  selectionLabel: string | null;
}

export type ExploreSectionId =
  | "coverage"
  | "topics"
  | "narrative"
  | "network";
