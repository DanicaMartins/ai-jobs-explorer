"use client";

import { create } from "zustand";

import type { ExploreDatasets, ExploreFilters, ExploreSectionId } from "@/lib/types";

interface ExploreState {
  datasets: ExploreDatasets | null;
  loading: boolean;
  error: string | null;
  activeSection: ExploreSectionId;
  filters: ExploreFilters;
  evidenceArticleId: string | null;

  setDatasets: (datasets: ExploreDatasets) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  setActiveSection: (section: ExploreSectionId) => void;
  selectMonth: (month: string, articleIds: string[], label: string) => void;
  toggleKeyword: (keywordId: string) => void;
  setActiveKeywords: (keywordIds: string[]) => void;
  selectFrame: (frameId: string, articleIds: string[], label: string) => void;
  selectNetworkPair: (
    ai: string,
    work: string,
    articleIds: string[],
    label: string,
  ) => void;
  selectKeywordPoint: (articleIds: string[], label: string) => void;
  setHighlightedArticles: (ids: string[]) => void;
  setSelectionLabel: (label: string | null) => void;
  openEvidence: (articleId: string) => void;
  resetExploration: () => void;
}

const initialFilters: ExploreFilters = {
  selectedMonth: null,
  activeKeywords: ["ai", "layoffs", "chatgpt", "hiring"],
  selectedFrameId: null,
  selectedNetworkPair: null,
  highlightedArticleIds: [],
  selectionLabel: null,
};

export const useExploreStore = create<ExploreState>((set) => ({
  datasets: null,
  loading: true,
  error: null,
  activeSection: "coverage",
  filters: initialFilters,
  evidenceArticleId: null,

  setDatasets: (datasets) => set({ datasets, loading: false, error: null }),
  setLoading: (loading) => set({ loading }),
  setError: (error) => set({ error, loading: false }),

  setActiveSection: (activeSection) => set({ activeSection }),

  selectMonth: (month, articleIds, label) =>
    set({
      filters: {
        ...initialFilters,
        selectedMonth: month,
        highlightedArticleIds: articleIds,
        selectionLabel: label,
      },
      evidenceArticleId: articleIds[0] ?? null,
    }),

  toggleKeyword: (keywordId) =>
    set((state) => {
      const active = state.filters.activeKeywords.includes(keywordId)
        ? state.filters.activeKeywords.filter((k) => k !== keywordId)
        : [...state.filters.activeKeywords, keywordId];
      return {
        filters: {
          ...state.filters,
          activeKeywords: active,
          selectedMonth: null,
          selectedFrameId: null,
          selectedNetworkPair: null,
          highlightedArticleIds: [],
          selectionLabel: null,
        },
        evidenceArticleId: null,
      };
    }),

  setActiveKeywords: (keywordIds) =>
    set((state) => ({
      filters: { ...state.filters, activeKeywords: keywordIds },
    })),

  selectFrame: (frameId, articleIds, label) =>
    set({
      filters: {
        ...initialFilters,
        selectedFrameId: frameId,
        highlightedArticleIds: articleIds,
        selectionLabel: label,
      },
      evidenceArticleId: articleIds[0] ?? null,
    }),

  selectNetworkPair: (ai, work, articleIds, label) =>
    set({
      filters: {
        ...initialFilters,
        selectedNetworkPair: { ai, work },
        highlightedArticleIds: articleIds,
        selectionLabel: label,
      },
      evidenceArticleId: articleIds[0] ?? null,
    }),

  selectKeywordPoint: (articleIds, label) =>
    set((state) => ({
      filters: {
        ...state.filters,
        highlightedArticleIds: articleIds,
        selectionLabel: label,
        selectedMonth: null,
        selectedFrameId: null,
        selectedNetworkPair: null,
      },
      evidenceArticleId: articleIds[0] ?? null,
    })),

  setHighlightedArticles: (highlightedArticleIds) =>
    set((state) => ({
      filters: { ...state.filters, highlightedArticleIds },
    })),

  setSelectionLabel: (selectionLabel) =>
    set((state) => ({
      filters: { ...state.filters, selectionLabel },
    })),

  openEvidence: (articleId) => set({ evidenceArticleId: articleId }),

  resetExploration: () =>
    set({
      filters: initialFilters,
      evidenceArticleId: null,
    }),
}));

export function selectEvidenceArticle(
  datasets: ExploreDatasets | null,
  articleId: string | null,
) {
  if (!datasets || !articleId) return null;
  return datasets.indexes.articles_by_id[articleId] ?? null;
}
