import { BookOpenCheck, CheckCircle2, Layers, Sparkles, Target } from "lucide-react";

const SHOWCASE_GROUPS = [
  {
    id: "organize",
    tag: "GROUP A · ORGANIZE & ANALYZE",
    items: ["Study Materials", "Syllabus Analyzer", "PYQ Analyzer", "Page-cited evidence"],
  },
  {
    id: "practise",
    tag: "GROUP B · PRACTISE & IMPROVE",
    items: ["Adaptive Practice", "Mistake Notebook", "Smart Revision", "AI Viva"],
  },
  {
    id: "plan",
    tag: "GROUP C · PLAN & PREPARE",
    items: ["Study Planner", "Exam Priorities", "Mock Exam Simulator", "Exam Readiness", "AI Mentor"],
  },
];

export function IntroProductShowcase() {
  return (
    <section
      data-scene="showcase"
      aria-label="AI Study Pal capabilities showcase"
      className="ci-scene"
    >
      <div className="mx-auto w-full max-w-5xl">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p
              className="text-[11px] font-bold tracking-wider uppercase"
              style={{ color: "var(--bp-primary)" }}
            >
              Built for University Exam Prep
            </p>
            <h2
              className="font-display text-lg font-bold sm:text-2xl"
              style={{ color: "var(--bp-heading)" }}
            >
              Every step connected by evidence.
            </h2>
          </div>

          <span
            className="rounded-full border px-2.5 py-0.5 text-[11px] font-semibold"
            style={{
              borderColor: "var(--bp-border-strong)",
              backgroundColor: "var(--bp-surface)",
              color: "var(--bp-text-muted)",
            }}
          >
            Demo data
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
          {/* GROUP A — Organize and Analyze */}
          <article className="ci-showcase-group ci-card max-md:col-start-1 max-md:row-start-1 rounded-2xl p-3.5 sm:p-4 flex flex-col justify-between gap-3">
            <div>
              <span
                className="inline-block text-[10px] font-bold tracking-wider uppercase"
                style={{ color: "var(--bp-primary)" }}
              >
                {SHOWCASE_GROUPS[0].tag}
              </span>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {SHOWCASE_GROUPS[0].items.map((label) => (
                  <span
                    key={label}
                    className="rounded-full border px-2 py-0.5 text-[11px] font-medium"
                    style={{
                      borderColor: "var(--bp-border)",
                      color: "var(--bp-text)",
                    }}
                  >
                    {label}
                  </span>
                ))}
              </div>
            </div>

            <div
              className="rounded-xl border p-3 space-y-2"
              style={{
                borderColor: "var(--bp-border)",
                backgroundColor: "var(--bp-bg)",
              }}
            >
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold flex items-center gap-1.5" style={{ color: "var(--bp-heading)" }}>
                  <BookOpenCheck className="h-3.5 w-3.5" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                  Syllabus Coverage
                </span>
                <span className="font-bold" style={{ color: "var(--bp-primary)" }}>78%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-500/20">
                <div
                  className="ci-showcase-cov-bar h-full origin-left rounded-full"
                  style={{ width: "78%", backgroundColor: "var(--bp-primary)", transform: "scaleX(0)" }}
                />
              </div>
              <div
                className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-[11px]"
                style={{ backgroundColor: "var(--bp-orange-soft)", color: "var(--bp-orange)" }}
              >
                <span className="font-semibold truncate">Mealy State Machine Design</span>
                <span className="shrink-0 font-bold uppercase">Missing</span>
              </div>
            </div>
          </article>

          {/* GROUP B — Practise and Improve */}
          <article className="ci-showcase-group ci-card max-md:col-start-1 max-md:row-start-1 rounded-2xl p-3.5 sm:p-4 flex flex-col justify-between gap-3">
            <div>
              <span
                className="inline-block text-[10px] font-bold tracking-wider uppercase"
                style={{ color: "#14b8a6" }}
              >
                {SHOWCASE_GROUPS[1].tag}
              </span>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {SHOWCASE_GROUPS[1].items.map((label) => (
                  <span
                    key={label}
                    className="rounded-full border px-2 py-0.5 text-[11px] font-medium"
                    style={{
                      borderColor: "var(--bp-border)",
                      color: "var(--bp-text)",
                    }}
                  >
                    {label}
                  </span>
                ))}
              </div>
            </div>

            <div
              className="rounded-xl border p-3 space-y-2"
              style={{
                borderColor: "var(--bp-border)",
                backgroundColor: "var(--bp-bg)",
              }}
            >
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold flex items-center gap-1.5" style={{ color: "var(--bp-heading)" }}>
                  <Target className="h-3.5 w-3.5" style={{ color: "#14b8a6" }} aria-hidden="true" />
                  Adaptive Retry
                </span>
                <span
                  className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold"
                  style={{ backgroundColor: "rgba(20, 184, 166, 0.14)", color: "#14b8a6" }}
                >
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Corrected
                </span>
              </div>
              <p className="text-[11px] leading-snug" style={{ color: "var(--bp-text-muted)" }}>
                DRAM leaks capacitor charge and needs periodic refresh; SRAM latches retain bits.
              </p>
              <div
                className="flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-[11px]"
                style={{ borderColor: "var(--bp-border)", backgroundColor: "var(--bp-surface)" }}
              >
                <span className="flex items-center gap-1.5 font-medium" style={{ color: "var(--bp-heading)" }}>
                  <Layers className="h-3 w-3" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                  SM-2 Flashcard
                </span>
                <span style={{ color: "var(--bp-text-muted)" }}>Notes U2 · p. 6</span>
              </div>
            </div>
          </article>

          {/* GROUP C — Plan and Prepare (Readiness Ring) */}
          <article className="ci-showcase-group ci-card max-md:col-start-1 max-md:row-start-1 rounded-2xl p-3.5 sm:p-4 flex flex-col justify-between gap-3">
            <div>
              <span
                className="inline-block text-[10px] font-bold tracking-wider uppercase"
                style={{ color: "var(--bp-orange)" }}
              >
                {SHOWCASE_GROUPS[2].tag}
              </span>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {SHOWCASE_GROUPS[2].items.map((label) => (
                  <span
                    key={label}
                    className="rounded-full border px-2 py-0.5 text-[11px] font-medium"
                    style={{
                      borderColor: "var(--bp-border)",
                      color: "var(--bp-text)",
                    }}
                  >
                    {label}
                  </span>
                ))}
              </div>
            </div>

            <div
              className="rounded-xl border p-3 flex items-center gap-3"
              style={{
                borderColor: "var(--bp-border)",
                backgroundColor: "var(--bp-bg)",
              }}
            >
              <div className="relative h-16 w-16 shrink-0">
                <svg viewBox="0 0 64 64" className="h-full w-full -rotate-90" aria-hidden="true">
                  <circle
                    cx="32"
                    cy="32"
                    r="26"
                    fill="none"
                    stroke="var(--bp-border-strong)"
                    strokeWidth="6"
                  />
                  <circle
                    className="ci-showcase-ring"
                    cx="32"
                    cy="32"
                    r="26"
                    fill="none"
                    stroke="var(--bp-primary)"
                    strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray="163.36"
                    strokeDashoffset="163.36"
                  />
                </svg>
                <span
                  className="absolute inset-0 flex items-center justify-center text-xs font-bold"
                  style={{ color: "var(--bp-heading)" }}
                >
                  66.7%
                </span>
              </div>

              <div className="min-w-0 space-y-1">
                <p className="text-xs font-bold flex items-center gap-1" style={{ color: "var(--bp-heading)" }}>
                  <Sparkles className="h-3 w-3 shrink-0" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                  10 of 15 topics assessed
                </p>
                <p className="text-[10px]" style={{ color: "var(--bp-text-muted)" }}>
                  66.7% syllabus breadth (not predicted score)
                </p>
                <div className="flex flex-wrap gap-x-2 gap-y-0.5 text-[10px] font-semibold">
                  <span style={{ color: "#10b981" }}>5 Strong</span>
                  <span style={{ color: "#f59e0b" }}>3 Developing</span>
                  <span style={{ color: "#fb7185" }}>2 Weak</span>
                  <span style={{ color: "var(--bp-text-muted)" }}>5 Unassessed</span>
                </div>
              </div>
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}
