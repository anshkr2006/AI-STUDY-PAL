import {
  AnimatePresence,
  motion,
  useMotionValueEvent,
  useScroll,
} from "framer-motion";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AnimatedProgressBar,
  ParallaxLayer,
  RevealOnScroll,
  ScrollProgressBar,
  StaggerGroup,
  StaggerItem,
} from "../components/motion/ScrollPrimitives";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const HERO_TABS = [
  {
    id: "gaps",
    label: "Gap Analysis",
    badge: "Sample Course · DECA (Demo)",
    headline: "Syllabus Coverage vs. Lecture Notes",
    metric: "68.4%",
    metricLabel: "Weighted Coverage",
    rows: [
      { title: "Unit 1 · Gray & BCD Codes", status: "Covered", pct: 86, ref: "Lecture_Notes_U1.pdf · p. 4" },
      { title: "Unit 2 · 4-Variable K-Maps", status: "Partial", pct: 48, ref: "Tutorial_Sheet_2.pdf · p. 1" },
      { title: "Unit 5 · Cache & Virtual Memory", status: "Covered", pct: 82, ref: "Memory_Notes.pdf · p. 9" },
    ],
  },
  {
    id: "pyq",
    label: "PYQ Engine",
    badge: "Sample Course · 5-Year Papers (Demo)",
    headline: "High-Yield Exam Topic Frequency",
    metric: "14",
    metricLabel: "Repeated Clusters",
    rows: [
      { title: "K-Map Minimization & Don't Cares", status: "4x Asked", pct: 92, ref: "2022, 2023, 2024, 2025" },
      { title: "SRAM vs DRAM & Cache Mapping", status: "3x Asked", pct: 76, ref: "2022, 2024, 2025" },
      { title: "Mealy vs Moore FSM Design", status: "2x Asked", pct: 58, ref: "2023, 2025" },
    ],
  },
  {
    id: "planner",
    label: "Study Plan",
    badge: "Exam in 6 Days · Survival Mode (Demo)",
    headline: "Prerequisite-Ordered Daily Queue",
    metric: "2.5h",
    metricLabel: "Daily Focus Target",
    rows: [
      { title: "1. Boolean Algebra (Prereq Fix)", status: "Priority 1", pct: 100, ref: "1.0h · Weak Prereq" },
      { title: "2. K-Maps Simplification", status: "Priority 2", pct: 60, ref: "1.0h · High PYQ Weight" },
      { title: "3. SM-2 Flashcards Due", status: "Due Today", pct: 40, ref: "0.5h · 8 Cards" },
    ],
  },
];

const FEATURES = [
  {
    id: "syllabus",
    tag: "Differentiator",
    title: "Syllabus vs. Notes Gap Analyzer",
    summary: "Extracts units and topics from university syllabus PDFs, compares them against your notes, and pinpoints missing or assignment-only topics with exact page numbers.",
    highlight: "Separates assignment mentions from real explanatory lecture notes.",
    accent: "from-indigo-500/20 to-violet-500/10 border-indigo-500/30",
  },
  {
    id: "pyq",
    tag: "Exam Intel",
    title: "Previous Year Question Analyzer",
    summary: "Extracts multi-line questions, exam years, and marks from past papers, groups them by syllabus topic, and clusters semantically repeated concepts.",
    highlight: "Evidence-linked question clusters with interactive marks distribution.",
    accent: "from-violet-500/20 to-fuchsia-500/10 border-violet-500/30",
  },
  {
    id: "quiz",
    tag: "Assessment",
    title: "Source-Grounded Adaptive Quizzes",
    summary: "Generates MCQs grounded strictly in your explanatory study materials with answer hiding until submission, timers, and detailed page-cited explanations.",
    highlight: "Skips header noise and assignment prompts automatically.",
    accent: "from-cyan-500/20 to-indigo-500/10 border-cyan-500/30",
  },
  {
    id: "weakness",
    tag: "Graph Engine",
    title: "Prerequisite Weakness Detection",
    summary: "Uses NetworkX concept dependency graphs and real quiz attempts to separate untested topics from genuine weak concepts—and diagnoses missing prerequisites first.",
    highlight: "Struggling with K-Maps? Automatically surfaces Boolean Algebra.",
    accent: "from-amber-500/20 to-rose-500/10 border-amber-500/30",
  },
  {
    id: "planner",
    tag: "Scheduling",
    title: "Dynamic Study Planner",
    summary: "Builds daily and weekly schedules around your exam date, daily hours, prerequisite order, PYQ weight, and missed-task rescheduling—plus Exam Survival Mode.",
    highlight: "Respects prerequisite order and auto-rebalances missed sessions.",
    accent: "from-emerald-500/20 to-teal-500/10 border-emerald-500/30",
  },
  {
    id: "viva",
    tag: "Active Recall",
    title: "AI Viva & SM-2 Revision",
    summary: "Practice one-question-at-a-time oral viva exams with rubric feedback alongside an SM-2 spaced repetition flashcard queue tuned to your recall history.",
    highlight: "Local-first processing; explicit consent required before any external AI.",
    accent: "from-sky-500/20 to-indigo-500/10 border-sky-500/30",
  },
];

const SHOWCASE_STEPS = [
  {
    step: "01",
    title: "Upload & Index With Page Provenance",
    body: "Upload syllabi, lecture notes, and past papers outside public directories. PyMuPDF extracts text page-by-page so every insight traces back to an exact page number.",
    previewTitle: "Document Pipeline · Page Provenance",
    previewItems: [
      { label: "DECA_Syllabus_2025.pdf", meta: "6 units · 63 topics extracted", pct: 100 },
      { label: "Memory_Architecture_Notes.pdf", meta: "18 pages · Explanatory prose", pct: 100 },
      { label: "Sample_PYQ_2025.pdf", meta: "6 questions · Marks & year parsed", pct: 100 },
    ],
  },
  {
    step: "02",
    title: "Expose Hidden Coverage Gaps",
    body: "TF-IDF + optional local embeddings compare each syllabus topic against your notes, distinguishing true lecture explanations from bare assignment mentions.",
    previewTitle: "Gap Report · Formula Verified",
    previewItems: [
      { label: "Cache Memory & Virtual Memory", meta: "Explanatory · Lecture Notes p. 4", pct: 84 },
      { label: "UV-EPROM (matched via EPROM)", meta: "Assignment Mention · Capped 39%", pct: 39 },
      { label: "Mealy Machine Circuits", meta: "Missing · Prioritized in Plan", pct: 12 },
    ],
  },
  {
    step: "03",
    title: "Trace Weaknesses to Prerequisites",
    body: "Take topic quizzes without seeing answers prematurely. Low mastery triggers prerequisite graph traversal so you fix foundational concepts before advanced ones.",
    previewTitle: "Mastery Graph · Prerequisite Check",
    previewItems: [
      { label: "Boolean Algebra (Prerequisite)", meta: "Diagnostic Recommended First", pct: 42 },
      { label: "4-Variable K-Maps", meta: "Weak (< 60%) · 2 attempts", pct: 35 },
      { label: "Gray & BCD Codes", meta: "Strong (90%) · Mastered", pct: 90 },
    ],
  },
  {
    step: "04",
    title: "Execute Your Adaptive Exam Plan",
    body: "Generate a realistic daily schedule up to exam day, test yourself in the AI Viva Simulator, and lock in retention with SM-2 spaced repetition.",
    previewTitle: "Adaptive Schedule & SM-2 Queue",
    previewItems: [
      { label: "Today · 1.0h Boolean Algebra", meta: "Prerequisite · On Track", pct: 100 },
      { label: "Viva · Explain Race-Around", meta: "Rubric Clarity: 8/10", pct: 80 },
      { label: "SM-2 Queue · 6 Flashcards Due", meta: "Next interval: 4 days", pct: 65 },
    ],
  },
];

const WORKFLOW_NODES = [
  { num: "1", title: "Ingest", desc: "Syllabus, Notes & PYQ PDFs parsed with page numbers" },
  { num: "2", title: "Analyze", desc: "Semantic gap detection & repeated PYQ clustering" },
  { num: "3", title: "Diagnose", desc: "Source quizzes & NetworkX prerequisite mastery" },
  { num: "4", title: "Master", desc: "Survival-mode planner, AI Viva & SM-2 recall" },
];

export function LandingPage() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [scrolled, setScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeHeroTab, setActiveHeroTab] = useState("gaps");
  const [activeFeature, setActiveFeature] = useState(0);
  const [activeShowcase, setActiveShowcase] = useState(0);

  const { scrollY } = useScroll();
  useMotionValueEvent(scrollY, "change", (latest) => {
    setScrolled(latest > 24);
  });

  const currentHero = HERO_TABS.find((t) => t.id === activeHeroTab) || HERO_TABS[0];
  const currentShowcase = SHOWCASE_STEPS[activeShowcase] || SHOWCASE_STEPS[0];

  return (
    <div className="min-h-screen bg-[#050816] bg-slate-950 text-slate-100 selection:bg-indigo-500/30 selection:text-indigo-200 overflow-x-clip">
      <ScrollProgressBar />

      {/* Glass Sticky Navigation Bar */}
      <header
        className={`sticky top-0 z-40 transition-all duration-300 ${
          scrolled
            ? "border-b border-slate-800/80 bg-slate-950/80 backdrop-blur-xl shadow-lg shadow-indigo-950/20"
            : "border-b border-transparent bg-transparent backdrop-blur-sm"
        }`}
      >
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5 group">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-md shadow-indigo-500/25 transition-transform duration-200 group-hover:scale-105">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                <path d="M6 12v5c3 3 9 3 12 0v-5" />
              </svg>
            </span>
            <span className="font-display text-base font-bold tracking-tight text-white sm:text-lg">
              AI Study Pal <span className="text-indigo-400">V2</span>
            </span>
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-300">
            <a href="#features" className="hover:text-white transition-colors">Features</a>
            <a href="#showcase" className="hover:text-white transition-colors">Showcase</a>
            <a href="#workflow" className="hover:text-white transition-colors">Workflow</a>
          </nav>

          <div className="hidden md:flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              className="rounded-xl border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs font-medium text-slate-300 hover:border-indigo-500/50 hover:text-white transition cursor-pointer"
            >
              {theme === "dark" ? "Light" : "Dark"}
            </button>
            {user ? (
              <Link
                to="/dashboard"
                className="rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2 text-sm font-semibold text-white shadow-md shadow-indigo-600/25 hover:from-indigo-500 hover:to-violet-500 transition"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-2 text-sm font-medium text-slate-200 hover:border-slate-700 hover:text-white transition"
                >
                  Sign In
                </Link>
                <Link
                  to="/signup"
                  className="rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2 text-sm font-semibold text-white shadow-md shadow-indigo-600/25 hover:from-indigo-500 hover:to-violet-500 transition"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileMenuOpen}
            className="md:hidden rounded-xl border border-slate-800 bg-slate-900/70 p-2 text-slate-200 cursor-pointer"
          >
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
              {mobileMenuOpen ? (
                <path d="M18 6L6 18M6 6l12 12" />
              ) : (
                <path d="M4 6h16M4 12h16M4 18h16" />
              )}
            </svg>
          </button>
        </div>

        <AnimatePresence>
          {mobileMenuOpen && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.18 }}
              className="md:hidden border-t border-slate-800 bg-slate-950/95 backdrop-blur-xl px-4 py-4 space-y-3"
            >
              <div className="flex flex-col gap-2 text-sm text-slate-300">
                <a href="#features" onClick={() => setMobileMenuOpen(false)} className="py-1.5 hover:text-white">Features</a>
                <a href="#showcase" onClick={() => setMobileMenuOpen(false)} className="py-1.5 hover:text-white">Showcase</a>
                <a href="#workflow" onClick={() => setMobileMenuOpen(false)} className="py-1.5 hover:text-white">Workflow</a>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800">
                <button
                  type="button"
                  onClick={toggleTheme}
                  className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-300 cursor-pointer"
                >
                  {theme === "dark" ? "Light Mode" : "Dark Mode"}
                </button>
                {user ? (
                  <Link
                    to="/dashboard"
                    className="flex-1 text-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
                  >
                    Open Dashboard
                  </Link>
                ) : (
                  <>
                    <Link to="/login" className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200">
                      Sign In
                    </Link>
                    <Link to="/signup" className="flex-1 text-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white">
                      Get Started
                    </Link>
                  </>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      {/* Cinematic Hero Section */}
      <section className="relative pt-14 pb-20 sm:pt-20 sm:pb-28">
        {/* Ambient radial gradients with subtle parallax */}
        <ParallaxLayer offset={28} className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -top-24 left-1/2 h-96 w-[44rem] -translate-x-1/2 rounded-full bg-indigo-600/20 blur-3xl" />
          <div className="absolute top-32 right-0 h-72 w-72 rounded-full bg-violet-600/15 blur-3xl" />
        </ParallaxLayer>

        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            {/* Hero Copy */}
            <div className="lg:col-span-6">
              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45 }}
                className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-semibold text-indigo-300"
              >
                <span className="h-2 w-2 rounded-full bg-indigo-400" />
                Local-First Adaptive Academic Intelligence
              </motion.div>

              <h1 className="mt-6 font-display text-4xl font-extrabold tracking-tight text-white sm:text-5xl lg:text-6xl leading-[1.08]">
                <motion.span
                  initial={{ opacity: 0, y: 18 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, delay: 0.08 }}
                  className="block"
                >
                  Master Every Syllabus.
                </motion.span>
                <motion.span
                  initial={{ opacity: 0, y: 18 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, delay: 0.18 }}
                  className="block bg-gradient-to-r from-indigo-400 via-violet-400 to-cyan-300 bg-clip-text text-transparent"
                >
                  Close Every Study Gap.
                </motion.span>
              </h1>

              <motion.p
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: 0.28 }}
                className="mt-5 max-w-xl text-base leading-relaxed text-slate-300 sm:text-lg"
              >
                Upload your university syllabus, lecture notes, and past exam papers. AI Study Pal V2 pinpoints missing topics with page citations, maps repeated PYQ concepts, detects weak prerequisites, and builds your daily exam plan.
              </motion.p>

              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45, delay: 0.36 }}
                className="mt-8 flex flex-wrap items-center gap-3.5"
              >
                {user ? (
                  <Link
                    to="/dashboard"
                    className="rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/30 hover:from-indigo-500 hover:to-violet-500 transition"
                  >
                    Continue to Dashboard &rarr;
                  </Link>
                ) : (
                  <>
                    <Link
                      to="/signup"
                      className="rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/30 hover:from-indigo-500 hover:to-violet-500 transition"
                    >
                      Start Studying Free &rarr;
                    </Link>
                    <Link
                      to="/login"
                      className="rounded-xl border border-slate-700 bg-slate-900/70 px-6 py-3.5 text-sm font-semibold text-slate-200 hover:border-indigo-500/50 hover:text-white transition"
                    >
                      Sign In
                    </Link>
                  </>
                )}
              </motion.div>

              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.5, delay: 0.45 }}
                className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-400"
              >
                <span>PyMuPDF Page Provenance</span>
                <span>&bull;</span>
                <span>NetworkX Prerequisite Graphs</span>
                <span>&bull;</span>
                <span>SM-2 Spaced Repetition</span>
              </motion.div>
            </div>

            {/* Floating Application Dashboard Preview (Clearly Labelled Demo Data) */}
            <div className="lg:col-span-6">
              <ParallaxLayer offset={-18}>
                <motion.div
                  initial={{ opacity: 0, y: 24, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.65, delay: 0.2, ease: [0.22, 1, 0.36, 1] }}
                  whileHover={{ y: -4 }}
                  className="rounded-2xl border border-slate-800/90 bg-slate-900/80 p-5 sm:p-6 shadow-2xl shadow-indigo-950/50 backdrop-blur-xl"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-4">
                    <div className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full bg-rose-500/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                      <span className="ml-2 text-xs font-medium text-slate-400">
                        {currentHero.badge}
                      </span>
                    </div>
                    <div className="flex rounded-lg border border-slate-800 bg-slate-950/70 p-0.5">
                      {HERO_TABS.map((tab) => (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => setActiveHeroTab(tab.id)}
                          className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition cursor-pointer ${
                            activeHeroTab === tab.id
                              ? "bg-indigo-600 text-white"
                              : "text-slate-400 hover:text-white"
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <AnimatePresence mode="wait">
                    <motion.div
                      key={currentHero.id}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.22 }}
                      className="mt-5 space-y-4"
                    >
                      <div className="flex items-end justify-between gap-4">
                        <div>
                          <p className="text-[11px] font-semibold uppercase tracking-wider text-indigo-400">
                            Live Workspace Preview
                          </p>
                          <h2 className="mt-0.5 text-base font-semibold text-white">
                            {currentHero.headline}
                          </h2>
                        </div>
                        <div className="text-right">
                          <p className="text-2xl font-bold text-white">{currentHero.metric}</p>
                          <p className="text-[11px] text-slate-400">{currentHero.metricLabel}</p>
                        </div>
                      </div>

                      <div className="space-y-3">
                        {currentHero.rows.map((row) => (
                          <div
                            key={row.title}
                            className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5"
                          >
                            <div className="flex items-center justify-between gap-2 text-xs">
                              <span className="font-medium text-slate-100">{row.title}</span>
                              <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[11px] font-semibold text-indigo-300">
                                {row.status}
                              </span>
                            </div>
                            <div className="mt-2">
                              <AnimatedProgressBar percent={row.pct} />
                            </div>
                            <p className="mt-1.5 text-[11px] text-slate-400">{row.ref}</p>
                          </div>
                        ))}
                      </div>
                    </motion.div>
                  </AnimatePresence>
                </motion.div>
              </ParallaxLayer>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Feature Cards */}
      <section id="features" className="relative py-20 border-t border-slate-800/70">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <RevealOnScroll className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              Platform Capabilities
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              Six specialized engines built for university exams
            </h2>
            <p className="mt-3 text-sm sm:text-base text-slate-400">
              Select any module card to inspect how it connects your course materials to measurable exam readiness.
            </p>
          </RevealOnScroll>

          <StaggerGroup className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat, idx) => {
              const isSelected = activeFeature === idx;
              return (
                <StaggerItem key={feat.id}>
                  <motion.button
                    type="button"
                    onClick={() => setActiveFeature(idx)}
                    whileHover={{ y: -4 }}
                    transition={{ duration: 0.2 }}
                    className={`h-full w-full text-left rounded-2xl border bg-gradient-to-br p-6 transition cursor-pointer ${
                      feat.accent
                    } ${
                      isSelected
                        ? "ring-2 ring-indigo-400/70 shadow-xl shadow-indigo-950/40"
                        : "hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full border border-white/10 bg-slate-950/50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-300">
                        {feat.tag}
                      </span>
                      <span className="text-xs font-mono text-slate-400">0{idx + 1}</span>
                    </div>
                    <h3 className="mt-4 font-display text-lg font-bold text-white">
                      {feat.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-300">
                      {feat.summary}
                    </p>
                    <p className="mt-4 border-t border-white/10 pt-3 text-xs font-medium text-indigo-300">
                      {feat.highlight}
                    </p>
                  </motion.button>
                </StaggerItem>
              );
            })}
          </StaggerGroup>
        </div>
      </section>

      {/* Sticky Product Showcase Section */}
      <section id="showcase" className="relative py-24 border-t border-slate-800/70 bg-gradient-to-b from-slate-950 via-indigo-950/15 to-slate-950">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <RevealOnScroll className="max-w-2xl mb-14">
            <p className="text-xs font-semibold uppercase tracking-widest text-violet-400">
              Guided Product Walkthrough
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              From raw PDFs to a daily exam strategy
            </h2>
          </RevealOnScroll>

          <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
            {/* Sticky Left Preview */}
            <div className="lg:col-span-5 lg:sticky lg:top-24">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/90 p-6 shadow-2xl shadow-indigo-950/40 backdrop-blur-xl">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span className="font-semibold uppercase tracking-wider text-indigo-400">
                    Step {currentShowcase.step} · Demo State
                  </span>
                  <span>Interactive Preview</span>
                </div>

                <AnimatePresence mode="wait">
                  <motion.div
                    key={currentShowcase.step}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    transition={{ duration: 0.25 }}
                    className="mt-4"
                  >
                    <h3 className="font-display text-xl font-bold text-white">
                      {currentShowcase.previewTitle}
                    </h3>
                    <div className="mt-5 space-y-3.5">
                      {currentShowcase.previewItems.map((item) => (
                        <div
                          key={item.label}
                          className="rounded-xl border border-slate-800 bg-slate-950/80 p-3.5"
                        >
                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="font-semibold text-white">{item.label}</span>
                            <span className="text-indigo-300 font-mono">{item.pct}%</span>
                          </div>
                          <p className="mt-1 text-[11px] text-slate-400">{item.meta}</p>
                          <div className="mt-2">
                            <AnimatedProgressBar percent={item.pct} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>

            {/* Right Storytelling Steps */}
            <div className="lg:col-span-7 space-y-6">
              {SHOWCASE_STEPS.map((s, idx) => {
                const isActive = activeShowcase === idx;
                return (
                  <motion.div
                    key={s.step}
                    onViewportEnter={() => setActiveShowcase(idx)}
                    viewport={{ amount: 0.55 }}
                    onClick={() => setActiveShowcase(idx)}
                    className={`rounded-2xl border p-6 sm:p-8 transition cursor-pointer ${
                      isActive
                        ? "border-indigo-500/60 bg-slate-900/90 shadow-lg shadow-indigo-950/30"
                        : "border-slate-800/80 bg-slate-900/40 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/20 font-mono text-xs font-bold text-indigo-300">
                        {s.step}
                      </span>
                      <h3 className="font-display text-lg sm:text-xl font-bold text-white">
                        {s.title}
                      </h3>
                    </div>
                    <p className="mt-3 text-sm sm:text-base leading-relaxed text-slate-300">
                      {s.body}
                    </p>
                  </motion.div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* Animated Academic Workflow Visualization */}
      <section id="workflow" className="relative py-20 border-t border-slate-800/70">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <RevealOnScroll className="text-center max-w-2xl mx-auto">
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              End-to-End Pipeline
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              How every module reinforces the next
            </h2>
          </RevealOnScroll>

          <StaggerGroup className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_NODES.map((node, idx) => (
              <StaggerItem key={node.num}>
                <div className="relative h-full rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
                  <div className="flex items-center justify-between">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 font-display text-sm font-bold text-white">
                      {node.num}
                    </span>
                    {idx < WORKFLOW_NODES.length - 1 && (
                      <span className="hidden lg:inline text-xs font-mono text-indigo-400">
                        &rarr;
                      </span>
                    )}
                  </div>
                  <h3 className="mt-4 font-display text-lg font-bold text-white">{node.title}</h3>
                  <p className="mt-2 text-sm text-slate-400 leading-relaxed">{node.desc}</p>
                </div>
              </StaggerItem>
            ))}
          </StaggerGroup>
        </div>
      </section>

      {/* Call to Action Banner */}
      <section className="py-16 px-4 sm:px-6 lg:px-8">
        <RevealOnScroll className="mx-auto max-w-5xl rounded-3xl border border-indigo-500/30 bg-gradient-to-r from-indigo-950/80 via-slate-900 to-violet-950/80 p-8 sm:p-12 text-center shadow-2xl">
          <h2 className="font-display text-2xl sm:text-4xl font-bold text-white">
            Ready to organize your semester with real data?
          </h2>
          <p className="mt-3 max-w-2xl mx-auto text-sm sm:text-base text-slate-300">
            Create an account to upload your courses, run syllabus gap analyses, and generate personalized exam schedules.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3.5">
            <Link
              to={user ? "/dashboard" : "/signup"}
              className="rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/30 hover:from-indigo-500 hover:to-violet-500 transition"
            >
              {user ? "Go to My Dashboard" : "Create Free Account"}
            </Link>
            {!user && (
              <Link
                to="/login"
                className="rounded-xl border border-slate-700 bg-slate-900/70 px-6 py-3 text-sm font-semibold text-slate-200 hover:text-white transition"
              >
                Sign In to Existing Account
              </Link>
            )}
          </div>
        </RevealOnScroll>
      </section>

      {/* Professional Footer */}
      <footer className="border-t border-slate-800/80 bg-slate-950 py-10">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div>
            <p className="font-display text-sm font-bold text-white">
              AI Study Pal <span className="text-indigo-400">V2</span>
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Adaptive Academic Intelligence Platform &middot; Local-First Document Processing
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-5 text-xs text-slate-400">
            <a href="#features" className="hover:text-white transition">Features</a>
            <a href="#showcase" className="hover:text-white transition">Showcase</a>
            <Link to="/login" className="hover:text-white transition">Sign In</Link>
            <Link to="/signup" className="hover:text-white transition">Sign Up</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
