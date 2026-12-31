import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import {
  ArrowUpRight,
  BookOpenCheck,
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ExternalLink,
  FileText,
  Menu,
  Sparkles,
  Target,
  X,
} from "lucide-react";
import { Component, Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { FEEDBACK_FORM_URL } from "../config/feedback";
import { BlueprintFlashcardStack } from "../components/blueprint/BlueprintFlashcardStack";
import {
  BlueprintIntro,
  shouldShowBlueprintIntro,
} from "../components/blueprint/BlueprintIntro";
import { BrandLogo } from "../components/branding/BrandLogo";
import {
  EntrySelectionModal,
  hasDismissedEntryModal,
} from "../components/landing/EntrySelectionModal";
import { shouldShowCinematicIntro } from "../components/landing/intro/introConfig";
import { DayNightToggle } from "../components/ui/DayNightToggle";
import { DynamicIslandNav } from "../components/ui/DynamicIslandNav";
import { NewtonCradleLoader } from "../components/ui/NewtonCradleLoader";
import { useAuth } from "../context/AuthContext";

const loadCinematicIntro = () => import("../components/landing/intro/CinematicIntro");
const LazyCinematicIntro = lazy(loadCinematicIntro);

class CinematicFallbackBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  componentDidCatch() {
    this.props.onFail?.();
  }
  render() {
    return this.state.hasError ? null : this.props.children;
  }
}

gsap.registerPlugin(ScrollTrigger, useGSAP);

const ORGANIZE_DOCS = [
  { label: "SYLLABUS", title: "Digital Electronics Syllabus", meta: "5 units · 28 topics extracted", color: "#073DF3" },
  { label: "NOTES", title: "Unit 2 · Memory & Latches", meta: "24 pages · explanatory prose", color: "#0f766e" },
  { label: "PYQ", title: "2022–2025 Question Papers", meta: "36 questions · 4 repeats clustered", color: "#FF6838" },
];

const ANALYZE_BARS = [
  { topic: "Number Systems & Gray Code", status: "Covered", pct: 88, note: "Lecture Notes U1 · p. 2" },
  { topic: "SRAM vs DRAM Memory Cells", status: "Covered", pct: 82, note: "Lecture Notes U2 · p. 6" },
  { topic: "UV-EPROM Programming", status: "Mentioned", pct: 39, note: "Assignment sheet only — upload notes" },
  { topic: "Mealy State Machine Design", status: "Missing", pct: 8, note: "Auto-prioritized in Study Planner" },
];

const DEMO_QUIZ = {
  question: "Why does Dynamic RAM (DRAM) require periodic refreshing whereas Static RAM (SRAM) does not?",
  options: [
    "DRAM uses magnetic domains that demagnetize when read.",
    "DRAM stores bits as electrical charge in leaking capacitors.",
    "SRAM stores bits on non-volatile floating-gate transistors.",
    "SRAM executes directly on the motherboard BIOS clock.",
  ],
  correctIndex: 1,
  explanation:
    "DRAM holds each bit as charge in a tiny capacitor that gradually leaks, so it must be refreshed periodically. SRAM uses bistable flip-flop latches that retain state while powered.",
};

const PLAN_DAYS = [
  {
    day: "Day 1 · Today",
    capacity: "2.5h / 3.0h",
    tasks: [
      { title: "Boolean Algebra (Prerequisite)", tag: "High", done: true, dur: "0.8h" },
      { title: "4-Variable K-Map Practice", tag: "High", done: false, dur: "1.0h" },
      { title: "SM-2 Flashcard Review (6 due)", tag: "Medium", done: false, dur: "0.7h" },
    ],
  },
  {
    day: "Day 2 · Tomorrow",
    capacity: "2.0h / 3.0h",
    tasks: [
      { title: "Mealy vs Moore FSM Comparison", tag: "High", done: false, dur: "1.2h" },
      { title: "PYQ Repeat Cluster Timed Drill", tag: "Medium", done: false, dur: "0.8h" },
    ],
  },
  {
    day: "Day 3 · Pre-Exam",
    capacity: "1.5h / 3.0h",
    tasks: [
      { title: "Mock Viva: Memory Hierarchy", tag: "Medium", done: false, dur: "0.8h" },
      { title: "Rapid Formula Sheet Recall", tag: "Low", done: false, dur: "0.7h" },
    ],
  },
];

const FAQ_ITEMS = [
  {
    q: "What study materials are supported?",
    a: "You can upload PDF syllabi, lecture notes, tutorial sheets, and previous year question papers (PYQs). Text is extracted page-by-page using PyMuPDF so every reference preserves its exact document title and page number.",
  },
  {
    q: "How does syllabus analysis work?",
    a: "The analyzer extracts units and topics from your syllabus PDF (which you can review and edit) and compares them against your uploaded notes using local TF-IDF, keyword/abbreviation matching, and optional local embeddings—distinguishing assignment mentions from explanatory lecture notes.",
  },
  {
    q: "How are personalized study plans generated?",
    a: "You enter your exam date, available daily study hours, and subjects. The planner orders topics using prerequisite dependencies, syllabus gaps, weak quiz topics, and historical PYQ frequency, excluding exam day by default unless you opt in.",
  },
  {
    q: "How is my document privacy protected?",
    a: "Uploaded PDFs are stored outside publicly served web directories, authenticated via session cookies and CSRF protection, and strictly isolated per user in PostgreSQL.",
  },
  {
    q: "Does AI Study Pal require external AI APIs?",
    a: "No. Core parsing, gap analysis, PYQ clustering, weakness graphs, study planning, Viva heuristics, and SM-2 spaced repetition run locally. Optional Gemini API features only run if you explicitly grant consent in Settings.",
  },
];

export function LandingPage() {
  const { user, isLoading: authLoading, startGuestDemo } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const rootRef = useRef(null);
  const scrollBarRef = useRef(null);

  const [guestExitedBanner, setGuestExitedBanner] = useState(() => {
    if (location.state?.guestDemoExited) return true;
    try {
      if (window.sessionStorage.getItem("asp_guest_demo_exited") === "1") {
        window.sessionStorage.removeItem("asp_guest_demo_exited");
        return true;
      }
    } catch {
      // Ignore storage errors
    }
    return false;
  });

  const [introPhase, setIntroPhase] = useState(() => {
    if (shouldShowBlueprintIntro({ isAuthenticated: false })) return "loader";
    if (shouldShowCinematicIntro({ isAuthenticated: false })) return "cinematic";
    return "landing";
  });
  const [entryModalOpen, setEntryModalOpen] = useState(false);
  const [isLaunchingGuest, setIsLaunchingGuest] = useState(false);
  const [guestLaunchError, setGuestLaunchError] = useState("");
  const launchingGuestRef = useRef(false);
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [selectedOption, setSelectedOption] = useState(1);
  const [openFaq, setOpenFaq] = useState(0);

  // Preload lazy GSAP cinematic intro while original 0-100% loader plays
  useEffect(() => {
    if (introPhase === "loader" && !user && shouldShowCinematicIntro({ isAuthenticated: false })) {
      loadCinematicIntro().catch(() => {});
    }
  }, [introPhase, user]);

  // Never block returning authenticated users with the opening intro or entry popup
  useEffect(() => {
    if (!authLoading && user) {
      if (introPhase !== "landing") setIntroPhase("landing");
      if (entryModalOpen) setEntryModalOpen(false);
    }
  }, [authLoading, user, introPhase, entryModalOpen]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const handleLoaderComplete = useCallback(() => {
    if (shouldShowCinematicIntro({ isAuthenticated: Boolean(user) })) {
      setIntroPhase("cinematic");
    } else {
      setIntroPhase("landing");
      if (!user && !hasDismissedEntryModal()) {
        setEntryModalOpen(true);
      }
    }
  }, [user]);

  const handleCinematicComplete = useCallback(() => {
    setIntroPhase("landing");
    if (!user && !hasDismissedEntryModal()) {
      setEntryModalOpen(true);
      return;
    }
    const main = document.getElementById("main-content");
    if (main && typeof main.focus === "function") {
      main.focus({ preventScroll: true });
    }
  }, [user]);

  // Scoped GSAP ScrollTrigger storytelling (native scrolling, smooth reverse, zero hijacking)
  useGSAP(
    () => {
      const root = rootRef.current;
      if (!root) return;
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      if (reduced) return;

      // Top subtle scroll progress bar
      if (scrollBarRef.current) {
        gsap.fromTo(
          scrollBarRef.current,
          { scaleX: 0 },
          {
            scaleX: 1,
            ease: "none",
            scrollTrigger: {
              trigger: root,
              start: "top top",
              end: "bottom bottom",
              scrub: 0.25,
            },
          }
        );
      }

      // Hero flashcard layer separation on scroll (scrubbed, reversible)
      const hero = root.querySelector("#bp-hero");
      if (hero) {
        const tl = gsap.timeline({
          scrollTrigger: {
            trigger: hero,
            start: "top top",
            end: "bottom top",
            scrub: 0.6,
          },
        });
        tl.to(root.querySelector(".bp-card-back"), { x: -58, y: 54, rotation: -14, ease: "none" }, 0)
          .to(root.querySelector(".bp-card-mid"), { x: -24, y: 20, rotation: -7, ease: "none" }, 0)
          .to(root.querySelector(".bp-card-front"), { x: 22, y: -28, rotation: 6, ease: "none" }, 0);
      }

      // Gentle ambient float on top hero card (non-ScrollTrigger)
      gsap.to(root.querySelector(".bp-float-card"), {
        y: "-=8",
        duration: 2.8,
        repeat: -1,
        yoyo: true,
        ease: "sine.inOut",
      });

      // Staggered section reveals
      root.querySelectorAll(".bp-reveal-section").forEach((section) => {
        const targets = section.querySelectorAll(".bp-reveal-item");
        if (!targets.length) return;
        gsap.fromTo(
          targets,
          { y: 28, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.68,
            stagger: 0.08,
            ease: "power3.out",
            scrollTrigger: {
              trigger: section,
              start: "top 82%",
              toggleActions: "play none none reverse",
            },
          }
        );
      });

      // Section 02: Animated syllabus coverage progress bars
      root.querySelectorAll(".bp-cov-fill").forEach((bar) => {
        const pct = Number(bar.getAttribute("data-pct") || "0");
        gsap.fromTo(
          bar,
          { scaleX: 0 },
          {
            scaleX: pct / 100,
            duration: 0.85,
            ease: "power3.out",
            scrollTrigger: {
              trigger: bar,
              start: "top 88%",
              toggleActions: "play none none reverse",
            },
          }
        );
      });

      // Section 01: Gentle scroll parallax fan-out on document cards
      root.querySelectorAll(".bp-doc-card").forEach((card, idx) => {
        gsap.fromTo(
          card,
          { y: 22 + idx * 14, rotate: idx === 0 ? -2.2 : idx === 2 ? 2.2 : 0 },
          {
            y: 0,
            rotate: 0,
            ease: "none",
            scrollTrigger: {
              trigger: "#features",
              start: "top 88%",
              end: "center 55%",
              scrub: 0.5,
            },
          }
        );
      });
    },
    { scope: rootRef }
  );

  const handleLaunchGuest = useCallback(async () => {
    if (launchingGuestRef.current) return;
    launchingGuestRef.current = true;
    setGuestLaunchError("");
    setEntryModalOpen(false);
    setIsLaunchingGuest(true);
    try {
      await startGuestDemo();
      navigate("/dashboard", { replace: true });
    } catch (err) {
      launchingGuestRef.current = false;
      setIsLaunchingGuest(false);
      setGuestLaunchError(
        err instanceof Error
          ? err.message
          : "Could not start Guest Demo right now. Please try again."
      );
      setEntryModalOpen(true);
    }
  }, [startGuestDemo, navigate]);

  const primaryHref = user ? "/dashboard" : "/signup";

  const overlayActive = !user && introPhase !== "landing";
  const keepBackdropShield = overlayActive && shouldShowCinematicIntro({ isAuthenticated: false });

  return (
    <div ref={rootRef} className="bp-shell bp-dot-bg min-h-screen overflow-x-clip">
      {/* Seamless backdrop shield between 0-100% loader fade-out and cinematic intro */}
      {keepBackdropShield && (
        <div
          aria-hidden="true"
          data-testid="intro-backdrop-shield"
          className="bp-shell bp-dot-bg"
          style={{ position: "fixed", inset: 0, zIndex: 94 }}
        />
      )}

      {/* Phase 7C.2: Original 0-100% Cinematic Opening Loader (unchanged) */}
      {!user && introPhase === "loader" && (
        <BlueprintIntro onComplete={handleLoaderComplete} />
      )}

      {/* Landing Experience V2: Lazy-loaded GSAP Cinematic Product Introduction */}
      {!user && introPhase === "cinematic" && (
        <CinematicFallbackBoundary onFail={handleCinematicComplete}>
          <Suspense
            fallback={
              <div
                aria-hidden="true"
                className="bp-shell bp-dot-bg"
                style={{ position: "fixed", inset: 0, zIndex: 95 }}
              />
            }
          >
            <LazyCinematicIntro onComplete={handleCinematicComplete} />
          </Suspense>
        </CinematicFallbackBoundary>
      )}

      {/* Subtle Scroll Progress Line */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed top-0 left-0 right-0 z-50 h-[2.5px] bg-transparent"
      >
        <div
          ref={scrollBarRef}
          className="h-full w-full origin-left"
          style={{ backgroundColor: "var(--bp-primary)", transform: "scaleX(0)" }}
        />
      </div>

      {!user && isLaunchingGuest && (
        <div
          role="status"
          aria-live="polite"
          data-testid="guest-launch-overlay"
          className="bp-shell bp-dot-bg fixed inset-0 z-[110] flex flex-col items-center justify-center px-6 text-center"
        >
          <div className="max-w-sm space-y-5">
            <div className="flex justify-center">
              <BrandLogo
                size={52}
                variant="standalone"
                showEyes
                eyeSize="lg"
                textClassName="text-2xl"
                wordmarkStyle={{ color: "var(--bp-heading)" }}
              />
            </div>
            <div className="flex justify-center">
              <NewtonCradleLoader size="md" label="Preparing your workspace..." />
            </div>
            <div className="space-y-1.5">
              <h2 className="font-display text-xl font-bold" style={{ color: "var(--bp-heading)" }}>
                Preparing your workspace...
              </h2>
              <p className="text-sm" style={{ color: "var(--bp-muted)" }}>
                Setting up your demo subjects and study materials.
              </p>
            </div>
          </div>
        </div>
      )}

      {!user && (
        <EntrySelectionModal
          isOpen={entryModalOpen && !isLaunchingGuest}
          externalError={guestLaunchError}
          onClose={() => {
            setGuestLaunchError("");
            setEntryModalOpen(false);
          }}
          onSelectGuest={handleLaunchGuest}
          onSelectAccount={() => {
            setGuestLaunchError("");
            setEntryModalOpen(false);
            navigate("/login");
          }}
        />
      )}

      {/* Navigation Header */}
      <header
        aria-hidden={overlayActive ? "true" : undefined}
        inert={overlayActive}
        className={`sticky top-0 z-40 transition-all duration-200 ${
          scrolled
            ? "border-b border-[var(--bp-border)] backdrop-blur-xl"
            : "border-b border-transparent bg-transparent"
        }`}
        style={scrolled ? { backgroundColor: "var(--bp-nav-bg)" } : undefined}
      >
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          {/* Left: Official ASP monogram + wordmark + standalone interactive eyes */}
          <div className="flex items-center gap-2.5 shrink-0">
            <Link to="/" className="flex items-center gap-2.5">
              <BrandLogo
                size={42}
                variant="standalone"
                showEyes
                eyeSize="lg"
                textClassName="text-[18px] sm:text-[20px]"
                wordmarkStyle={{ color: "var(--bp-heading)" }}
              />
            </Link>
          </div>

          {/* Center: Existing Dynamic Island Navigation */}
          <DynamicIslandNav />

          {/* Right: Existing DayNightToggle + Login + Black Get Started capsule */}
          <div className="hidden lg:flex items-center gap-3 shrink-0">
            <DayNightToggle />
            {user ? (
              <Link
                to="/dashboard"
                className="bp-cta-capsule inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-sm font-semibold whitespace-nowrap shrink-0"
              >
                <span>Dashboard</span>
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => setEntryModalOpen(true)}
                  className="bp-outline-capsule rounded-full px-3.5 py-2 text-sm font-semibold whitespace-nowrap shrink-0 cursor-pointer"
                >
                  Try Demo
                </button>
                <Link
                  to="/login"
                  className="bp-outline-capsule rounded-full px-4 py-2 text-sm font-semibold whitespace-nowrap shrink-0"
                >
                  Login
                </Link>
                <Link
                  to="/signup"
                  className="bp-cta-capsule inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-sm font-semibold whitespace-nowrap shrink-0"
                >
                  <span>Get Started</span>
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </>
            )}
          </div>

          {/* Mobile & Tablet Menu Toggle */}
          <div className="flex items-center gap-2 lg:hidden">
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle navigation menu"
              aria-expanded={mobileOpen}
              className="bp-outline-capsule rounded-xl p-2 cursor-pointer"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile & Tablet Drawer */}
        {mobileOpen && (
          <div
            className="lg:hidden border-t border-[var(--bp-border)] px-4 py-4 space-y-3 backdrop-blur-xl"
            style={{ backgroundColor: "var(--bp-nav-bg)" }}
          >
            <div className="flex flex-col gap-2 text-sm font-medium" style={{ color: "var(--bp-heading)" }}>
              <a href="#features" onClick={() => setMobileOpen(false)} className="py-1.5">Features</a>
              <a href="#how-it-works" onClick={() => setMobileOpen(false)} className="py-1.5">How It Works</a>
              <a href="#faq" onClick={() => setMobileOpen(false)} className="py-1.5">FAQ</a>
            </div>
            <div className="flex items-center gap-2.5 pt-2 border-t border-[var(--bp-border)]">
              <DayNightToggle compact />
              {user ? (
                <Link to="/dashboard" className="bp-cta-capsule flex-1 text-center rounded-full px-4 py-2 text-sm font-semibold">
                  Dashboard
                </Link>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => {
                      setMobileOpen(false);
                      setEntryModalOpen(true);
                    }}
                    className="bp-outline-capsule rounded-full px-3 py-2 text-sm font-semibold cursor-pointer"
                  >
                    Try Demo
                  </button>
                  <Link to="/login" className="bp-outline-capsule rounded-full px-4 py-2 text-sm font-semibold">
                    Login
                  </Link>
                  <Link to="/signup" className="bp-cta-capsule flex-1 text-center rounded-full px-4 py-2 text-sm font-semibold">
                    Get Started
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      {guestExitedBanner && !user && introPhase === "landing" && (
        <div
          role="status"
          aria-live="polite"
          className="relative z-30 mx-auto mt-3 max-w-4xl px-4 sm:px-6"
        >
          <div
            className="relative flex flex-col gap-2 rounded-2xl border border-[var(--bp-border)] px-4 py-2.5 pr-10 text-xs backdrop-blur-md sm:flex-row sm:items-center sm:justify-between sm:gap-3 sm:pr-4"
            style={{ backgroundColor: "var(--bp-nav-bg)", color: "var(--bp-text-muted)" }}
          >
            <span>Guest demo ended — your temporary workspace was cleared.</span>
            <div className="flex items-center gap-3">
              <a
                href={FEEDBACK_FORM_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 font-semibold text-accent-text hover:underline w-fit"
              >
                <span>Share Your Experience</span>
                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              </a>
              <button
                type="button"
                aria-label="Dismiss demo exit notice"
                onClick={() => setGuestExitedBanner(false)}
                className="absolute right-2.5 top-2 sm:static rounded-lg p-1 hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}

      <main
        id="main-content"
        tabIndex={-1}
        aria-hidden={overlayActive ? "true" : undefined}
        inert={overlayActive}
        className="relative z-10 outline-none"
      >
        {/* ================================================================
            HERO — Approved Blueprint Split Composition
            ================================================================ */}
        <section
          id="bp-hero"
          className="relative mx-auto max-w-6xl px-4 pt-12 pb-20 sm:px-6 sm:pt-16 sm:pb-28 lg:pt-20 lg:pb-32"
        >
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-10">
            {/* Hero Left */}
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full bp-badge px-3.5 py-1 text-xs font-semibold tracking-wide">
                <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: "var(--bp-orange)" }} />
                <span>Adaptive Academic Blueprint</span>
              </div>

              <h1 className="bp-display text-[3.35rem] font-bold sm:text-[4.6rem] lg:text-[5.25rem]">
                <span className="block" style={{ color: "var(--bp-heading)" }}>
                  Study with
                </span>
                <span className="block" style={{ color: "var(--bp-primary)" }}>
                  a plan.
                </span>
              </h1>

              <p
                className="max-w-md text-lg sm:text-xl leading-relaxed"
                style={{ color: "var(--bp-text-muted)" }}
              >
                Find gaps in your notes and practise what matters.
              </p>

              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                <Link
                  to={primaryHref}
                  className="bp-cta-capsule inline-flex items-center gap-2 rounded-full px-7 py-3.5 text-sm sm:text-base font-semibold"
                >
                  <span>Build my plan</span>
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="#features"
                  className="bp-outline-capsule inline-flex items-center gap-2 rounded-full px-6 py-3.5 text-sm font-semibold"
                >
                  <span>See how it works</span>
                </a>
              </div>

              <div
                className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-3 text-xs font-medium"
                style={{ color: "var(--bp-text-muted)" }}
              >
                <span className="inline-flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5" style={{ color: "var(--bp-orange)" }} aria-hidden="true" />
                  Find answers with page references
                </span>
              </div>
            </div>

            {/* Hero Right: Dimensional 3-Flashcard Stack */}
            <div className="lg:col-span-6">
              <BlueprintFlashcardStack />
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 01 — ORGANIZE
            ================================================================ */}
        <section
          id="features"
          className="bp-reveal-section bp-section-grid relative border-t border-[var(--bp-border)] py-20 sm:py-28"
        >
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="bp-reveal-item flex flex-col gap-3 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                01 · Organize
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                Every syllabus, note, and past paper in one structured stack.
              </h2>
              <p className="text-base sm:text-lg leading-relaxed" style={{ color: "var(--bp-text-muted)" }}>
                Upload PDFs with page-preserved extraction. The system separates explanatory lecture notes from unsolved question papers and syllabus outlines automatically.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
              {ORGANIZE_DOCS.map((doc) => (
                <article
                  key={doc.label}
                  className="bp-doc-card bp-panel rounded-3xl p-6 flex flex-col justify-between gap-8"
                >
                  <div className="flex items-center justify-between">
                    <span
                      className="rounded-full px-3 py-1 text-[11px] font-bold uppercase tracking-wider"
                      style={{ backgroundColor: `${doc.color}18`, color: doc.color }}
                    >
                      {doc.label}
                    </span>
                    <FileText className="h-5 w-5 opacity-60" style={{ color: doc.color }} aria-hidden="true" />
                  </div>
                  <div>
                    <h3 className="font-display text-xl font-bold" style={{ color: "var(--bp-heading)" }}>
                      {doc.title}
                    </h3>
                    <p className="mt-2 text-sm" style={{ color: "var(--bp-text-muted)" }}>
                      {doc.meta}
                    </p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 02 — ANALYZE
            ================================================================ */}
        <section
          id="how-it-works"
          className="bp-reveal-section relative border-t border-[var(--bp-border)] py-20 sm:py-28"
        >
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-4 sm:px-6 lg:grid-cols-12">
            <div className="bp-reveal-item lg:col-span-5 space-y-4">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                02 · Analyze
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                See real syllabus gaps before exam week.
              </h2>
              <p className="text-base leading-relaxed" style={{ color: "var(--bp-text-muted)" }}>
                Compare your university syllabus against uploaded lecture notes. Assignment mentions are capped separately from genuine lecture coverage, and every match links back to the exact PDF page.
              </p>
              <span className="inline-block rounded-full bp-badge-orange px-3 py-1 text-[11px] font-semibold">
                Demonstration Data · Sample Course
              </span>
            </div>

            <div className="bp-reveal-item lg:col-span-7">
              <div className="bp-panel rounded-3xl p-6 sm:p-8 space-y-5">
                <div className="flex items-center justify-between border-b border-[var(--bp-border)] pb-4">
                  <div className="flex items-center gap-2 font-display text-base font-bold" style={{ color: "var(--bp-heading)" }}>
                    <BookOpenCheck className="h-5 w-5" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                    <span>Syllabus Coverage Matrix</span>
                  </div>
                  <span className="text-xs font-semibold" style={{ color: "var(--bp-primary)" }}>
                    Weighted · 54%
                  </span>
                </div>

                <div className="space-y-4">
                  {ANALYZE_BARS.map((row) => (
                    <div key={row.topic} className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2 text-sm">
                        <span className="font-semibold" style={{ color: "var(--bp-heading)" }}>
                          {row.topic}
                        </span>
                        <span
                          className="shrink-0 text-xs font-bold tabular-nums"
                          style={{
                            color:
                              row.status === "Covered"
                                ? "var(--bp-primary)"
                                : row.status === "Mentioned"
                                ? "var(--bp-orange)"
                                : "#dc2626",
                          }}
                        >
                          {row.status} · {row.pct}%
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--bp-border)]/70">
                        <div
                          className="bp-cov-fill h-full w-full origin-left rounded-full"
                          data-pct={row.pct}
                          style={{
                            backgroundColor:
                              row.status === "Covered"
                                ? "var(--bp-primary)"
                                : row.status === "Mentioned"
                                ? "var(--bp-orange)"
                                : "#ef4444",
                            transform: `scaleX(${row.pct / 100})`,
                          }}
                        />
                      </div>
                      <p className="text-[11px]" style={{ color: "var(--bp-text-muted)" }}>
                        {row.note}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 03 — PRACTICE (Interactive Quiz Demo)
            ================================================================ */}
        <section className="bp-reveal-section bp-section-grid relative border-t border-[var(--bp-border)] py-20 sm:py-28">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-4 sm:px-6 lg:grid-cols-12">
            <div className="bp-reveal-item lg:col-span-7 order-2 lg:order-1">
              <div className="bp-panel rounded-3xl p-6 sm:p-8 space-y-5">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 rounded-full bp-badge px-3 py-1 text-xs font-semibold">
                    <Target className="h-3.5 w-3.5" aria-hidden="true" />
                    Interactive Quiz Demo
                  </span>
                  <span className="text-[11px] font-medium" style={{ color: "var(--bp-text-muted)" }}>
                    Click an option to check
                  </span>
                </div>

                <h3 className="font-display text-lg sm:text-xl font-bold" style={{ color: "var(--bp-heading)" }}>
                  {DEMO_QUIZ.question}
                </h3>

                <div className="space-y-2.5">
                  {DEMO_QUIZ.options.map((opt, idx) => {
                    const isSelected = selectedOption === idx;
                    const isCorrect = idx === DEMO_QUIZ.correctIndex;
                    return (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setSelectedOption(idx)}
                        className="w-full flex items-start gap-3 rounded-2xl border px-4 py-3 text-left text-sm transition cursor-pointer"
                        style={{
                          borderColor: isSelected
                            ? isCorrect
                              ? "#10b981"
                              : "var(--bp-orange)"
                            : "var(--bp-border)",
                          backgroundColor: isSelected
                            ? isCorrect
                              ? "rgba(16,185,129,0.10)"
                              : "var(--bp-orange-soft)"
                            : "var(--bp-surface-elevated)",
                          color: "var(--bp-heading)",
                        }}
                      >
                        <span className="mt-0.5 text-xs font-bold opacity-70">
                          {String.fromCharCode(65 + idx)}.
                        </span>
                        <span className="font-medium">{opt}</span>
                      </button>
                    );
                  })}
                </div>

                <div
                  className="rounded-2xl border p-4 text-xs sm:text-sm leading-relaxed"
                  style={{
                    borderColor:
                      selectedOption === DEMO_QUIZ.correctIndex
                        ? "rgba(16,185,129,0.35)"
                        : "rgba(255,104,56,0.35)",
                    backgroundColor:
                      selectedOption === DEMO_QUIZ.correctIndex
                        ? "rgba(16,185,129,0.08)"
                        : "var(--bp-orange-soft)",
                    color: "var(--bp-heading)",
                  }}
                >
                  <strong className="mr-1.5">
                    {selectedOption === DEMO_QUIZ.correctIndex ? "Correct!" : "Try again:"}
                  </strong>
                  {DEMO_QUIZ.explanation}
                </div>
              </div>
            </div>

            <div className="bp-reveal-item lg:col-span-5 order-1 lg:order-2 space-y-4">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                03 · Practice
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                Quiz what you actually need to strengthen.
              </h2>
              <p className="text-base leading-relaxed" style={{ color: "var(--bp-text-muted)" }}>
                Adaptive Weakness Detection pairs your real quiz accuracy with a NetworkX prerequisite graph—requiring at least 3 questions before confirming mastery so a single lucky guess never hides a gap.
              </p>
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 04 — AI MENTOR
            ================================================================ */}
        <section className="bp-reveal-section relative border-t border-[var(--bp-border)] py-20 sm:py-28">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-4 sm:px-6 lg:grid-cols-12">
            <div className="bp-reveal-item lg:col-span-5 space-y-4">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                04 · AI Mentor
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                Ask in English, Hindi, or Hinglish.
              </h2>
              <p className="text-base leading-relaxed" style={{ color: "var(--bp-text-muted)" }}>
                Get streaming, source-backed explanations grounded in your own lecture notes, syllabus gaps, and PYQs—strictly opt-in with offline fallback always available.
              </p>
            </div>

            <div className="bp-reveal-item lg:col-span-7">
              <div className="bp-panel rounded-3xl p-6 sm:p-8 space-y-4">
                <div className="flex items-center justify-between border-b border-[var(--bp-border)] pb-3">
                  <div className="flex items-center gap-2 font-display text-sm font-bold" style={{ color: "var(--bp-heading)" }}>
                    <Sparkles className="h-4 w-4" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                    <span>Sample Mentor Conversation</span>
                  </div>
                  <span className="text-[11px] font-medium" style={{ color: "var(--bp-text-muted)" }}>
                    Demonstration Data
                  </span>
                </div>

                <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm px-4 py-3 text-sm font-medium bp-on-primary" style={{ backgroundColor: "#073DF3" }}>
                  Explain SRAM vs DRAM simply for tomorrow&apos;s DECA exam.
                </div>

                <div
                  className="max-w-[92%] space-y-2.5 rounded-2xl rounded-bl-sm border p-4 text-sm leading-relaxed"
                  style={{
                    backgroundColor: "var(--bp-surface-elevated)",
                    borderColor: "var(--bp-border)",
                    color: "var(--bp-text)",
                  }}
                >
                  <p>
                    <strong style={{ color: "var(--bp-heading)" }}>SRAM</strong> uses bistable flip-flop latches, so it stays fast without refresh cycles—great for CPU cache.
                  </p>
                  <p>
                    <strong style={{ color: "var(--bp-heading)" }}>DRAM</strong> stores charge in leaking capacitors, so it needs periodic refreshing but is denser and cheaper for main memory.
                  </p>
                  <div className="pt-1 flex flex-wrap gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bp-badge px-2.5 py-0.5 text-[11px] font-semibold">
                      <FileText className="h-3 w-3" aria-hidden="true" />
                      Lecture_Notes_U2.pdf · p. 6
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bp-badge-orange px-2.5 py-0.5 text-[11px] font-semibold">
                      PYQ · Repeated 3×
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 05 — PLAN
            ================================================================ */}
        <section className="bp-reveal-section bp-section-grid relative border-t border-[var(--bp-border)] py-20 sm:py-28">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="bp-reveal-item flex flex-col gap-3 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                05 · Plan
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                Turn gaps into a realistic daily schedule.
              </h2>
              <p className="text-base sm:text-lg leading-relaxed" style={{ color: "var(--bp-text-muted)" }}>
                Prerequisite-ordered tasks respect your daily study capacity, highlight High/Medium/Low priorities, and keep exam day clear by default.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
              {PLAN_DAYS.map((day) => (
                <div key={day.day} className="bp-reveal-item bp-panel rounded-3xl p-6 space-y-4">
                  <div className="flex items-center justify-between border-b border-[var(--bp-border)] pb-3">
                    <div className="flex items-center gap-2 font-display text-base font-bold" style={{ color: "var(--bp-heading)" }}>
                      <CalendarClock className="h-4 w-4" style={{ color: "var(--bp-primary)" }} aria-hidden="true" />
                      <span>{day.day}</span>
                    </div>
                    <span className="text-xs font-semibold tabular-nums" style={{ color: "var(--bp-text-muted)" }}>
                      {day.capacity}
                    </span>
                  </div>

                  <ul className="space-y-2.5">
                    {day.tasks.map((task) => (
                      <li
                        key={task.title}
                        className="flex items-start justify-between gap-2 rounded-xl border border-[var(--bp-border)] p-3 text-xs"
                        style={{ backgroundColor: "var(--bp-surface-elevated)" }}
                      >
                        <div className="flex items-start gap-2 min-w-0">
                          <CheckCircle2
                            className="h-4 w-4 shrink-0 mt-0.5"
                            style={{ color: task.done ? "#10b981" : "var(--bp-border-strong)" }}
                            aria-hidden="true"
                          />
                          <span
                            className={`font-semibold ${task.done ? "line-through opacity-65" : ""}`}
                            style={{ color: "var(--bp-heading)" }}
                          >
                            {task.title}
                          </span>
                        </div>
                        <span className="shrink-0 font-bold" style={{ color: task.tag === "High" ? "var(--bp-orange)" : "var(--bp-primary)" }}>
                          {task.dur}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ================================================================
            FAQ
            ================================================================ */}
        <section id="faq" className="bp-reveal-section relative border-t border-[var(--bp-border)] py-20 sm:py-28">
          <div className="mx-auto max-w-3xl px-4 sm:px-6">
            <div className="bp-reveal-item text-center space-y-3 mb-12">
              <span className="text-xs font-bold uppercase tracking-[0.22em]" style={{ color: "var(--bp-primary)" }}>
                FAQ
              </span>
              <h2 className="bp-display text-3xl sm:text-5xl font-bold">
                Questions, answered clearly.
              </h2>
            </div>

            <div className="bp-reveal-item space-y-3">
              {FAQ_ITEMS.map((item, idx) => {
                const open = openFaq === idx;
                return (
                  <div key={item.q} className="bp-panel rounded-2xl overflow-hidden">
                    <button
                      type="button"
                      onClick={() => setOpenFaq(open ? -1 : idx)}
                      aria-expanded={open}
                      className="w-full flex items-center justify-between gap-4 px-5 py-4 text-left text-sm sm:text-base font-semibold cursor-pointer"
                      style={{ color: "var(--bp-heading)" }}
                    >
                      <span>{item.q}</span>
                      <ChevronDown
                        className={`h-4 w-4 shrink-0 transition-transform duration-200 ${open ? "rotate-180" : ""}`}
                        style={{ color: "var(--bp-primary)" }}
                        aria-hidden="true"
                      />
                    </button>
                    {open && (
                      <div
                        className="px-5 pb-4 text-sm leading-relaxed border-t border-[var(--bp-border)] pt-3"
                        style={{ color: "var(--bp-text-muted)" }}
                      >
                        {item.a}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ================================================================
            SECTION 06 — FINAL CTA
            ================================================================ */}
        <section className="bp-reveal-section relative border-t border-[var(--bp-border)] py-20 sm:py-28">
          <div className="mx-auto max-w-4xl px-4 sm:px-6">
            <div
              className="bp-reveal-item relative overflow-hidden rounded-[2rem] px-8 py-14 text-center sm:px-14 sm:py-16"
              style={{
                background: "linear-gradient(135deg, #073DF3 0%, #0932c9 65%, #06229a 100%)",
                color: "#ffffff",
                boxShadow: "0 32px 72px -28px rgba(7, 61, 243, 0.55)",
              }}
            >
              <div aria-hidden="true" className="bp-draft-grid pointer-events-none absolute inset-0 opacity-35" />
              <div className="relative z-10 space-y-5">
                <p className="text-xs font-bold uppercase tracking-[0.22em] text-white/80">
                  06 · Get Started
                </p>
                <h2 className="font-display text-3xl sm:text-5xl font-bold tracking-tight" style={{ color: "#ffffff" }}>
                  Start organizing your semester today.
                </h2>
                <p className="mx-auto max-w-lg text-sm sm:text-base text-white/85">
                  Upload your syllabus, lecture notes, and past papers—get a clear, page-cited study plan in minutes.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-3.5 pt-3">
                  <Link
                    to={primaryHref}
                    className="inline-flex items-center gap-2 rounded-full bg-white px-7 py-3.5 text-sm font-semibold transition hover:bg-blue-50"
                    style={{ color: "#101114" }}
                  >
                    <span>{user ? "Open Dashboard" : "Get Started"}</span>
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  {!user && (
                    <Link
                      to="/login"
                      className="inline-flex items-center gap-2 rounded-full border border-white/40 bg-white/10 px-6 py-3.5 text-sm font-semibold transition hover:bg-white/20"
                      style={{ color: "#ffffff" }}
                    >
                      <span>Login</span>
                    </Link>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--bp-border)] py-8">
        <div
          className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6 text-xs"
          style={{ color: "var(--bp-text-muted)" }}
        >
          <span className="font-semibold" style={{ color: "var(--bp-heading)" }}>
            © {new Date().getFullYear()} AI Study Pal
          </span>
          <div className="flex flex-wrap items-center gap-4">
            <Link to="/privacy" className="hover:underline">
              Privacy Policy
            </Link>
            <Link to="/terms" className="hover:underline">
              Terms of Use
            </Link>
            <a
              href={FEEDBACK_FORM_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:underline"
            >
              Feedback
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
