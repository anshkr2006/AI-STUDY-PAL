import { useEffect, useRef } from "react";

/**
 * Dimensional stack of three individually controllable floating academic flashcards.
 * - Uses CSS 3D perspective + requestAnimationFrame pointer parallax (no React re-renders per mousemove).
 * - Exposes .bp-card-back, .bp-card-mid, and .bp-card-front for GSAP ScrollTrigger layer separation.
 * - Respects prefers-reduced-motion and disables pointer tracking on touch-only devices.
 */
export function BlueprintFlashcardStack({ className = "" }) {
  const stageRef = useRef(null);
  const tiltRef = useRef(null);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const isTouchOnly =
      typeof window !== "undefined" &&
      window.matchMedia?.("(pointer: coarse)").matches &&
      !window.matchMedia?.("(pointer: fine)").matches;

    if (prefersReduced || isTouchOnly) return undefined;

    let rafId = 0;
    let destroyed = false;
    const target = { rx: 0, ry: 0 };
    const current = { rx: 0, ry: 0 };

    const animate = () => {
      rafId = 0;
      if (destroyed || document.hidden) return;
      current.rx += (target.rx - current.rx) * 0.1;
      current.ry += (target.ry - current.ry) * 0.1;
      if (tiltRef.current) {
        tiltRef.current.style.transform = `perspective(1100px) rotateX(${current.rx.toFixed(2)}deg) rotateY(${current.ry.toFixed(2)}deg)`;
      }
      if (
        Math.abs(target.rx - current.rx) > 0.04 ||
        Math.abs(target.ry - current.ry) > 0.04
      ) {
        rafId = window.requestAnimationFrame(animate);
      }
    };

    const schedule = () => {
      if (!rafId && !destroyed && !document.hidden) {
        rafId = window.requestAnimationFrame(animate);
      }
    };

    const onMove = (e) => {
      const stage = stageRef.current;
      if (!stage) return;
      const rect = stage.getBoundingClientRect();
      const nx = (e.clientX - (rect.left + rect.width / 2)) / Math.max(1, rect.width / 2);
      const ny = (e.clientY - (rect.top + rect.height / 2)) / Math.max(1, rect.height / 2);
      target.ry = Math.max(-1, Math.min(1, nx)) * 6.5;
      target.rx = Math.max(-1, Math.min(1, -ny)) * 5.2;
      schedule();
    };

    const onLeave = () => {
      target.rx = 0;
      target.ry = 0;
      schedule();
    };

    const onVisibility = () => {
      if (document.hidden && rafId) {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
      }
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    document.documentElement.addEventListener("pointerleave", onLeave);
    window.addEventListener("blur", onLeave);
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      destroyed = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      window.removeEventListener("blur", onLeave);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  return (
    <div
      ref={stageRef}
      className={`relative mx-auto flex h-[340px] w-full max-w-[480px] items-center justify-center sm:h-[400px] lg:h-[430px] select-none ${className}`}
      aria-label="Illustration of three floating academic flashcards featuring Physics formulas and an atom diagram"
      role="img"
    >
      {/* Subtle blueprint drafting crosshair behind cards */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-2 -right-1 bp-crosshair text-[var(--bp-primary)] opacity-45"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-2 left-0 bp-crosshair text-[var(--bp-orange)] opacity-60"
      />

      {/* Ambient ground shadow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-6 left-1/2 h-10 w-[72%] -translate-x-1/2 rounded-full bg-[#073DF3]/20 blur-2xl"
      />

      <div
        ref={tiltRef}
        className="relative h-[265px] w-[300px] sm:h-[296px] sm:w-[372px]"
        style={{ transformStyle: "preserve-3d", willChange: "transform" }}
      >
        {/* CARD 3 (Bottom) — Solid Royal Blue Card */}
        <div
          className="bp-card-back absolute inset-0 rounded-[22px] border border-white/20 p-5 text-white shadow-[0_28px_56px_-20px_rgba(7,61,243,0.48)]"
          style={{
            background: "linear-gradient(135deg, #073DF3 0%, #0932c9 65%, #06229a 100%)",
            transform: "translate3d(-30px, 34px, -40px) rotate(-10deg)",
          }}
        >
          <div className="bp-draft-grid pointer-events-none absolute inset-0 rounded-[22px] opacity-35" />
          <div className="relative flex h-full flex-col justify-between">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.18em] text-white/80">
              <span>Unit 04</span>
              <span>PYQ · 3×</span>
            </div>
            <div>
              <p className="font-display text-xl font-bold tracking-tight text-white">
                Revision Queue
              </p>
              <p className="mt-1 text-xs text-white/75">
                SM-2 adaptive recall scheduled
              </p>
            </div>
          </div>
        </div>

        {/* CARD 2 (Middle) — White Ruled Sheet with Orange Index Tab */}
        <div
          className="bp-card-mid bp-ruled-card absolute inset-0 rounded-[22px] p-5"
          style={{
            transform: "translate3d(-12px, 16px, -16px) rotate(-4.5deg)",
          }}
        >
          {/* Orange index tab */}
          <div
            aria-hidden="true"
            className="absolute -top-3.5 right-10 flex h-5 items-center rounded-t-lg px-3 text-[10px] font-bold uppercase tracking-wider text-white shadow-sm"
            style={{ backgroundColor: "#FF6838" }}
          >
            Notes
          </div>

          <div className="flex h-full flex-col justify-between pl-7">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#FF6838]">
                Mechanics · Ch. 2
              </span>
              <span className="text-[11px] font-medium text-[#526078]">p. 14</span>
            </div>
            <div className="space-y-2.5 text-[12px] font-medium text-[#1e293b]">
              <p>• Conservation of Momentum</p>
              <p>• Work–Energy Theorem</p>
              <p>• Wave–Particle Duality</p>
            </div>
            <div className="text-[11px] font-semibold text-[#073DF3]">
              K = ½mv²
            </div>
          </div>
        </div>

        {/* CARD 1 (Top) — Textured White Paper Physics Card with Realistic Blue Binder Clip */}
        <div
          className="bp-card-front bp-paper-card bp-float-card absolute inset-0 rounded-[22px] p-5 sm:p-6"
          style={{
            transform: "translate3d(10px, -6px, 24px) rotate(2.5deg)",
          }}
        >
          {/* Realistic Blue Binder Clip */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-6 left-1/2 -translate-x-1/2"
          >
            <svg width="62" height="44" viewBox="0 0 62 44" fill="none">
              {/* Silver wire handle loop */}
              <path
                d="M19 20V8a12 12 0 0 1 24 0v12"
                stroke="#94a3b8"
                strokeWidth="3.2"
                strokeLinecap="round"
              />
              <path
                d="M21.5 20V9a9.5 9.5 0 0 1 19 0v11"
                stroke="#e2e8f0"
                strokeWidth="1.2"
                strokeLinecap="round"
              />
              {/* Royal blue clamped body */}
              <rect x="8" y="18" width="46" height="22" rx="6" fill="#073DF3" />
              <rect x="8" y="18" width="46" height="6" rx="3" fill="#2c5eff" />
              <path d="M12 36h38" stroke="#0428a3" strokeWidth="2.4" strokeLinecap="round" />
              {/* Subtle specular highlight */}
              <rect x="14" y="21" width="16" height="2.4" rx="1.2" fill="rgba(255,255,255,0.45)" />
            </svg>
          </div>

          <div className="flex h-full flex-col justify-between pt-2">
            {/* Header */}
            <div className="flex items-start justify-between">
              <div>
                <h3
                  className="font-display text-2xl sm:text-[1.75rem] font-bold tracking-tight"
                  style={{ color: "#073DF3" }}
                >
                  Physics
                </h3>
                <p className="text-[11px] font-medium text-[#526078]">
                  Modern &amp; Classical Concepts
                </p>
              </div>
              <span
                className="rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider"
                style={{ backgroundColor: "rgba(255,104,56,0.12)", color: "#FF6838" }}
              >
                Core
              </span>
            </div>

            {/* Accurate Atom Diagram */}
            <div className="flex items-center justify-center py-1">
              <svg viewBox="0 0 220 120" className="h-[112px] w-full max-w-[230px]">
                {/* Orbital rings at 0°, 60°, -60° */}
                <ellipse
                  cx="110"
                  cy="60"
                  rx="76"
                  ry="25"
                  fill="none"
                  stroke="#073DF3"
                  strokeWidth="2.2"
                  opacity="0.88"
                />
                <ellipse
                  cx="110"
                  cy="60"
                  rx="76"
                  ry="25"
                  fill="none"
                  stroke="#073DF3"
                  strokeWidth="2.2"
                  opacity="0.72"
                  transform="rotate(60 110 60)"
                />
                <ellipse
                  cx="110"
                  cy="60"
                  rx="76"
                  ry="25"
                  fill="none"
                  stroke="#073DF3"
                  strokeWidth="2.2"
                  opacity="0.72"
                  transform="rotate(-60 110 60)"
                />
                {/* Electrons */}
                <circle cx="186" cy="60" r="5" fill="#073DF3" />
                <circle cx="72" cy="18" r="4.5" fill="#073DF3" />
                <circle cx="144" cy="100" r="4.5" fill="#073DF3" />
                {/* Nucleus */}
                <circle cx="110" cy="60" r="10.5" fill="#FF6838" />
                <circle cx="106.5" cy="56.5" r="3" fill="rgba(255,255,255,0.65)" />
              </svg>
            </div>

            {/* Factually accurate handwritten-style formulas */}
            <div className="flex items-center justify-between border-t border-[#d7e0f2] pt-2.5 text-[12px] font-semibold tracking-tight text-[#073DF3]">
              <span>E = mc²</span>
              <span>F = ma</span>
              <span>p = mv</span>
              <span className="text-[#526078]">λ = h/p</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
