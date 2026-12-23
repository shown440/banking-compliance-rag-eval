/**
 * The feedback control: what it sends, and what it refuses to lose.
 *
 * The payload is the whole point. A verdict without the passages the
 * answer was given, or without the configuration fingerprint, cannot be
 * turned into a golden label later — a reviewer would have no evidence to
 * label and no way to tell a live defect from a complaint about settings
 * nobody runs. These tests assert the payload field by field for that
 * reason, not for coverage.
 *
 * payload-টাই আসল: passage আর fingerprint ছাড়া verdict পরে golden label
 * বানানো যায় না — reviewer-এর হাতে প্রমাণও থাকে না, পুরোনো configuration
 * চেনার উপায়ও থাকে না।
 */
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders, screen } from "@/test/render";

const mutate = vi.fn();
const state = {
  mutate,
  isPending: false,
  isSuccess: false,
  isError: false,
  error: null,
};

vi.mock("@/features/feedback/services/feedback-services", () => ({
  useSubmitFeedback: () => state,
}));

const { default: AnswerFeedback } = await import("./AnswerFeedback");

const ANSWER = {
  answer: "The threshold is BDT 15,00,000.",
  abstained: false,
  config_fingerprint: "a1b2c3d4e5f60718",
  retrieved: [
    { chunk: { chunk_id: "f39ddc85c970:s0002" } },
    { chunk: { chunk_id: "955215d19550:s0001" } },
  ],
};

function render(props = {}) {
  return renderWithProviders(
    <AnswerFeedback
      question="What is the cash transaction reporting threshold?"
      answer={ANSWER}
      citedChunkIds={["f39ddc85c970:s0002"]}
      {...props}
    />
  );
}

beforeEach(() => {
  mutate.mockClear();
  state.isPending = false;
  state.isSuccess = false;
  state.isError = false;
  state.error = null;
});

describe("AnswerFeedback", () => {
  it("offers three verdicts, not two", async () => {
    /**
     * "Wrong" and "incomplete" need different fixes — grounding versus
     * retrieval. One thumbs-down would discard the part that says where
     * to look.
     */
    render();
    expect(
      screen.getByRole("button", { name: /helpful/i })
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /wrong/i })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /incomplete/i })
    ).toBeInTheDocument();
  });

  it("sends the evidence the answer was given, not just the verdict", async () => {
    render();
    await userEvent.click(screen.getByRole("button", { name: /wrong/i }));

    expect(mutate).toHaveBeenCalledTimes(1);
    expect(mutate).toHaveBeenCalledWith({
      question: "What is the cash transaction reporting threshold?",
      verdict: "wrong",
      answerText: "The threshold is BDT 15,00,000.",
      comment: "",
      retrievedChunkIds: ["f39ddc85c970:s0002", "955215d19550:s0001"],
      citedChunkIds: ["f39ddc85c970:s0002"],
      abstained: false,
      configFingerprint: "a1b2c3d4e5f60718",
    });
  });

  it("sends the comment, trimmed", async () => {
    /** The one field that cannot be inferred from the answer itself. */
    render();
    await userEvent.type(
      screen.getByRole("textbox"),
      "  Quoted the superseded circular.  "
    );
    await userEvent.click(screen.getByRole("button", { name: /incomplete/i }));

    expect(mutate.mock.calls[0][0].comment).toBe(
      "Quoted the superseded circular."
    );
    expect(mutate.mock.calls[0][0].verdict).toBe("incomplete");
  });

  it("records a complaint about an abstention as such", async () => {
    /**
     * Over-abstention is measured separately from a wrong answer, so the
     * two must be distinguishable in the queue.
     */
    render({ answer: { ...ANSWER, abstained: true }, citedChunkIds: [] });
    await userEvent.click(screen.getByRole("button", { name: /incomplete/i }));

    expect(mutate.mock.calls[0][0].abstained).toBe(true);
    expect(mutate.mock.calls[0][0].citedChunkIds).toEqual([]);
  });

  it("says the label is not added automatically", async () => {
    /**
     * The review gate is the honest part of the loop, and hiding it would
     * promise the reader an immediate fix that is not coming.
     */
    state.isSuccess = true;
    render();
    expect(screen.getByText(/Recorded for review/i)).toBeInTheDocument();
    expect(screen.getByText(/not added automatically/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /wrong/i })).toBeNull();
  });

  it("surfaces a failure instead of pretending the verdict was stored", async () => {
    state.isError = true;
    state.error = { message: "Rate limit exceeded." };
    render();
    expect(
      screen.getByText(/Feedback could not be recorded/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Rate limit exceeded\./)).toBeInTheDocument();
  });

  it("blocks a second click while the first is in flight", async () => {
    /** A retried thumbs-down becomes two complaints about one answer. */
    state.isPending = true;
    render();
    expect(screen.getByRole("button", { name: /wrong/i })).toBeDisabled();
  });
});
