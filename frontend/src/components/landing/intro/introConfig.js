export const LANDING_V2_INTRO_KEY = "ai-study-pal-landing-v2-intro-seen";

export const INTRO_SCENES = [
  { id: "welcome", label: "Welcome", duration: 2.5 },
  { id: "problem", label: "The Problem", duration: 3.0 },
  { id: "difference", label: "What Makes Us Different", duration: 2.0 },
  { id: "comparison", label: "Connected Workflow", duration: 6.1 },
  { id: "showcase", label: "Product Showcase", duration: 6.0 },
  { id: "statement", label: "Study With a Plan", duration: 1.8 },
  { id: "reveal", label: "Homepage Reveal", duration: 1.0 },
];

/**
 * Reversible feature flag for Landing Experience V2.
 * Enabled by default so production builds show the full cinematic sequence;
 * set VITE_LANDING_V2_ENABLED="false" to disable.
 * Tests may explicitly override via window.__AI_STUDY_PAL_LANDING_V2__.
 */
export function isLandingV2Enabled() {
  if (typeof window !== "undefined" && typeof window.__AI_STUDY_PAL_LANDING_V2__ === "boolean") {
    return window.__AI_STUDY_PAL_LANDING_V2__;
  }
  return import.meta.env.VITE_LANDING_V2_ENABLED !== "false";
}

export function shouldShowCinematicIntro({ isAuthenticated = false } = {}) {
  if (isAuthenticated) return false;
  if (!isLandingV2Enabled()) return false;
  if (typeof window === "undefined") return false;
  try {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return false;
    }
    if (import.meta.env.DEV && new URLSearchParams(window.location.search).get("replayIntro") === "1") {
      return true;
    }
    return window.sessionStorage.getItem(LANDING_V2_INTRO_KEY) !== "1";
  } catch {
    return false;
  }
}

export function markCinematicIntroSeen() {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(LANDING_V2_INTRO_KEY, "1");
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export function clearCinematicIntroSeen() {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(LANDING_V2_INTRO_KEY);
  } catch {
    // Ignore storage errors
  }
}
