import {
  AnimatePresence,
  m,
  useMotionValueEvent,
  useScroll,
} from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  BookOpenCheck,
  CalendarClock,
  ChevronDown,
  FileSearch,
  GitBranch,
  GraduationCap,
  Menu,
  Mic,
  Moon,
  RotateCw,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AnimatedProgressBar,
  ContainerScrollReveal,
  RevealOnScroll,
  ScrollProgressBar,
  SplitTextReveal,
  StaggerGroup,
  StaggerItem,
} from "../components/motion/ScrollPrimitives";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const PREVIEW_TABS = [
  {
    id: "overview",
    label: "Dashboard Overview",
    badge: "Demonstration Data · Sample Course",
    kpis: [
      { label: "Syllabus Coverage", value: "68%", accent: "text-[#6366F1]" },
      { label: "Quiz Accuracy", value: "74%", accent: "text-emerald-700 dark:text-[#34D399]" },
      { label: "Weak Concepts", value: "2", accent: "text-amber-300" },
      { label: "Revision Due", value: "6", accent: "text-accent-text" },
    ],
    rows: [
      { title: "Recommended: Strengthen Boolean Algebra (Prereq)", badge: "Priority 1", pct: 42, note: "Triggered by <60% quiz score in 4-Variable K-Maps" },
      { title: "Unit 5 · Cache & Virtual Memory", badge: "Covered", pct: 84, note: "Lecture_Notes_U5.pdf · Page 4" },
      { title: "Unit 1 · Gray & BCD Codes", badge: "Covered", pct: 88, note: "Lecture_Notes_U1.pdf · Page 2" },
    ],
  },
  {
    id: "gaps",
    label: "Gap Analysis",
    badge: "Demonstration Data · Syllabus vs Notes",
    kpis: [
      { label: "Covered", value: "14", accent: "text-emerald-700 dark:text-[#34D399]" },
      { label: "Partial / Mention", value: "11", accent: "text-amber-300" },
      { label: "Missing", value: "6", accent: "text-rose-300" },
      { label: "Formula", value: "Verified", accent: "text-accent-text" },
    ],
    rows: [
      { title: "Cache Memory & Virtual Memory", badge: "Explanatory", pct: 84, note: "Matched in lecture notes (p. 4)" },
      { title: "UV-EPROM (matched via EPROM)", badge: "Assignment Mention", pct: 39, note: "Capped at 39% — upload lecture prose" },
      { title: "Mealy Machine Circuits", badge: "Missing", pct: 8, note: "Scheduled automatically in Study Planner" },
    ],
  },
  {
    id: "plan",
    label: "Study Plan",
    badge: "Demonstration Data · 6 Days Left",
    kpis: [
      { label: "Daily Target", value: "2.5h", accent: "text-[#6366F1]" },
      { label: "Mode", value: "Survival", accent: "text-amber-300" },
      { label: "Tasks Done", value: "5/12", accent: "text-emerald-700 dark:text-[#34D399]" },
      { label: "Prereq Order", value: "Active", accent: "text-accent-text" },
    ],
    rows: [
      { title: "1. Boolean Algebra Review", badge: "1.0h Today", pct: 100, note: "Prerequisite for K-Maps" },
      { title: "2. 4-Variable K-Map Practice", badge: "1.0h Today", pct: 60, note: "Asked 4x in past papers" },
      { title: "3. SM-2 Flashcard Recall", badge: "0.5h Today", pct: 40, note: "6 cards due today" },
    ],
  },
];

const STICKY_FEATURES = [
  {
    id: "gap",
    step: "01",
    icon: FileSearch,
    title: "Syllabus Gap Analyzer",
    description:
      "Parse units and topics directly from your university syllabus PDF, edit them anytime, and compare them against your notes with exact page references—separating assignment mentions from true lecture coverage.",
    demoTitle: "Syllabus vs. Notes Gap Matrix (Demo)",
    demoItems: [
      { name: "Cache Memory & Virtual Memory", tag: "Covered · Notes p. 4", pct: 84, color: "bg-[#34D399]" },
      { name: "UV-EPROM (via EPROM)", tag: "Assignment Mention · 39%", pct: 39, color: "bg-amber-400" },
      { name: "Mealy State Machine Circuits", tag: "Missing · 0%", pct: 6, color: "bg-rose-400" },
    ],
  },
  {
    id: "pyq",
    step: "02",
    icon: BookOpenCheck,
    title: "Previous Year Paper Intelligence",
    description:
      "Extract multi-line questions, exam years, and marks from past papers. Group questions by syllabus topic and cluster semantically repeated concepts so you know which units carry historical weight.",
    demoTitle: "Repeated Concept Clusters (Demo)",
    demoItems: [
      { name: "K-Map Simplification (Unit 2)", tag: "4x Repeated · 2022–2025", pct: 90, color: "bg-accent" },
      { name: "SRAM vs DRAM & Cache (Unit 5)", tag: "3x Repeated · 5 Marks", pct: 74, color: "bg-[#A78BFA]" },
      { name: "Race-Around in JK Flip-Flop (Unit 4)", tag: "2x Repeated · 5 Marks", pct: 55, color: "bg-accent" },
    ],
  },
  {
    id: "weakness",
    step: "03",
    icon: GitBranch,
    title: "Adaptive Weakness Detection",
    description:
      "Distinguish untested topics from genuine weak concepts using actual quiz attempts. A NetworkX prerequisite dependency graph surfaces foundational gaps before you drill advanced topics.",
    demoTitle: "Prerequisite Dependency Diagnosis (Demo)",
    demoItems: [
      { name: "Boolean Algebra (Prerequisite)", tag: "Diagnose First · Foundational", pct: 45, color: "bg-amber-400" },
      { name: "4-Variable K-Maps", tag: "Weak (< 60%) · 2 Attempts", pct: 35, color: "bg-rose-400" },
      { name: "Gray & Excess-3 Codes", tag: "Mastered (90%)", pct: 90, color: "bg-[#34D399]" },
    ],
  },
  {
    id: "planner",
    step: "04",
    icon: CalendarClock,
    title: "Personalized Study Planner",
    description:
      "Generate daily and weekly study schedules based on your exam date, daily study hours, prerequisite order, syllabus gaps, and PYQ importance—with one-click missed-task rescheduling and Exam Survival Mode.",
    demoTitle: "Prerequisite-Ordered Schedule (Demo)",
    demoItems: [
      { name: "Day 1 · Boolean Algebra (1.0h)", tag: "Prerequisite · Scheduled", pct: 100, color: "bg-[#34D399]" },
      { name: "Day 1 · K-Map Reduction (1.0h)", tag: "High PYQ Priority", pct: 72, color: "bg-accent" },
      { name: "Day 2 · Mealy FSM Design (1.5h)", tag: "Missing Coverage", pct: 48, color: "bg-[#A78BFA]" },
    ],
  },
];

const BENTO_CARDS = [
  {
    id: "viva",
    icon: Mic,
    title: "AI Viva Simulator",
    description:
      "Practice one-question-at-a-time oral exams grounded in your uploaded materials, with adaptive follow-up questions and rubric clarity feedback.",
    meta: "Interactive turn-by-turn oral evaluation",
    span: "md:col-span-2",
  },
  {
    id: "revision",
    icon: RotateCw,
    title: "Smart Revision",
    description:
      "SM-2 spaced repetition flashcards with Today's Revision Queue and adaptive recall intervals.",
    meta: "Connected to quiz performance",
    span: "md:col-span-1",
  },
  {
    id: "quizzes",
    icon: Target,
    title: "Practice Quizzes",
    description:
      "Source-grounded and manual MCQs with timers, strict answer hiding before submission, and page-cited explanations.",
    meta: "Easy, Medium & Hard tiers",
    span: "md:col-span-1",
  },
  {
    id: "analytics",
    icon: BarChart3,
    title: "Performance Analytics",
    description:
      "Subject-wise syllabus coverage, quiz accuracy trends, weak vs. strong concepts, and real study plan completion metrics.",
    meta: "100% backed by PostgreSQL records",
    span: "md:col-span-2",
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
    a: "You enter your exam date, available daily study hours, and subjects. The planner orders topics using prerequisite dependencies, syllabus gaps, weak quiz topics, and historical PYQ frequency, and supports Survival Mode plus automatic missed-task rescheduling.",
  },
  {
    q: "How is my document privacy protected?",
    a: "Uploaded PDFs are stored outside publicly served web directories, authenticated via session cookies and CSRF protection, and strictly isolated per user in PostgreSQL.",
  },
  {
    q: "Does AI Study Pal V2 require external AI APIs?",
    a: "No. Core parsing, gap analysis, PYQ clustering, weakness graphs, study planning, and SM-2 spaced repetition run locally. Optional Gemini API features only run if you explicitly grant consent in Settings.",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const [activeSticky, setActiveSticky] = useState(0);
  const [openFaq, setOpenFaq] = useState(0);

  const { scrollY } = useScroll();
  useMotionValueEvent(scrollY, "change", (y) => {
    setScrolled(y > 24);
  });

  const currentTab = PREVIEW_TABS.find((t) => t.id === activeTab) || PREVIEW_TABS[0];
  const currentSticky = STICKY_FEATURES[activeSticky] || STICKY_FEATURES[0];

  return (
    <div className="min-h-screen bg-transparent text-text-primary selection:bg-accent/30 overflow-x-clip">
      <ScrollProgressBar />

      {/* SECTION A — Minimal Floating Navigation */}
      <header
        className={`sticky top-0 z-40 transition-all duration-200 ${
          scrolled
            ? "glass-surface rounded-none border-x-0 border-t-0 border-b border-border-token"
            : "border-b border-transparent bg-transparent"
        }`}
      >
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-accent text-text-primary shadow-[0_6px_18px_-6px_var(--accent-glow)]">
              <GraduationCap className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="font-display text-base font-bold tracking-tight text-text-primary">
              AI Study Pal
            </span>
          </Link>

          <nav aria-label="Main navigation" className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-700 dark:text-slate-200">
            <a href="#features" className="hover:text-indigo-600 dark:hover:text-text-primary transition-colors duration-150">Features</a>
            <a href="#how-it-works" className="hover:text-indigo-600 dark:hover:text-text-primary transition-colors duration-150">How It Works</a>
            <a href="#faq" className="hover:text-indigo-600 dark:hover:text-text-primary transition-colors duration-150">FAQ</a>
          </nav>

          <div className="hidden md:flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              className="glass-surface rounded-xl p-2 text-text-muted hover:text-text-primary transition cursor-pointer"
            >
              {theme === "dark" ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-indigo-600" />}
            </button>
            {user ? (
              <Link
                to="/dashboard"
                className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover transition duration-150"
              >
                Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="glass-surface rounded-xl px-4 py-2 text-sm font-medium text-text-primary hover:border-[var(--border-strong)] transition duration-150"
                >
                  Login
                </Link>
                <Link
                  to="/signup"
                  className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white shadow-[0_8px_20px_-6px_var(--accent-glow)] hover:bg-accent-hover transition duration-150"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            className="md:hidden glass-surface rounded-xl p-2 text-text-muted hover:text-text-primary transition cursor-pointer"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        <AnimatePresence>
          {mobileOpen && (
            <m.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.18 }}
              className="md:hidden border-t border-border-token bg-[var(--glass-bg-subtle)]/95 backdrop-blur-xl px-4 py-4 space-y-3"
            >
              <div className="flex flex-col gap-2 text-sm text-text-muted">
                <a href="#features" onClick={() => setMobileOpen(false)} className="py-1.5 hover:text-text-primary">Features</a>
                <a href="#how-it-works" onClick={() => setMobileOpen(false)} className="py-1.5 hover:text-text-primary">How It Works</a>
                <a href="#faq" onClick={() => setMobileOpen(false)} className="py-1.5 hover:text-text-primary">FAQ</a>
              </div>
              <div className="flex items-center gap-2 pt-2 border-t border-border-token">
                <button
                  type="button"
                  onClick={toggleTheme}
                  aria-label="Toggle theme"
                  className="rounded-lg border border-border-token glass-surface p-2 text-text-muted cursor-pointer"
                >
                  {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                </button>
                {user ? (
                  <Link to="/dashboard" className="flex-1 text-center rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white">
                    Dashboard
                  </Link>
                ) : (
                  <>
                    <Link to="/login" className="rounded-lg border border-border-token px-4 py-2 text-sm text-text-primary">
                      Login
                    </Link>
                    <Link to="/signup" className="flex-1 text-center rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white">
                      Get Started
                    </Link>
                  </>
                )}
              </div>
            </m.div>
          )}
        </AnimatePresence>
      </header>

      <main id="main-content">
      {/* SECTION B — Hero with Subtle Aurora & Split-Text Reveal */}
      <section className="relative pt-20 pb-16 sm:pt-28 sm:pb-24 overflow-hidden">
        {/* Subtle low-intensity Aurora lighting */}
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="aurora-layer absolute -top-36 left-1/2 h-[32rem] w-[60rem] -translate-x-1/2 rounded-full bg-gradient-to-r from-[#6366F1]/18 via-[#A78BFA]/14 to-[#22D3EE]/10 blur-[110px]" />
        </div>

        <div className="relative mx-auto max-w-5xl px-4 text-center sm:px-6">
          <m.div
            initial={{ opacity: 1, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.38, ease: [0.22, 1, 0.36, 1] }}
            className="glass-surface inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-medium text-accent-text"
          >
            <Sparkles className="h-3.5 w-3.5 text-accent-text" aria-hidden="true" />
            Adaptive Academic Intelligence
          </m.div>

          <h1 className="mt-7 font-display text-[clamp(2.75rem,7vw,5.5rem)] font-bold tracking-[-0.03em] text-text-primary leading-[1.04]">
            <SplitTextReveal
              text="Know what to study next."
              highlightWords={["study", "next."]}
            />
          </h1>

          <m.p
            initial={{ opacity: 1, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.38, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="mt-6 mx-auto max-w-2xl text-base sm:text-lg leading-relaxed text-text-muted"
          >
            Turn your syllabus, notes and past papers into a personalized exam preparation plan.
          </m.p>

          <m.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: 0.36, ease: [0.22, 1, 0.36, 1] }}
            className="mt-9 flex flex-wrap items-center justify-center gap-3.5"
          >
            <Link
              to={user ? "/dashboard" : "/signup"}
              className="inline-flex items-center gap-2 rounded-xl bg-accent px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 hover:bg-accent-hover transition duration-150"
            >
              {user ? "Open Dashboard" : "Get Started"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <a
              href="#features"
              className="glass-surface inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold text-text-primary hover:border-[var(--border-strong)] transition duration-150"
            >
              Explore Features
            </a>
          </m.div>
        </div>
      </section>

      {/* SECTION C — Cinematic Dashboard Reveal (Container Scroll Animation) */}
      <section className="pb-24 px-4 sm:px-6">
        <ContainerScrollReveal className="mx-auto max-w-5xl">
          <div className="glass-surface-elevated rounded-3xl p-4 sm:p-6">
            {/* Window Top Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-token pb-4">
              <div className="flex items-center gap-2.5">
                <div className="flex gap-1.5" aria-hidden="true">
                  <span className="h-2.5 w-2.5 rounded-full bg-slate-400/50" />
                  <span className="h-2.5 w-2.5 rounded-full bg-slate-400/50" />
                  <span className="h-2.5 w-2.5 rounded-full bg-slate-400/50" />
                </div>
                <span className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-1 text-[11px] font-medium text-text-muted">
                  {currentTab.badge}
                </span>
              </div>

              <div className="flex rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-0.5">
                {PREVIEW_TABS.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium transition duration-150 cursor-pointer ${
                      activeTab === tab.id
                        ? "bg-accent text-white"
                        : "text-text-muted hover:text-text-primary"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <AnimatePresence mode="wait">
              <m.div
                key={currentTab.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                className="mt-5 space-y-5"
              >
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {currentTab.kpis.map((kpi) => (
                    <div
                      key={kpi.label}
                      className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5"
                    >
                      <p className="text-[11px] text-text-muted">{kpi.label}</p>
                      <p className={`mt-1 font-display text-xl font-bold ${kpi.accent}`}>
                        {kpi.value}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="space-y-2.5">
                  {currentTab.rows.map((row) => (
                    <div
                      key={row.title}
                      className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-text-primary">{row.title}</span>
                        <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-200">
                          {row.badge}
                        </span>
                      </div>
                      <div className="mt-2">
                        <AnimatedProgressBar percent={row.pct} label={row.title} />
                      </div>
                      <p className="mt-1.5 text-[11px] text-text-muted">{row.note}</p>
                    </div>
                  ))}
                </div>
              </m.div>
            </AnimatePresence>
          </div>
        </ContainerScrollReveal>
      </section>

      {/* SECTION D — Interactive Feature Showcase (Sticky Scroll Reveal) */}
      <section id="how-it-works" className="py-24 sm:py-28 border-t border-border-token bg-[var(--glass-bg-subtle)]">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <RevealOnScroll className="max-w-2xl mb-14">
            <p className="text-xs font-semibold uppercase tracking-widest text-accent-text">
              How It Works
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-text-primary sm:text-4xl">
              Four connected engines from syllabus to exam day
            </h2>
          </RevealOnScroll>

          <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
            {/* Left Side: Feature Titles & Descriptions */}
            <div className="lg:col-span-6 space-y-5">
              {STICKY_FEATURES.map((item, idx) => {
                const Icon = item.icon;
                const isActive = activeSticky === idx;
                return (
                  <m.div
                    key={item.id}
                    onViewportEnter={() => setActiveSticky(idx)}
                    viewport={{ amount: 0.55 }}
                    onClick={() => setActiveSticky(idx)}
                    className={`rounded-2xl border p-6 transition duration-150 cursor-pointer ${
                      isActive
                        ? "border-[#6366F1]/60 bg-[#111827] shadow-lg shadow-black/30"
                        : "border-border-token bg-[var(--glass-bg-subtle)]/70 hover:border-border-token"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/15 text-accent-text">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <span className="text-[11px] font-mono text-text-muted">STEP {item.step}</span>
                        <h3 className="font-display text-lg font-bold text-text-primary">{item.title}</h3>
                      </div>
                    </div>
                    <p className="mt-3 text-sm leading-relaxed text-text-muted">
                      {item.description}
                    </p>

                    {/* Mobile inline preview */}
                    <div className="mt-4 lg:hidden rounded-xl border border-border-token glass-surface p-3.5 space-y-2.5">
                      {item.demoItems.map((d) => (
                        <div key={d.name} className="text-xs">
                          <div className="flex justify-between gap-2 text-slate-200">
                            <span className="truncate">{d.name}</span>
                            <span className="shrink-0 text-accent-text">{d.tag}</span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full rounded-full bg-[var(--glass-bg-subtle)] overflow-hidden">
                            <div className={`h-full rounded-full ${d.color}`} style={{ width: `${d.pct}%` }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </m.div>
                );
              })}
            </div>

            {/* Right Side: Desktop Sticky Visual Demonstration */}
            <div className="hidden lg:block lg:col-span-6 lg:sticky lg:top-24">
              <div className="rounded-2xl border border-border-token bg-[#111827] p-6 shadow-xl">
                <div className="flex items-center justify-between text-xs text-text-muted border-b border-border-token pb-3.5">
                  <span className="font-semibold text-accent-text">
                    STEP {currentSticky.step} · LIVE PREVIEW
                  </span>
                  <span>Demo Data</span>
                </div>
                <AnimatePresence mode="wait">
                  <m.div
                    key={currentSticky.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.22 }}
                    className="mt-5"
                  >
                    <h3 className="font-display text-lg font-bold text-text-primary">
                      {currentSticky.demoTitle}
                    </h3>
                    <div className="mt-4 space-y-3.5">
                      {currentSticky.demoItems.map((d) => (
                        <div
                          key={d.name}
                          className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4"
                        >
                          <div className="flex items-center justify-between gap-3 text-xs">
                            <span className="font-medium text-text-primary">{d.name}</span>
                            <span className="shrink-0 rounded-md bg-[var(--glass-bg-subtle)] px-2 py-0.5 text-[11px] text-accent-text">
                              {d.tag}
                            </span>
                          </div>
                          <div className="mt-2.5">
                            <AnimatedProgressBar
                              percent={d.pct}
                              label={d.name}
                              barClassName={`h-full w-full origin-left rounded-full ${d.color}`}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </m.div>
                </AnimatePresence>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION E — Bento Feature Grid */}
      <section id="features" className="py-24 sm:py-28 border-t border-border-token">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <RevealOnScroll className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-accent-text">
              Complete Academic Toolkit
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-text-primary sm:text-4xl">
              Built for active recall, diagnostics, and exam readiness
            </h2>
          </RevealOnScroll>

          <StaggerGroup className="mt-12 grid gap-4 md:grid-cols-3">
            {BENTO_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <StaggerItem key={card.id} className={card.span}>
                  <m.div
                    whileHover={{ y: -3 }}
                    transition={{ duration: 0.16 }}
                    className="h-full rounded-2xl border border-border-token bg-[#111827] p-6 hover:border-[#6366F1]/40 transition"
                  >
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-accent/15 text-accent-text">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <h3 className="mt-4 font-display text-lg font-bold text-text-primary">
                      {card.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-text-muted">
                      {card.description}
                    </p>
                    <p className="mt-4 border-t border-border-token pt-3 text-xs font-medium text-emerald-700 dark:text-[#34D399]">
                      {card.meta}
                    </p>
                  </m.div>
                </StaggerItem>
              );
            })}
          </StaggerGroup>
        </div>
      </section>

      {/* SECTION F — Accessible FAQ Accordion & Final CTA */}
      <section id="faq" className="py-24 sm:py-28 border-t border-border-token bg-[var(--glass-bg-subtle)]">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <RevealOnScroll className="text-center mb-10">
            <p className="text-xs font-semibold uppercase tracking-widest text-accent-text">
              Frequently Asked Questions
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-text-primary">
              Clear answers, no guesswork
            </h2>
          </RevealOnScroll>

          <div className="space-y-3">
            {FAQ_ITEMS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div
                  key={item.q}
                  className="rounded-xl border border-border-token bg-[#111827] overflow-hidden"
                >
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                    className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-semibold text-white hover:bg-[var(--glass-bg-subtle)]/30 transition cursor-pointer"
                  >
                    <span>{item.q}</span>
                    <ChevronDown
                      className={`h-4 w-4 shrink-0 text-text-muted transition-transform duration-200 ${
                        isOpen ? "rotate-180" : ""
                      }`}
                      aria-hidden="true"
                    />
                  </button>
                  <AnimatePresence initial={false}>
                    {isOpen && (
                      <m.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: 0.22 }}
                        className="overflow-hidden"
                      >
                        <p className="px-5 pb-4 text-sm leading-relaxed text-text-muted">
                          {item.a}
                        </p>
                      </m.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </div>
        </div>

        {/* Final Signup CTA */}
        <RevealOnScroll className="mx-auto mt-16 max-w-5xl px-4 sm:px-6">
          <div className="glass-surface rounded-2xl border border-accent/25 dark:border-[#6366F1]/30 bg-gradient-to-br from-white/85 via-indigo-50/75 to-sky-50/75 dark:from-[#111827] dark:via-[#0D1220] dark:to-[#111827] p-8 sm:p-12 text-center shadow-xl">
            <ShieldCheck className="mx-auto h-7 w-7 text-emerald-600 dark:text-[#34D399]" aria-hidden="true" />
            <h2 className="mt-4 font-display text-2xl sm:text-3xl font-bold text-text-primary">
              Start organizing your semester today
            </h2>
            <p className="mt-2.5 mx-auto max-w-xl text-sm text-text-muted">
              Create a free account to upload your syllabi and notes, uncover gaps, and build your personalized exam plan.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link
                to={user ? "/dashboard" : "/signup"}
                className="rounded-xl bg-accent px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface transition duration-150"
              >
                {user ? "Open Dashboard" : "Get Started"}
              </Link>
              {!user && (
                <Link
                  to="/login"
                  className="rounded-xl border border-border-token bg-white/80 dark:bg-[var(--glass-bg-subtle)] px-6 py-3 text-sm font-semibold text-text-primary hover:border-accent/45 hover:bg-white dark:hover:border-[var(--border-strong)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface transition duration-150"
                >
                  Login
                </Link>
              )}
            </div>
          </div>
        </RevealOnScroll>
      </section>
      </main>

      {/* Minimal Footer */}
      <footer className="border-t border-border-token bg-[var(--glass-bg-subtle)] py-8">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-center gap-2 text-xs text-text-muted">
            <GraduationCap className="h-4 w-4 text-[#6366F1]" aria-hidden="true" />
            <span className="font-semibold text-text-primary">AI Study Pal V2</span>
            <span>&middot;</span>
            <span>Adaptive Academic Intelligence Platform</span>
          </div>
          <div className="flex flex-wrap items-center gap-5 text-xs text-text-muted">
            <a href="#features" className="hover:text-text-primary transition">Features</a>
            <a href="#how-it-works" className="hover:text-text-primary transition">How It Works</a>
            <a href="#faq" className="hover:text-text-primary transition">FAQ</a>
            <Link to="/login" className="hover:text-text-primary transition">Login</Link>
            <Link to="/signup" className="hover:text-text-primary transition">Get Started</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
