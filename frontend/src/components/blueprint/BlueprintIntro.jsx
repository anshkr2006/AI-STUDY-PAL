import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { GraduationCap } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

gsap.registerPlugin(useGSAP);

export const BLUEPRINT_INTRO_KEY = "ai-study-pal-blueprint-intro-seen";

export function shouldShowBlueprintIntro({ isAuthenticated = false } = {}) {
  if (isAuthenticated) return false;
  if (typeof window === "undefined") return false;
  try {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return false;
    }
    return window.sessionStorage.getItem(BLUEPRINT_INTRO_KEY) !== "1";
  } catch {
    return false;
  }
}

export function markBlueprintIntroSeen() {
  try {
    window.sessionStorage.setItem(BLUEPRINT_INTRO_KEY, "1");
  } catch {
    // Ignore storage errors
  }
}

/**
 * Full-screen electric royal-blue Blueprint opening sequence (0-100%).
 * Plays once per browser session for guests; never blocks authenticated users;
 * always skippable and safe under prefers-reduced-motion.
 */
export function BlueprintIntro({ onComplete }) {
  const containerRef = useRef(null);
  const progressBarRef = useRef(null);
  const pctTextRef = useRef(null);
  const finishedRef = useRef(false);
  const [pct, setPct] = useState(0);

  const finish = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    markBlueprintIntroSeen();
    if (typeof onComplete === "function") onComplete();
  }, [onComplete]);

  // Safety fallback so landing page is never trapped
  useEffect(() => {
    const failsafe = window.setTimeout(finish, 4200);
    return () => window.clearTimeout(failsafe);
  }, [finish]);

  useGSAP(
    () => {
      const root = containerRef.current;
      if (!root) return;

      try {
        const counter = { value: 0 };
        const drawTargets = root.querySelectorAll(".bp-draw");
        drawTargets.forEach((el) => {
          try {
            const len = typeof el.getTotalLength === "function" ? el.getTotalLength() : 600;
            gsap.set(el, { strokeDasharray: len, strokeDashoffset: len });
          } catch {
            // Non-geometry SVG element fallback
          }
        });

        const tl = gsap.timeline({
          onComplete: () => {
            finish();
          },
        });

        // Smooth 0-100% animation progress indicator (2.6s total)
        tl.to(
          counter,
          {
            value: 100,
            duration: 2.55,
            ease: "power2.inOut",
            onUpdate: () => {
              const rounded = Math.min(100, Math.round(counter.value));
              setPct(rounded);
              if (pctTextRef.current) {
                pctTextRef.current.textContent = `${String(rounded).padStart(2, "0")}%`;
              }
              if (progressBarRef.current) {
                progressBarRef.current.style.transform = `scaleX(${counter.value / 100})`;
              }
            },
          },
          0
        );

        // 0-20%: Grid, registration crosshairs, and drafting guides appear
        tl.fromTo(
          root.querySelectorAll(".bp-intro-reg"),
          { opacity: 0, scale: 0.7 },
          { opacity: 1, scale: 1, duration: 0.45, stagger: 0.05, ease: "power2.out" },
          0.05
        );

        // 20-45%: SVG outlines of stacked flashcards draw themselves
        tl.to(
          root.querySelectorAll(".bp-draw-card"),
          { strokeDashoffset: 0, duration: 0.65, stagger: 0.08, ease: "power2.inOut" },
          0.42
        );

        // 45-70%: Atom diagram, ruled lines, and measurement annotations draw themselves
        tl.to(
          root.querySelectorAll(".bp-draw-detail"),
          { strokeDashoffset: 0, duration: 0.62, stagger: 0.04, ease: "power1.inOut" },
          0.98
        );
        tl.fromTo(
          root.querySelectorAll(".bp-intro-label"),
          { opacity: 0, y: 6 },
          { opacity: 1, y: 0, duration: 0.4, stagger: 0.06, ease: "power2.out" },
          1.15
        );

        // 70-90%: Flashcards separate into exploded dimensional arrangement
        tl.to(
          root.querySelector(".bp-wire-back"),
          { x: -34, y: 26, rotation: -6, duration: 0.55, ease: "power3.out" },
          1.62
        );
        tl.to(
          root.querySelector(".bp-wire-mid"),
          { x: -8, y: 8, rotation: -2, duration: 0.55, ease: "power3.out" },
          1.62
        );
        tl.to(
          root.querySelector(".bp-wire-front"),
          { x: 24, y: -16, rotation: 3, duration: 0.55, ease: "power3.out" },
          1.62
        );

        // 90-100%: Wireframes fill into paper tint and reveal landing seamlessly
        tl.to(
          root.querySelectorAll(".bp-fill-reveal"),
          { opacity: 1, duration: 0.32, ease: "power2.out" },
          2.12
        );
        tl.to(
          root,
          {
            opacity: 0,
            y: -18,
            duration: 0.36,
            ease: "power2.inOut",
          },
          2.44
        );
      } catch {
        finish();
      }
    },
    { scope: containerRef }
  );

  const overlay = (
    <div
      ref={containerRef}
      role="region"
      aria-label="Blueprint introduction animation"
      data-testid="blueprint-intro"
      className="fixed inset-0 z-[100] flex h-[100dvh] w-full flex-col justify-between overflow-hidden text-white select-none"
      style={{ backgroundColor: "#073DF3" }}
    >
      {/* Fine drafting grid */}
      <div
        aria-hidden="true"
        className="bp-draft-grid pointer-events-none absolute inset-0 opacity-90"
      />

      {/* Corner registration crosshairs */}
      <div aria-hidden="true" className="bp-intro-reg pointer-events-none absolute top-6 left-6 bp-crosshair text-white/60" />
      <div aria-hidden="true" className="bp-intro-reg pointer-events-none absolute top-6 right-6 bp-crosshair text-white/60" />
      <div aria-hidden="true" className="bp-intro-reg pointer-events-none absolute bottom-6 left-6 bp-crosshair text-white/60" />
      <div aria-hidden="true" className="bp-intro-reg pointer-events-none absolute bottom-6 right-6 bp-crosshair text-white/60" />

      {/* Top Bar: White AI Study Pal Logo + Skip Intro */}
      <div className="relative z-10 flex items-center justify-between px-6 py-6 sm:px-10">
        <div className="flex items-center gap-2.5">
          <span
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/35 bg-white/15"
            style={{ color: "#ffffff" }}
          >
            <GraduationCap className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="font-display text-lg font-bold tracking-tight" style={{ color: "#ffffff" }}>
            AI Study Pal
          </span>
        </div>

        <button
          type="button"
          onClick={finish}
          className="rounded-full border border-white/40 bg-white/12 px-4 py-1.5 text-xs font-semibold tracking-wide uppercase backdrop-blur-sm transition hover:bg-white/22 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white cursor-pointer"
          style={{ color: "#ffffff" }}
        >
          Skip Intro
        </button>
      </div>

      {/* Center Stage: Wireframe Flashcards + Atom + Measurement Lines + Counter */}
      <div className="relative z-10 mx-auto grid w-full max-w-6xl grid-cols-1 items-center gap-8 px-6 sm:px-10 lg:grid-cols-12">
        <div className="lg:col-span-7 flex items-center justify-center">
          <svg
            viewBox="0 0 540 360"
            className="w-full max-w-[520px] h-auto overflow-visible"
            aria-hidden="true"
          >
            {/* Technical drafting reference axes */}
            <line className="bp-draw bp-draw-detail" x1="28" y1="322" x2="512" y2="322" stroke="rgba(255,255,255,0.45)" strokeWidth="1" />
            <line className="bp-draw bp-draw-detail" x1="28" y1="42" x2="28" y2="322" stroke="rgba(255,255,255,0.35)" strokeWidth="1" strokeDasharray="4 5" />
            <text className="bp-intro-label" x="34" y="340" fill="rgba(255,255,255,0.72)" fontSize="11" fontFamily="Inter, sans-serif">
              FIG 01 · ADAPTIVE FLASHCARD STACK
            </text>
            <text className="bp-intro-label" x="410" y="340" fill="rgba(255,255,255,0.72)" fontSize="11" fontFamily="Inter, sans-serif">
              SCALE 1 : 1
            </text>

            {/* Back Card (Royal Blue solid on reveal) */}
            <g className="bp-wire-back">
              <rect
                className="bp-fill-reveal"
                x="118"
                y="96"
                width="260"
                height="182"
                rx="16"
                fill="#0a2ec0"
                opacity="0"
              />
              <rect
                className="bp-draw bp-draw-card"
                x="118"
                y="96"
                width="260"
                height="182"
                rx="16"
                fill="none"
                stroke="#ffffff"
                strokeWidth="1.6"
              />
              <rect
                className="bp-draw bp-draw-detail"
                x="332"
                y="84"
                width="30"
                height="12"
                rx="4"
                fill="none"
                stroke="#ff895e"
                strokeWidth="1.6"
              />
            </g>

            {/* Middle Card (White ruled sheet) */}
            <g className="bp-wire-mid">
              <rect
                className="bp-fill-reveal"
                x="136"
                y="80"
                width="260"
                height="182"
                rx="16"
                fill="rgba(255,255,255,0.9)"
                opacity="0"
              />
              <rect
                className="bp-draw bp-draw-card"
                x="136"
                y="80"
                width="260"
                height="182"
                rx="16"
                fill="none"
                stroke="#ffffff"
                strokeWidth="1.8"
              />
              {[118, 146, 174, 202, 230].map((y) => (
                <line
                  key={y}
                  className="bp-draw bp-draw-detail"
                  x1="158"
                  y1={y}
                  x2="372"
                  y2={y}
                  stroke="rgba(255,255,255,0.5)"
                  strokeWidth="1"
                />
              ))}
            </g>

            {/* Front Card (Physics + Atom Diagram) */}
            <g className="bp-wire-front">
              <rect
                className="bp-fill-reveal"
                x="154"
                y="62"
                width="268"
                height="190"
                rx="18"
                fill="#ffffff"
                opacity="0"
              />
              <rect
                className="bp-draw bp-draw-card"
                x="154"
                y="62"
                width="268"
                height="190"
                rx="18"
                fill="none"
                stroke="#ffffff"
                strokeWidth="2"
              />
              {/* Wireframe binder clip with silver loop handles */}
              <path
                className="bp-draw bp-draw-detail"
                d="M272 52V38a16 16 0 0 1 32 0v14"
                fill="none"
                stroke="rgba(255,255,255,0.85)"
                strokeWidth="1.6"
              />
              <rect
                className="bp-draw bp-draw-detail"
                x="262"
                y="48"
                width="52"
                height="22"
                rx="6"
                fill="none"
                stroke="#ffffff"
                strokeWidth="1.8"
              />
              {/* Subtle card thickness edge */}
              <rect
                className="bp-draw bp-draw-detail"
                x="156"
                y="68"
                width="268"
                height="190"
                rx="18"
                fill="none"
                stroke="rgba(255,255,255,0.38)"
                strokeWidth="1"
              />
              {/* Physics atom orbits */}
              <ellipse className="bp-draw bp-draw-detail" cx="288" cy="158" rx="64" ry="22" fill="none" stroke="rgba(255,255,255,0.9)" strokeWidth="1.5" />
              <ellipse className="bp-draw bp-draw-detail" cx="288" cy="158" rx="64" ry="22" fill="none" stroke="rgba(255,255,255,0.9)" strokeWidth="1.5" transform="rotate(60 288 158)" />
              <ellipse className="bp-draw bp-draw-detail" cx="288" cy="158" rx="64" ry="22" fill="none" stroke="rgba(255,255,255,0.9)" strokeWidth="1.5" transform="rotate(-60 288 158)" />
              <circle className="bp-intro-label" cx="288" cy="158" r="6" fill="#ff895e" />
              <text className="bp-intro-label" x="176" y="96" fill="rgba(255,255,255,0.9)" fontSize="14" fontWeight="700" fontFamily="Space Grotesk, sans-serif">
                Physics
              </text>
              <text className="bp-intro-label" x="176" y="230" fill="rgba(255,255,255,0.75)" fontSize="12" fontFamily="Inter, sans-serif">
                E = mc²   ·   F = ma
              </text>
            </g>

            {/* Dimension callout ticks */}
            <line className="bp-draw bp-draw-detail" x1="452" y1="62" x2="452" y2="252" stroke="rgba(255,255,255,0.55)" strokeWidth="1" />
            <line className="bp-draw bp-draw-detail" x1="444" y1="62" x2="460" y2="62" stroke="rgba(255,255,255,0.55)" strokeWidth="1" />
            <line className="bp-draw bp-draw-detail" x1="444" y1="252" x2="460" y2="252" stroke="rgba(255,255,255,0.55)" strokeWidth="1" />
            <text className="bp-intro-label" x="466" y="160" fill="rgba(255,255,255,0.8)" fontSize="10" fontFamily="Inter, sans-serif">
              190px
            </text>
          </svg>
        </div>

        {/* Right Side: Large Blueprint Intro Progress Counter */}
        <div className="lg:col-span-5 flex flex-col items-start lg:items-end text-left lg:text-right">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-white/75">
            Drafting Study Blueprint
          </p>
          <p
            ref={pctTextRef}
            data-testid="blueprint-intro-percent"
            className="mt-2 font-display text-7xl sm:text-8xl lg:text-[7.5rem] font-bold leading-none tracking-tighter tabular-nums"
            style={{ color: "#ffffff" }}
          >
            {String(pct).padStart(2, "0")}%
          </p>
          <p className="mt-3 max-w-xs text-sm text-white/80">
            Organizing flashcards, syllabus maps, and exam intelligence into a focused workspace.
          </p>
        </div>
      </div>

      {/* Bottom: Thin horizontal progress line */}
      <div className="relative z-10 px-6 pb-8 sm:px-10">
        <div className="h-[2px] w-full overflow-hidden rounded-full bg-white/25">
          <div
            ref={progressBarRef}
            className="h-full w-full origin-left bg-white"
            style={{ transform: `scaleX(${pct / 100})` }}
          />
        </div>
        <div className="mt-2 flex items-center justify-between gap-3 text-[10px] sm:text-[11px] uppercase tracking-wider sm:tracking-widest text-white/70">
          <span>Intro sequence</span>
          <span className="hidden sm:inline">Adaptive Academic Intelligence</span>
          <span className="sm:hidden">AI Study Pal V2</span>
        </div>
      </div>
    </div>
  );

  if (typeof document === "undefined") return overlay;
  return createPortal(overlay, document.body);
}
