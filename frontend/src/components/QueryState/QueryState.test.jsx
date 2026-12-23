/**
 * QueryState is the component every data view delegates its loading,
 * error and empty handling to. If it is wrong, every screen is wrong in
 * the same way — which is exactly why it is worth testing directly.
 */
import { describe, expect, it, vi } from "vitest";
import userEvent from "@testing-library/user-event";

import { renderWithProviders, screen } from "@/test/render";

import QueryState from "./QueryState";

const child = vi.fn((data) => <div>loaded: {String(data)}</div>);

describe("QueryState", () => {
  it("renders a skeleton while pending and never calls children", () => {
    const children = vi.fn();
    const { container } = renderWithProviders(
      <QueryState isPending isError={false}>
        {children}
      </QueryState>
    );
    // The success branch must not run with undefined data.
    expect(children).not.toHaveBeenCalled();
    expect(container.querySelector(".ant-skeleton")).toBeInTheDocument();
  });

  it("shows the error message and the correlation id", () => {
    const error = { message: "Upstream timed out", requestId: "req-42" };
    renderWithProviders(
      <QueryState isPending={false} isError error={error}>
        {child}
      </QueryState>
    );
    expect(screen.getByText("Upstream timed out")).toBeInTheDocument();
    // The id is the only handle a user has for reporting a failure.
    expect(screen.getByText(/req-42/)).toBeInTheDocument();
  });

  it("offers a retry that calls back exactly once", async () => {
    const onRetry = vi.fn();
    renderWithProviders(
      <QueryState isPending={false} isError error={{}} onRetry={onRetry}>
        {child}
      </QueryState>
    );
    await userEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("renders the empty state rather than an unexplained blank panel", () => {
    renderWithProviders(
      <QueryState
        isPending={false}
        isError={false}
        data={[]}
        isEmpty
        emptyText="No runs yet."
      >
        {child}
      </QueryState>
    );
    expect(screen.getByText("No runs yet.")).toBeInTheDocument();
  });

  it("passes the loaded data to children on success", () => {
    renderWithProviders(
      <QueryState isPending={false} isError={false} data="ok">
        {(data) => <div>loaded: {data}</div>}
      </QueryState>
    );
    expect(screen.getByText("loaded: ok")).toBeInTheDocument();
  });
});
