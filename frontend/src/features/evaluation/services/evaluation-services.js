/**
 * Evaluation: golden labels, runs, history.
 *
 * Evaluation runs use the long-task client — a full run is minutes of
 * local inference, and the ordinary 45-second timeout would abort it
 * halfway through, having already spent the compute.
 *
 * eval চালানো মিনিটের ব্যাপার, তাই আলাদা লম্বা timeout — নইলে অর্ধেক পথে
 * বাতিল হয়ে যাবে, কিন্তু খরচটা ততক্ষণে হয়ে গেছে।
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { del, get, post, put } from "@/lib/api-client";

export const evaluationKeys = {
  all: ["evaluation"],
  golden: (filters) => [...evaluationKeys.all, "golden", filters],
  goldenSummary: () => [...evaluationKeys.all, "golden", "summary"],
  runs: (filters) => [...evaluationKeys.all, "runs", filters],
  run: (runId) => [...evaluationKeys.all, "run", runId],
};

/**
 * Golden questions, with validation against the live index.
 *
 * The validation report is the reason this endpoint is worth loading on
 * the Golden Set screen rather than listing from a local file: it answers
 * "do these labels still resolve?", which is the question behind the most
 * common evaluation bug in RAG work.
 *
 * @param {{ page?: number, pageSize?: number, category?: string }} [filters]
 */
export function useGoldenQuestions(filters = {}) {
  const { page = 1, pageSize = 25, category } = filters;
  return useQuery({
    queryKey: evaluationKeys.golden({ page, pageSize, category }),
    queryFn: ({ signal }) =>
      get("/evaluation/golden", {
        signal,
        params: { page, page_size: pageSize, category, validate: true },
      }),
    staleTime: 30_000,
  });
}

/** Add a golden question. */
export function useCreateGoldenQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => post("/evaluation/golden", payload),
    onSuccess: () => {
      // The whole golden branch, because adding a question changes the
      // list, the pagination and the composition summary at once.
      queryClient.invalidateQueries({ queryKey: evaluationKeys.all });
    },
  });
}

/** Update a golden question. */
export function useUpdateGoldenQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ qid, ...payload }) =>
      put(`/evaluation/golden/${qid}`, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: evaluationKeys.all });
    },
  });
}

/** Delete a golden question. */
export function useDeleteGoldenQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (qid) => del(`/evaluation/golden/${qid}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: evaluationKeys.all });
    },
  });
}

/** Sync golden labels between the JSONL file and the database. */
export function useSyncGolden() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (direction) =>
      post(`/evaluation/golden/sync?direction=${direction}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: evaluationKeys.all });
    },
  });
}

/**
 * Run an evaluation.
 *
 * `long: true` routes through the extended-timeout client.
 */
export function useRunEvaluation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => post("/evaluation/run", payload, { long: true }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [...evaluationKeys.all, "runs"],
      });
    },
  });
}

/**
 * Evaluation history.
 *
 * @param {{ page?: number, pageSize?: number, fingerprint?: string }} [filters]
 */
export function useEvaluationRuns(filters = {}) {
  const { page = 1, pageSize = 25, fingerprint } = filters;
  return useQuery({
    queryKey: evaluationKeys.runs({ page, pageSize, fingerprint }),
    queryFn: ({ signal }) =>
      get("/evaluation/runs", {
        signal,
        params: {
          page,
          page_size: pageSize,
          config_fingerprint: fingerprint,
        },
      }),
    staleTime: 30_000,
  });
}

/**
 * One run, with per-question detail.
 *
 * `staleTime: Infinity` — a completed run is immutable, so refetching it
 * can only ever return the same bytes.
 *
 * @param {string | undefined} runId
 */
export function useEvaluationRun(runId) {
  return useQuery({
    queryKey: evaluationKeys.run(runId),
    queryFn: ({ signal }) => get(`/evaluation/runs/${runId}`, { signal }),
    enabled: Boolean(runId),
    staleTime: Infinity,
  });
}
