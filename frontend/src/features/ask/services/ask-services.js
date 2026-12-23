/**
 * Asking questions and retrieving passages.
 *
 * `/ask` is a mutation, not a query, although it reads no state. Three
 * reasons, all practical: it is expensive (seconds of inference), it must
 * never fire automatically on mount or on window focus, and it is
 * audited — an accidental refetch would be a recorded action nobody took.
 *
 * `/ask` আসলে কিছু বদলায় না, তবুও mutation — কারণ এটা ব্যয়বহুল, নিজে থেকে
 * চলা উচিত নয়, আর প্রতিটা কল audit-এ লেখা হয়।
 */
import { useMutation } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";

import { ApiError, post, streamEvents } from "@/lib/api-client";

export const askKeys = {
  all: ["ask"],
};

/**
 * Ask a question and receive a cited answer, or a justified abstention.
 *
 * @returns {import("@tanstack/react-query").UseMutationResult}
 */
export function useAskQuestion() {
  return useMutation({
    mutationFn: ({ question, topK, useCache = true }) =>
      post(
        "/ask",
        { question, top_k: topK ?? null, use_cache: useCache },
        { long: true }
      ),
  });
}

/**
 * Retrieve passages without generating an answer.
 *
 * No LLM is involved, so this is free and fast — which is why the
 * Retrieval Lab can be used interactively while tuning.
 */
export function useRetrievePassages() {
  return useMutation({
    mutationFn: ({ question, topK, compare = false }) =>
      post("/retrieve", {
        question,
        top_k: topK ?? null,
        compare_retrievers: compare,
      }),
  });
}

/**
 * Ask with progress: stages, passages, then the validated answer.
 *
 * Not a TanStack mutation. The value this produces is a sequence of
 * states, not one resolved result, and modelling it as a mutation would
 * mean either keeping the sequence in a ref invisible to React or firing
 * a `setState` per event through a cache that is designed to hold the
 * final value. A reducer over the event stream is the honest shape.
 *
 * এটা mutation নয়: ফলাফল একটা নয়, ধাপে ধাপে আসা কয়েকটা অবস্থা।
 *
 * The `answer` event is authoritative. The draft text is kept in a
 * SEPARATE field from the answer so that no component can render it
 * believing it is the result — nothing in a draft has been validated:
 * citations are unresolved and monetary figures unchecked.
 *
 * @returns {{
 *   ask: (input: { question: string, topK?: number, useCache?: boolean }) => Promise<void>,
 *   cancel: () => void,
 *   stage: string | null,
 *   draft: string,
 *   passages: Array<Object>,
 *   answer: Object | null,
 *   error: Error | null,
 *   isStreaming: boolean,
 * }}
 */
export function useAskStream() {
  const [state, setState] = useState(initialStreamState);
  const abortRef = useRef(null);

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setState((current) => ({ ...current, isStreaming: false }));
  }, []);

  const ask = useCallback(async ({ question, topK, useCache = true }) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    // `initialStreamState()`, called — spreading the function itself
    // yields `{}`, which leaves `passages` undefined and crashes the
    // progress card on its first render.
    setState({ ...initialStreamState(), isStreaming: true });

    try {
      await streamEvents(
        "/ask/stream",
        { question, top_k: topK ?? null, use_cache: useCache },
        {
          signal: controller.signal,
          onEvent: (event, data) =>
            setState((current) => reduceStreamEvent(current, event, data)),
        }
      );
    } catch (error) {
      // An aborted stream is a deliberate cancellation, not a failure.
      if (controller.signal.aborted) return;
      setState((current) => ({ ...current, error, isStreaming: false }));
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
    }
  }, []);

  return { ...state, ask, cancel };
}

/** @type {Object} */
const INITIAL_STREAM_STATE = {
  stage: null,
  draft: "",
  passages: [],
  answer: null,
  error: null,
  isStreaming: false,
};

/** Fresh copy per run, so a previous answer cannot leak into the next. */
function initialStreamState() {
  return { ...INITIAL_STREAM_STATE };
}

/**
 * Fold one server event into the view state.
 *
 * Exported for testing: the event vocabulary is a contract with the
 * backend, and a pure reducer is the one place it can be asserted
 * without a server.
 *
 * @param {Object} state
 * @param {string} event
 * @param {Object} data
 * @returns {Object}
 */
export function reduceStreamEvent(state, event, data) {
  switch (event) {
    case "stage":
      return { ...state, stage: data.stage };
    case "passages":
      return { ...state, passages: data.passages ?? [] };
    case "token":
      // Appended to `draft`, never to `answer`.
      return { ...state, draft: state.draft + (data.draft ?? "") };
    case "answer":
      // The validated result replaces the draft outright. Keeping both
      // would let a stale draft be rendered beside the answer it was
      // superseded by.
      return { ...state, answer: data.answer, draft: "" };
    case "error":
      return {
        ...state,
        error: new ApiError({
          code: String(data.code ?? "stream_error"),
          message: String(data.message ?? "The answer could not be produced."),
          details: {},
          status: 0,
          requestId: "-",
        }),
      };
    case "done":
      return { ...state, isStreaming: false, stage: null };
    default:
      return state;
  }
}
