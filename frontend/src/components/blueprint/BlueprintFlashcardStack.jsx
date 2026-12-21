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
        {/* CARD 3 (Bottom) — Solid Royal Blue Card with layered paper edge thickness */}
        <div
          className="bp-card-back absolute inset-0 rounded-[22px] border border-white/25 p-5 text-white"
          style={{
            background: "linear-gradient(145deg, #0b45ff 0%, #073DF3 48%, #0528a8 100%)",
            boxShadow:
              "0 3px 0 #04218a, 0 6px 0 #03196b, 0 34px 64px -22px rgba(7,61,243,0.52), 0 12px 24px -10px rgba(8,13,28,0.28)",
            transform: "translate3d(-34px, 38px, -48px) rotate(-10.5deg)",
          }}
        >
          <div className="bp-draft-grid pointer-events-none absolute inset-0 rounded-[22px] opacity-35" />
          <div className="pointer-events-none absolute inset-x-0 top-0 h-px rounded-t-[22px] bg-white/35" />
          <div className="relative flex h-full flex-col justify-between">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.18em] text-white/85">
              <span>Unit 04</span>
              <span>PYQ · 3×</span>
            </div>
            <div>
              <p className="font-display text-xl font-bold tracking-tight text-white">
                Revision Queue
              </p>
              <p className="mt-1 text-xs text-white/80">
                SM-2 adaptive recall scheduled
              </p>
            </div>
          </div>
        </div>

        {/* CARD 2 (Middle) — White Ruled Sheet with Orange Index Tab & stacked paper edge */}
        <div
          className="bp-card-mid bp-ruled-card absolute inset-0 rounded-[22px] p-5"
          style={{
            boxShadow:
              "0 2px 0 #e6ecf8, 0 4px 0 #d5dff2, 0 28px 54px -24px rgba(7,61,243,0.26), 0 10px 22px -10px rgba(16,17,20,0.14)",
            transform: "translate3d(-14px, 18px, -18px) rotate(-4.8deg)",
          }}
        >
          {/* Orange stitched index tab */}
          <div
            aria-hidden="true"
            className="absolute -top-4 right-9 flex h-5.5 items-center rounded-t-lg border border-b-0 border-white/35 px-3.5 text-[10px] font-bold uppercase tracking-wider text-white shadow-[0_-4px_10px_-4px_rgba(255,104,56,0.45)]"
            style={{ background: "linear-gradient(180deg, #ff7b50 0%, #FF6838 100%)" }}
          >
            Notes
          </div>

          <div className="flex h-full flex-col justify-between pl-7">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#FF6838]">
                Mechanics · Ch. 2
              </span>
              <span className="font-mono text-[10px] font-medium text-[#526078]">p. 14</span>
            </div>
            <div className="space-y-2.5 text-[12px] font-medium text-[#1e293b]">
              <p>• Conservation of Momentum</p>
              <p>• Work–Energy Theorem</p>
              <p>• Wave–Particle Duality</p>
            </div>
            <div className="flex items-center justify-between text-[11px] font-semibold text-[#073DF3]">
              <span>K = ½mv²</span>
              <span className="font-mono text-[10px] text-[#526078]">FIG. 02</span>
            </div>
          </div>
        </div>

        {/* CARD 1 (Top) — Textured White Paper Physics Card with Realistic Blue Binder Clip & Paper Thickness */}
        <div
          className="bp-card-front bp-paper-card bp-float-card absolute inset-0 rounded-[22px] p-5 sm:p-6"
          style={{
            boxShadow:
              "0 2px 0 #eef2fb, 0 4px 0 #dce4f5, 0 6px 0 #cad5ec, 0 38px 72px -26px rgba(7,61,243,0.34), 0 14px 28px -12px rgba(16,17,20,0.18), inset 0 1px 0 rgba(255,255,255,0.98)",
            transform: "translate3d(12px, -8px, 28px) rotate(2.4deg)",
          }}
        >
          {/* Cast shadow beneath binder clip onto card paper */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-0 left-1/2 h-4 w-14 -translate-x-1/2 rounded-b-full bg-[#073DF3]/18 blur-[4px]"
          />

          {/* Realistic Blue Binder Clip */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-6.5 left-1/2 -translate-x-1/2 drop-shadow-[0_6px_8px_rgba(7,61,243,0.28)]"
          >
            <svg width="68" height="48" viewBox="0 0 68 48" fill="none">
              {/* Silver wire handle loop */}
              <path
                d="M20 22V9a14 14 0 0 1 28 0v13"
                stroke="#64748b"
                strokeWidth="3.6"
                strokeLinecap="round"
              />
              <path
                d="M22.5 22V10a11.5 11.5 0 0 1 23 0v12"
                stroke="#e2e8f0"
                strokeWidth="1.3"
                strokeLinecap="round"
              />
              {/* Back clip flange */}
              <rect x="10" y="19" width="48" height="24" rx="6" fill="#0428a3" />
              {/* Royal blue clamped body */}
              <rect x="8" y="18" width="52" height="23" rx="6" fill="#073DF3" />
              <rect x="8" y="18" width="52" height="7" rx="3.5" fill="#3263ff" />
              <path d="M13 37h42" stroke="#042288" strokeWidth="2.4" strokeLinecap="round" />
              {/* Side grip ridges */}
              <circle cx="13" cy="29" r="1.3" fill="rgba(255,255,255,0.4)" />
              <circle cx="55" cy="29" r="1.3" fill="rgba(255,255,255,0.4)" />
              {/* Subtle specular highlight */}
              <rect x="16" y="21.5" width="18" height="2.4" rx="1.2" fill="rgba(255,255,255,0.5)" />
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
              <div className="flex flex-col items-end gap-1">
                <span
                  className="rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider"
                  style={{ backgroundColor: "rgba(255,104,56,0.12)", color: "#FF6838" }}
                >
                  Core
                </span>
                <span className="font-mono text-[9px] font-medium tracking-wider text-[#526078]/80">
                  FIG. 01
                </span>
              </div>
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
                {/* Subtle technical leader line */}
                <path d="M186 52l14-14h14" stroke="#526078" strokeWidth="1" opacity="0.5" fill="none" />
                <text x="195" y="34" fill="#526078" fontSize="9" fontFamily="monospace">e⁻</text>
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
