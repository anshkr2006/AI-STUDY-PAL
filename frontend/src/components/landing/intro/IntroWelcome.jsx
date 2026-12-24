import { GraduationCap } from "lucide-react";

export function IntroWelcome() {
  return (
    <section
      data-scene="welcome"
      aria-label="Welcome to AI Study Pal"
      className="ci-scene"
    >
      <div className="mx-auto flex w-full max-w-4xl flex-col items-center text-center">
        <div
          className="ci-welcome-logo mb-6 flex h-16 w-16 items-center justify-center rounded-2xl shadow-[0_14px_34px_-12px_rgba(7,61,243,0.5)] sm:h-20 sm:w-20"
          style={{ backgroundColor: "var(--bp-primary)", color: "#ffffff" }}
        >
          <GraduationCap className="h-8 w-8 sm:h-10 sm:w-10" aria-hidden="true" />
        </div>

        <h1 className="bp-display text-[clamp(2.35rem,6vw,4.75rem)] font-bold tracking-tight">
          <span className="ci-mask">
            <span className="ci-welcome-line block" style={{ color: "var(--bp-heading)" }}>
              Welcome to
            </span>
          </span>
          <span className="ci-mask mt-1">
            <span className="ci-welcome-line block" style={{ color: "var(--bp-primary)" }}>
              AI Study Pal.
            </span>
          </span>
        </h1>

        <p
          className="ci-welcome-sub mt-5 max-w-lg text-base font-medium sm:text-xl"
          style={{ color: "var(--bp-text-muted)" }}
        >
          Your personal academic companion.
        </p>
      </div>
    </section>
  );
}
