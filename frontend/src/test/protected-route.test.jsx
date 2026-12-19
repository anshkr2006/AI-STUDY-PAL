import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { useAuth } from "../context/AuthContext";

vi.mock("../context/AuthContext", () => ({ useAuth: vi.fn() }));

function renderRoute(auth) {
  vi.mocked(useAuth).mockReturnValue(auth);
  render(<MemoryRouter initialEntries={["/private"]}>
    <Routes>
      <Route path="/private" element={<ProtectedRoute><p>Private study materials</p></ProtectedRoute>} />
      <Route path="/login" element={<p>Login required</p>} />
    </Routes>
  </MemoryRouter>);
}

describe("protected routes", () => {
  it("waits for the session before rendering protected content", () => {
    renderRoute({ user: null, isLoading: true });
    expect(screen.getByText("Verifying session...")).toBeVisible();
    expect(screen.queryByText("Private study materials")).not.toBeInTheDocument();
  });
  it("redirects signed-out users to login", () => {
    renderRoute({ user: null, isLoading: false });
    expect(screen.getByText("Login required")).toBeVisible();
    expect(screen.queryByText("Private study materials")).not.toBeInTheDocument();
  });
  it("renders content for the authenticated session", () => {
    renderRoute({ user: { id: 1 }, isLoading: false });
    expect(screen.getByText("Private study materials")).toBeVisible();
  });
});
