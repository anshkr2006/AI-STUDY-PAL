export function IntroFinalReveal() {
  return (
    <section
      data-scene="statement"
      aria-label="Study with a plan"
      className="ci-scene"
    >
      <div className="mx-auto flex w-full max-w-4xl flex-col items-center text-center">
        <div className="ci-final-pre space-y-1.5 mb-5">
          <p
            className="ci-final-pre-line font-display text-xl font-semibold sm:text-3xl"
            style={{ color: "var(--bp-text-muted)" }}
          >
            Less guessing.
          </p>
          <p
            className="ci-final-pre-line font-display text-xl font-semibold sm:text-3xl"
            style={{ color: "var(--bp-heading)" }}
          >
            More learning.
          </p>
        </div>

        <div className="ci-final-hero">
          <h2 className="bp-display text-[3.1rem] font-bold sm:text-[4.6rem] lg:text-[5.25rem]">
            <span className="block" style={{ color: "var(--bp-heading)" }}>
              Study with
            </span>
            <span className="block" style={{ color: "var(--bp-primary)" }}>
              a plan.
            </span>
          </h2>
        </div>
      </div>
    </section>
  );
}
