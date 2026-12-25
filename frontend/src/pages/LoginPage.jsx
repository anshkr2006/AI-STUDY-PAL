import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AuthLayout } from "../components/AuthLayout";
import { FormField } from "../components/FormField";
import { PasswordField } from "../components/PasswordField";
import { useAuth } from "../context/AuthContext";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateLogin(values) {
  const errors = {};
  const email = values.email.trim();
  if (!email) {
    errors.email = "Email is required.";
  } else if (!EMAIL_PATTERN.test(email)) {
    errors.email = "Enter an email address in the format you@example.com.";
  }

  if (!values.password) {
    errors.password = "Password is required.";
  }

  return errors;
}

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [values, setValues] = useState({ email: "", password: "" });
  const [touched, setTouched] = useState({ email: false, password: false });
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [passwordFocused, setPasswordFocused] = useState(false);

  const registrationMessage = location.state?.registeredMessage || "";
  const redirectPath = location.state?.from?.pathname || "/dashboard";

  const validationErrors = validateLogin(values);
  const emailError =
    touched.email || submitted ? validationErrors.email : undefined;
  const passwordError =
    touched.password || submitted ? validationErrors.password : undefined;

  const handleChange = (field) => (event) => {
    setValues((prev) => ({ ...prev, [field]: event.target.value }));
    if (serverError) setServerError("");
  };

  const handleBlur = (field) => () => {
    setTouched((prev) => ({ ...prev, [field]: true }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitted(true);
    setServerError("");

    const errors = validateLogin(values);
    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      await login({
        email: values.email.trim(),
        password: values.password,
      });
      navigate(redirectPath, { replace: true });
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : "Unable to sign in right now."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      variant="login"
      eyebrow="Welcome back"
      title="Sign in to your account"
      subtitle="Continue your adaptive study sessions."
      eyesClosed={passwordFocused}
      footer={
        <>
          New to AI Study Pal?{" "}
          <Link
            to="/signup"
            className="font-semibold text-accent-text hover:underline transition"
          >
            Create an account
          </Link>
        </>
      }
    >
      {registrationMessage && (
        <div
          role="status"
          className="mb-5 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-800 dark:text-emerald-300"
        >
          {registrationMessage}
        </div>
      )}

      {serverError && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
        >
          {serverError}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        <FormField
          id="login-email"
          name="email"
          label="Email address"
          type="email"
          value={values.email}
          onChange={handleChange("email")}
          onBlur={handleBlur("email")}
          autoComplete="username"
          placeholder="student@university.edu"
          spellCheck={false}
          enterKeyHint="next"
          required
          error={emailError}
        />

        <PasswordField
          id="login-password"
          name="password"
          label="Password"
          value={values.password}
          onChange={handleChange("password")}
          onFocus={() => setPasswordFocused(true)}
          onBlur={() => {
            setPasswordFocused(false);
            handleBlur("password")();
          }}
          autoComplete="current-password"
          placeholder="Enter your password"
          enterKeyHint="done"
          required
          error={passwordError}
        />

        <div className="-mt-2 flex justify-end">
          <Link
            to="/forgot-password"
            className="text-xs font-semibold text-accent-text hover:underline transition"
          >
            Forgot password?
          </Link>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="bp-on-primary w-full flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
        >
          {isSubmitting && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          )}
          <span>{isSubmitting ? "Signing in..." : "Sign in"}</span>
        </button>
      </form>
    </AuthLayout>
  );
}
