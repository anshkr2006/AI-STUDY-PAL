import { useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PasswordField } from "../components/PasswordField";
import { GlassCheckbox } from "../components/ui/GlassInput";
import { ThemeProvider, useTheme } from "../context/ThemeContext";
import { ProgressBar } from "../components/ui/ProgressBar";

vi.mock("framer-motion", () => ({ m: { div: ({ children, className }) =>
  <div className={className}>{children}</div> } }));

describe("academic UI controls", () => {
  it("toggles password visibility and preserves associated error and hint", async () => {
    const user = userEvent.setup();
    render(<PasswordField id="password" label="Password" value="example"
      onChange={() => {}} hint="At least 8 characters" error="Invalid password" />);
    const input = screen.getByLabelText("Password", { exact: true });
    expect(input).toHaveAttribute("type", "password");
    expect(input).toHaveAccessibleDescription("At least 8 characters Invalid password");
    expect(input).toHaveAttribute("aria-invalid", "true");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input).toHaveAttribute("type", "password");
  });

  it("updates explicit consent using the accessible checkbox", async () => {
    function Consent() {
      const [checked, setChecked] = useState(false);
      return <GlassCheckbox id="consent" label="Allow external AI" checked={checked}
        onChange={e => setChecked(e.target.checked)} />;
    }
    render(<Consent />);
    const consent = screen.getByRole("checkbox", { name: "Allow external AI" });
    expect(consent).not.toBeChecked();
    await userEvent.setup().click(consent);
    expect(consent).toBeChecked();
  });

  it("clamps displayed progress to the valid accessible range", () => {
    const { rerender } = render(<ProgressBar value={180} label="Coverage" />);
    const progress = screen.getByRole("progressbar", { name: "Coverage" });
    expect(progress).toHaveAttribute("aria-valuenow", "100");
    rerender(<ProgressBar value={-5} label="Coverage" />);
    expect(progress).toHaveAttribute("aria-valuenow", "0");
  });

  it("persists theme changes and restores the selection after remount", async () => {
    function Toggle() {
      const { theme, toggleTheme } = useTheme();
      return <button onClick={toggleTheme}>{theme}</button>;
    }
    const { unmount } = render(<ThemeProvider><Toggle /></ThemeProvider>);
    await userEvent.setup().click(screen.getByRole("button", { name: "dark" }));
    await waitFor(() => expect(document.documentElement).toHaveAttribute("data-theme", "light"));
    expect(localStorage.getItem("ai-study-pal-theme")).toBe("light");
    unmount();
    render(<ThemeProvider><Toggle /></ThemeProvider>);
    expect(screen.getByRole("button", { name: "light" })).toBeVisible();
  });
});
