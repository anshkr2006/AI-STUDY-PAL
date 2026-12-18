import { motion } from "framer-motion";
import { ArrowLeft, BookOpenCheck, GraduationCap, ShieldCheck, Target } from "lucide-react";
import { Link } from "react-router-dom";

export function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-screen bg-[#080B14] text-[#F8FAFC] flex flex-col lg:flex-row">
      {/* Left Split-Screen Academic Visual Panel */}
      <aside className="relative hidden lg:flex lg:w-5/12 xl:w-1/2 flex-col justify-between overflow-hidden border-r border-slate-800/80 bg-[#0D1220] p-12">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="aurora-layer absolute -top-24 -left-12 h-80 w-96 rounded-full bg-[#6366F1]/20 blur-3xl" />
          <div className="aurora-layer absolute bottom-0 right-0 h-72 w-72 rounded-full bg-[#A78BFA]/15 blur-3xl" />
        </div>

        <div className="relative">
          <Link to="/" className="inline-flex items-center gap-2.5 group">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#6366F1] text-white shadow-sm shadow-indigo-500/30">
              <GraduationCap className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="font-display text-lg font-bold tracking-tight text-white">
              AI Study Pal
            </span>
            <span className="rounded-md border border-[#6366F1]/30 bg-[#6366F1]/15 px-2 py-0.5 text-[11px] font-semibold text-[#A78BFA]">
              V2
            </span>
          </Link>

          <div className="mt-16 max-w-md">
            <p className="text-xs font-semibold uppercase tracking-widest text-[#A78BFA]">
              Adaptive Academic Intelligence
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold leading-snug text-white">
              Know what to study next, backed by your own notes.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[#A1A9BC]">
              Analyze syllabus coverage against your lecture materials, uncover past-paper patterns, and build a prerequisite-ordered exam plan.
            </p>

            <div className="mt-8 space-y-3">
              <div className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-[#111827]/80 p-3.5">
                <BookOpenCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#6366F1]" aria-hidden="true" />
                <div className="text-xs">
                  <p className="font-semibold text-white">Page-Cited Syllabus Gap Analysis</p>
                  <p className="mt-0.5 text-[#A1A9BC]">Separates assignment mentions from explanatory notes.</p>
                </div>
              </div>
              <div className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-[#111827]/80 p-3.5">
                <Target className="mt-0.5 h-4 w-4 shrink-0 text-[#34D399]" aria-hidden="true" />
                <div className="text-xs">
                  <p className="font-semibold text-white">Prerequisite Weakness Detection</p>
                  <p className="mt-0.5 text-[#A1A9BC]">Pinpoints foundational gaps before advanced topics.</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="relative flex items-center gap-3 pt-6 border-t border-slate-800/80 text-xs text-[#A1A9BC]">
          <ShieldCheck className="h-4 w-4 shrink-0 text-[#34D399]" aria-hidden="true" />
          <span>HttpOnly session cookies, CSRF protection, and strict per-user data isolation.</span>
        </div>
      </aside>

      {/* Right Authentication Form Container */}
      <main className="flex flex-1 flex-col items-center justify-center px-5 py-10 sm:px-10">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
          className="w-full max-w-md"
        >
          <div className="mb-6 flex items-center justify-between">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-[#A1A9BC] hover:text-white transition"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Home
            </Link>
            <div className="flex items-center gap-2 lg:hidden">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#6366F1] text-white">
                <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              <span className="font-display text-sm font-bold text-white">AI Study Pal V2</span>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-[#111827] p-7 sm:p-8 shadow-2xl shadow-black/30">
            <header className="mb-6">
              <h1 className="font-display text-2xl font-bold tracking-tight text-white">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-1.5 text-sm text-[#A1A9BC]">{subtitle}</p>
              )}
            </header>

            {children}

            {footer && (
              <footer className="mt-6 border-t border-slate-800 pt-5 text-center text-sm text-[#A1A9BC]">
                {footer}
              </footer>
            )}
          </div>
        </motion.div>
      </main>
    </div>
  );
}
