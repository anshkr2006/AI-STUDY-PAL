import { RotateCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";

const GSI_SCRIPT_SRC = "https://accounts.google.com/gsi/client";

function loadGoogleIdentityScript() {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Window unavailable."));
  }
  if (window.google?.accounts?.id) {
    return Promise.resolve(window.google);
  }
  const existing = document.querySelector(`script[src="${GSI_SCRIPT_SRC}"]`);
  if (existing) {
    return new Promise((resolve, reject) => {
      existing.addEventListener("load", () => resolve(window.google), { once: true });
      existing.addEventListener("error", () => reject(new Error("Google Sign-In failed to load.")), {
        once: true,
      });
    });
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = GSI_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => {
      if (window.google?.accounts?.id) {
        resolve(window.google);
      } else {
        reject(new Error("Google Identity Services did not initialize."));
      }
    };
    script.onerror = () => reject(new Error("Unable to load Google Sign-In SDK."));
    document.head.appendChild(script);
  });
}

/**
 * Official Google Identity Services popup button with server-issued single-use nonce,
 * StrictMode-safe challenge deduplication, theme-aware re-rendering without re-fetching,
 * and Retry-After rate-limit recovery.
 */
export function GoogleSignInButton({
  mode = "signin",
  variant = "auth",
  showDivider = true,
  onSuccess,
  onLinkRequired,
  onError,
  disabled = false,
}) {
  const [theme, setTheme] = useState(() =>
    typeof document !== "undefined"
      ? document.documentElement.getAttribute("data-theme") || "dark"
      : "dark"
  );

  useEffect(() => {
    if (typeof document === "undefined" || typeof MutationObserver === "undefined") {
      return undefined;
    }
    const observer = new MutationObserver(() => {
      setTheme(document.documentElement.getAttribute("data-theme") || "dark");
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, []);

  const { fetchGoogleChallenge, loginWithGoogle } = useAuth();
  const containerRef = useRef(null);
  const submittingRef = useRef(false);
  const googleRef = useRef(null);
  const callbacksRef = useRef({ onSuccess, onLinkRequired, onError });
  callbacksRef.current = { onSuccess, onLinkRequired, onError };

  const envEnabled = import.meta.env.VITE_GOOGLE_AUTH_ENABLED === "true";
  const envClientId = String(import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();

  const [isReady, setIsReady] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [sdkError, setSdkError] = useState("");
  const [retryCountdown, setRetryCountdown] = useState(0);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    if (retryCountdown <= 0) return undefined;
    const timer = window.setInterval(() => {
      setRetryCountdown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryCountdown]);

  useEffect(() => {
    if (!envEnabled || !envClientId) return undefined;
    let active = true;

    async function setup() {
      setSdkError("");
      setIsReady(false);
      try {
        const [challenge, googleObj] = await Promise.all([
          fetchGoogleChallenge({ force: retryToken > 0 }),
          loadGoogleIdentityScript(),
        ]);
        if (!active) return;
        if (!challenge?.enabled || !challenge?.nonce) {
          setSdkError("Google sign-in is currently unavailable on the server.");
          return;
        }
        const effectiveClientId = challenge.client_id || envClientId;
        googleRef.current = googleObj;

        const handleCredential = async (response) => {
          if (submittingRef.current) return;
          if (!response?.credential) {
            callbacksRef.current.onError?.("Google sign-in was cancelled.");
            return;
          }
          submittingRef.current = true;
          setIsSubmitting(true);
          try {
            const data = await loginWithGoogle({ credential: response.credential });
            callbacksRef.current.onSuccess?.(data);
          } catch (err) {
            if (err?.code === "google_account_link_required") {
              callbacksRef.current.onLinkRequired?.({
                message: err.message,
                maskedEmail: err.masked_email || "",
              });
            } else {
              callbacksRef.current.onError?.(
                err instanceof Error
                  ? err.message
                  : "Unable to complete Google sign-in."
              );
            }
            // Refresh challenge nonce after an attempt so retries get a fresh single-use nonce
            fetchGoogleChallenge({ force: true })
              .then((nextChallenge) => {
                if (active && nextChallenge?.enabled && nextChallenge?.nonce) {
                  googleObj.accounts.id.initialize({
                    client_id: nextChallenge.client_id || envClientId,
                    nonce: nextChallenge.nonce,
                    auto_select: false,
                    cancel_on_tap_outside: true,
                    callback: handleCredential,
                  });
                }
              })
              .catch(() => {});
          } finally {
            submittingRef.current = false;
            if (active) setIsSubmitting(false);
          }
        };

        googleObj.accounts.id.initialize({
          client_id: effectiveClientId,
          nonce: challenge.nonce,
          auto_select: false,
          cancel_on_tap_outside: true,
          callback: handleCredential,
        });

        if (active) setIsReady(true);
      } catch (err) {
        if (!active) return;
        const status = err?.status;
        if (status === 429) {
          const waitSec = Math.max(1, Number(err?.retryAfter) || 15);
          setRetryCountdown(waitSec);
          setSdkError(
            variant === "settings"
              ? "Too many Google connection requests. Please wait before retrying."
              : "Too many requests. Please wait before retrying."
          );
        } else {
          setSdkError(
            err instanceof Error ? err.message : "Google Sign-In could not be loaded."
          );
        }
      }
    }

    setup();
    return () => {
      active = false;
    };
  }, [envEnabled, envClientId, fetchGoogleChallenge, loginWithGoogle, retryToken, variant]);

  // Render/re-render official button on theme, mode, or variant changes without re-fetching challenge
  useEffect(() => {
    const googleObj = googleRef.current;
    if (!isReady || !googleObj?.accounts?.id || !containerRef.current) return;
    containerRef.current.innerHTML = "";
    const maxW = variant === "settings" ? 260 : 400;
    const minW = variant === "settings" ? 200 : 220;
    const width = Math.min(Math.max(containerRef.current.offsetWidth || maxW, minW), maxW);
    googleObj.accounts.id.renderButton(containerRef.current, {
      type: "standard",
      theme: theme === "dark" ? "filled_black" : "outline",
      size: variant === "settings" ? "medium" : "large",
      text: mode === "signup" ? "signup_with" : "continue_with",
      shape: "pill",
      logo_alignment: "left",
      width,
    });
  }, [isReady, theme, mode, variant]);

  if (!envEnabled || !envClientId) {
    return null;
  }

  return (
    <div className={variant === "settings" ? "" : "space-y-4"} data-testid="google-auth-section">
      {sdkError ? (
        <div
          role="status"
          className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-xs font-medium text-amber-800 dark:text-amber-300 space-y-2"
        >
          <p>
            {sdkError}
            {variant !== "settings" && " You can continue using email and password below."}
          </p>
          <button
            type="button"
            onClick={() => setRetryToken((prev) => prev + 1)}
            disabled={retryCountdown > 0}
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-2.5 py-1 text-[11px] font-semibold text-amber-900 dark:text-amber-200 hover:bg-amber-500/25 disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer transition"
          >
            <RotateCw className="h-3 w-3" aria-hidden="true" />
            <span>
              {retryCountdown > 0 ? `Retry in ${retryCountdown}s` : "Retry"}
            </span>
          </button>
        </div>
      ) : (
        <div
          aria-busy={!isReady || isSubmitting}
          className={`relative flex min-h-[40px] w-full items-center ${
            variant === "settings" ? "justify-start sm:justify-end" : "justify-center min-h-[44px]"
          } ${disabled || isSubmitting ? "pointer-events-none opacity-60" : ""}`}
        >
          {!isReady && (
            <div
              className={`animate-pulse rounded-full border border-border bg-surface-elevated/60 ${
                variant === "settings" ? "h-[36px] w-[220px]" : "h-[40px] w-full"
              }`}
            />
          )}
          <div
            ref={containerRef}
            data-testid="google-signin-button-host"
            style={{ colorScheme: "light" }}
            className={`flex overflow-hidden ${
              variant === "settings" ? "justify-start sm:justify-end" : "w-full justify-center"
            }`}
          />
        </div>
      )}

      {showDivider && variant !== "settings" && (
        <div className="relative flex items-center py-0.5" aria-hidden="true">
          <div className="flex-grow border-t border-border" />
          <span className="mx-3 shrink text-xs font-medium uppercase tracking-wider text-text-muted">
            or
          </span>
          <div className="flex-grow border-t border-border" />
        </div>
      )}
    </div>
  );
}
