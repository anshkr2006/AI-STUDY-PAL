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
 * Official Google Identity Services popup button with server-issued single-use nonce.
 * Renders nothing when VITE_GOOGLE_AUTH_ENABLED !== "true" or VITE_GOOGLE_CLIENT_ID is empty.
 */
export function GoogleSignInButton({
  mode = "signin",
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

  const envEnabled = import.meta.env.VITE_GOOGLE_AUTH_ENABLED === "true";
  const envClientId = String(import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();

  const [isReady, setIsReady] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [sdkError, setSdkError] = useState("");

  useEffect(() => {
    if (!envEnabled || !envClientId) return undefined;
    let active = true;

    async function setup() {
      try {
        const [challenge, googleObj] = await Promise.all([
          fetchGoogleChallenge(),
          loadGoogleIdentityScript(),
        ]);
        if (!active) return;
        if (!challenge?.enabled || !challenge?.nonce) {
          setSdkError("Google sign-in is currently unavailable on the server.");
          return;
        }
        const effectiveClientId = challenge.client_id || envClientId;

        googleObj.accounts.id.initialize({
          client_id: effectiveClientId,
          nonce: challenge.nonce,
          auto_select: false,
          cancel_on_tap_outside: true,
          callback: async (response) => {
            if (submittingRef.current) return;
            if (!response?.credential) {
              onError?.("Google sign-in was cancelled.");
              return;
            }
            submittingRef.current = true;
            setIsSubmitting(true);
            try {
              const data = await loginWithGoogle({ credential: response.credential });
              onSuccess?.(data);
            } catch (err) {
              if (err?.code === "google_account_link_required") {
                onLinkRequired?.({
                  message: err.message,
                  maskedEmail: err.masked_email || "",
                });
              } else {
                onError?.(
                  err instanceof Error
                    ? err.message
                    : "Unable to complete Google sign-in."
                );
              }
              // Refresh challenge nonce after an attempt so retries get a fresh single-use nonce
              fetchGoogleChallenge().catch(() => {});
            } finally {
              submittingRef.current = false;
              if (active) setIsSubmitting(false);
            }
          },
        });

        if (containerRef.current) {
          containerRef.current.innerHTML = "";
          const width = Math.min(Math.max(containerRef.current.offsetWidth || 320, 220), 400);
          googleObj.accounts.id.renderButton(containerRef.current, {
            type: "standard",
            theme: theme === "dark" ? "filled_black" : "outline",
            size: "large",
            text: mode === "signup" ? "signup_with" : "continue_with",
            shape: "pill",
            logo_alignment: "left",
            width,
          });
        }
        if (active) setIsReady(true);
      } catch (err) {
        if (active) {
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
  }, [envEnabled, envClientId, theme, mode, fetchGoogleChallenge, loginWithGoogle, onSuccess, onLinkRequired, onError]);

  if (!envEnabled || !envClientId) {
    return null;
  }

  return (
    <div className="space-y-4" data-testid="google-auth-section">
      {sdkError ? (
        <div
          role="status"
          className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-2.5 text-xs font-medium text-amber-800 dark:text-amber-300"
        >
          {sdkError} You can continue using email and password below.
        </div>
      ) : (
        <div
          aria-busy={!isReady || isSubmitting}
          className={`relative flex min-h-[44px] w-full items-center justify-center ${
            disabled || isSubmitting ? "pointer-events-none opacity-60" : ""
          }`}
        >
          {!isReady && (
            <div className="h-[40px] w-full animate-pulse rounded-full border border-border bg-surface-elevated/60" />
          )}
          <div
            ref={containerRef}
            data-testid="google-signin-button-host"
            style={{ colorScheme: "light" }}
            className="flex w-full justify-center overflow-hidden"
          />
        </div>
      )}

      <div className="relative flex items-center py-0.5" aria-hidden="true">
        <div className="flex-grow border-t border-border" />
        <span className="mx-3 shrink text-xs font-medium uppercase tracking-wider text-text-muted">
          or
        </span>
        <div className="flex-grow border-t border-border" />
      </div>
    </div>
  );
}
