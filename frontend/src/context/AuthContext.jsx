import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { apiDownloadBlob, apiRequest } from "../api/client";
import {
  exitGuestDemoApi,
  getGuestStatusApi,
  setGuestConsentApi,
  startGuestDemoApi,
} from "../api/guest";

const AuthContext = createContext(null);
const GOOGLE_CHALLENGE_CACHE_MS = 60_000;
const SESSION_REVALIDATE_MIN_MS = 15_000;
const REMOTE_SIGN_OUT_MESSAGE = "You've been signed out of this session.";
const HAD_SESSION_KEY = "asp_had_session";

function markHadSession(active) {
  try {
    if (typeof window === "undefined") return;
    if (active) {
      window.sessionStorage.setItem(HAD_SESSION_KEY, "1");
    } else {
      window.sessionStorage.removeItem(HAD_SESSION_KEY);
    }
  } catch {
    // Ignore storage quota/privacy mode errors
  }
}

function consumeHadSession() {
  try {
    if (typeof window === "undefined") return false;
    const had = window.sessionStorage.getItem(HAD_SESSION_KEY) === "1";
    window.sessionStorage.removeItem(HAD_SESSION_KEY);
    return had;
  } catch {
    return false;
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [guestStatus, setGuestStatus] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");
  const userIdRef = useRef(null);
  const isLoggingOutRef = useRef(false);
  const guestStartInFlightRef = useRef(null);
  const lastRevalidatedAtRef = useRef(0);
  const refreshInFlightRef = useRef(null);
  const googleChallengeInFlightRef = useRef(null);
  const googleChallengeCacheRef = useRef(null);
  const googleChallengeEpochRef = useRef(0);

  const invalidateGoogleChallengeCache = useCallback(() => {
    googleChallengeEpochRef.current += 1;
    googleChallengeCacheRef.current = null;
    googleChallengeInFlightRef.current = null;
  }, []);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice("");
  }, []);

  const handleRemoteSignOut = useCallback(() => {
    if (isLoggingOutRef.current) {
      return;
    }
    const hadSession = userIdRef.current !== null || consumeHadSession();
    if (!hadSession) {
      return;
    }
    invalidateGoogleChallengeCache();
    markHadSession(false);
    userIdRef.current = null;
    setUser(null);
    setSessionNotice(REMOTE_SIGN_OUT_MESSAGE);
  }, [invalidateGoogleChallengeCache]);

  const refreshUser = useCallback(async () => {
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }
    const promise = (async () => {
      try {
        const data = await apiRequest("/api/auth/me");
        const nextUser = data?.user ?? null;
        const prevId = userIdRef.current;
        const nextId = nextUser?.id ?? null;
        if ((prevId !== null && nextId === null) || (prevId !== null && nextId !== null && prevId !== nextId)) {
          invalidateGoogleChallengeCache();
        }
        if (nextId !== null) {
          markHadSession(true);
        } else if (!isLoggingOutRef.current && (prevId !== null || consumeHadSession())) {
          setSessionNotice(REMOTE_SIGN_OUT_MESSAGE);
        }
        userIdRef.current = nextId;
        lastRevalidatedAtRef.current = Date.now();
        setUser(nextUser);
        setGuestStatus(nextUser?.is_guest ? data?.guest ?? null : null);
        return nextUser;
      } catch (err) {
        if (err?.status === 401 && err?.data?.guest_expired) {
          markHadSession(false);
          userIdRef.current = null;
          setUser(null);
          setGuestStatus(null);
          setSessionNotice("Your 60-minute guest demo session has expired. Start a new demo or create a free account.");
        } else if (err?.status === 401 && !isLoggingOutRef.current && (userIdRef.current !== null || consumeHadSession())) {
          userIdRef.current = userIdRef.current ?? -1;
          setGuestStatus(null);
          handleRemoteSignOut();
        } else {
          if (userIdRef.current !== null) {
            invalidateGoogleChallengeCache();
          }
          markHadSession(false);
          userIdRef.current = null;
          setUser(null);
          setGuestStatus(null);
        }
        return null;
      } finally {
        setIsLoading(false);
        if (refreshInFlightRef.current === promise) {
          refreshInFlightRef.current = null;
        }
      }
    })();
    refreshInFlightRef.current = promise;
    return promise;
  }, [handleRemoteSignOut, invalidateGoogleChallengeCache]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    if (typeof window === "undefined") return undefined;
    const onUnauthorized = (event) => {
      const reqPath = String(event?.detail?.path || "");
      const code = event?.detail?.code || null;
      if (reqPath.startsWith("/api/auth/login") || reqPath.startsWith("/api/auth/register")) {
        return;
      }
      if (code === "session_required") {
        handleRemoteSignOut();
        return;
      }
      // Do not sign out on operation-specific auth errors (wrong current password, invalid OTP, etc.)
      if (code) {
        return;
      }
      // Without a structured code, authoritatively revalidate /api/auth/me before signing out
      if (userIdRef.current !== null && !isLoggingOutRef.current) {
        refreshUser();
      }
    };
    const onVisibilityOrFocus = () => {
      if (document.visibilityState === "hidden") return;
      if (userIdRef.current === null) return;
      if (Date.now() - lastRevalidatedAtRef.current < SESSION_REVALIDATE_MIN_MS) return;
      lastRevalidatedAtRef.current = Date.now();
      refreshUser();
    };
    window.addEventListener("asp:session-unauthorized", onUnauthorized);
    window.addEventListener("focus", onVisibilityOrFocus);
    document.addEventListener("visibilitychange", onVisibilityOrFocus);
    return () => {
      window.removeEventListener("asp:session-unauthorized", onUnauthorized);
      window.removeEventListener("focus", onVisibilityOrFocus);
      document.removeEventListener("visibilitychange", onVisibilityOrFocus);
    };
  }, [handleRemoteSignOut, refreshUser]);

  const login = useCallback(async ({ email, password }) => {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    invalidateGoogleChallengeCache();
    setSessionNotice("");
    markHadSession(Boolean(data?.user?.id));
    userIdRef.current = data?.user?.id ?? null;
    lastRevalidatedAtRef.current = Date.now();
    setUser(data?.user ?? null);
    return data;
  }, [invalidateGoogleChallengeCache]);

  const register = useCallback(async ({ name, email, password }) => {
    return apiRequest("/api/auth/register", {
      method: "POST",
      body: { name, email, password },
    });
  }, []);

  const verifyEmail = useCallback(async ({ email, otp }) => {
    return apiRequest("/api/auth/verify-email", {
      method: "POST",
      body: { email, otp },
    });
  }, []);

  const resendOtp = useCallback(async ({ email }) => {
    return apiRequest("/api/auth/resend-otp", {
      method: "POST",
      body: { email },
    });
  }, []);

  const forgotPassword = useCallback(async ({ email }) => {
    return apiRequest("/api/auth/forgot-password", {
      method: "POST",
      body: { email },
    });
  }, []);

  const validateResetToken = useCallback(async ({ token }) => {
    return apiRequest("/api/auth/reset-password/validate", {
      method: "POST",
      body: { token },
    });
  }, []);

  const resetPassword = useCallback(async ({ token, password, confirmPassword }) => {
    const data = await apiRequest("/api/auth/reset-password", {
      method: "POST",
      body: { token, password, confirm_password: confirmPassword },
    });
    invalidateGoogleChallengeCache();
    userIdRef.current = null;
    setUser(null);
    return data;
  }, [invalidateGoogleChallengeCache]);

  const fetchGoogleChallenge = useCallback(async ({ force = false } = {}) => {
    const now = Date.now();
    const cached = googleChallengeCacheRef.current;
    if (
      !force &&
      cached &&
      now < cached.expiresAt
    ) {
      return cached.data;
    }

    if (!force && googleChallengeInFlightRef.current) {
      return googleChallengeInFlightRef.current;
    }

    const requestEpoch = googleChallengeEpochRef.current;
    const requestPromise = apiRequest("/api/auth/google/challenge")
      .then((data) => {
        if (googleChallengeEpochRef.current === requestEpoch) {
          if (data?.enabled && data?.nonce) {
            const fetchedAt = Date.now();
            const parsedExpiry = data?.expires_at ? Date.parse(data.expires_at) : NaN;
            const expiresAt = Number.isFinite(parsedExpiry)
              ? Math.min(parsedExpiry, fetchedAt + GOOGLE_CHALLENGE_CACHE_MS)
              : fetchedAt + GOOGLE_CHALLENGE_CACHE_MS;
            googleChallengeCacheRef.current = {
              data,
              fetchedAt,
              expiresAt,
            };
          } else {
            googleChallengeCacheRef.current = null;
          }
        }
        return data;
      })
      .finally(() => {
        if (googleChallengeInFlightRef.current === requestPromise) {
          googleChallengeInFlightRef.current = null;
        }
      });

    googleChallengeInFlightRef.current = requestPromise;
    return requestPromise;
  }, []);

  const loginWithGoogle = useCallback(async ({ credential }) => {
    invalidateGoogleChallengeCache();
    try {
      const data = await apiRequest("/api/auth/google/callback", {
        method: "POST",
        body: { credential },
      });
      invalidateGoogleChallengeCache();
      setSessionNotice("");
      markHadSession(Boolean(data?.user?.id));
      userIdRef.current = data?.user?.id ?? null;
      lastRevalidatedAtRef.current = Date.now();
      setUser(data?.user ?? null);
      return data;
    } catch (err) {
      invalidateGoogleChallengeCache();
      throw err;
    }
  }, [invalidateGoogleChallengeCache]);

  const linkGoogleAccount = useCallback(async ({ password, consent }) => {
    const data = await apiRequest("/api/auth/google/link", {
      method: "POST",
      body: { password, consent },
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const logout = useCallback(async () => {
    isLoggingOutRef.current = true;
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } finally {
      invalidateGoogleChallengeCache();
      markHadSession(false);
      setSessionNotice("");
      userIdRef.current = null;
      setUser(null);
      isLoggingOutRef.current = false;
    }
  }, [invalidateGoogleChallengeCache]);

  const updatePreferences = useCallback(async (preferences) => {
    const data = await apiRequest("/api/auth/preferences", {
      method: "PATCH",
      body: preferences,
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const updateProfile = useCallback(async ({ name }) => {
    const data = await apiRequest("/api/auth/profile", {
      method: "PATCH",
      body: { name },
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const uploadAvatar = useCallback(async (formData) => {
    const data = await apiRequest("/api/auth/avatar", {
      method: "POST",
      body: formData,
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const removeAvatar = useCallback(async () => {
    const data = await apiRequest("/api/auth/avatar", {
      method: "DELETE",
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const sendExistingEmailOtp = useCallback(async () => {
    return apiRequest("/api/auth/verify-existing-email/send", {
      method: "POST",
    });
  }, []);

  const confirmExistingEmailOtp = useCallback(async ({ otp }) => {
    const data = await apiRequest("/api/auth/verify-existing-email/confirm", {
      method: "POST",
      body: { otp },
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const sendSetPasswordOtp = useCallback(async () => {
    return apiRequest("/api/auth/set-password/send-otp", {
      method: "POST",
    });
  }, []);

  const changePassword = useCallback(
    async ({
      currentPassword,
      newPassword,
      confirmPassword,
      otp = "",
      googleCredential = "",
      googleNonce = "",
    }) => {
      const data = await apiRequest("/api/auth/change-password", {
        method: "POST",
        body: {
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
          ...(otp ? { otp } : {}),
          ...(googleCredential ? { google_credential: googleCredential } : {}),
          ...(googleNonce ? { google_nonce: googleNonce } : {}),
        },
      });
      if (data?.user) {
        userIdRef.current = data.user.id;
        setUser(data.user);
      }
      invalidateGoogleChallengeCache();
      return data;
    },
    [invalidateGoogleChallengeCache]
  );

  const disconnectGoogleAccount = useCallback(async ({ password, consent }) => {
    const data = await apiRequest("/api/auth/google/disconnect", {
      method: "POST",
      body: { password, consent },
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data;
  }, []);

  const listSessions = useCallback(async () => {
    return apiRequest("/api/auth/sessions");
  }, []);

  const revokeSession = useCallback(async (sessionId) => {
    return apiRequest(`/api/auth/sessions/${encodeURIComponent(sessionId)}/revoke`, {
      method: "POST",
    });
  }, []);

  const revokeOtherSessions = useCallback(async () => {
    return apiRequest("/api/auth/sessions/revoke-others", {
      method: "POST",
    });
  }, []);

  const requestExportOtp = useCallback(async () => {
    return apiRequest("/api/auth/account/export-otp", {
      method: "POST",
    });
  }, []);

  const exportAccountData = useCallback(async ({ password = "", otp = "" } = {}) => {
    return apiDownloadBlob("/api/auth/account/export", {
      method: "POST",
      body: {
        ...(password ? { password } : {}),
        ...(otp ? { otp } : {}),
      },
    });
  }, []);

  const getDeletionSummary = useCallback(async () => {
    return apiRequest("/api/auth/account/deletion-summary");
  }, []);

  const requestDeleteOtp = useCallback(async () => {
    return apiRequest("/api/auth/account/delete-otp", {
      method: "POST",
    });
  }, []);

  const deleteAccount = useCallback(
    async ({ acknowledge, confirmation, password = "", otp = "" }) => {
      const data = await apiRequest("/api/auth/account/delete", {
        method: "POST",
        body: {
          acknowledge,
          confirmation,
          ...(password ? { password } : {}),
          ...(otp ? { otp } : {}),
        },
      });
      invalidateGoogleChallengeCache();
      markHadSession(false);
      userIdRef.current = null;
      setUser(null);
      const isDeletionNotice =
        data?.message ||
        "Your AI Study Pal account has been deleted. You've been signed out on all devices.";
      setSessionNotice(isDeletionNotice);
      return data;
    },
    [invalidateGoogleChallengeCache]
  );

  const startGuestDemo = useCallback(async () => {
    if (guestStartInFlightRef.current) {
      return guestStartInFlightRef.current;
    }
    const promise = (async () => {
      const data = await startGuestDemoApi();
      const nextUser = data?.user ?? null;
      if (nextUser?.id) {
        markHadSession(true);
        userIdRef.current = nextUser.id;
      }
      setSessionNotice("");
      setUser(nextUser);
      setGuestStatus(data?.guest ?? null);
      return data;
    })();
    guestStartInFlightRef.current = promise;
    try {
      return await promise;
    } finally {
      if (guestStartInFlightRef.current === promise) {
        guestStartInFlightRef.current = null;
      }
    }
  }, []);

  const refreshGuestStatus = useCallback(async () => {
    const data = await getGuestStatusApi();
    if (data?.is_guest) {
      setGuestStatus(data);
    } else {
      setGuestStatus(null);
    }
    return data;
  }, []);

  const setGuestConsent = useCallback(async (externalAiConsent) => {
    const data = await setGuestConsentApi(externalAiConsent);
    if (data?.user) setUser(data.user);
    if (data?.guest) setGuestStatus(data.guest);
    return data;
  }, []);

  const exitGuestDemo = useCallback(async () => {
    isLoggingOutRef.current = true;
    try {
      await exitGuestDemoApi();
    } finally {
      invalidateGoogleChallengeCache();
      markHadSession(false);
      userIdRef.current = null;
      setUser(null);
      setGuestStatus(null);
      setSessionNotice("");
      isLoggingOutRef.current = false;
    }
  }, [invalidateGoogleChallengeCache]);

  const value = useMemo(
    () => ({
      user,
      guestStatus,
      isLoading,
      sessionNotice,
      clearSessionNotice,
      login,
      register,
      verifyEmail,
      resendOtp,
      forgotPassword,
      validateResetToken,
      resetPassword,
      fetchGoogleChallenge,
      loginWithGoogle,
      linkGoogleAccount,
      logout,
      refreshUser,
      startGuestDemo,
      refreshGuestStatus,
      setGuestConsent,
      exitGuestDemo,
      updatePreferences,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      sendExistingEmailOtp,
      confirmExistingEmailOtp,
      sendSetPasswordOtp,
      changePassword,
      disconnectGoogleAccount,
      listSessions,
      revokeSession,
      revokeOtherSessions,
      requestExportOtp,
      exportAccountData,
      getDeletionSummary,
      requestDeleteOtp,
      deleteAccount,
    }),
    [
      user,
      guestStatus,
      isLoading,
      sessionNotice,
      clearSessionNotice,
      login,
      register,
      verifyEmail,
      resendOtp,
      forgotPassword,
      validateResetToken,
      resetPassword,
      fetchGoogleChallenge,
      loginWithGoogle,
      linkGoogleAccount,
      logout,
      refreshUser,
      startGuestDemo,
      refreshGuestStatus,
      setGuestConsent,
      exitGuestDemo,
      updatePreferences,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      sendExistingEmailOtp,
      confirmExistingEmailOtp,
      sendSetPasswordOtp,
      changePassword,
      disconnectGoogleAccount,
      listSessions,
      revokeSession,
      revokeOtherSessions,
      requestExportOtp,
      exportAccountData,
      getDeletionSummary,
      requestDeleteOtp,
      deleteAccount,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
