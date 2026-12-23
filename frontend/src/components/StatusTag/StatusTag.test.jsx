/**
 * The property worth asserting: a tone maps to its own measured pair, and
 * an unknown tone degrades to neutral rather than to antd's preset — the
 * preset is the 3.37:1 contrast this component exists to avoid.
 *
 * একটা tone নিজের মাপা রঙের জোড়াতেই যায়, আর অজানা tone neutral হয়ে যায়।
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StatusTag } from "@/components/StatusTag/StatusTag";

/** @param {string} label */
function tagFor(label) {
  return screen.getByText(label).closest(".ant-tag");
}

describe("StatusTag", () => {
  it("uses the success pair", () => {
    render(<StatusTag tone="success">answerable</StatusTag>);
    expect(tagFor("answerable")).toHaveStyle({
      backgroundColor: "var(--tag-success-bg)",
      color: "var(--tag-success-fg)",
    });
  });

  it("uses the danger pair", () => {
    render(<StatusTag tone="danger">never found</StatusTag>);
    expect(tagFor("never found")).toHaveStyle({
      color: "var(--tag-danger-fg)",
    });
  });

  it("falls back to neutral for an unknown tone, never to a preset", () => {
    render(<StatusTag tone="mystery">unknown</StatusTag>);
    const tag = tagFor("unknown");
    expect(tag).toHaveStyle({ color: "var(--tag-neutral-fg)" });
    expect(tag?.className).not.toMatch(/ant-tag-(green|red|orange)/);
  });

  it("renders without a theme provider", () => {
    render(<StatusTag tone="warning">abstention test</StatusTag>);
    expect(screen.getByText("abstention test")).toBeInTheDocument();
  });
});
