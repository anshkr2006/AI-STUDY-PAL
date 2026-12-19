import { motion, useReducedMotion } from "framer-motion";
import { ArrowLeft, BookOpenCheck, GraduationCap, ShieldCheck, Target } from "lucide-react";
import { Link } from "react-router-dom";
import { fadeUp, scaleIn, staggerContainer } from "../lib/motion";

export function AuthLayout({ title, subtitle, children, footer }) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <div className="min-h-screen text-text-primary flex flex-col lg:flex-row relative">
      {/* Left Split-Screen Brand Panel */}
      <aside className="relative hidden lg:flex lg:w-5/12 xl:w-1/2 flex-col justify-between overflow-hidden border-r border-border-token bg-[var(--glass-bg-subtle)] p-12 backdrop-blur-md">
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="relative"
        >
          <motion.div variants={fadeUp}>
            <Link to="/" className="inline-flex items-center gap-2.5 group">
              <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-accent text-white shadow-[0_10px_28px_-8px_var(--accent-glow)]">
                <GraduationCap className="h-5 w-5" aria-hidden="true" />
              </span>
              <span className="font-display text-lg font-bold tracking-tight text-text-primary">
                AI Study Pal
              </span>
              <span className="rounded-full border border-accent/30 bg-accent-soft px-2.5 py-0.5 text-[11px] font-semibold text-accent">
                V2
              </span>
            </Link>
          </motion.div>

          <div className="mt-14 max-w-md space-y-4">
            <motion.p
              variants={fadeUp}
              className="text-xs font-semibold uppercase tracking-widest text-accent"
            >
              Adaptive Academic Intelligence
            </motion.p>
            <motion.h2
              variants={fadeUp}
              className="font-display text-3xl xl:text-4xl font-bold leading-tight text-text-primary"
            >
              Know what to study next, backed by your own notes.
            </motion.h2>
            <motion.p
              variants={fadeUp}
              className="text-sm leading-relaxed text-text-muted"
            >
              Analyze syllabus coverage against your lecture materials, uncover past-paper patterns, and build a prerequisite-ordered exam plan.
            </motion.p>
          </div>

          {/* Floating decorative glass cards with gentle y-axis loop */}
          <div className="mt-10 max-w-md space-y-3.5">
            <motion.div
              animate={shouldReduceMotion ? undefined : { y: [0, -6, 0] }}
              transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
              className="glass-surface flex items-start gap-3.5 rounded-2xl border-indigo-400/30 bg-indigo-500/12 p-4"
            >
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent-soft text-accent">
                <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="text-xs">
                <p className="font-semibold text-text-primary">Page-Cited Syllabus Gap Analysis</p>
                <p className="mt-0.5 text-text-muted">Separates assignment mentions from explanatory notes.</p>
              </div>
            </motion.div>

            <motion.div
              animate={shouldReduceMotion ? undefined : { y: [0, 6, 0] }}
              transition={{ duration: 7, repeat: Infinity, ease: "easeInOut", delay: 0.6 }}
              className="glass-surface ml-6 flex items-start gap-3.5 rounded-2xl border-violet-400/30 bg-violet-500/12 p-4"
            >
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-500">
                <Target className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="text-xs">
                <p className="font-semibold text-text-primary">Prerequisite Weakness Detection</p>
                <p className="mt-0.5 text-text-muted">Pinpoints foundational gaps before advanced topics.</p>
              </div>
            </motion.div>
          </div>
        </motion.div>

        <div className="relative flex items-center gap-3 pt-6 border-t border-border-token text-xs text-text-muted">
          <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-500" aria-hidden="true" />
          <span>HttpOnly session cookies, CSRF protection, and strict per-user data isolation.</span>
        </div>
      </aside>

      {/* Right Authentication Form Container */}
      <main className="flex flex-1 flex-col items-center justify-center px-5 py-10 sm:px-10">
        <div className="w-full max-w-md">
          <div className="mb-6 flex items-center justify-between">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-text-muted hover:text-text-primary transition"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Home
            </Link>
            <div className="flex items-center gap-2 lg:hidden">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-accent text-white">
                <GraduationCap className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="font-display text-sm font-bold text-text-primary">
                AI Study Pal V2
              </span>
            </div>
          </div>

          <motion.div
            variants={scaleIn}
            initial="hidden"
            animate="visible"
            className="glass-surface-elevated rounded-3xl p-7 sm:p-8"
          >
            <header className="mb-6">
              <h1 className="font-display text-2xl font-bold tracking-tight text-text-primary">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-1.5 text-sm text-text-muted">{subtitle}</p>
              )}
            </header>

            {children}

            {footer && (
              <footer className="mt-6 border-t border-border-token pt-5 text-center text-sm text-text-muted">
                {footer}
              </footer>
            )}
          </motion.div>
        </div>
      </main>
    </div>
  );
}
