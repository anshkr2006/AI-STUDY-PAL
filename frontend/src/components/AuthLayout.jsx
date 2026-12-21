import { m, useReducedMotion } from "framer-motion";
import { ArrowLeft, GraduationCap, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { DayNightToggle } from "./ui/DayNightToggle";
import { EyeFollow } from "./ui/EyeFollow";

function LoginArtwork({ reduced }) {
  return (
    <div className="relative mx-auto w-full max-w-[340px] py-2 select-none" aria-hidden="true">
      {/* Subtle stacked royal card */}
      <div
        className="absolute inset-x-4 top-6 h-[196px] rounded-[20px] border border-white/20 bg-white/10"
        style={{ transform: "rotate(-7deg)" }}
      />
      {/* Main white textured Physics card */}
      <m.div
        animate={reduced ? undefined : { y: [0, -6, 0] }}
        transition={{ duration: 5.5, repeat: Infinity, ease: "easeInOut" }}
        className="relative rounded-[20px] bg-[#fcfdff] p-5 text-[#101114]"
        style={{
          transform: "rotate(2.2deg)",
          boxShadow: "0 2px 0 #e6ecf8, 0 4px 0 #d5dff2, 0 28px 54px -18px rgba(4,16,66,0.5)",
        }}
      >
        {/* Binder clip */}
        <div className="absolute -top-5 left-1/2 -translate-x-1/2">
          <svg width="52" height="36" viewBox="0 0 68 48" fill="none">
            <path d="M20 22V9a14 14 0 0 1 28 0v13" stroke="#cbd5e1" strokeWidth="3.6" strokeLinecap="round" />
            <rect x="8" y="18" width="52" height="23" rx="6" fill="#073DF3" />
            <rect x="8" y="18" width="52" height="7" rx="3.5" fill="#3263ff" />
          </svg>
        </div>

        <div className="flex items-start justify-between pt-1">
          <div>
            <p className="font-display text-xl font-bold text-[#073DF3]">Physics</p>
            <p className="text-[11px] text-[#526078]">Saved session · Unit 2</p>
          </div>
          <span
            className="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider"
            style={{ backgroundColor: "rgba(255,104,56,0.14)", color: "#FF6838" }}
          >
            Resume
          </span>
        </div>

        <div className="flex justify-center py-2">
          <svg viewBox="0 0 220 108" className="h-[92px] w-full max-w-[210px]">
            <ellipse cx="110" cy="54" rx="70" ry="22" fill="none" stroke="#073DF3" strokeWidth="2.2" />
            <ellipse cx="110" cy="54" rx="70" ry="22" fill="none" stroke="#073DF3" strokeWidth="2" opacity="0.72" transform="rotate(60 110 54)" />
            <ellipse cx="110" cy="54" rx="70" ry="22" fill="none" stroke="#073DF3" strokeWidth="2" opacity="0.72" transform="rotate(-60 110 54)" />
            <circle cx="180" cy="54" r="4.5" fill="#073DF3" />
            <circle cx="75" cy="15" r="4" fill="#073DF3" />
            <circle cx="110" cy="54" r="9.5" fill="#FF6838" />
          </svg>
        </div>

        <div className="flex items-center justify-between border-t border-[#d7e0f2] pt-2 text-[11px] font-semibold text-[#073DF3]">
          <span>E = mc²</span>
          <span>F = ma</span>
          <span className="text-[#526078]">p = mv</span>
        </div>
      </m.div>
    </div>
  );
}

function SignupArtwork({ reduced }) {
  return (
    <div className="relative mx-auto w-full max-w-[340px] py-2 select-none" aria-hidden="true">
      {/* Back blue binder */}
      <div
        className="absolute inset-x-3 top-5 h-[206px] rounded-[20px] border border-white/25 bg-[#042396]"
        style={{ transform: "rotate(-6deg)" }}
      />
      {/* Checklist notebook sheet */}
      <m.div
        animate={reduced ? undefined : { y: [0, -5, 0] }}
        transition={{ duration: 5.8, repeat: Infinity, ease: "easeInOut" }}
        className="bp-ruled-card relative rounded-[20px] p-5 text-[#101114]"
        style={{
          transform: "rotate(1.6deg)",
          boxShadow: "0 2px 0 #e6ecf8, 0 4px 0 #d5dff2, 0 28px 54px -18px rgba(4,16,66,0.5)",
        }}
      >
        <div
          className="absolute -top-3.5 right-8 rounded-t-md px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white"
          style={{ backgroundColor: "#FF6838" }}
        >
          Plan
        </div>
        <div className="space-y-3 pl-6">
          <div className="flex items-center justify-between">
            <p className="font-display text-base font-bold text-[#073DF3]">Study Checklist</p>
            <span className="font-mono text-[10px] text-[#526078]">WEEK 01</span>
          </div>
          {[
            { label: "Upload syllabus & notes PDF", done: true },
            { label: "Find missing exam topics", done: true },
            { label: "Practice repeated PYQs", done: false },
            { label: "Daily SM-2 flashcard recall", done: false },
          ].map((item) => (
            <div key={item.label} className="flex items-center gap-2.5 text-xs font-medium text-[#1e293b]">
              <span
                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border text-[10px] ${
                  item.done
                    ? "border-[#073DF3] bg-[#073DF3] text-white"
                    : "border-[#94a3b8] bg-white"
                }`}
              >
                {item.done ? "✓" : ""}
              </span>
              <span className={item.done ? "line-through text-[#64748b]" : ""}>{item.label}</span>
            </div>
          ))}
        </div>

        {/* Minimal drafting pencil accent */}
        <svg
          width="88"
          height="18"
          viewBox="0 0 88 18"
          fill="none"
          className="mt-4 ml-auto block drop-shadow-sm"
        >
          <rect x="0" y="4" width="66" height="10" rx="2" fill="#FF6838" />
          <rect x="0" y="4" width="12" height="10" rx="2" fill="#cbd5e1" />
          <polygon points="66,4 86,9 66,14" fill="#fde68a" />
          <polygon points="80,7.5 86,9 80,10.5" fill="#101114" />
        </svg>
      </m.div>
    </div>
  );
}

export function AuthLayout({
  title,
  subtitle,
  variant = "login",
  eyebrow,
  children,
  footer,
}) {
  const shouldReduceMotion = useReducedMotion();
  const isSignup = variant === "signup";
  const heroHeadline = isSignup ? ["Make a", "study plan."] : ["Pick up where", "you left off."];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-surface text-text-primary relative">
      {/* LEFT PANEL (Desktop ~48% cobalt Blueprint drafting illustration) */}
      <aside className="bp-cobalt-panel relative hidden lg:flex lg:w-[48%] flex-col justify-between overflow-hidden p-10 xl:p-14 border-y-0 border-l-0 border-r border-white/15 rounded-none">
        <div
          aria-hidden="true"
          className="bp-draft-grid pointer-events-none absolute inset-0 opacity-75"
        />
        <div aria-hidden="true" className="pointer-events-none absolute top-6 right-6 bp-crosshair text-white/45" />
        <div aria-hidden="true" className="pointer-events-none absolute bottom-6 left-6 bp-crosshair text-white/45" />

        {/* Brand + Eyes */}
        <div className="relative z-10 flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/30 bg-white/15 text-white">
              <GraduationCap className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="font-display text-lg font-bold tracking-tight text-white">
              AI Study Pal
            </span>
          </Link>
          <EyeFollow className="opacity-95" />
        </div>

        {/* Headline + Artwork */}
        <div className="relative z-10 my-auto py-8 space-y-8">
          <div className="max-w-md">
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-white/75">
              {isSignup ? "BLUEPRINT · NEW WORKSPACE" : "BLUEPRINT · MEMBER ACCESS"}
            </p>
            <h2 className="mt-3 font-display text-4xl xl:text-[3.1rem] font-bold leading-[1.02] tracking-tight text-white">
              {heroHeadline[0]}
              <br />
              {heroHeadline[1]}
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-white/80 max-w-sm">
              {isSignup
                ? "Organize syllabi, lecture notes, past papers, and adaptive revision into one calm drafting workspace."
                : "Return to your syllabus gaps, weak concepts, study schedule, and AI Mentor right where you stopped."}
            </p>
          </div>

          {isSignup ? (
            <SignupArtwork reduced={shouldReduceMotion} />
          ) : (
            <LoginArtwork reduced={shouldReduceMotion} />
          )}
        </div>

        {/* Footer Security Guarantee */}
        <div className="relative z-10 flex items-center gap-2.5 border-t border-white/20 pt-5 text-xs text-white/80">
          <ShieldCheck className="h-4 w-4 shrink-0 text-[#ff9f7d]" aria-hidden="true" />
          <span>HttpOnly session cookies, CSRF protection, and strict per-user data isolation.</span>
        </div>
      </aside>

      {/* RIGHT PANEL (Desktop ~52% clean paper form surface; Mobile form-first) */}
      <main className="relative flex flex-1 flex-col justify-between bg-surface-elevated px-5 py-6 sm:px-10 lg:px-14 lg:py-8">
        {/* Top Row: Back Home + DayNightToggle */}
        <div className="flex items-center justify-between gap-3">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-text-muted hover:text-text-primary transition"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Home
          </Link>

          <DayNightToggle compact />
        </div>

        {/* Mobile Compact Branded Cobalt Banner */}
        <div className="mt-5 mb-2 flex items-center justify-between rounded-2xl bp-cobalt-panel px-4 py-3 lg:hidden">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/30 bg-white/15 text-white">
              <GraduationCap className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="font-display text-sm font-bold text-white leading-tight">
                AI Study Pal
              </p>
              <p className="text-[11px] text-white/80 truncate">
                {heroHeadline.join(" ")}
              </p>
            </div>
          </div>
          <span className="font-mono text-[10px] uppercase tracking-wider text-white/75">V2</span>
        </div>

        {/* Centered Form Container */}
        <div className="mx-auto my-auto w-full max-w-[420px] py-6">
          <m.div
            initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
          >
            <header className="mb-7">
              {eyebrow && (
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-accent-text">
                  {eyebrow}
                </p>
              )}
              <h1 className="mt-1.5 font-display text-3xl font-bold tracking-tight text-text-primary">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-2 text-sm text-text-muted">{subtitle}</p>
              )}
            </header>

            {children}

            {footer && (
              <footer className="mt-6 border-t border-border-token pt-5 text-center text-sm text-text-muted">
                {footer}
              </footer>
            )}
          </m.div>
        </div>

        <p className="text-center text-[11px] text-text-muted lg:text-left">
          Offline-first academic intelligence · Optional Gemini opt-in
        </p>
      </main>
    </div>
  );
}
