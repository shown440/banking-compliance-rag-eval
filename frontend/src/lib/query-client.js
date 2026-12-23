/**
 * The TanStack Query client.
 *
 * Defaults are chosen around one fact: this application's data is
 * expensive to produce and does not change on its own. An answer takes
 * seconds of local inference; an evaluation run takes minutes. Refetching
 * either on window focus would be actively hostile.
 *
 * এই app-এর ডেটা তৈরি করা ব্যয়বহুল (inference লাগে) আর নিজে থেকে বদলায়
 * না — তাই window focus-এ refetch বন্ধ রাখা হয়েছে।
 */
import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/lib/api-client";

/**
 * Should a failed query be retried?
 *
 * A 4xx means the request was wrong and will be wrong again. Retrying it
 * wastes time and, on an authorisation failure, floods the audit log with
 * identical denials.
 *
 * @param {number} failureCount
 * @param {unknown} error
 * @returns {boolean}
 */
function shouldRetry(failureCount, error) {
  if (error instanceof ApiError) {
    if (error.status === 429) {
      // Rate limited: retrying immediately makes it worse. One delayed
      // attempt, then surface it.
      return failureCount < 1;
    }
    if (error.status >= 400 && error.status < 500) {
      return false;
    }
  }
  return failureCount < 2;
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: shouldRetry,
      retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 8000),
      // Health and corpus stats go stale in a minute; everything else is
      // explicit about its own staleTime where it differs.
      staleTime: 60_000,
      gcTime: 10 * 60_000,
      refetchOnWindowFocus: false,
      refetchOnReconnect: true,
      throwOnError: false,
    },
    mutations: {
      // A mutation is a deliberate user action. Retrying it automatically
      // could double-ingest a corpus or double-charge an evaluation run.
      retry: false,
    },
  },
});
