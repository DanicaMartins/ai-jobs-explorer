import type { ExploreDatasets } from "@/lib/types";

/** Fetch bundled explore data generated from frontend_ready exports. */
export async function loadExploreDatasets(): Promise<ExploreDatasets> {
  const res = await fetch("/data/explore-datasets.json");
  if (!res.ok) {
    throw new Error(`Failed to load explore datasets: ${res.status}`);
  }
  return res.json() as Promise<ExploreDatasets>;
}
