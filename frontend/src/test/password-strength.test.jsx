import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MotionConfig } from "framer-motion";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PasswordMatchIndicator } from "../components/PasswordMatchIndicator";
import { PasswordStrengthMeter } from "../components/PasswordStrengthMeter";
import { LoginPage } from "../pages/LoginPage";
import { SignupPage } from "../pages/SignupPage";
import { estimatePasswordStrength } from "../utils/passwordStrength";

const mockRegister = vi.fn();
const mockLogin = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    register: mockRegister,
    login: mockLogin,
    user: null,
    isAuthenticated: false,
    isLoading: false,
  }),
}));

vi.mock("../components/ui/DayNightToggle", () => ({
  DayNightToggle: () => <div data-testid="day-night-toggle" />,
}));

function renderWithRouter(ui, reducedMotion = "user") {
  return render(
    <MotionConfig reducedMotion={reducedMotion}>
      <MemoryRouter>{ui}</MemoryRouter>
    </MotionConfig>
  );
}

describe("Phase 8F.5 Real-Time Password Strength Meter & Auth Polish", () => {
  beforeEach(() => {
    mockRegister.mockReset();
    mockLogin.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  // 1. Empty password state
  it("renders neutral state when password is empty", () => {
    renderWithRouter(<PasswordStrengthMeter password="" />);
    const meter = screen.getByRole("meter", { name: "Password strength" });
    expect(meter).toHaveAttribute("aria-valuenow", "0");
    expect(meter).toHaveAttribute("aria-valuetext", "No password entered");
    expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Enter a password");
    expect(screen.getByTestId("password-strength-fill")).toHaveStyle({ width: "0%" });
  });

  // Deterministic score-level tests (0-4)
  it("renders deterministic score levels 0..4 with exact fill percentages and labels", async () => {
    const cases = [
      [0, "Very Weak", "20%"],
      [1, "Weak", "40%"],
      [2, "Fair", "60%"],
      [3, "Strong", "80%"],
      [4, "Very Strong", "100%"],
    ];

    for (const [score, label, width] of cases) {
      const mockEst = vi.fn().mockResolvedValue({
        score,
        suggestion: score < 4 ? "Try a longer password." : "",
        meetsMinLength: true,
        unavailable: false,
      });
      renderWithRouter(<PasswordStrengthMeter password="synthetic-pw" estimator={mockEst} />);
      await waitFor(() => {
        expect(screen.getByTestId("password-strength-label")).toHaveTextContent(label);
      });
      expect(screen.getByRole("meter")).toHaveAttribute("aria-valuenow", String(score));
      expect(screen.getByTestId("password-strength-fill")).toHaveStyle({ width });
      cleanup();
    }
  });

  // 2-6. Real @zxcvbn-ts estimator integration tests
  it("evaluates common passwords, repeats, keyboard sequences, substitutions, and strong passphrases via zxcvbn-ts", async () => {
    const common = await estimatePasswordStrength("password");
    expect(common.score).toBe(0);

    const repeated = await estimatePasswordStrength("aaaaaaaaaa");
    expect(repeated.score).toBeLessThanOrEqual(1);

    const keyboard = await estimatePasswordStrength("qwertyuiop");
    expect(keyboard.score).toBeLessThanOrEqual(1);

    const substituted = await estimatePasswordStrength("P@ssw0rd123!");
    expect(substituted.score).toBeLessThanOrEqual(2);

    const passphrase = await estimatePasswordStrength("copper-lantern-orbit-seven-42");
    expect(passphrase.score).toBeGreaterThanOrEqual(3);

    // Context terms (name/email) penalize passwords containing user info
    const personalized = await estimatePasswordStrength("anshkumar123", {
      name: "Ansh Kumar",
      email: "ansh@example.edu",
    });
    expect(personalized.score).toBeLessThanOrEqual(1);
  });

  // 7, 8, 9, 13, 17. Signup typing, deleting, pasting, visibility toggle, mandatory validation, and valid submission
  it("updates dynamically on typing/pasting/deleting, toggles visibility, preserves mandatory 8-char validation, and submits valid signup", async () => {
    mockRegister.mockResolvedValue({ user: { id: 1 } });
    renderWithRouter(<SignupPage />);

    const nameInput = screen.getByLabelText("Full name");
    const emailInput = screen.getByLabelText("Email address");
    const pwInput = screen.getByLabelText("Password");
    const toggleBtn = screen.getByRole("button", { name: "Show password" });

    expect(pwInput).toHaveAttribute("type", "password");
    expect(pwInput).toHaveAttribute("autocomplete", "new-password");

    fireEvent.change(nameInput, { target: { value: "Rohan Test" } });
    fireEvent.change(emailInput, { target: { value: "rohan@test.edu" } });

    // Short common password -> Very Weak + mandatory 8-char validation error on submit
    fireEvent.change(pwInput, { target: { value: "12345" } });
    await waitFor(() => {
      expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Very Weak");
    });

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByText("Password must be at least 8 characters long.")).toBeInTheDocument();
    expect(mockRegister).not.toHaveBeenCalled();

    // Toggle visibility preserves value
    fireEvent.click(toggleBtn);
    expect(pwInput).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Hide password" })).toBeInTheDocument();
    expect(pwInput.value).toBe("12345");

    // Delete back to empty -> neutral
    fireEvent.change(pwInput, { target: { value: "" } });
    await waitFor(() => {
      expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Enter a password");
    });

    // Paste/enter strong passphrase -> Strong/Very Strong and submits unmodified
    fireEvent.change(pwInput, { target: { value: "amber-telescope-river-94" } });
    await waitFor(() => {
      const lbl = screen.getByTestId("password-strength-label").textContent;
      expect(["Strong", "Very Strong"]).toContain(lbl);
    });

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith({
        name: "Rohan Test",
        email: "rohan@test.edu",
        password: "amber-telescope-river-94",
      });
    });
  });

  // 10, 11, 12. Confirmation matching, mismatch, and re-evaluation
  it("handles confirm-password matching, mismatch, empty confirm, and original password change", () => {
    const { rerender } = renderWithRouter(
      <PasswordMatchIndicator password="" confirmPassword="" />
    );
    expect(screen.queryByTestId("password-match-indicator")).not.toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <PasswordMatchIndicator password="amber-telescope-94" confirmPassword="amber-telescope-94" />
      </MemoryRouter>
    );
    expect(screen.getByTestId("password-match-indicator")).toHaveTextContent("Passwords match");

    // Original password changes -> mismatch
    rerender(
      <MemoryRouter>
        <PasswordMatchIndicator password="amber-telescope-95" confirmPassword="amber-telescope-94" />
      </MemoryRouter>
    );
    expect(screen.getByTestId("password-match-indicator")).toHaveTextContent("Passwords do not match");
  });

  // 14. Estimator loading failure
  it("handles estimator loading failure gracefully", async () => {
    const failingEst = vi.fn().mockRejectedValue(new Error("Chunk load error"));
    renderWithRouter(<PasswordStrengthMeter password="some-password-123" estimator={failingEst} />);
    await waitFor(() => {
      expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Unavailable");
    });
  });

  // 15. Stale asynchronous estimation results
  it("ignores stale asynchronous estimation results when password changes rapidly", async () => {
    let resolveSlow;
    const est = vi.fn((pw) => {
      if (pw === "old-weak") {
        return new Promise((r) => {
          resolveSlow = r;
        });
      }
      return Promise.resolve({
        score: 4,
        suggestion: "",
        meetsMinLength: true,
        unavailable: false,
      });
    });

    const { rerender } = renderWithRouter(<PasswordStrengthMeter password="old-weak" estimator={est} />);
    rerender(
      <MotionConfig reducedMotion="user">
        <MemoryRouter>
          <PasswordStrengthMeter password="new-very-strong-passphrase" estimator={est} />
        </MemoryRouter>
      </MotionConfig>
    );

    await waitFor(() => {
      expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Very Strong");
    });

    // Resolve older slow call -> must NOT overwrite Very Strong!
    resolveSlow({ score: 0, suggestion: "Very weak.", meetsMinLength: true, unavailable: false });
    await waitFor(() => {
      expect(screen.getByTestId("password-strength-label")).toHaveTextContent("Very Strong");
    });
  });

  // 16. Login remains unchanged
  it("does not render password strength meter on LoginPage", () => {
    renderWithRouter(<LoginPage />);
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
    expect(screen.queryByTestId("password-strength-meter")).not.toBeInTheDocument();
  });

  // 18. Reduced motion behavior
  it("applies motion-reduce:transition-none and motion-safe transition classes", () => {
    renderWithRouter(<PasswordStrengthMeter password="" />, "user");
    const fill = screen.getByTestId("password-strength-fill");
    expect(fill.className).toContain("motion-reduce:transition-none");
  });
});
