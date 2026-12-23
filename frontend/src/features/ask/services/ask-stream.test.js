/**
 * The event contract with the backend, asserted without a server.
 *
 * The property under test is the one that keeps a compliance tool
 * honest: a streamed DRAFT never reaches the field a component renders
 * as the answer. Everything else about streaming is cosmetic; this is
 * not.
 *
 * যে বৈশিষ্ট্যটা এখানে পরীক্ষা করা হচ্ছে: খসড়া লেখা কখনো সেই field-এ যায় না
 * যেটা component উত্তর হিসেবে দেখায়।
 */
import { describe, expect, it } from "vitest";

import { reduceStreamEvent } from "@/features/ask/services/ask-services";

const EMPTY = {
  stage: null,
  draft: "",
  passages: [],
  answer: null,
  error: null,
  isStreaming: true,
};

describe("reduceStreamEvent", () => {
  it("tracks the stage the server reports", () => {
    const next = reduceStreamEvent(EMPTY, "stage", { stage: "retrieving" });
    expect(next.stage).toBe("retrieving");
  });

  it("shows the passages before any answer exists", () => {
    /** The reason the endpoint is worth having with drafts switched off. */
    const next = reduceStreamEvent(EMPTY, "passages", {
      passages: [{ chunk: { chunk_id: "abc123:s0001" } }],
    });
    expect(next.passages).toHaveLength(1);
    expect(next.answer).toBeNull();
  });

  it("accumulates draft pieces into `draft`, never into `answer`", () => {
    let state = reduceStreamEvent(EMPTY, "token", { draft: "The thresh" });
    state = reduceStreamEvent(state, "token", { draft: "old is" });
    expect(state.draft).toBe("The threshold is");
    expect(state.answer).toBeNull();
  });

  it("replaces the draft outright when the validated answer arrives", () => {
    /**
     * Keeping both would let a superseded draft be rendered beside the
     * answer that corrected it — in a compliance screen, two different
     * figures on one page.
     */
    let state = reduceStreamEvent(EMPTY, "token", { draft: "BDT 5,00,000" });
    state = reduceStreamEvent(state, "answer", {
      answer: { answer: "BDT 15,00,000 [1]", citations: [] },
    });
    expect(state.draft).toBe("");
    expect(state.answer.answer).toBe("BDT 15,00,000 [1]");
  });

  it("turns an error event into an ApiError with the server's code", () => {
    /** The UI branches on a code, never on an English sentence. */
    const state = reduceStreamEvent(EMPTY, "error", {
      code: "llm_unavailable",
      message: "Cannot reach Ollama.",
    });
    expect(state.error.code).toBe("llm_unavailable");
    expect(state.error.message).toBe("Cannot reach Ollama.");
  });

  it("stops streaming on done, even after an error", () => {
    /** One place to clean up, whatever happened. */
    let state = reduceStreamEvent(EMPTY, "error", { code: "x", message: "y" });
    state = reduceStreamEvent(state, "done", {});
    expect(state.isStreaming).toBe(false);
    expect(state.stage).toBeNull();
    expect(state.error).not.toBeNull();
  });

  it("ignores an event it does not know", () => {
    /**
     * A newer server must not break an older page: an unknown event is
     * dropped rather than throwing inside the read loop, which would
     * abandon an answer that had already arrived.
     */
    const state = reduceStreamEvent(EMPTY, "future_event", { whatever: 1 });
    expect(state).toEqual(EMPTY);
  });
});

/**
 * The hook itself, not just its reducer.
 *
 * A reducer test cannot see the state the hook *starts* a run with, and
 * that is exactly where bug 21 lived: `{ ...initialStreamState }` spread
 * the function rather than calling it, so `passages` was `undefined` and
 * the progress card threw on its first render — with the request already
 * in flight, so the server logs looked perfect.
 *
 * reducer-এর test শুরুর state দেখতে পায় না — bug 21 ঠিক সেখানেই ছিল।
 */
describe("useAskStream", () => {
  it("starts a run from a complete, fresh state", async () => {
    const { renderHook, act, waitFor } = await import("@testing-library/react");
    const { useAskStream } = await import(
      "@/features/ask/services/ask-services"
    );

    const { result } = renderHook(() => useAskStream());

    expect(result.current.passages).toEqual([]);
    expect(result.current.draft).toBe("");

    act(() => {
      result.current.ask({ question: "What is the threshold?" });
    });

    await waitFor(() => expect(result.current.isStreaming).toBe(true));
    // Every field the component reads must exist while the request runs.
    expect(Array.isArray(result.current.passages)).toBe(true);
    expect(result.current.draft).toBe("");
    expect(result.current.answer).toBeNull();
    expect(result.current.stage).toBeNull();

    act(() => result.current.cancel());
  });
});
