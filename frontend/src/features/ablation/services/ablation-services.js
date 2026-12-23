/**
 * Ablation studies.
 *
 * The heaviest operation in the system: one index build per configuration,
 * and in full mode the entire golden set run against each. Admin-only on
 * the backend, long-task client here.
 *
 * সবচেয়ে ভারী কাজ — প্রতিটা config-এর জন্য আলাদা index, আর full mode-এ
 * প্রতিটার জন্য পুরো golden set। তাই শুধু admin, আর লম্বা timeout।
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { get, post } from "@/lib/api-client";

export const ablationKeys = {
  all: ["ablation"],
  configs: () => [...ablationKeys.all, "configs"],
  studies: () => [...ablationKeys.all, "studies"],
  study: (studyId) => [...ablationKeys.all, "study", studyId],
};

/**
 * The configurations the default study compares, with each one's rationale.
 *
 * The rationale is served alongside the configuration so the results
 * table explains itself, rather than needing prose that someone has to
 * keep in sync with it.
 */
export function useAblationConfigs() {
  return useQuery({
    queryKey: ablationKeys.configs(),
    queryFn: ({ signal }) => get("/ablation/configs", { signal }),
    staleTime: Infinity,
  });
}

/** Past studies. */
export function useAblationStudies() {
  return useQuery({
    queryKey: ablationKeys.studies(),
    queryFn: ({ signal }) => get("/ablation/studies", { signal }),
    staleTime: 60_000,
  });
}

/**
 * One study, with every configuration's row.
 *
 * @param {string | undefined} studyId
 */
export function useAblationStudy(studyId) {
  return useQuery({
    queryKey: ablationKeys.study(studyId),
    queryFn: ({ signal }) => get(`/ablation/studies/${studyId}`, { signal }),
    enabled: Boolean(studyId),
    staleTime: Infinity,
  });
}

/** Run a study. */
export function useRunAblation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => post("/ablation/run", payload, { long: true }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ablationKeys.studies() });
    },
  });
}
