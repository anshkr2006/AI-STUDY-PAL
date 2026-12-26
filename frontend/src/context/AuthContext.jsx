import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { apiRequest } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    try {
      const data = await apiRequest("/api/auth/me");
      setUser(data?.user ?? null);
      return data?.user ?? null;
    } catch {
      setUser(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = useCallback(async ({ email, password }) => {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    setUser(data?.user ?? null);
    return data;
  }, []);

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
    setUser(null);
    return data;
  }, []);

  const fetchGoogleChallenge = useCallback(async () => {
    return apiRequest("/api/auth/google/challenge");
  }, []);

  const loginWithGoogle = useCallback(async ({ credential }) => {
    const data = await apiRequest("/api/auth/google/callback", {
      method: "POST",
      body: { credential },
    });
    setUser(data?.user ?? null);
    return data;
  }, []);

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
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
    }
  }, []);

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
        setUser(data.user);
      }
      return data;
    },
    []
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

  const value = useMemo(
    () => ({
      user,
      isLoading,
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
      updatePreferences,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      sendExistingEmailOtp,
      confirmExistingEmailOtp,
      sendSetPasswordOtp,
      changePassword,
      disconnectGoogleAccount,
    }),
    [
      user,
      isLoading,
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
      updatePreferences,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      sendExistingEmailOtp,
      confirmExistingEmailOtp,
      sendSetPasswordOtp,
      changePassword,
      disconnectGoogleAccount,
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
