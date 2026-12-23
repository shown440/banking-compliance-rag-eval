/**
 * Corpus: documents, chunks, ingestion.
 *
 * The chunk browser is the practical centre of this feature. Writing a
 * golden label needs an exact `chunk_id`, and this is the supported way
 * to find one — the alternative is a SQL query, which is not a workflow.
 *
 * golden label লিখতে exact chunk_id দরকার — এটাই সেটা খোঁজার উপায়।
 * বিকল্প হলো SQL query, যেটা কোনো কাজের পদ্ধতি নয়।
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { corpusKeys } from "@/features/dashboard/services/dashboard-services";
import { del, get, post, upload } from "@/lib/api-client";

export { corpusKeys };

/**
 * @param {{ page?: number, pageSize?: number }} [filters]
 */
export function useDocuments(filters = {}) {
  const { page = 1, pageSize = 25 } = filters;
  return useQuery({
    queryKey: corpusKeys.documents(page, pageSize),
    queryFn: ({ signal }) =>
      get("/corpus/documents", {
        signal,
        params: { page, page_size: pageSize },
      }),
    staleTime: 60_000,
  });
}

/**
 * Browse chunks.
 *
 * @param {{ page?: number, pageSize?: number, docId?: string, search?: string, strategy?: string }} [filters]
 */
export function useChunks(filters = {}) {
  const { page = 1, pageSize = 25, docId, search, strategy } = filters;
  const key = { page, pageSize, docId, search, strategy };
  return useQuery({
    queryKey: corpusKeys.chunks(key),
    queryFn: ({ signal }) =>
      get("/corpus/chunks", {
        signal,
        params: {
          page,
          page_size: pageSize,
          doc_id: docId,
          search,
          strategy,
        },
      }),
    staleTime: 60_000,
    // Keeps the previous page visible while the next loads, so the table
    // does not collapse to a skeleton on every page change.
    placeholderData: (previous) => previous,
  });
}

/**
 * One chunk's full text, for verifying a citation in place.
 *
 * @param {string | undefined} chunkId
 */
export function useChunk(chunkId) {
  return useQuery({
    queryKey: corpusKeys.chunk(chunkId),
    queryFn: ({ signal }) => get(`/corpus/chunks/${chunkId}`, { signal }),
    enabled: Boolean(chunkId),
    // A chunk is immutable for the lifetime of an index, so this never
    // needs refetching.
    staleTime: Infinity,
  });
}

/** Ingest the corpus. */
export function useIngestCorpus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ directory = "", reset = false, strategy = null }) =>
      post("/corpus/ingest", { directory, reset, strategy }, { long: true }),
    onSuccess: () => {
      // Ingestion changes the corpus, which invalidates the golden-label
      // validation report and every cached answer. Both branches go.
      queryClient.invalidateQueries({ queryKey: corpusKeys.all });
      queryClient.invalidateQueries({ queryKey: ["evaluation"] });
      queryClient.invalidateQueries({ queryKey: ["meta"] });
    },
  });
}

/**
 * Upload one document and index it in the same request.
 *
 * `long` client: the response arrives only after the file has been
 * embedded, which on CPU is seconds per document and not an ordinary
 * request's worth of waiting.
 */
export function useUploadDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ file, onProgress }) =>
      upload("/corpus/upload", file, { onProgress }),
    onSuccess: () => {
      // Same invalidation set as an ingest: the corpus changed, so the
      // label validation report and every cached answer are stale.
      queryClient.invalidateQueries({ queryKey: corpusKeys.all });
      queryClient.invalidateQueries({ queryKey: ["evaluation"] });
      queryClient.invalidateQueries({ queryKey: ["meta"] });
    },
  });
}

/** Delete a document and its chunks. */
export function useDeleteDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (docId) => del(`/corpus/documents/${docId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: corpusKeys.all });
      queryClient.invalidateQueries({ queryKey: ["evaluation"] });
    },
  });
}
