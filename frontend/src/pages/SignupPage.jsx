import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthLayout } from "../components/AuthLayout";
import { GoogleSignInButton } from "../components/auth/GoogleSignInButton";
import { FormField } from "../components/FormField";
import { PasswordField } from "../components/PasswordField";
import { PasswordStrengthMeter } from "../components/PasswordStrengthMeter";
import { useAuth } from "../context/AuthContext";
import { loadPasswordEstimator } from "../utils/passwordStrength";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function isValidEmailFormat(email) {
  if (!EMAIL_PATTERN.test(email) || email.length > 255 || email.includes("..")) {
    return false;
  }
  const [local, domain] = email.split("@");
  return (
    Boolean(local) &&
    Boolean(domain) &&
    !local.startsWith(".") &&
    !local.endsWith(".") &&
    !domain.startsWith(".") &&
    !domain.endsWith(".")
  );
}

function validateSignup(values) {
  const errors = {};
  const name = values.name.trim();
  const email = values.email.trim();

  if (!name) {
    errors.name = "Full name is required.";
  } else if (name.length > 120) {
    errors.name = "Full name must be 120 characters or fewer.";
  }

  if (!email) {
    errors.email = "Email is required.";
  } else if (!isValidEmailFormat(email)) {
    errors.email = "Enter an email address in the format you@example.com.";
  }

  if (!values.password) {
    errors.password = "Password is required.";
  } else if (values.password.length < 8) {
    errors.password = "Password must be at least 8 characters long.";
  }

  return errors;
}

export function SignupPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [values, setValues] = useState({ name: "", email: "", password: "" });
  const [touched, setTouched] = useState({
    name: false,
    email: false,
    password: false,
  });
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [passwordFocused, setPasswordFocused] = useState(false);

  const validationErrors = validateSignup(values);
  const nameError =
    touched.name || submitted ? validationErrors.name : undefined;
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

    const errors = validateSignup(values);
    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      const normalizedEmail = values.email.trim().toLowerCase();
      const response = await register({
        name: values.name.trim(),
        email: normalizedEmail,
        password: values.password,
      });
      navigate("/verify-email", {
        replace: true,
        state: {
          email: normalizedEmail,
          maskedEmail: response?.masked_email || normalizedEmail,
          cooldownSeconds: response?.resend_available_in ?? 60,
        },
      });
    } catch (err) {
      setServerError(
        err instanceof Error
          ? err.message
          : "Unable to create your account right now."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      variant="signup"
      eyebrow="Create your account"
      title="Create your student account"
      subtitle="Start organizing your syllabus, notes, and exam prep."
      eyesClosed={passwordFocused}
      footer={
        <div className="space-y-2">
          <div>
            Already have an account?{" "}
            <Link
              to="/login"
              className="font-semibold text-accent-text hover:underline transition"
            >
              Sign in
            </Link>
          </div>
          <div className="text-xs text-text-muted">
            By creating an account, you acknowledge our{" "}
            <Link to="/privacy" className="font-medium text-accent-text hover:underline">
              Privacy Policy
            </Link>{" "}
            and{" "}
            <Link to="/terms" className="font-medium text-accent-text hover:underline">
              Terms of Use
            </Link>
            .
          </div>
        </div>
      }
    >
      {serverError && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
        >
          {serverError}
        </div>
      )}

      <GoogleSignInButton
        mode="signup"
        disabled={isSubmitting}
        onSuccess={() => navigate("/dashboard", { replace: true })}
        onLinkRequired={({ message }) => {
          navigate("/login", {
            replace: true,
            state: { registeredMessage: message },
          });
        }}
        onError={(msg) => setServerError(msg)}
      />

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        <FormField
          id="signup-name"
          name="name"
          label="Full name"
          type="text"
          value={values.name}
          onChange={handleChange("name")}
          onBlur={handleBlur("name")}
          autoComplete="name"
          placeholder="Ansh Kumar"
          enterKeyHint="next"
          required
          error={nameError}
        />

        <FormField
          id="signup-email"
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

        <div>
          <PasswordField
            id="signup-password"
            name="password"
            label="Password"
            value={values.password}
            onChange={handleChange("password")}
            onBlur={() => {
              setPasswordFocused(false);
              handleBlur("password")();
            }}
            onFocus={() => {
              setPasswordFocused(true);
              loadPasswordEstimator().catch(() => {});
            }}
            autoComplete="new-password"
            placeholder="Create a strong password"
            hint="Must be at least 8 characters."
            describedByIds="signup-password-strength"
            minLength={8}
            enterKeyHint="done"
            required
            error={passwordError}
          />
          <PasswordStrengthMeter
            id="signup-password-strength"
            password={values.password}
            userContext={{ name: values.name, email: values.email }}
            minLength={8}
          />
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="bp-on-primary w-full flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
        >
          {isSubmitting && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          )}
          <span>{isSubmitting ? "Creating account..." : "Create account"}</span>
        </button>
      </form>
    </AuthLayout>
  );
}
