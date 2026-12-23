/**
 * The Ask screen, end to end within the browser half.
 *
 * Three behaviours are load-bearing for this project's claim and are
 * tested here rather than by eye:
 *
 *   1. An answer is never shown without the passages it was given.
 *   2. An abstention is a RESULT, with its reason, not an error state.
 *   3. A monetary figure absent from the evidence is surfaced loudly.
 *
 * The service module is mocked rather than the HTTP layer: the contract
 * being tested is "what the screen does with an API response", and
 * putting a real client in the way would test axios instead.
 *
 * API service mock করা হয়েছে — এখানে পরীক্ষা হচ্ছে API-র উত্তর পেয়ে স্ক্রিন
 * কী করে, axios ঠিক আছে কিনা তা নয়।
 */
import { describe, expect, it, vi, beforeEach } from "vitest";
import userEvent from "@testing-library/user-event";

import { renderWithProviders, screen, waitFor } from "@/test/render";

/**
 * The submit button carries an icon, so its accessible name is the icon's
 * label followed by the text ("search Ask"). Matching the submit TYPE is
 * stable against adding or changing that icon.
 */
const askButton = () => document.querySelector('button[type="submit"]');

const mutate = vi.fn();
const askState = {
  mutate,
  data: undefined,
  isPending: false,
  isError: false,
  error: null,
};

/**
 * The streaming path is the screen's default, so these tests drive it.
 * The stub mirrors the mutation stub's fields, which keeps every
 * rendering assertion below written once: both paths deliver the SAME
 * validated answer payload, and that equivalence is the contract — if it
 * ever stopped holding, a reader would see a different answer depending
 * on a progress toggle.
 *
 * দুই পথেই একই যাচাই করা উত্তর আসে — এই সমতাই শর্ত, তাই rendering-এর
 * assertion একবারই লেখা হয়েছে।
 */
const streamAsk = vi.fn();
const streamState = {
  ask: streamAsk,
  cancel: vi.fn(),
  stage: null,
  draft: "",
  passages: [],
  answer: undefined,
  error: null,
  isStreaming: false,
};

vi.mock("@/features/ask/services/ask-services", () => ({
  useAskQuestion: () => askState,
  useAskStream: () => streamState,
}));

vi.mock("@/features/dashboard/services/dashboard-services", () => ({
  useCorpusStats: () => ({
    data: { active_chunks: 388, all_documents_synthetic: true },
  }),
}));

const { default: AskPage } = await import("./AskPage");

/** A passage shaped as `/ask` returns one. */
function passage(id, citation) {
  return {
    chunk: {
      chunk_id: id,
      citation,
      text: "The cash transaction reporting threshold is BDT 15,00,000.",
    },
    found_by: "both",
    dense_score: 0.81,
    dense_rank: 1,
    sparse_score: 4.5,
    sparse_rank: 2,
    rrf_score: 0.0328,
    rerank_score: 0.87,
    rank_movement: 0,
  };
}

/** The validated answer payload, as both paths deliver it. */
function answered(overrides = {}) {
  return {
    answer: "The threshold is BDT 15,00,000.",
    abstained: false,
    abstain_reason: null,
    abstain_detail: null,
    citations: [
      { chunk_id: "f39ddc85c970:s0002", citation: "Amendment 2024 — §1.1" },
    ],
    retrieved: [
      passage("f39ddc85c970:s0002", "Amendment 2024 — §1.1"),
      passage("955215d19550:s0001", "Circular 24 of 2018 — §1.1"),
    ],
    unsupported_amounts: [],
    generator: "qwen3:8b",
    cached: false,
    retrieval_ms: 178,
    generation_ms: 8200,
    total_ms: 8378,
    config_fingerprint: "a1b2c3d4e5f60718",
    ...overrides,
  };
}

beforeEach(() => {
  mutate.mockClear();
  streamAsk.mockClear();
  askState.data = undefined;
  askState.isPending = false;
  askState.isError = false;
  askState.error = null;
  streamState.answer = undefined;
  streamState.error = null;
  streamState.isStreaming = false;
  streamState.draft = "";
  streamState.stage = null;
  streamState.passages = [];
});

describe("AskPage", () => {
  it("submits the trimmed question and the cache preference", async () => {
    renderWithProviders(<AskPage />);
    await userEvent.type(
      screen.getByLabelText(/question/i),
      "  What is the threshold?  "
    );
    await userEvent.click(askButton());

    await waitFor(() => expect(streamAsk).toHaveBeenCalledTimes(1));
    expect(streamAsk).toHaveBeenCalledWith({
      question: "What is the threshold?",
      useCache: true,
    });
  });

  it("refuses to submit a question shorter than the server would accept", async () => {
    renderWithProviders(<AskPage />);
    await userEvent.type(screen.getByLabelText(/question/i), "hi");
    await userEvent.click(askButton());

    // Client-side validation mirrors the server's bound, so the user is
    // not made to wait for a round trip to learn the same thing.
    expect(
      await screen.findByText(/3 to 1000 characters/i)
    ).toBeInTheDocument();
    expect(streamAsk).not.toHaveBeenCalled();
  });

  it("shows the answer together with every passage it was given", () => {
    streamState.answer = answered();
    renderWithProviders(<AskPage />);

    expect(
      screen.getByText("The threshold is BDT 15,00,000.")
    ).toBeInTheDocument();
    // Both supplied passages appear, not only the cited one: "what the
    // model used" and "what it was given" are different questions.
    expect(screen.getByText("Amendment 2024 — §1.1")).toBeInTheDocument();
    expect(screen.getByText("Circular 24 of 2018 — §1.1")).toBeInTheDocument();
    expect(screen.getByText(/Citations \(1\)/)).toBeInTheDocument();
    expect(
      screen.getByText(/Context given to the model \(2\)/)
    ).toBeInTheDocument();
  });

  it("presents an abstention as a result with its reason", () => {
    streamState.answer = answered({
      abstained: true,
      abstain_reason: "no_relevant_passage",
      abstain_detail: "Nothing cleared the relevance floor.",
      answer: "I could not find this in the documents provided.",
      citations: [],
    });
    renderWithProviders(<AskPage />);

    expect(
      screen.getByText(/Abstention reason: no_relevant_passage/)
    ).toBeInTheDocument();
    expect(
      screen.getByText("Nothing cleared the relevance floor.")
    ).toBeInTheDocument();
    // It must not be rendered through the error path.
    expect(
      screen.queryByText("The question could not be answered")
    ).not.toBeInTheDocument();
  });

  it("flags a monetary figure that appears in no retrieved passage", () => {
    streamState.answer = answered({ unsupported_amounts: ["2500000.00"] });
    renderWithProviders(<AskPage />);

    expect(
      screen.getByText("Hallucinated figure detected")
    ).toBeInTheDocument();
    expect(
      screen.getByText(/appear in the answer but in none of the/i)
    ).toBeInTheDocument();
  });

  it("renders a request failure as an error, distinct from an abstention", () => {
    streamState.error = new Error("boom");
    renderWithProviders(<AskPage />);

    expect(
      screen.getByText("The question could not be answered")
    ).toBeInTheDocument();
    expect(screen.queryByText(/Abstention reason/)).not.toBeInTheDocument();
  });

  it("disables asking while a question is in flight", () => {
    streamState.isStreaming = true;
    renderWithProviders(<AskPage />);
    expect(askButton()).toBeDisabled();
  });
});
