"use client";

import { useEffect } from "react";

import { loadExploreDatasets } from "@/lib/data/load-explore-datasets";
import { useExploreStore } from "@/lib/store/explore-store";

export function ExploreProvider({ children }: { children: React.ReactNode }) {
  const setDatasets = useExploreStore((s) => s.setDatasets);
  const setLoading = useExploreStore((s) => s.setLoading);
  const setError = useExploreStore((s) => s.setError);

  useEffect(() => {
    setLoading(true);
    loadExploreDatasets()
      .then(setDatasets)
      .catch((err: Error) => setError(err.message));
  }, [setDatasets, setLoading, setError]);

  return <>{children}</>;
}
