/**
 * Auth queries. Branding is fetched unauthenticated, for the login page.
 *
 * Hierarchical query keys throughout: `["auth"]` invalidates everything
 * auth-related, `["auth","users"]` only the user list. A flat string key
 * forces either over-invalidation (refetching the world on any change) or
 * a hand-maintained list of what to invalidate, which drifts.
 *
 * key গুলো স্তরে সাজানো — তাই একটা অংশ invalidate করলে পুরো cache মুছতে
 * হয় না, আর কোনটা মুছতে হবে সেই তালিকা হাতে রাখতেও হয় না।
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { get, patch, post } from "@/lib/api-client";

export const authKeys = {
  all: ["auth"],
  branding: () => [...authKeys.all, "branding"],
  me: () => [...authKeys.all, "me"],
  users: () => [...authKeys.all, "users"],
  roles: () => [...authKeys.all, "roles"],
};

/**
 * Product identity for the login page.
 *
 * Needed before a token exists, so the endpoint is unauthenticated.
 * `staleTime: Infinity` because branding only changes on a redeploy —
 * refetching it would be pure waste.
 *
 * @returns {import("@tanstack/react-query").UseQueryResult}
 */
export function useBranding() {
  return useQuery({
    queryKey: authKeys.branding(),
    queryFn: ({ signal }) => get("/branding", { signal }),
    staleTime: Infinity,
    gcTime: Infinity,
    retry: 1,
  });
}

/**
 * The role vocabulary, served by the backend.
 *
 * Fetched rather than hardcoded so adding a role server-side does not
 * need a frontend release to become selectable.
 */
export function useRoles() {
  return useQuery({
    queryKey: authKeys.roles(),
    queryFn: ({ signal }) => get("/auth/roles", { signal }),
    staleTime: Infinity,
  });
}

/** All users. Admin only — the backend enforces it. */
export function useUsers() {
  return useQuery({
    queryKey: authKeys.users(),
    queryFn: ({ signal }) => get("/auth/users", { signal }),
    staleTime: 30_000,
  });
}

/** Create a user. */
export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => post("/auth/users", payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: authKeys.users() });
    },
  });
}

/** Change a user's role. */
export function useChangeRole() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, role }) =>
      patch(`/auth/users/${userId}/role`, { role }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: authKeys.users() });
    },
  });
}
