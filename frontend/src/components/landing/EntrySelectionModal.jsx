import { useCallback, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import "./EntrySelectionModal.css";

export const ENTRY_MODAL_DISMISSED_KEY = "ai-study-pal-entry-modal-dismissed";

export function hasDismissedEntryModal() {
  if (typeof window === "undefined") return false;
  try {
    return window.sessionStorage.getItem(ENTRY_MODAL_DISMISSED_KEY) === "1";
  } catch {
    return false;
  }
}

export function markEntryModalDismissed() {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(ENTRY_MODAL_DISMISSED_KEY, "1");
  } catch {
    // Ignore storage restriction errors
  }
}

export function EntrySelectionModal({
  isOpen,
  onClose,
  onSelectGuest,
  onSelectAccount,
  externalError = "",
}) {
  const backdropRef = useRef(null);
  const dialogRef = useRef(null);
  const closeBtnRef = useRef(null);
  const prevFocusedRef = useRef(null);
  const closingRef = useRef(false);
  const [busyMode, setBusyMode] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  const prefersReducedMotion =
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

  const finishClose = useCallback(
    (cb) => {
      markEntryModalDismissed();
      if (prefersReducedMotion || !dialogRef.current || !backdropRef.current) {
        cb?.();
        return;
      }
      if (closingRef.current) return;
      closingRef.current = true;
      gsap
        .timeline({
          onComplete: () => {
            closingRef.current = false;
            cb?.();
          },
        })
        .to(dialogRef.current, {
          opacity: 0,
          y: 10,
          scale: 0.97,
          duration: 0.2,
          ease: "power2.in",
        })
        .to(
          backdropRef.current,
          { opacity: 0, duration: 0.18, ease: "power1.in" },
          "<"
        );
    },
    [prefersReducedMotion]
  );

  const handleDismiss = useCallback(() => {
    if (busyMode) return;
    finishClose(onClose);
  }, [busyMode, finishClose, onClose]);
  const handleDismissRef = useRef(handleDismiss);
  handleDismissRef.current = handleDismiss;

  useEffect(() => {
    if (!isOpen) return undefined;
    closingRef.current = false;
    setErrorMsg("");
    setBusyMode(null);
    prevFocusedRef.current = document.activeElement;

    const ctx = gsap.context(() => {
      if (prefersReducedMotion) return;
      const cards = dialogRef.current?.querySelectorAll(".asp-entry-choice");
      const eyes = dialogRef.current?.querySelectorAll(".asp-entry-eye");
      const tl = gsap.timeline();
      tl.fromTo(
        backdropRef.current,
        { opacity: 0 },
        { opacity: 1, duration: 0.24, ease: "power2.out" }
      )
        .fromTo(
          dialogRef.current,
          { opacity: 0, y: 18, scale: 0.96 },
          { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "power3.out" },
          0.04
        );
      if (cards?.length) {
        tl.fromTo(
          cards,
          { opacity: 0, y: 18 },
          { opacity: 1, y: 0, duration: 0.36, stagger: 0.08, ease: "power2.out" },
          0.16
        );
      }
      if (eyes?.length) {
        tl.fromTo(
          eyes,
          { scaleY: 0.15 },
          { scaleY: 1, duration: 0.2, ease: "power2.out" },
          0.34
        );
      }
    }, backdropRef);

    // Move focus into dialog for keyboard accessibility
    const focusTimer = window.setTimeout(() => {
      dialogRef.current?.querySelector("#entry-guest-btn")?.focus();
    }, 30);

    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        handleDismissRef.current();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = Array.from(
          dialogRef.current.querySelectorAll(
            'button:not([disabled]), [href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);

    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKeyDown);
      ctx.revert();
      if (prevFocusedRef.current && typeof prevFocusedRef.current.focus === "function") {
        prevFocusedRef.current.focus();
      }
    };
  }, [isOpen, prefersReducedMotion]);

  const handleCardHover = (cardIndex, hovered) => {
    if (prefersReducedMotion || !dialogRef.current) return;
    const cards = dialogRef.current.querySelectorAll(".asp-entry-choice");
    const svg = cards[cardIndex]?.querySelector(".asp-entry-choice-svg");
    const pupils = dialogRef.current.querySelectorAll(".asp-entry-pupil");
    if (svg) {
      gsap.to(svg, {
        y: hovered ? -4 : 0,
        rotation: hovered ? (cardIndex === 1 ? 4 : -4) : 0,
        duration: 0.24,
        ease: "power2.out",
      });
    }
    if (pupils?.length) {
      gsap.to(pupils, {
        x: hovered ? (cardIndex === 1 ? 3 : -3) : 0,
        duration: 0.18,
        ease: "power2.out",
      });
    }
  };

  const handleGuestClick = async () => {
    if (busyMode) return;
    setErrorMsg("");
    setBusyMode("guest");
    try {
      await onSelectGuest?.();
      markEntryModalDismissed();
      setBusyMode(null);
    } catch (err) {
      setBusyMode(null);
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Could not start Guest Demo right now. Please try again."
      );
    }
  };

  const handleAccountClick = () => {
    if (busyMode) return;
    setBusyMode("account");
    finishClose(() => {
      onSelectAccount?.();
    });
  };

  if (!isOpen) return null;

  return (
    <div
      ref={backdropRef}
      className="asp-entry-backdrop"
      data-testid="entry-selection-backdrop"
      onMouseDown={(e) => {
        if (e.target === backdropRef.current) {
          handleDismiss();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="entry-modal-title"
        data-testid="entry-selection-modal"
        className="asp-entry-dialog"
      >
        <button
          ref={closeBtnRef}
          type="button"
          className="asp-entry-close"
          aria-label="Close entry selection"
          onClick={handleDismiss}
          disabled={Boolean(busyMode)}
        >
          ×
        </button>

        <div className="asp-entry-brand">
          <span className="font-display">AI Study Pal</span>
          <span className="asp-entry-eyes" aria-hidden="true">
            <span className="asp-entry-eye">
              <span className="asp-entry-pupil" />
            </span>
            <span className="asp-entry-eye">
              <span className="asp-entry-pupil" />
            </span>
          </span>
        </div>

        <h2 id="entry-modal-title" className="asp-entry-title font-display">
          How would you like to start?
        </h2>
        <p className="asp-entry-subtitle">
          Explore a sample course or study with your own notes.
        </p>

        {(errorMsg || externalError) && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3.5 py-2 text-xs font-medium text-rose-200"
          >
            {errorMsg || externalError}
          </div>
        )}

        <div className="asp-entry-grid">
          <button
            id="entry-guest-btn"
            type="button"
            className="asp-entry-choice"
            disabled={Boolean(busyMode)}
            onMouseEnter={() => handleCardHover(0, true)}
            onMouseLeave={() => handleCardHover(0, false)}
            onFocus={() => handleCardHover(0, true)}
            onBlur={() => handleCardHover(0, false)}
            onClick={handleGuestClick}
          >
            <svg
              className="asp-entry-choice-svg"
              viewBox="0 0 120 86"
              fill="none"
              aria-hidden="true"
            >
              <rect x="13" y="20" width="70" height="54" rx="8" transform="rotate(-12 48 47)" fill="#2448ec" />
              <rect x="20" y="14" width="70" height="56" rx="7" transform="rotate(-5 55 42)" fill="#829fff" />
              <g transform="rotate(6 62 40)">
                <rect x="28" y="10" width="70" height="56" rx="6" fill="#eef4ff" />
                <path d="M35 22H53M35 57H47M77 57H91" stroke="#a7bdfb" strokeWidth="3" />
                <g stroke="#365bfd" strokeWidth="1.4">
                  <ellipse cx="63" cy="39" rx="21" ry="7" />
                  <ellipse cx="63" cy="39" rx="21" ry="7" transform="rotate(60 63 39)" />
                  <ellipse cx="63" cy="39" rx="21" ry="7" transform="rotate(-60 63 39)" />
                </g>
                <circle cx="63" cy="39" r="3.5" fill="#ff763c" />
              </g>
              <rect x="54" y="6" width="21" height="8" rx="3" fill="#315af8" />
              <path d="M106 17v12m-6-6h12" stroke="#73a7ff" strokeWidth="2" />
            </svg>
            <strong className="asp-entry-choice-title font-display">Guest demo</strong>
            <span className="asp-entry-choice-desc">
              Explore OS, DBMS &amp; Networks with sample quizzes and a study plan. No sign-up needed.
            </span>
            <span className="asp-entry-cta">
              <span>{busyMode === "guest" ? "Starting demo..." : "Try the demo"}</span>
              <span aria-hidden="true">→</span>
            </span>
          </button>

          <button
            id="entry-account-btn"
            type="button"
            className="asp-entry-choice asp-entry-choice--primary"
            disabled={Boolean(busyMode)}
            onMouseEnter={() => handleCardHover(1, true)}
            onMouseLeave={() => handleCardHover(1, false)}
            onFocus={() => handleCardHover(1, true)}
            onBlur={() => handleCardHover(1, false)}
            onClick={handleAccountClick}
          >
            <svg
              className="asp-entry-choice-svg"
              viewBox="0 0 120 86"
              aria-hidden="true"
            >
              <defs>
                <linearGradient id="asp-entry-folder-grad" x2="0" y2="1">
                  <stop stopColor="#648bff" />
                  <stop offset="1" stopColor="#2043df" />
                </linearGradient>
              </defs>
              <path d="M13 23Q13 15 21 15H44L54 23H91Q98 23 98 31V66H13Z" fill="#2245d2" />
              <g transform="rotate(-9 57 36)">
                <rect x="24" y="10" width="62" height="50" rx="6" fill="#b1c8ff" />
                <rect x="30" y="16" width="60" height="48" rx="5" fill="#f2f6ff" />
                <path d="M38 24h21M38 30h38" stroke="#7195f8" strokeWidth="3" />
              </g>
              <path
                d="M11 39Q10 34 16 34H95Q102 34 100 41L96 66Q95 73 88 73H23Q15 73 15 66Z"
                fill="url(#asp-entry-folder-grad)"
              />
              <path d="M26 45h17" stroke="white" strokeWidth="3" opacity=".8" />
              <circle cx="89" cy="60" r="17" fill="#6de5d1" />
              <path
                d="M81 60l6 6 10-12"
                fill="none"
                stroke="#103466"
                strokeWidth="3"
                strokeLinecap="round"
              />
              <path d="M103 9v12m-6-6h12" stroke="#73a7ff" strokeWidth="2" />
            </svg>
            <strong className="asp-entry-choice-title font-display">My account</strong>
            <span className="asp-entry-choice-desc">
              Upload your PDFs, save your progress and pick up where you left off.
            </span>
            <span className="asp-entry-cta">
              <span>Log in or sign up</span>
              <span aria-hidden="true">→</span>
            </span>
          </button>
        </div>

        <small className="asp-entry-foot">
          Guest progress expires after 60 minutes or when your demo ends.
        </small>
      </div>
    </div>
  );
}
