/**
 * Answer feedback: the only path by which the dataset grows from use.
 *
 * Submission is a mutation that must never be retried automatically. A
 * retried thumbs-down becomes two complaints about one answer, and the
 * review queue would then show a defect that was reported once as if it
 * were reported twice — which is exactly the signal a reviewer uses to
 * decide what to fix first.
 *
 * Promotion and dismissal invalidate the golden set as well as the queue,
 * because promoting creates a golden question: leaving the Golden Set
 * screen on its cached page would show a dataset missing the label that
 * was just added to it.
 *
 * একটা thumbs-down দুইবার পাঠালে এক সমস্যা দুইবার রিপোর্ট হওয়া দেখাত —
 * আর reviewer ওই সংখ্যা দেখেই ঠিক করেন কোনটা আগে সারাবেন। তাই retry নেই।
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { get, post } from "@/lib/api-client";

export const feedbackKeys = {
  all: ["feedback"],
  list: (filters) => ["feedback", "list", filters],
};

/**
 * Submit a verdict on one answer.
 *
 * The passages are sent as the reader saw them. Re-deriving them on the
 * server would record what retrieval returns now, which is a different
 * fact from the one being complained about.
 *
 * @returns {import("@tanstack/react-query").UseMutationResult}
 */
export function useSubmitFeedback() {
  const queryClient = useQueryClient();
  return useMutation({
    retry: false,
    mutationFn: ({
      question,
      verdict,
      answerText = "",
      comment = "",
      retrievedChunkIds = [],
      citedChunkIds = [],
      abstained = false,
      configFingerprint = "",
    }) =>
      post("/feedback", {
        question,
        verdict,
        answer_text: answerText,
        comment,
        retrieved_chunk_ids: retrievedChunkIds,
        cited_chunk_ids: citedChunkIds,
        abstained,
        config_fingerprint: configFingerprint,
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: feedbackKeys.all }),
  });
}

/**
 * The review queue. Reviewer and above.
 *
 * @param {{ status?: string, verdict?: string, page?: number, pageSize?: number }} [filters]
 */
export function useFeedbackQueue(filters = {}) {
  const { status = "new", verdict, page = 1, pageSize = 25 } = filters;
  const key = { status, verdict, page, pageSize };
  return useQuery({
    queryKey: feedbackKeys.list(key),
    queryFn: ({ signal }) =>
      get("/feedback", {
        signal,
        params: {
          status: status || undefined,
          verdict,
          page,
          page_size: pageSize,
        },
      }),
    staleTime: 30_000,
    placeholderData: (previous) => previous,
  });
}

/**
 * Turn one complaint into a golden question.
 *
 * Invalidates the evaluation keys too: a run started against the cached
 * golden set would be measured against a dataset that no longer exists.
 */
export function usePromoteFeedback() {
  const queryClient = useQueryClient();
  return useMutation({
    retry: false,
    mutationFn: ({
      id,
      relevantChunkIds = [],
      relevantDocIds = [],
      expectedAnswerPoints = [],
      isAnswerable = true,
      category = "general",
      difficulty = "medium",
      notes = "",
    }) =>
      post(`/feedback/${id}/promote`, {
        relevant_chunk_ids: relevantChunkIds,
        relevant_doc_ids: relevantDocIds,
        expected_answer_points: expectedAnswerPoints,
        is_answerable: isAnswerable,
        category,
        difficulty,
        notes,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: feedbackKeys.all });
      queryClient.invalidateQueries({ queryKey: ["evaluation"] });
    },
  });
}

/** Mark feedback reviewed and not actionable. */
export function useDismissFeedback() {
  const queryClient = useQueryClient();
  return useMutation({
    retry: false,
    mutationFn: ({ id }) => post(`/feedback/${id}/dismiss`, {}),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: feedbackKeys.all }),
  });
}
