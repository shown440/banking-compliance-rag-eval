/**
 * Audit trail: events and chain verification.
 *
 * Verification is a mutation rather than a query, although it changes
 * nothing. It recomputes a hash over every row, which on a large trail is
 * real work — it must happen when someone asks for it, not on a refetch
 * or a window focus.
 *
 * verify কিছু বদলায় না, তবুও mutation — প্রতিটা সারির hash আবার হিসাব হয়,
 * তাই এটা শুধু চাওয়া হলেই চলবে, নিজে থেকে নয়।
 */
import { useMutation, useQuery } from "@tanstack/react-query";

import { get } from "@/lib/api-client";

export const auditKeys = {
  all: ["audit"],
  events: (filters) => [...auditKeys.all, "events", filters],
  actions: () => [...auditKeys.all, "actions"],
};

/**
 * @param {{ page?: number, pageSize?: number, action?: string, actorEmail?: string }} [filters]
 */
export function useAuditEvents(filters = {}) {
  const { page = 1, pageSize = 25, action, actorEmail } = filters;
  return useQuery({
    queryKey: auditKeys.events({ page, pageSize, action, actorEmail }),
    queryFn: ({ signal }) =>
      get("/audit/events", {
        signal,
        params: {
          page,
          page_size: pageSize,
          action,
          actor_email: actorEmail,
        },
      }),
    staleTime: 15_000,
    placeholderData: (previous) => previous,
  });
}

/** The action vocabulary, for the filter. */
export function useAuditActions() {
  return useQuery({
    queryKey: auditKeys.actions(),
    queryFn: ({ signal }) => get("/audit/actions", { signal }),
    staleTime: Infinity,
  });
}

/** Recompute the hash chain. */
export function useVerifyChain() {
  return useMutation({
    mutationFn: (limit) =>
      get("/audit/verify", { params: limit ? { limit } : undefined }),
  });
}
