/**
 * RoleGuard is the only thing standing between a viewer and a control
 * that would fail server-side. The server check is authoritative — this
 * is about not offering an action that cannot succeed — so the guard
 * must be strict about the role ORDER, not merely about equality.
 */
import { describe, expect, it, vi } from "vitest";

import { renderWithProviders, screen } from "@/test/render";

const mockUser = vi.fn();
vi.mock("@/app/providers/AuthProvider", () => ({
  useAuth: () => ({ user: mockUser() }),
}));

const { default: RoleGuard } = await import("./RoleGuard");

const Secret = () => <div>run evaluation</div>;

describe("RoleGuard", () => {
  it("permits a role above the minimum, not only an exact match", () => {
    mockUser.mockReturnValue({ role: "admin" });
    renderWithProviders(
      <RoleGuard minimumRole="analyst">
        <Secret />
      </RoleGuard>
    );
    expect(screen.getByText("run evaluation")).toBeInTheDocument();
  });

  it("permits the exact minimum role", () => {
    mockUser.mockReturnValue({ role: "analyst" });
    renderWithProviders(
      <RoleGuard minimumRole="analyst">
        <Secret />
      </RoleGuard>
    );
    expect(screen.getByText("run evaluation")).toBeInTheDocument();
  });

  it("denies a role below the minimum", () => {
    mockUser.mockReturnValue({ role: "viewer" });
    renderWithProviders(
      <RoleGuard minimumRole="analyst">
        <Secret />
      </RoleGuard>
    );
    expect(screen.queryByText("run evaluation")).not.toBeInTheDocument();
  });

  it("denies when there is no user at all", () => {
    mockUser.mockReturnValue(null);
    renderWithProviders(
      <RoleGuard minimumRole="viewer">
        <Secret />
      </RoleGuard>
    );
    expect(screen.queryByText("run evaluation")).not.toBeInTheDocument();
  });

  it("renders nothing by default, so a denied control leaves no gap", () => {
    mockUser.mockReturnValue({ role: "viewer" });
    const { container } = renderWithProviders(
      <RoleGuard minimumRole="admin">
        <Secret />
      </RoleGuard>
    );
    expect(container.textContent).toBe("");
  });

  it("explains the denial when asked to, naming both roles", () => {
    mockUser.mockReturnValue({ role: "viewer" });
    renderWithProviders(
      <RoleGuard minimumRole="reviewer" showMessage>
        <Secret />
      </RoleGuard>
    );
    // Naming the role the user has, and the one needed, is what makes the
    // message actionable instead of merely discouraging.
    expect(screen.getByText(/reviewer/)).toBeInTheDocument();
    expect(screen.getByText(/viewer/)).toBeInTheDocument();
  });

  it("prefers an explicit fallback over both other branches", () => {
    mockUser.mockReturnValue({ role: "viewer" });
    renderWithProviders(
      <RoleGuard
        minimumRole="admin"
        showMessage
        fallback={<div>ask an administrator</div>}
      >
        <Secret />
      </RoleGuard>
    );
    expect(screen.getByText("ask an administrator")).toBeInTheDocument();
  });
});
