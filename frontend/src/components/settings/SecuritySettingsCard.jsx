import { KeyRound, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";
import { ChangePasswordDialog } from "./ChangePasswordDialog";
import { GoogleAccountSettings } from "./GoogleAccountSettings";

/**
 * Sign-in & security section: password management + Google account linking/disconnecting.
 */
export function SecuritySettingsCard() {
  const { user } = useAuth();
  const [passwordDialogOpen, setPasswordDialogOpen] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  const hasPassword = Boolean(user?.has_password);

  return (
    <BlueprintPanel className="p-5 sm:p-6 space-y-5">
      <div className="flex flex-col gap-1 border-b border-border-token pb-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4.5 w-4.5 text-accent-text" aria-hidden="true" />
          <h3 className="font-display text-lg font-semibold text-text-primary">
            Sign-in &amp; security
          </h3>
        </div>
        <p className="text-xs text-text-muted">
          Manage your password and connected sign-in providers.
        </p>
      </div>

      {feedback.message && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
          className={`rounded-xl border px-4 py-2.5 text-xs ${
            feedback.type === "error"
              ? "border-rose-500/40 bg-rose-500/10 text-rose-600 dark:text-rose-300"
              : "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
          }`}
        >
          {feedback.message}
        </div>
      )}

      {/* Password management row */}
      <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-accent-text" aria-hidden="true" />
              <span className="text-sm font-semibold text-text-primary">Password</span>
            </div>
            <p className="text-xs text-text-muted">
              {hasPassword
                ? "Use a strong, unique password. Updating it revokes other active sessions."
                : "No password is set yet. Set one so you can sign in with email and password too."}
            </p>
          </div>

          <BlueprintButton
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => {
              setFeedback({ type: "", message: "" });
              setPasswordDialogOpen(true);
            }}
          >
            {hasPassword ? "Change password" : "Set password"}
          </BlueprintButton>
        </div>
      </div>

      {/* Google account row */}
      <GoogleAccountSettings user={user} onFeedback={setFeedback} />

      <ChangePasswordDialog
        isOpen={passwordDialogOpen}
        hasPassword={hasPassword}
        userContext={{ name: user?.name || "", email: user?.email || "" }}
        onClose={() => setPasswordDialogOpen(false)}
        onSuccess={(msg) =>
          setFeedback({
            type: "success",
            message: msg || "Password updated.",
          })
        }
      />
    </BlueprintPanel>
  );
}
