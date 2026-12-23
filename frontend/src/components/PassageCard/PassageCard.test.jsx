/**
 * PassageCard is where the project's auditability claim is actually
 * rendered: the citation, which retriever found the passage, each stage's
 * score, and how far reranking moved it. A passage shown without its
 * provenance is a passage a reviewer cannot check.
 */
import { describe, expect, it } from "vitest";

import { renderWithProviders, screen } from "@/test/render";

import PassageCard from "./PassageCard";

/** A `Retrieved` object shaped exactly as the API returns one. */
function makePassage(overrides = {}) {
  return {
    chunk: {
      chunk_id: "f39ddc85c970:s0002",
      citation: "Synthetic AML/CFT Amendment 2024 — §1.1",
      text: "The cash transaction reporting threshold is raised to BDT 15,00,000.",
    },
    found_by: "both",
    dense_score: 0.8123,
    dense_rank: 1,
    sparse_score: 4.56,
    sparse_rank: 4,
    rrf_score: 0.032_79,
    rerank_score: 0.8681,
    rank_movement: -3,
    ...overrides,
  };
}

describe("PassageCard", () => {
  it("renders the citation, the marker and the chunk id", () => {
    renderWithProviders(<PassageCard marker={2} passage={makePassage()} />);
    expect(screen.getByText("C2")).toBeInTheDocument();
    expect(
      screen.getByText("Synthetic AML/CFT Amendment 2024 — §1.1")
    ).toBeInTheDocument();
    // The chunk id is what a golden label contains, so it must be visible
    // and copyable, not hidden behind a tooltip.
    expect(screen.getByText("f39ddc85c970:s0002")).toBeInTheDocument();
  });

  it("shows every stage's score at its own precision", () => {
    renderWithProviders(<PassageCard marker={1} passage={makePassage()} />);
    expect(screen.getByText("dense 0.812")).toBeInTheDocument();
    expect(screen.getByText("lexical 4.56")).toBeInTheDocument();
    // RRF scores are small by construction — five places, or they read 0.000.
    expect(screen.getByText("rrf 0.03279")).toBeInTheDocument();
    expect(screen.getByText("rerank 0.868")).toBeInTheDocument();
  });

  it("marks a cited passage distinguishably from one merely supplied", () => {
    const { rerender } = renderWithProviders(
      <PassageCard marker={1} passage={makePassage()} isCited />
    );
    expect(screen.getByText("cited")).toBeInTheDocument();

    rerender(<PassageCard marker={1} passage={makePassage()} />);
    expect(screen.queryByText("cited")).not.toBeInTheDocument();
  });

  it("renders rerank movement, which is how the reranker justifies itself", () => {
    const { container } = renderWithProviders(
      <PassageCard marker={1} passage={makePassage()} />
    );
    // Promoted three places: shown, because a reranker that never moves
    // anything is pure latency. The glyph carries the direction.
    expect(container.textContent).toContain("▲ 3");
  });

  it("hides the movement indicator when reranking changed nothing", () => {
    const { container } = renderWithProviders(
      <PassageCard marker={1} passage={makePassage({ rank_movement: 0 })} />
    );
    expect(container.textContent).not.toContain("▲");
    expect(container.textContent).not.toContain("▼");
  });

  it("omits a score the pipeline did not produce rather than printing 0.000", () => {
    renderWithProviders(
      <PassageCard
        marker={1}
        passage={makePassage({
          sparse_score: null,
          sparse_rank: null,
          rrf_score: null,
          found_by: "dense",
        })}
      />
    );
    // A dense-only passage has no lexical score. Printing 0.00 would read
    // as "the lexical retriever scored it zero", which is a different and
    // wrong statement.
    expect(screen.queryByText(/^lexical/)).not.toBeInTheDocument();
    expect(screen.queryByText(/^rrf/)).not.toBeInTheDocument();
    expect(screen.getByText("dense 0.812")).toBeInTheDocument();
  });

  it("truncates by default and shows the whole passage when expanded", () => {
    const long = { chunk: { ...makePassage().chunk, text: "x".repeat(2000) } };
    const passage = { ...makePassage(), ...long };

    const body = (container) =>
      container.querySelector(".ant-typography.whitespace-pre-wrap")
        .textContent;

    const { container, rerender } = renderWithProviders(
      <PassageCard marker={1} passage={passage} />
    );
    expect(body(container).length).toBeLessThan(2000);

    rerender(<PassageCard marker={1} passage={passage} expanded />);
    expect(body(container)).toHaveLength(2000);
  });
});
