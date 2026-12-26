import {
  BadgeCheck,
  Calendar,
  Camera,
  CheckCircle2,
  Mail,
  ShieldAlert,
  Trash2,
  UserRound,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { Avatar } from "../auth/Avatar";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";
import { GlassInput } from "../ui";
import { AvatarCropDialog } from "./AvatarCropDialog";
import { VerifyExistingEmailDialog } from "./VerifyExistingEmailDialog";

const ALLOWED_AVATAR_MIME_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_AVATAR_BYTES = 5 * 1024 * 1024;

function formatMemberSince(isoString) {
  if (!isoString) return "—";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/**
 * Personal details section: avatar upload/crop/remove, editable full name,
 * read-only email with verification badge/OTP dialog, and member since date.
 */
export function PersonalDetailsCard({ onUnsavedChangesChange }) {
  const { user, updateProfile, uploadAvatar, removeAvatar } = useAuth();
  const fileInputRef = useRef(null);

  const [name, setName] = useState(user?.name || "");
  const [isSavingName, setIsSavingName] = useState(false);
  const [isRemovingAvatar, setIsRemovingAvatar] = useState(false);
  const [isUploadingAvatar, setIsUploadingAvatar] = useState(false);
  const [pendingFile, setPendingFile] = useState(null);
  const [cropError, setCropError] = useState("");
  const [verifyDialogOpen, setVerifyDialogOpen] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  useEffect(() => {
    setName(user?.name || "");
  }, [user?.name]);

  const trimmedName = name.trim();
  const persistedName = (user?.name || "").trim();
  const isDirty = trimmedName !== persistedName;
  const isNameValid = trimmedName.length >= 2 && trimmedName.length <= 100;

  useEffect(() => {
    onUnsavedChangesChange?.(isDirty);
    return () => {
      onUnsavedChangesChange?.(false);
    };
  }, [isDirty, onUnsavedChangesChange]);

  useEffect(() => {
    if (!isDirty) return undefined;
    const handleBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [isDirty]);

  const handleSaveName = async (event) => {
    event.preventDefault();
    if (!isDirty || !isNameValid || isSavingName) return;
    setFeedback({ type: "", message: "" });
    setIsSavingName(true);
    try {
      const res = await updateProfile({ name: trimmedName });
      setFeedback({
        type: "success",
        message: res?.message || "Personal details updated.",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message: err instanceof Error ? err.message : "Failed to update name.",
      });
    } finally {
      setIsSavingName(false);
    }
  };

  const handleFileSelected = (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setFeedback({ type: "", message: "" });
    setCropError("");

    if (!ALLOWED_AVATAR_MIME_TYPES.has(file.type)) {
      setFeedback({
        type: "error",
        message: "Please choose a JPEG, PNG, or WebP image.",
      });
      return;
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setFeedback({
        type: "error",
        message: "Profile photo must be 5 MB or smaller.",
      });
      return;
    }
    setPendingFile(file);
  };

  const handleConfirmCrop = async ({ file, cropX, cropY, cropSize }) => {
    setCropError("");
    setIsUploadingAvatar(true);
    try {
      const formData = new FormData();
      formData.append("avatar", file);
      formData.append("crop_x", String(cropX));
      formData.append("crop_y", String(cropY));
      formData.append("crop_size", String(cropSize));
      const res = await uploadAvatar(formData);
      setPendingFile(null);
      setFeedback({
        type: "success",
        message: res?.message || "Profile photo updated.",
      });
    } catch (err) {
      setCropError(err instanceof Error ? err.message : "Failed to upload photo.");
    } finally {
      setIsUploadingAvatar(false);
    }
  };

  const handleRemoveAvatar = async () => {
    if (!user?.avatar_url || isRemovingAvatar) return;
    setFeedback({ type: "", message: "" });
    setIsRemovingAvatar(true);
    try {
      const res = await removeAvatar();
      setFeedback({
        type: "success",
        message: res?.message || "Profile photo removed.",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message: err instanceof Error ? err.message : "Failed to remove photo.",
      });
    } finally {
      setIsRemovingAvatar(false);
    }
  };

  return (
    <BlueprintPanel className="p-5 sm:p-6 space-y-6">
      <div className="flex flex-col gap-1 border-b border-border-token pb-4">
        <div className="flex items-center gap-2">
          <UserRound className="h-4.5 w-4.5 text-accent-text" aria-hidden="true" />
          <h3 className="font-display text-lg font-semibold text-text-primary">
            Personal details
          </h3>
        </div>
        <p className="text-xs text-text-muted">
          Update how your name and profile photo appear across your workspace.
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

      {/* Avatar Row */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
        <div className="flex items-center gap-4">
          <Avatar user={user} size="xl" />
          <div className="space-y-1">
            <p className="text-sm font-semibold text-text-primary">Profile photo</p>
            <p className="text-xs text-text-muted">
              JPEG, PNG, or WebP up to 5 MB. Cropped to a clean square.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={handleFileSelected}
            className="hidden"
            aria-label="Choose profile photo"
          />
          <BlueprintButton
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploadingAvatar || isRemovingAvatar}
          >
            <Camera className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{user?.avatar_url ? "Change photo" : "Upload photo"}</span>
          </BlueprintButton>

          {user?.avatar_url && (
            <BlueprintButton
              type="button"
              variant="ghost"
              size="sm"
              onClick={handleRemoveAvatar}
              disabled={isRemovingAvatar || isUploadingAvatar}
              className="text-rose-500 hover:bg-rose-500/10"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isRemovingAvatar ? "Removing..." : "Remove"}</span>
            </BlueprintButton>
          )}
        </div>
      </div>

      {/* Name, Email, Member Since Form */}
      <form onSubmit={handleSaveName} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="profile-full-name"
              className="mb-1.5 block text-xs font-medium text-text-primary"
            >
              Full name
            </label>
            <GlassInput
              id="profile-full-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={100}
              placeholder="Enter your full name"
              required
            />
            {!isNameValid && trimmedName.length > 0 && (
              <p className="mt-1 text-[11px] text-rose-500 dark:text-rose-300">
                Name must be at least 2 characters.
              </p>
            )}
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <label
                htmlFor="profile-email-readonly"
                className="block text-xs font-medium text-text-primary"
              >
                Email address
              </label>
              {user?.email_verified ? (
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/35 bg-emerald-500/12 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                  <BadgeCheck className="h-3 w-3" aria-hidden="true" />
                  Verified
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/35 bg-amber-500/12 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                  <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                  Unverified
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <Mail
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
                  aria-hidden="true"
                />
                <input
                  id="profile-email-readonly"
                  type="email"
                  value={user?.email || ""}
                  readOnly
                  aria-readonly="true"
                  className="glass-input w-full rounded-xl py-2.5 pl-9 pr-3 text-sm opacity-80 cursor-not-allowed"
                />
              </div>
              {!user?.email_verified && (
                <BlueprintButton
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setVerifyDialogOpen(true)}
                >
                  Verify email
                </BlueprintButton>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-t border-border-token pt-4">
          <div className="inline-flex items-center gap-2 text-xs text-text-muted">
            <Calendar className="h-3.5 w-3.5 text-accent-text" aria-hidden="true" />
            <span>
              Member since{" "}
              <strong className="font-medium text-text-primary">
                {formatMemberSince(user?.created_at)}
              </strong>
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            {isDirty && (
              <BlueprintButton
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  setName(user?.name || "");
                  setFeedback({ type: "", message: "" });
                }}
                disabled={isSavingName}
              >
                Discard
              </BlueprintButton>
            )}
            <BlueprintButton
              type="submit"
              variant="primary"
              size="sm"
              disabled={!isDirty || !isNameValid || isSavingName}
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isSavingName ? "Saving..." : "Save changes"}</span>
            </BlueprintButton>
          </div>
        </div>
      </form>

      <AvatarCropDialog
        file={pendingFile}
        isOpen={Boolean(pendingFile)}
        isSubmitting={isUploadingAvatar}
        error={cropError}
        onCancel={() => {
          setPendingFile(null);
          setCropError("");
        }}
        onConfirm={handleConfirmCrop}
      />

      <VerifyExistingEmailDialog
        isOpen={verifyDialogOpen}
        email={user?.email || ""}
        onClose={() => setVerifyDialogOpen(false)}
        onVerified={(msg) =>
          setFeedback({
            type: "success",
            message: msg || "Email verified.",
          })
        }
      />
    </BlueprintPanel>
  );
}
