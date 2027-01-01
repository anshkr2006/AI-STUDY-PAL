import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EntrySelectionModal } from "../components/landing/EntrySelectionModal";
import { GuestModeBanner } from "../components/dashboard/GuestModeBanner";
describe("Phase 8J — EntrySelectionModal & GuestModeBanner", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  it("renders approved entry selection popup cards, triggers guest/account callbacks, and closes on Escape", async () => {
    const onClose = vi.fn();
    const onSelectGuest = vi.fn().mockResolvedValue({});
    const onSelectAccount = vi.fn();

    render(
      <EntrySelectionModal
        isOpen
        onClose={onClose}
        onSelectGuest={onSelectGuest}
        onSelectAccount={onSelectAccount}
      />
    );

    await waitFor(() => expect(screen.getByRole("dialog")).toBeVisible());
    expect(screen.getByText("How would you like to start?")).toBeInTheDocument();
    expect(screen.getByText("Guest demo")).toBeInTheDocument();
    expect(screen.getByText("My account")).toBeInTheDocument();
    expect(screen.getByText(/Guest progress expires after 60 minutes/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Guest demo/i }));
    await waitFor(() => expect(onSelectGuest).toHaveBeenCalledTimes(1));

    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it("renders GuestModeBanner sample and personal workspace states, switches modes, and warns before discarding", async () => {
    const onCreateAccount = vi.fn().mockResolvedValue(undefined);
    const onExitDemo = vi.fn().mockResolvedValue(undefined);
    const onSwitchWorkspace = vi.fn();

    const guestStatus = {
      is_guest: true,
      expires_at: new Date(Date.now() + 3000_000).toISOString(),
      remaining_seconds: 3000,
      limits: {
        quiz_attempts_max: 3,
        mock_exam_attempts_max: 1,
        viva_sessions_max: 1,
        extra_uploads_max: 3,
        gemini_requests_max: 3,
      },
      usage: {
        quiz_attempts_used: 1,
        mock_exam_attempts_used: 0,
        viva_sessions_used: 1,
        extra_uploads_used: 0,
        gemini_requests_used: 2,
      },
    };

    const { rerender } = render(
      <MemoryRouter>
        <GuestModeBanner
          guestStatus={guestStatus}
          workspaceMode="sample"
          onSwitchWorkspace={onSwitchWorkspace}
          onCreateAccount={onCreateAccount}
          onLogIn={vi.fn()}
          onExitDemo={onExitDemo}
        />
      </MemoryRouter>
    );

    const banner = screen.getByTestId("guest-mode-banner");
    expect(banner).toBeVisible();
    expect(banner).toHaveAttribute("data-workspace-mode", "sample");
    expect(screen.getByText("Guest Mode")).toBeVisible();
    expect(screen.getByRole("timer")).toBeVisible();
    expect(screen.getByText(/preloaded sample data/i)).toBeVisible();
    const sample = screen.getByRole("button", { name: "Sample Workspace", pressed: true });
    fireEvent.click(sample);
    expect(onSwitchWorkspace).not.toHaveBeenCalled();
    expect(screen.getByText("1/3")).toBeVisible();
    expect(screen.getByText("2/3")).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Try Your Own Materials", pressed: false }));
    expect(onSwitchWorkspace).toHaveBeenCalledWith("personal");

    rerender(
      <MemoryRouter>
        <GuestModeBanner
          guestStatus={guestStatus}
          workspaceMode="personal"
          onSwitchWorkspace={onSwitchWorkspace}
          onCreateAccount={onCreateAccount}
          onLogIn={vi.fn()}
          onExitDemo={onExitDemo}
        />
      </MemoryRouter>
    );

    expect(banner).toHaveAttribute("data-workspace-mode", "personal");
    expect(screen.getByRole("button", { name: "Try Your Own Materials", pressed: true })).toBeVisible();
    expect(
      screen.getByText(
        "Your uploads and progress are temporary. Save important work before your guest session ends."
      )
    ).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Sample Workspace", pressed: false }));
    expect(onSwitchWorkspace).toHaveBeenCalledWith("sample");

    fireEvent.click(screen.getByRole("button", { name: /Create Free Account/i }));
    expect(screen.getByText(/not transferred/i)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /Discard & Sign Up/i }));
    await waitFor(() => expect(onCreateAccount).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByRole("button", { name: /Exit Demo/i }));
    fireEvent.click(screen.getByRole("button", { name: /Discard & Exit Demo/i }));
    await waitFor(() => expect(onExitDemo).toHaveBeenCalledTimes(1));
  });
});
