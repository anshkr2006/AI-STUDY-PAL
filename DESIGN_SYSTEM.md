# AI Study Pal V2 — Design System & Animation Inventory

## 1. Visual Language

AI Study Pal V2 uses a **premium glassmorphism aesthetic** with semantic dark/light theme tokens, layered soft ambient gradients, rounded capsules/cards, and crisp high-contrast typography.

- **Default Theme:** Dark (`data-theme="dark"` on `<html>`, persisted in `localStorage` key `ai-study-pal-theme`).
- **Pre-paint Flash Prevention:** `frontend/index.html` includes a synchronous `<style>` block painting `#070a14` (dark) or `#eef2ff` (light) immediately before the inline theme-init script and React mount.

## 2. Theme Tokens (`frontend/src/index.css`)

| Token | Dark Mode | Light Mode |
|---|---|---|
| `--surface` | `#070a14` | `#eef2ff` |
| `--surface-elevated` | `#0f172a` | `#ffffff` |
| `--surface-glass` | `rgba(255,255,255,0.06)` | `rgba(255,255,255,0.68)` |
| `--text` | `#f8fafc` | `#0f172a` |
| `--text-muted` | `#a1a9bc` | `#334155` |
| `--accent` | `#4f46e5` | `#4338ca` |
| `--accent-text` | `#a5b4fc` | `#4338ca` |
| `--accent-hover` | `#6366f1` | `#4f46e5` |
| `--success` | `#34d399` | `#047857` |
| `--warning` | `#fbbf24` | `#b45309` |
| `--danger` | `#fb7185` | `#be123c` |
| `--info` | `#38bdf8` | `#0369a1` |

**Typography:**
- Body (`--font-sans`): `"Inter", ui-sans-serif, system-ui, sans-serif`
- Display headings (`--font-display`): `"Space Grotesk", "Inter", ui-sans-serif, system-ui, sans-serif` (`letter-spacing: -0.025em`)

**Glass Utility Classes:** `.glass-surface`, `.glass-surface-elevated`, `.glass-modal`, `.glass-skeleton`.

> **Important Gotcha:** `frontend/src/index.css` still has transitional light-theme overrides for legacy `.bg-slate-900` and `.text-white:where(:not(.bg-accent):not(.bg-indigo-600)...)` classes. For SVG-backed or custom-surface components (like `EyeFollow` pupils or `TaffyUploadButton` label), always use explicit inline colors (`#0f172a`, `#ffffff`) or semantic tokens so light-mode rules cannot wash them out.

## 3. Existing Micro-Animations (Must Preserve)

All motion runs inside `<LazyMotion features={loadMotionFeatures}>` (`domMax`) and `<MotionConfig reducedMotion="user">` in `frontend/src/App.jsx`. **Always use `m.*` from `framer-motion`**, never `motion.*`.

| Component | Path | Location | Behavior |
|---|---|---|---|
| `DayNightToggle` | `frontend/src/components/ui/DayNightToggle.jsx` | Landing navbar (desktop + mobile drawer) & `DashboardHeader` | `60×30px` (`56×28px` compact) `role="switch"` capsule. Light: sky-blue gradient + glowing sun + white cloud. Dark: deep navy + twinkling stars + cratered glowing moon. `~520ms` spring slide/morph wired to existing `useTheme()`. |
| `NewtonCradleLoader` | `frontend/src/components/ui/NewtonCradleLoader.jsx` | `App.jsx` fallback, `SyllabusAnalyzerSection`, `PyqAnalyzerSection`, `QuizzesSection`, `PlannerSection` | 5 glossy balls (blue, purple, pink, orange, lime) on thin strings under a theme-aware bar. GPU-composited CSS `newton-swing-left` / `newton-swing-right` keyframes (`1.45s` cycle) under `prefers-reduced-motion: no-preference`. Accessible `role="status"`. |
| `EyeFollow` | `frontend/src/components/ui/EyeFollow.jsx` | **Landing page navbar ONLY** (next to logo) | Two rounded white eyes with `#0f172a` pupils and specular highlights, crisp light-mode outline. `requestAnimationFrame` tracking (no React state per `pointermove`), clamped bounds, randomized blinking, pauses when tab hidden, disabled on touch-only `(pointer: coarse)` devices, respects `prefers-reduced-motion`. |
| `DynamicIslandNav` | `frontend/src/components/ui/DynamicIslandNav.jsx` | Landing page navbar (`Features`, `How It Works`, `FAQ`) | Floating glass pill with `LayoutGrid`, `Workflow`, `CircleHelp` icons. Framer Motion `layout` + `layoutId="dynamic-island-pill"` elastic spring expansion, `IntersectionObserver` active-section tracking, sticky-header-aware smooth scroll, `md:min-w-[340px]` wrapper to prevent navbar shift. |
| `TaffyUploadButton` | `frontend/src/components/ui/TaffyUploadButton.jsx` | `UploadDocumentModal` confirm button | Deformable SVG Bézier membrane (`buildTaffyPath`). Hover crown stretch → upward absorption membrane swallowing a mini PDF icon → traveling liquid bulge (tracks real XHR `onProgress` or indeterminate glide) → emerald liquid flood + stroke-drawn SVG checkmark + 4 subtle particles (only after HTTP 2xx) → rose/red `"Retry Upload"` on failure. Explicit `#ffffff` text color for light mode. Full `useReducedMotion()` fallback. |

## 4. Accessibility & Responsiveness Standards

- Verified zero horizontal overflow at `320px`, `360px`, `390px`, `430px`, `768px`, `1024px`, `1366px`, and `1920px` in both dark and light themes.
- All interactive controls preserve keyboard navigation (`Tab`, `Enter`, `Space`, `Escape`), visible `:focus-visible` rings, `aria-busy` on async actions, and `role="status"`/`role="alert"` announcements.

## 5. Blueprint Visual System (`frontend/src/styles/blueprint.css`)

Introduced in Phase 7C.1–7C.4B and **scoped to `.bp-shell` / `.bp-*`** so internal dashboard and auth pages remain visually unchanged until their dedicated redesign phase:

| Token | Light Theme | Dark Theme |
|---|---|---|
| `--bp-primary` | `#073DF3` | `#5278FF` |
| `--bp-bg` | `#F7F9FF` | `#080D1C` |
| `--bp-surface` | `#FFFFFF` | `#111A30` |
| `--bp-surface-elevated` | `#FFFFFF` | `#16213B` |
| `--bp-heading` | `#101114` | `#F5F7FF` |
| `--bp-text-muted` | `#526078` | `#A5B4CF` |
| `--bp-orange` | `#FF6838` | `#FF895E` |
| `--bp-border` | `#DCE3F0` | `rgba(165,180,207,0.16)` |

Blueprint components (`frontend/src/components/blueprint/`):
- `BlueprintIntro.jsx` — Full-screen royal-blue `0–100%` wireframe-to-paper GSAP intro (portaled to `document.body`, `Skip Intro`, once per session via `sessionStorage`).
- `BlueprintFlashcardStack.jsx` — Dimensional 3-card hero stack with blue binder clip, textured Physics card, accurate atom diagram, equations, ruled card, and royal blue bottom card (`requestAnimationFrame` parallax + ScrollTrigger layer separation).
- `BlueprintRouteTransition.jsx` — Lightweight `340ms` CSS enter reveal (`animation-fill-mode: backwards`) for `/`, `/login`, and `/signup`.
