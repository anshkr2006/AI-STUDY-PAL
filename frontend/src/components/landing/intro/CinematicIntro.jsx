import { GraduationCap, Pause, Play } from "lucide-react";
import { Component, useCallback, useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { IntroComparison } from "./IntroComparison";
import { IntroFinalReveal } from "./IntroFinalReveal";
import { IntroProductShowcase } from "./IntroProductShowcase";
import { IntroStudentProblem } from "./IntroStudentProblem";
import { IntroWelcome } from "./IntroWelcome";
import "./cinematicIntro.css";
import { INTRO_SCENES, markCinematicIntroSeen } from "./introConfig";
import { useIntroTimeline } from "./useIntroTimeline";

class IntroErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch() {
    if (typeof this.props.onFail === "function") {
      this.props.onFail();
    }
  }

  render() {
    if (this.state.hasError) return null;
    return this.props.children;
  }
}

function CinematicIntroStage({ onComplete }) {
  const containerRef = useRef(null);
  const completedRef = useRef(false);

  const handleFinish = useCallback(() => {
    if (completedRef.current) return;
    completedRef.current = true;
    markCinematicIntroSeen();
    if (typeof onComplete === "function") {
      onComplete();
    }
  }, [onComplete]);

  const { sceneIndex, isPaused, togglePause, skip } = useIntroTimeline({
    containerRef,
    onComplete: handleFinish,
  });

  // Escape key & scroll lock while cinematic overlay is mounted
  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        skip();
      }
    };
    window.addEventListener("keydown", onKeyDown);

    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [skip]);

  const activeScene = INTRO_SCENES[sceneIndex] || INTRO_SCENES[0];

  const overlay = (
    <div
      ref={containerRef}
      role="dialog"
      aria-modal="true"
      aria-label="AI Study Pal cinematic product introduction"
      data-testid="cinematic-intro"
      data-scene-id={activeScene.id}
      className="bp-shell ci-overlay"
    >
      {/* Subtle drifting Blueprint grid */}
      <div aria-hidden="true" className="ci-grid-layer" />

      {/* Top Bar: Logo + Controls */}
      <div className="relative z-20 flex items-center justify-between px-4 py-4 sm:px-8 sm:py-5">
        <div className="flex items-center gap-2.5">
          <span
            className="flex h-8 w-8 items-center justify-center rounded-xl shadow-[0_6px_18px_-6px_rgba(7,61,243,0.45)] sm:h-9 sm:w-9"
            style={{ backgroundColor: "#073DF3", color: "#ffffff" }}
          >
            <GraduationCap className="h-4 w-4" aria-hidden="true" />
          </span>
          <span
            className="font-display text-sm font-bold tracking-tight sm:text-base"
            style={{ color: "var(--bp-heading)" }}
          >
            AI Study Pal
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={togglePause}
            aria-label={isPaused ? "Resume introduction" : "Pause introduction"}
            aria-pressed={isPaused}
            data-testid="cinematic-pause-btn"
            className="bp-outline-capsule inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold cursor-pointer"
          >
            {isPaused ? (
              <>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Resume</span>
              </>
            ) : (
              <>
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Pause</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={skip}
            data-testid="cinematic-skip-btn"
            className="bp-outline-capsule inline-flex items-center gap-1 rounded-full px-3.5 py-1.5 text-xs font-semibold cursor-pointer"
          >
            <span>Skip intro</span>
            <span aria-hidden="true">→</span>
          </button>
        </div>
      </div>

      {/* Scene Stage */}
      <div className="relative z-10 flex-1 overflow-hidden">
        <IntroWelcome />
        <IntroStudentProblem />
        <IntroComparison />
        <IntroProductShowcase />
        <IntroFinalReveal />
      </div>

      {/* Bottom Bar: Subtle Scene Progress Indicator (No Percentage) */}
      <div className="relative z-20 flex items-center justify-center gap-1.5 px-4 pb-5 sm:pb-6" aria-hidden="true">
        {INTRO_SCENES.map((scene, idx) => (
          <span
            key={scene.id}
            data-active={idx === sceneIndex ? "true" : "false"}
            data-past={idx < sceneIndex ? "true" : "false"}
            className="ci-progress-pill"
            style={{ width: idx === sceneIndex ? "24px" : "8px" }}
          />
        ))}
      </div>
    </div>
  );

  if (typeof document !== "undefined" && document.body) {
    return createPortal(overlay, document.body);
  }
  return overlay;
}

export function CinematicIntro({ onComplete }) {
  return (
    <IntroErrorBoundary onFail={onComplete}>
      <CinematicIntroStage onComplete={onComplete} />
    </IntroErrorBoundary>
  );
}

export default CinematicIntro;
