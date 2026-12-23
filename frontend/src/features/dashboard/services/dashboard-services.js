/**
 * Dashboard data: health, corpus composition, configuration, recent runs.
 *
 * Health polls; the rest do not. Health is the only thing here that
 * changes without a user action — a database or Ollama going away should
 * surface within half a minute, whereas corpus stats change only when
 * someone ingests.
 *
 * শুধু health নিয়মিত poll করা হয়, কারণ সেটাই ব্যবহারকারীর কোনো কাজ ছাড়া
 * বদলাতে পারে। বাকিগুলো কাজ করলেই বদলায়।
 */
import { useQuery } from "@tanstack/react-query";

import { get } from "@/lib/api-client";

export const metaKeys = {
  all: ["meta"],
  health: () => [...metaKeys.all, "health"],
  config: () => [...metaKeys.all, "config"],
};

export const corpusKeys = {
  all: ["corpus"],
  stats: () => [...corpusKeys.all, "stats"],
  documents: (page, pageSize) => [
    ...corpusKeys.all,
    "documents",
    { page, pageSize },
  ],
  chunks: (filters) => [...corpusKeys.all, "chunks", filters],
  chunk: (chunkId) => [...corpusKeys.all, "chunk", chunkId],
};

/**
 * Service health and the full active configuration.
 *
 * @param {{ pollMs?: number }} [options]
 */
export function useHealth({ pollMs = 30_000 } = {}) {
  return useQuery({
    queryKey: metaKeys.health(),
    queryFn: ({ signal }) => get("/health", { signal }),
    refetchInterval: pollMs,
    staleTime: 15_000,
    // A failed health check IS the answer, so one quick retry then show it.
    retry: 1,
  });
}

/** The exact active configuration. */
export function useConfig() {
  return useQuery({
    queryKey: metaKeys.config(),
    queryFn: ({ signal }) => get("/config", { signal }),
    staleTime: 5 * 60_000,
  });
}

/** Index composition, including synthetic-document provenance. */
export function useCorpusStats() {
  return useQuery({
    queryKey: corpusKeys.stats(),
    queryFn: ({ signal }) => get("/corpus/stats", { signal }),
    staleTime: 60_000,
  });
}

/** Composition of the golden dataset. */
export function useGoldenSummary() {
  return useQuery({
    queryKey: ["evaluation", "golden", "summary"],
    queryFn: ({ signal }) => get("/evaluation/golden/summary", { signal }),
    staleTime: 60_000,
  });
}
