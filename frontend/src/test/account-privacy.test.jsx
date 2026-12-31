import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MotionConfig } from "framer-motion";
import { ThemeProvider } from "../context/ThemeContext";
import { DataPrivacyCard } from "../components/settings/DataPrivacyCard";
import { DangerZoneCard } from "../components/settings/DangerZoneCard";
import { PrivacyPolicyPage } from "../pages/PrivacyPolicyPage";
import { TermsOfUsePage } from "../pages/TermsOfUsePage";

const mockAuth = {
  user: {
    id: 1,
    name: "Ansh",
    email: "ansh@example.test",
    has_password: true,
    preferences: { external_ai_consent: false },
  },
  updatePreferences: vi.fn(),
  requestExportOtp: vi.fn(),
  exportAccountData: vi.fn(),
  getDeletionSummary: vi.fn(),
  requestDeleteOtp: vi.fn(),
  deleteAccount: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

function renderWithProviders(ui, initialEntry = "/") {
  return render(
    <ThemeProvider>
      <MotionConfig reducedMotion="user">
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/" element={ui} />
            <Route path="/login" element={<div data-testid="login-landed">Login Page</div>} />
            <Route path="/privacy" element={<PrivacyPolicyPage />} />
            <Route path="/terms" element={<TermsOfUsePage />} />
          </Routes>
        </MemoryRouter>
      </MotionConfig>
    </ThemeProvider>
  );
}

describe("Phase 8H.6 Data & Privacy, Danger Zone, and Legal Pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuth.user = {
      id: 1,
      name: "Ansh",
      email: "ansh@example.test",
      has_password: true,
      preferences: { external_ai_consent: false },
    };
  });

  it("toggles external AI consent and triggers password-verified data export", async () => {
    mockAuth.updatePreferences.mockResolvedValue({ user: mockAuth.user });
    mockAuth.exportAccountData.mockResolvedValue({
      blob: new Blob(["zip"], { type: "application/zip" }),
      filename: "ai-study-pal-export.zip",
    });

    const origCreateObjectURL = URL.createObjectURL;
    const origRevokeObjectURL = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => "blob:mock-url");
    URL.revokeObjectURL = vi.fn();

    renderWithProviders(<DataPrivacyCard />);

    const checkbox = screen.getByLabelText(/allow sending selected study excerpts/i);
    expect(checkbox).not.toBeChecked();

    await act(async () => {
      fireEvent.click(checkbox);
    });
    expect(mockAuth.updatePreferences).toHaveBeenCalledWith({ external_ai_consent: true });
    expect(screen.getByTestId("privacy-consent-notice")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("open-export-data-btn"));
    expect(screen.getByTestId("export-data-modal")).toBeInTheDocument();

    const downloadBtn = screen.getByTestId("confirm-export-data-btn");
    expect(downloadBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/confirm your password/i), {
      target: { value: "StrongPass123!" },
    });
    expect(downloadBtn).toBeEnabled();

    await act(async () => {
      fireEvent.click(downloadBtn);
    });

    expect(mockAuth.exportAccountData).toHaveBeenCalledWith({
      password: "StrongPass123!",
      otp: "",
    });
    expect(screen.getByTestId("export-success-notice")).toBeInTheDocument();

    URL.createObjectURL = origCreateObjectURL;
    URL.revokeObjectURL = origRevokeObjectURL;
  });

  it("walks through Danger Zone summary, DELETE confirmation, and redirects to /login", async () => {
    mockAuth.getDeletionSummary.mockResolvedValue({
      counts: {
        subjects: 2,
        study_documents: 3,
        quiz_attempts: 4,
        mock_exam_attempts: 1,
        mistake_records: 5,
        revision_cards: 6,
        study_plans: 1,
        viva_sessions: 1,
        mentor_conversations: 2,
        active_sessions: 1,
      },
      has_password: true,
      google_connected: false,
    });
    mockAuth.deleteAccount.mockResolvedValue({
      message: "Your account and all associated data have been permanently deleted.",
    });

    renderWithProviders(<DangerZoneCard />);

    fireEvent.click(screen.getByTestId("open-delete-account-btn"));
    await waitFor(() => {
      expect(screen.getByTestId("deletion-summary-counts")).toHaveTextContent("Uploaded PDFs3");
    });

    fireEvent.click(screen.getByTestId("delete-step-continue-btn"));

    const confirmBtn = screen.getByTestId("confirm-delete-account-btn");
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/verify your password/i), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByLabelText(/i understand this permanently deletes/i));
    fireEvent.change(screen.getByTestId("delete-confirm-input"), {
      target: { value: "DELETE" },
    });
    expect(confirmBtn).toBeEnabled();

    await act(async () => {
      fireEvent.click(confirmBtn);
    });

    expect(mockAuth.deleteAccount).toHaveBeenCalledWith({
      acknowledge: true,
      confirmation: "DELETE",
      password: "StrongPass123!",
      otp: "",
    });
    await waitFor(() => {
      expect(screen.getByTestId("login-landed")).toBeInTheDocument();
    });
  });

  it("renders finalized public Privacy Policy and Terms of Use pages without placeholders", () => {
    renderWithProviders(<PrivacyPolicyPage />);
    expect(screen.getByRole("heading", { name: /privacy policy/i })).toBeInTheDocument();
    expect(screen.getByText(/last updated: december 31, 2026/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /aistudypal\.support@gmail\.com/i })).toHaveAttribute(
      "href",
      "mailto:aistudypal.support@gmail.com"
    );
    expect(screen.queryByText(/draft|owner review required|pending owner review/i)).not.toBeInTheDocument();

    renderWithProviders(<TermsOfUsePage />);
    expect(screen.getByRole("heading", { name: /terms of use/i })).toBeInTheDocument();
    expect(screen.getAllByText(/last updated: december 31, 2026/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByRole("link", { name: /aistudypal\.support@gmail\.com/i }).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/draft|owner review required|pending owner review/i)).not.toBeInTheDocument();
  });
});
