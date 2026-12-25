import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { MotionConfig } from "framer-motion";
import { ThemeProvider } from "../context/ThemeContext";
import { OtpCodeInput } from "../components/auth/OtpCodeInput";
import { ResendCountdownButton } from "../components/auth/ResendCountdownButton";
import { ForgotPasswordPage } from "../pages/ForgotPasswordPage";
import { ResetPasswordPage } from "../pages/ResetPasswordPage";
import { VerifyEmailPage } from "../pages/VerifyEmailPage";

const mockAuth = {
  user: null,
  isLoading: false,
  login: vi.fn(),
  register: vi.fn(),
  verifyEmail: vi.fn(),
  resendOtp: vi.fn(),
  forgotPassword: vi.fn(),
  validateResetToken: vi.fn(),
  resetPassword: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

function renderWithProviders(ui, initialEntries = ["/"]) {
  return render(
    <ThemeProvider>
      <MotionConfig reducedMotion="user">
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </MotionConfig>
    </ThemeProvider>
  );
}

describe("Phase 8H Frontend Auth Components", () => {
  it("OtpCodeInput accepts 6 numeric digits via paste and strips non-digits", () => {
    const onChange = vi.fn();
    render(<OtpCodeInput value="" onChange={onChange} />);
    const input = screen.getByLabelText(/6-digit verification code/i);
    expect(input).toHaveAttribute("autocomplete", "one-time-code");
    expect(input).toHaveAttribute("inputmode", "numeric");

    fireEvent.change(input, { target: { value: "12a34b56" } });
    expect(onChange).toHaveBeenCalledWith("123456");
  });

  it("ResendCountdownButton displays countdown and triggers resend when ready", async () => {
    const onResend = vi.fn().mockResolvedValue(60);
    render(<ResendCountdownButton initialSeconds={0} onResend={onResend} />);
    const btn = screen.getByTestId("resend-otp-button");
    expect(btn).not.toBeDisabled();
    fireEvent.click(btn);
    await waitFor(() => expect(onResend).toHaveBeenCalledTimes(1));
  });

  it("ForgotPasswordPage submits email and renders generic confirmation", async () => {
    mockAuth.forgotPassword.mockResolvedValue({
      message:
        "If an account exists for this email address, you will receive a password reset link shortly.",
    });

    renderWithProviders(<ForgotPasswordPage />);
    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: "student@example.edu" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send reset link/i }));

    const confirmation = await screen.findByTestId("forgot-password-confirmation");
    expect(confirmation).toHaveTextContent(
      /If an account exists for this email address/i
    );
  });

  it("VerifyEmailPage displays masked email and submits 6-digit OTP", async () => {
    mockAuth.verifyEmail.mockResolvedValue({ message: "Verified" });

    renderWithProviders(<VerifyEmailPage />, [
      {
        pathname: "/verify-email",
        state: {
          email: "student@example.edu",
          maskedEmail: "s*****t@example.edu",
          cooldownSeconds: 60,
        },
      },
    ]);

    expect(screen.getByText(/s\*\*\*\*\*t@example\.edu/i)).toBeInTheDocument();
    const otpInput = screen.getByLabelText(/6-digit verification code/i);
    fireEvent.change(otpInput, { target: { value: "654321" } });
    fireEvent.click(screen.getByRole("button", { name: /verify & activate/i }));

    await waitFor(() =>
      expect(mockAuth.verifyEmail).toHaveBeenCalledWith({
        email: "student@example.edu",
        otp: "654321",
      })
    );
  });

  it("ResetPasswordPage reads token from hash, scrubs URL, validates without consuming, and closes eyes on password focus", async () => {
    window.history.replaceState(null, "", "/reset-password#token=abc12345678901234567890");
    mockAuth.validateResetToken.mockResolvedValue({ valid: true });

    renderWithProviders(<ResetPasswordPage />);

    expect(window.location.hash).toBe("");
    await waitFor(() =>
      expect(mockAuth.validateResetToken).toHaveBeenCalledWith({
        token: "abc12345678901234567890",
      })
    );

    const newPw = await screen.findByLabelText(/^new password/i);
    fireEvent.focus(newPw);
    expect(screen.getByTestId("eye-follow")).toHaveAttribute(
      "data-eyes-closed",
      "true"
    );
    fireEvent.blur(newPw);

    const confirmPw = screen.getByLabelText(/^confirm new password/i);
    fireEvent.focus(confirmPw);
    expect(screen.getByTestId("eye-follow")).toHaveAttribute(
      "data-eyes-closed",
      "true"
    );
  });
});
