export function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col lg:flex-row">
      {/* Academic Brand Panel */}
      <aside className="hidden lg:flex lg:w-5/12 xl:w-1/2 flex-col justify-between border-r border-slate-800/80 bg-gradient-to-br from-slate-900 via-slate-950 to-indigo-950/60 p-12">
        <div>
          <div className="inline-flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                <path d="M6 12v5c3 3 9 3 12 0v-5" />
              </svg>
            </div>
            <div>
              <span className="text-lg font-semibold tracking-tight text-white">
                AI Study Pal
              </span>
              <span className="ml-2 rounded-md bg-indigo-500/20 px-2 py-0.5 text-xs font-medium text-indigo-300 border border-indigo-400/20">
                V2
              </span>
            </div>
          </div>

          <div className="mt-16 max-w-md">
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              Academic Intelligence Platform
            </p>
            <h2 className="mt-3 text-3xl font-semibold leading-snug text-white">
              Structured mastery for university coursework and exams.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-slate-400">
              Analyze syllabus coverage against your notes, uncover exam-paper
              patterns, and build an adaptive study plan tailored to your weak
              areas.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 pt-8 border-t border-slate-800/80 text-xs text-slate-400">
          <div className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-4">
            <p className="font-medium text-slate-200">Session Security</p>
            <p className="mt-1 text-slate-400">
              HttpOnly cookies with CSRF protection.
            </p>
          </div>
          <div className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-4">
            <p className="font-medium text-slate-200">University Ready</p>
            <p className="mt-1 text-slate-400">
              Built for focused, distraction-free study.
            </p>
          </div>
        </div>
      </aside>

      {/* Form Container */}
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-12 sm:px-10">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                <path d="M6 12v5c3 3 9 3 12 0v-5" />
              </svg>
            </div>
            <span className="text-base font-semibold text-white">
              AI Study Pal V2
            </span>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-7 sm:p-8 shadow-2xl">
            <header className="mb-6">
              <h1 className="text-2xl font-semibold tracking-tight text-white">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-1.5 text-sm text-slate-400">{subtitle}</p>
              )}
            </header>

            {children}
          </div>

          {footer && (
            <div className="mt-6 text-center text-sm text-slate-400">
              {footer}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
