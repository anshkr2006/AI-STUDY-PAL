import { ArrowRight, CalendarCheck, CheckCircle2, Compass, FileSearch, HelpCircle, Target } from "lucide-react";

const COMPARISONS = [
  {
    id: "notes",
    common: "Upload study notes",
    pal: "Find syllabus gaps with page-cited evidence",
    icon: FileSearch,
  },
  {
    id: "quiz",
    common: "Take a quiz",
    pal: "Identify weak topics and practise what matters",
    icon: Target,
  },
  {
    id: "score",
    common: "Check your score",
    pal: "Understand mastery, mistakes and exam readiness",
    icon: CheckCircle2,
  },
  {
    id: "schedule",
    common: "Create a study schedule",
    pal: "Build a daily plan around your priorities",
    icon: CalendarCheck,
  },
];

export function IntroComparison() {
  return (
    <>
      {/* Scene 3: What makes us different? */}
      <section
        data-scene="difference"
        aria-label="What makes AI Study Pal different"
        className="ci-scene"
      >
        <div className="mx-auto max-w-3xl text-center">
          <div
            className="ci-diff-badge mb-5 inline-flex items-center gap-2 rounded-full border px-3.5 py-1 text-xs font-semibold tracking-wide"
            style={{
              borderColor: "var(--bp-border-strong)",
              backgroundColor: "var(--bp-surface)",
              color: "var(--bp-text-muted)",
            }}
          >
            <Compass className="h-3.5 w-3.5" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
            <span>Connected Academic Workflow</span>
          </div>

          <h2 className="bp-display text-[clamp(2.35rem,6vw,4.75rem)] font-bold tracking-tight">
            <span className="ci-diff-line block" style={{ color: "var(--bp-heading)" }}>
              What makes us
            </span>
            <span className="ci-diff-line block" style={{ color: "var(--bp-primary)" }}>
              different?
            </span>
          </h2>

          <p
            className="ci-diff-sub mt-5 text-[clamp(1.05rem,2.1vw,1.38rem)] font-medium"
            style={{ color: "var(--bp-text-muted)" }}
          >
            From your syllabus to your next study session.
          </p>
        </div>
      </section>

      {/* Scene 4: Animated Product Differentiation */}
      <section
        data-scene="comparison"
        aria-label="Comparing common study tasks with AI Study Pal"
        className="ci-scene"
      >
        <div className="mx-auto w-full max-w-4xl">
          {/* Desktop Column Headers */}
          <div className="mb-3 hidden grid-cols-12 items-center gap-3 px-2 md:grid">
            <div className="col-span-5 text-xs font-bold tracking-wider uppercase" style={{ color: "var(--bp-text-muted)" }}>
              Common study tasks
            </div>
            <div className="col-span-1" aria-hidden="true" />
            <div className="col-span-6 text-xs font-bold tracking-wider uppercase" style={{ color: "var(--bp-primary)" }}>
              With AI Study Pal
            </div>
          </div>

          {/* Mobile Compact Header */}
          <div className="mb-3 flex items-center justify-between px-1 md:hidden">
            <span className="text-[11px] font-bold tracking-wider uppercase" style={{ color: "var(--bp-text-muted)" }}>
              Common study tasks
            </span>
            <span className="text-[11px] font-bold tracking-wider uppercase" style={{ color: "var(--bp-primary)" }}>
              With AI Study Pal
            </span>
          </div>

          <div className="space-y-2.5 sm:space-y-3">
            {COMPARISONS.map((row) => {
              const Icon = row.icon;
              return (
                <div
                  key={row.id}
                  className="ci-comp-row grid grid-cols-1 items-center gap-2 rounded-2xl border p-2.5 sm:p-3 md:grid-cols-12 md:gap-3"
                  style={{
                    backgroundColor: "var(--bp-surface)",
                    borderColor: "var(--bp-border)",
                  }}
                >
                  {/* Left: Common study task */}
                  <div className="flex items-center gap-2.5 md:col-span-5">
                    <span
                      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border"
                      style={{
                        borderColor: "var(--bp-border)",
                        color: "var(--bp-text-muted)",
                        backgroundColor: "var(--bp-bg)",
                      }}
                    >
                      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    <span
                      className="text-xs font-medium sm:text-sm"
                      style={{ color: "var(--bp-text-muted)" }}
                    >
                      {row.common}
                    </span>
                  </div>

                  {/* Arrow */}
                  <div className="hidden justify-center md:col-span-1 md:flex" aria-hidden="true">
                    <ArrowRight
                      className="ci-comp-arrow h-4 w-4"
                      style={{ color: "var(--bp-primary)" }}
                    />
                  </div>

                  {/* Right: With AI Study Pal */}
                  <div
                    className="flex items-center gap-2.5 rounded-xl border px-3 py-2 md:col-span-6"
                    style={{
                      backgroundColor: "var(--bp-primary-soft)",
                      borderColor: "var(--bp-border-strong)",
                    }}
                  >
                    <span
                      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg"
                      style={{
                        backgroundColor: "rgba(15, 118, 110, 0.14)",
                        color: "#14b8a6",
                      }}
                    >
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    <span
                      className="text-xs font-semibold leading-snug sm:text-sm"
                      style={{ color: "var(--bp-heading)" }}
                    >
                      {row.pal}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>
    </>
  );
}
