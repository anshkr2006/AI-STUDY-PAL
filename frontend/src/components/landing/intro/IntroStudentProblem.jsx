import { BookOpen, FileSpreadsheet, FileText, Layers } from "lucide-react";

const PROBLEM_DOCS = [
  {
    id: "notes",
    badge: "NOTES",
    title: "Lecture Notes",
    meta: "38 pages · definitions & examples",
    accent: "#0f766e",
    icon: BookOpen,
    scatter: { x: -84, y: -36, r: -9 },
    stack: { x: -18, y: -12, r: -3 },
  },
  {
    id: "syllabus",
    badge: "SYLLABUS",
    title: "University Syllabus",
    meta: "5 units · 28 exam topics",
    accent: "var(--bp-primary)",
    icon: FileSpreadsheet,
    scatter: { x: 86, y: -44, r: 8 },
    stack: { x: -6, y: -4, r: -1 },
  },
  {
    id: "pyq",
    badge: "PYQ",
    title: "Previous Year Papers",
    meta: "4 papers · repeated clusters",
    accent: "var(--bp-orange)",
    icon: FileText,
    scatter: { x: -72, y: 44, r: 7 },
    stack: { x: 6, y: 4, r: 1.5 },
  },
  {
    id: "revision",
    badge: "REVISION",
    title: "Revision Notes",
    meta: "Quick formulas & key rules",
    accent: "#0284c7",
    icon: Layers,
    scatter: { x: 78, y: 40, r: -7 },
    stack: { x: 18, y: 12, r: 3.5 },
  },
];

export function IntroStudentProblem() {
  return (
    <section
      data-scene="problem"
      aria-label="Organizing scattered study materials"
      className="ci-scene"
    >
      <div className="mx-auto grid w-full max-w-5xl grid-cols-1 items-center gap-8 lg:grid-cols-12 lg:gap-10">
        {/* Left: Sequential Problem Statements */}
        <div className="lg:col-span-6 space-y-3 text-center lg:text-left">
          <div className="space-y-2">
            <p
              className="ci-problem-line bp-display text-[clamp(1.65rem,4vw,2.75rem)] font-bold"
              style={{ color: "var(--bp-heading)" }}
            >
              Too many PDFs.
            </p>
            <p
              className="ci-problem-line bp-display text-[clamp(1.65rem,4vw,2.75rem)] font-bold"
              style={{ color: "var(--bp-heading)" }}
            >
              Too little time.
            </p>
            <p
              className="ci-problem-line bp-display text-[clamp(1.5rem,3.5vw,2.35rem)] font-bold"
              style={{ color: "var(--bp-text-muted)" }}
            >
              What should you study next?
            </p>
          </div>

          <p
            className="ci-problem-resolve pt-3 text-xl font-bold tracking-tight sm:text-2xl"
            style={{ color: "var(--bp-heading)" }}
          >
            Let&apos;s make it{" "}
            <span style={{ color: "var(--bp-primary)" }}>clear.</span>
          </p>
        </div>

        {/* Right: Scattered -> Organized Academic Stack */}
        <div className="lg:col-span-6 flex items-center justify-center">
          <div className="relative h-[220px] w-full max-w-[340px] sm:h-[260px] sm:max-w-[390px]">
            {PROBLEM_DOCS.map((doc, idx) => {
              const Icon = doc.icon;
              return (
                <div
                  key={doc.id}
                  data-doc-index={idx}
                  data-scatter-x={doc.scatter.x}
                  data-scatter-y={doc.scatter.y}
                  data-scatter-r={doc.scatter.r}
                  data-stack-x={doc.stack.x}
                  data-stack-y={doc.stack.y}
                  data-stack-r={doc.stack.r}
                  className="ci-problem-doc ci-card absolute inset-x-4 top-1/2 -translate-y-1/2 rounded-2xl p-4 sm:inset-x-6"
                  style={{ zIndex: idx + 1 }}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <span
                        className="inline-block rounded-full px-2.5 py-0.5 text-[10px] font-bold tracking-wider uppercase"
                        style={{
                          backgroundColor: "var(--bp-primary-soft)",
                          color: doc.accent,
                        }}
                      >
                        {doc.badge}
                      </span>
                      <h3
                        className="mt-2 truncate font-display text-sm font-bold sm:text-base"
                        style={{ color: "var(--bp-heading)" }}
                      >
                        {doc.title}
                      </h3>
                      <p
                        className="mt-0.5 truncate text-xs"
                        style={{ color: "var(--bp-text-muted)" }}
                      >
                        {doc.meta}
                      </p>
                    </div>
                    <span
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border"
                      style={{
                        borderColor: "var(--bp-border)",
                        color: doc.accent,
                        backgroundColor: "var(--bp-bg)",
                      }}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
