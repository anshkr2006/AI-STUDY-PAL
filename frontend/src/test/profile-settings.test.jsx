import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { LazyMotion, MotionConfig, domAnimation } from "framer-motion";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Avatar } from "../components/auth/Avatar";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { GoogleAccountSettings } from "../components/settings/GoogleAccountSettings";
import { PersonalDetailsCard } from "../components/settings/PersonalDetailsCard";
import { SecuritySettingsCard } from "../components/settings/SecuritySettingsCard";

const mockAuth = {
  user: null,
  updateProfile: vi.fn(),
  uploadAvatar: vi.fn(),
  removeAvatar: vi.fn(),
  sendExistingEmailOtp: vi.fn(),
  confirmExistingEmailOtp: vi.fn(),
  sendSetPasswordOtp: vi.fn(),
  changePassword: vi.fn(),
  disconnectGoogleAccount: vi.fn(),
  linkGoogleAccount: vi.fn(),
  refreshUser: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

vi.mock("../components/ui/DayNightToggle", () => ({
  DayNightToggle: () => <div data-testid="day-night-toggle" />,
}));

vi.mock("../components/auth/GoogleSignInButton", () => ({
  GoogleSignInButton: () => <button type="button">Google Sign-In Mock</button>,
}));

function renderUi(ui) {
  return render(
    <LazyMotion features={domAnimation}>
      <MotionConfig reducedMotion="user">{ui}</MotionConfig>
    </LazyMotion>
  );
}

describe("Phase 8H.4 Profile & Account Settings UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuth.user = {
      id: 1,
      name: "Ansh Kumar",
      email: "ansh@example.test",
      email_verified: true,
      has_password: true,
      google_connected: false,
      google_email: null,
      google_auth_enabled: true,
      avatar_url: null,
      created_at: "2026-01-15T10:00:00Z",
    };
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Avatar initials fallback and switches to initials on image error", () => {
    const { rerender } = renderUi(<Avatar user={{ name: "Ansh Kumar", avatar_url: null }} />);
    expect(screen.getByText("AK")).toBeTruthy();

    rerender(
      <LazyMotion features={domAnimation}>
        <MotionConfig reducedMotion="user">
          <Avatar user={{ name: "José Álvarez", avatar_url: "/api/auth/avatar/1?v=123" }} />
        </MotionConfig>
      </LazyMotion>
    );
    const img = screen.getByAltText("José Álvarez avatar");
    expect(img).toBeTruthy();
    fireEvent.error(img);
    expect(screen.getByText("JÁ")).toBeTruthy();
  });

  it("handles Unicode name editing, save button gating, and email verification trigger", async () => {
    mockAuth.user.email_verified = false;
    mockAuth.updateProfile.mockResolvedValue({
      message: "Profile updated.",
      user: { ...mockAuth.user, name: "José Álvarez-Müller" },
    });
    mockAuth.sendExistingEmailOtp.mockResolvedValue({
      message: "Verification code sent.",
      masked_email: "an**@example.test",
      resend_available_in: 60,
    });

    renderUi(<PersonalDetailsCard />);

    const saveBtn = screen.getByRole("button", { name: /save changes/i });
    expect(saveBtn.disabled).toBe(true);

    const nameInput = screen.getByLabelText(/full name/i);
    fireEvent.change(nameInput, { target: { value: "José Álvarez-Müller" } });
    expect(saveBtn.disabled).toBe(false);

    fireEvent.click(saveBtn);
    await waitFor(() => {
      expect(mockAuth.updateProfile).toHaveBeenCalledWith({ name: "José Álvarez-Müller" });
    });

    expect(screen.getByText("Unverified")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /verify email/i }));
    await waitFor(() => {
      expect(screen.getByRole("dialog")).toBeTruthy();
      expect(mockAuth.sendExistingEmailOtp).toHaveBeenCalledTimes(1);
    });
  });

  it("shows Change password vs Set password with fresh OTP verification based on has_password", async () => {
    mockAuth.sendSetPasswordOtp.mockResolvedValue({
      message: "Verification code sent.",
      masked_email: "an**@example.test",
      resend_available_in: 60,
    });
    const { rerender } = renderUi(<SecuritySettingsCard />);
    fireEvent.click(screen.getByRole("button", { name: /change password/i }));
    expect(screen.getByLabelText(/current password/i)).toBeTruthy();
    expect(screen.getByTestId("password-strength-meter")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /close password dialog/i }));

    mockAuth.user = { ...mockAuth.user, has_password: false, google_connected: true };
    rerender(
      <LazyMotion features={domAnimation}>
        <MotionConfig reducedMotion="user">
          <SecuritySettingsCard />
        </MotionConfig>
      </LazyMotion>
    );
    const setBtn = screen.getByRole("button", { name: /set password/i });
    expect(setBtn).toBeTruthy();
    fireEvent.click(setBtn);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/fresh identity verification/i)).toBeTruthy();
    const submitBtn = within(dialog).getByRole("button", { name: /^set password$/i });
    expect(submitBtn.disabled).toBe(true);
    fireEvent.click(within(dialog).getByRole("button", { name: /send email code/i }));
    await waitFor(() => {
      expect(mockAuth.sendSetPasswordOtp).toHaveBeenCalledTimes(1);
    });
  });

  it("protects last login method when Google is connected without a password", () => {
    renderUi(
      <GoogleAccountSettings
        user={{
          ...mockAuth.user,
          google_connected: true,
          google_email: "ansh@gmail.com",
          has_password: false,
        }}
      />
    );
    expect(screen.getByText("Connected")).toBeTruthy();
    expect(screen.getByText(/set a password before disconnecting/i)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /disconnect/i })).toBeNull();
  });

  it("disables Update Password until current password and matching new password are entered", () => {
    renderUi(<SecuritySettingsCard />);
    fireEvent.click(screen.getByRole("button", { name: /change password/i }));
    const dialog = screen.getByRole("dialog");
    const submitBtn = within(dialog).getByRole("button", { name: /update password/i });
    expect(submitBtn.disabled).toBe(true);

    fireEvent.change(within(dialog).getByLabelText(/^new password$/i), {
      target: { value: "StrongerPass789!" },
    });
    fireEvent.change(within(dialog).getByLabelText(/confirm new password/i), {
      target: { value: "StrongerPass789!" },
    });
    // Still disabled while Current password is empty
    expect(submitBtn.disabled).toBe(true);

    fireEvent.change(within(dialog).getByLabelText(/current password/i), {
      target: { value: "OldPassword123!" },
    });
    expect(submitBtn.disabled).toBe(false);
  });

  it("renders Profile & Settings in DashboardHeader dropdown and triggers onOpenSettings", () => {
    const onOpenSettings = vi.fn();
    renderUi(
      <DashboardHeader
        title="Dashboard"
        user={mockAuth.user}
        onOpenMobileMenu={vi.fn()}
        onOpenSettings={onOpenSettings}
        onLogout={vi.fn()}
        isLoggingOut={false}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /account menu for ansh kumar/i }));
    const settingsItem = screen.getByRole("menuitem", { name: /profile & settings/i });
    fireEvent.click(settingsItem);
    expect(onOpenSettings).toHaveBeenCalledTimes(1);
  });
});
