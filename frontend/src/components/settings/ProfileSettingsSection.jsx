import { PersonalDetailsCard } from "./PersonalDetailsCard";
import { SecuritySettingsCard } from "./SecuritySettingsCard";

/**
 * Top-level Profile & Account Settings section combining Personal details
 * and Sign-in & security cards.
 */
export function ProfileSettingsSection({ onUnsavedChangesChange }) {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-xl font-bold text-text-primary">
          Profile &amp; Settings
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Manage your student identity, email verification, sign-in security, and workspace preferences.
        </p>
      </div>

      <PersonalDetailsCard onUnsavedChangesChange={onUnsavedChangesChange} />
      <SecuritySettingsCard />
    </div>
  );
}
