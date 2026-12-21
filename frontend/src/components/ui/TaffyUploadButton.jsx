import { AnimatePresence, m, useReducedMotion } from "framer-motion";
import { AlertCircle, Upload } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";

/**
 * Build a smooth, closed, genuinely deformable rounded-capsule SVG path
 * with optional upward absorption membrane and localized traveling bulge.
 *
 * Coordinate box: button body spans x: [0, 220], y: [0, 48], corner radius ~24.
 */
function buildTaffyPath({
  stretchTop = 0, // upward pull in px (negative pulls up)
  topSpread = 48, // half-width of upward membrane neck
  bulgeX = 110, // horizontal center of liquid bulge (36..184)
  bulgeAmp = 0, // height of traveling bulge in px (0..11)
  squashY = 0, // positive compresses vertically slightly
  hoverDome = 0, // gentle idle-hover crown lift
}) {
  const W = 220;
  const H = 48;
  const yTop = squashY * 0.55;
  const yBot = H - squashY * 0.55;
  const r = Math.max(16, (yBot - yTop) / 2);

  // Subtle crown dome on hover or bulge crest along the top edge
  const peakX = Math.max(r + 8, Math.min(W - r - 8, bulgeX));
  const peakY = yTop - Math.max(0, hoverDome) - Math.max(0, bulgeAmp);
  const botBulge = Math.max(0, bulgeAmp) * 0.35;

  if (Math.abs(stretchTop) > 0.5) {
    // Upper membrane actively reaches upward to swallow the document
    const cx = W / 2;
    const neckLeft = Math.max(r + 6, cx - topSpread);
    const neckRight = Math.min(W - r - 6, cx + topSpread);
    const tipY = yTop - Math.abs(stretchTop);
    const shoulder = topSpread * 0.42;

    return [
      `M ${r} ${yTop}`,
      `L ${neckLeft} ${yTop}`,
      `C ${neckLeft + shoulder * 0.7} ${yTop}, ${cx - shoulder * 0.55} ${tipY}, ${cx} ${tipY}`,
      `C ${cx + shoulder * 0.55} ${tipY}, ${neckRight - shoulder * 0.7} ${yTop}, ${neckRight} ${yTop}`,
      `L ${W - r} ${yTop}`,
      `A ${r} ${r} 0 0 1 ${W - r} ${yBot}`,
      `L ${r} ${yBot}`,
      `A ${r} ${r} 0 0 1 ${r} ${yTop}`,
      "Z",
    ].join(" ");
  }

  // Smooth rounded capsule with localized organic traveling bulge
  const leftEdge = Math.max(r, peakX - 42);
  const rightEdge = Math.min(W - r, peakX + 42);

  return [
    `M ${r} ${yTop}`,
    `L ${leftEdge} ${yTop}`,
    `C ${leftEdge + 16} ${yTop}, ${peakX - 18} ${peakY}, ${peakX} ${peakY}`,
    `C ${peakX + 18} ${peakY}, ${rightEdge - 16} ${yTop}, ${rightEdge} ${yTop}`,
    `L ${W - r} ${yTop}`,
    `A ${r} ${r} 0 0 1 ${W - r} ${yBot}`,
    `L ${rightEdge} ${yBot}`,
    `C ${rightEdge - 16} ${yBot}, ${peakX + 18} ${yBot + botBulge}, ${peakX} ${yBot + botBulge}`,
    `C ${peakX - 18} ${yBot + botBulge}, ${leftEdge + 16} ${yBot}, ${leftEdge} ${yBot}`,
    `L ${r} ${yBot}`,
    `A ${r} ${r} 0 0 1 ${r} ${yTop}`,
    "Z",
  ].join(" ");
}

const PARTICLES = [
  { id: 1, x: -24, y: -22, size: 5, color: "#6ee7b7" },
  { id: 2, x: 26, y: -24, size: 4, color: "#a7f3d0" },
  { id: 3, x: 34, y: 12, size: 4.5, color: "#34d399" },
  { id: 4, x: -30, y: 14, size: 3.5, color: "#ffffff" },
];

/**
 * Tactile elastic upload button with deformable SVG membrane,
 * document absorption animation, traveling liquid bulge, emerald
 * flood success state with drawn checkmark + subtle particles,
 * and restrained error/retry handling.
 *
 * status: "idle" | "absorbing" | "uploading" | "success" | "error"
 */
export function TaffyUploadButton({
  status = "idle",
  progress = 0,
  idleLabel = "Upload & Extract",
  errorLabel = "Retry Upload",
  successLabel = "Uploaded",
  disabled = false,
  type = "submit",
  onClick,
  className = "",
}) {
  const reducedMotion = useReducedMotion();
  const uid = useId().replace(/:/g, "");
  const gradId = `taffy-grad-${uid}`;
  const gradTrackId = `taffy-track-${uid}`;
  const fillId = `taffy-fill-${uid}`;
  const emeraldId = `taffy-emerald-${uid}`;
  const errorId = `taffy-error-${uid}`;
  const shineId = `taffy-shine-${uid}`;
  const clipId = `taffy-clip-${uid}`;

  const [isHovered, setIsHovered] = useState(false);
  const [displayProgress, setDisplayProgress] = useState(0);
  const [geom, setGeom] = useState({
    stretchTop: 0,
    topSpread: 48,
    bulgeX: 110,
    bulgeAmp: 0,
    squashY: 0,
    hoverDome: 0,
    docY: -40,
    docOpacity: 0,
    docScale: 1,
    floodProgress: 0,
  });

  const rafRef = useRef(0);
  const phaseStartRef = useRef(0);
  const displayProgressRef = useRef(0);
  const actualProgressRef = useRef(0);
  actualProgressRef.current = Number.isFinite(progress)
    ? Math.max(0, Math.min(100, progress))
    : 0;

  // Reset displayProgress cleanly when returning to idle/error, or lock to 100 on confirmed success
  useEffect(() => {
    if (status === "idle" || status === "error") {
      displayProgressRef.current = 0;
      setDisplayProgress(0);
    } else if (status === "success") {
      displayProgressRef.current = 100;
      setDisplayProgress(100);
    } else if (reducedMotion && status === "uploading") {
      const clamped = Math.round(actualProgressRef.current);
      displayProgressRef.current = clamped;
      setDisplayProgress(clamped);
    }
  }, [status, progress, reducedMotion]);

  // Drive smooth organic membrane geometry via requestAnimationFrame per phase
  useEffect(() => {
    if (rafRef.current) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = 0;
    }

    if (reducedMotion) {
      setGeom({
        stretchTop: 0,
        topSpread: 48,
        bulgeX: 110,
        bulgeAmp: 0,
        squashY: 0,
        hoverDome: 0,
        docY: -40,
        docOpacity: 0,
        docScale: 1,
        floodProgress: status === "success" ? 1 : 0,
      });
      return undefined;
    }

    phaseStartRef.current = performance.now();

    if (status === "idle") {
      setGeom({
        stretchTop: 0,
        topSpread: 48,
        bulgeX: 110,
        bulgeAmp: 0,
        squashY: 0,
        hoverDome: isHovered && !disabled ? 3.2 : 0,
        docY: -40,
        docOpacity: 0,
        docScale: 1,
        floodProgress: 0,
      });
      return undefined;
    }

    if (status === "error") {
      setGeom({
        stretchTop: 0,
        topSpread: 48,
        bulgeX: 110,
        bulgeAmp: 0,
        squashY: 0,
        hoverDome: 0,
        docY: -40,
        docOpacity: 0,
        docScale: 1,
        floodProgress: 0,
      });
      return undefined;
    }

    const tick = (now) => {
      const elapsed = now - phaseStartRef.current;

      if (status === "absorbing") {
        // 0..260ms: membrane reaches upward to greet PDF
        // 260..540ms: PDF drops into membrane pocket and clips inside
        // 540..760ms: membrane snaps shut with damped elastic overshoot
        const t = Math.min(1, elapsed / 760);
        let stretchTop;
        let topSpread = 52;
        let docY;
        let docOpacity;
        let docScale = 1;
        let squashY = 0;

        if (t < 0.34) {
          const p = t / 0.34;
          const ease = 1 - Math.pow(1 - p, 3);
          stretchTop = ease * 28;
          topSpread = 42 + ease * 18;
          docY = -42 + ease * 10;
          docOpacity = ease;
        } else if (t < 0.72) {
          const p = (t - 0.34) / 0.38;
          const ease = p * p * (3 - 2 * p);
          stretchTop = 28 - ease * 18;
          topSpread = 60 - ease * 14;
          docY = -32 + ease * 58;
          docScale = 1 - ease * 0.25;
          docOpacity = p < 0.85 ? 1 : 1 - (p - 0.85) / 0.15;
          squashY = Math.sin(p * Math.PI) * 2.5;
        } else {
          const p = (t - 0.72) / 0.28;
          const wobble = Math.sin(p * Math.PI * 2.2) * (1 - p);
          stretchTop = Math.max(0, 10 * (1 - p)) + wobble * -4;
          squashY = wobble * 4.2;
          docY = 26;
          docOpacity = 0;
          docScale = 0.75;
        }

        setGeom({
          stretchTop,
          topSpread,
          bulgeX: 110,
          bulgeAmp: Math.max(0, -stretchTop * 0.18),
          squashY,
          hoverDome: 0,
          docY,
          docOpacity,
          docScale,
          floodProgress: 0,
        });

        if (t < 1) {
          rafRef.current = window.requestAnimationFrame(tick);
        }
        return;
      }

      if (status === "uploading") {
        // Real progress positions both the liquid fill and the traveling bulge (strictly <= reported progress);
        // otherwise use smooth indeterminate elastic glide without fake percentages.
        const reported = actualProgressRef.current;
        const hasReal = reported > 0 && reported < 100;
        if (hasReal) {
          const cur = displayProgressRef.current;
          const next = cur < reported ? Math.min(reported, cur + Math.max(0.35, (reported - cur) * 0.22)) : reported;
          if (Math.round(next) !== Math.round(cur)) {
            setDisplayProgress(Math.min(reported, Math.floor(next)));
          }
          displayProgressRef.current = next;
        } else if (reported >= 100) {
          displayProgressRef.current = 100;
          setDisplayProgress(100);
        }

        const cycle = (elapsed % 1650) / 1650;
        const wave = 0.5 - 0.5 * Math.cos(cycle * Math.PI * 2);
        const syncedPct = hasReal ? Math.min(reported, displayProgressRef.current) : 0;
        const targetX = hasReal ? 36 + (syncedPct / 100) * 148 : 38 + wave * 144;
        const bulgePulse = hasReal
          ? 7.2 + Math.sin(elapsed * 0.008) * 1.4
          : 7.5 + Math.sin(elapsed * 0.008) * 1.8;

        setGeom((prev) => ({
          ...prev,
          stretchTop: 0,
          topSpread: 48,
          bulgeX: prev.bulgeX + (targetX - prev.bulgeX) * 0.16,
          bulgeAmp: bulgePulse,
          squashY: Math.sin(elapsed * 0.006) * 1.2,
          hoverDome: 0,
          docY: 26,
          docOpacity: 0,
          docScale: 0.75,
          floodProgress: 0,
        }));
        rafRef.current = window.requestAnimationFrame(tick);
        return;
      }

      if (status === "success") {
        const t = Math.min(1, elapsed / 680);
        const flood = Math.min(1, t / 0.62);
        const floodEase = 1 - Math.pow(1 - flood, 3);
        const bounce = t < 0.75 ? Math.sin((t / 0.75) * Math.PI * 2) * (1 - t / 0.75) * 4.5 : 0;

        setGeom({
          stretchTop: 0,
          topSpread: 48,
          bulgeX: 184,
          bulgeAmp: (1 - floodEase) * 8,
          squashY: bounce,
          hoverDome: 0,
          docY: 26,
          docOpacity: 0,
          docScale: 0.7,
          floodProgress: floodEase,
        });

        if (t < 1) {
          rafRef.current = window.requestAnimationFrame(tick);
        }
      }
    };

    rafRef.current = window.requestAnimationFrame(tick);
    return () => {
      if (rafRef.current) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = 0;
      }
    };
  }, [status, progress, isHovered, disabled, reducedMotion]);

  const pathD = useMemo(() => buildTaffyPath(geom), [geom]);

  const isBusy = status === "absorbing" || status === "uploading";
  const clampedActual = Number.isFinite(progress) ? Math.max(0, Math.min(100, Math.round(progress))) : 0;
  const shownPct = Math.min(clampedActual, Math.max(0, Math.round(displayProgress)));
  const hasRealPercent = status === "uploading" && clampedActual > 0 && clampedActual < 100;
  const isExtracting = status === "uploading" && clampedActual >= 100;

  const displayedLabel = (() => {
    if (status === "absorbing") return "Absorbing...";
    if (status === "uploading") {
      if (isExtracting) return "Extracting PDF...";
      return hasRealPercent ? `Uploading ${shownPct}%` : "Uploading...";
    }
    if (status === "success") return `${successLabel} 100%`;
    if (status === "error") return errorLabel;
    return idleLabel;
  })();

  const announcement = (() => {
    if (status === "absorbing") return "Preparing PDF upload";
    if (status === "uploading") {
      if (isExtracting) return "Upload complete. Extracting PDF pages.";
      if (hasRealPercent) {
        const milestone = Math.floor(shownPct / 25) * 25;
        return milestone > 0 ? `Uploading PDF, ${milestone} percent complete` : "Uploading PDF";
      }
      return "Uploading PDF";
    }
    if (status === "success") return "Uploaded 100 percent successfully";
    if (status === "error") return "PDF upload failed. Retry available.";
    return "";
  })();

  const glowColor =
    status === "success"
      ? "rgba(16, 185, 129, 0.48)"
      : status === "error"
      ? "rgba(225, 29, 72, 0.42)"
      : "rgba(99, 102, 241, 0.44)";

  return (
    <div className={`relative inline-flex shrink-0 items-center justify-center ${className}`}>
      <span className="sr-only" role="status" aria-live="polite">
        {announcement}
      </span>

      <m.button
        type={type}
        disabled={disabled || isBusy}
        aria-busy={isBusy}
        onClick={onClick}
        onPointerEnter={() => setIsHovered(true)}
        onPointerLeave={() => setIsHovered(false)}
        whileTap={!disabled && !isBusy && !reducedMotion ? { scale: 0.96 } : undefined}
        transition={{ type: "spring", stiffness: 420, damping: 28 }}
        className="group relative inline-flex h-12 w-[220px] items-center justify-center rounded-full text-sm font-semibold outline-none focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[var(--focus-ring)] disabled:cursor-not-allowed cursor-pointer select-none"
        style={{
          color: "#ffffff",
          filter: disabled
            ? "grayscale(0.35) opacity(0.62)"
            : `drop-shadow(0 10px 22px ${glowColor})`,
        }}
      >
        {/* Deformable SVG Elastic Membrane + Document Absorption + Emerald Wave Flood */}
        <svg
          aria-hidden="true"
          viewBox="0 -44 220 102"
          className="pointer-events-none absolute -top-[44px] left-0 h-[102px] w-[220px] overflow-visible"
        >
          <defs>
            <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#4f46e5" />
              <stop offset="52%" stopColor="#6366f1" />
              <stop offset="100%" stopColor="#7c3aed" />
            </linearGradient>

            <linearGradient id={gradTrackId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#312e81" />
              <stop offset="55%" stopColor="#3730a3" />
              <stop offset="100%" stopColor="#4c1d95" />
            </linearGradient>

            <linearGradient id={fillId} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#4f46e5" />
              <stop offset="60%" stopColor="#7c3aed" />
              <stop offset="100%" stopColor="#818cf8" />
            </linearGradient>

            <linearGradient id={emeraldId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#059669" />
              <stop offset="52%" stopColor="#10b981" />
              <stop offset="100%" stopColor="#34d399" />
            </linearGradient>

            <linearGradient id={errorId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#be123c" />
              <stop offset="100%" stopColor="#e11d48" />
            </linearGradient>

            <linearGradient id={shineId} x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="rgba(255,255,255,0.42)" />
              <stop offset="55%" stopColor="rgba(255,255,255,0.06)" />
              <stop offset="100%" stopColor="rgba(255,255,255,0)" />
            </linearGradient>

            <clipPath id={clipId}>
              <path d={pathD} />
            </clipPath>
          </defs>

          {/* Floating PDF document icon being swallowed into the membrane */}
          {geom.docOpacity > 0.01 && (
            <g
              transform={`translate(110, ${geom.docY.toFixed(1)}) scale(${geom.docScale.toFixed(3)})`}
              opacity={geom.docOpacity}
            >
              <rect
                x="-11"
                y="-14"
                width="22"
                height="28"
                rx="3.5"
                fill="#ffffff"
                stroke="#cbd5e1"
                strokeWidth="1.2"
              />
              <path d="M5 -14 L11 -8 L5 -8 Z" fill="#e2e8f0" />
              <rect x="-7" y="-4" width="14" height="2.2" rx="1" fill="#6366f1" />
              <rect x="-7" y="1" width="11" height="2" rx="1" fill="#94a3b8" />
              <rect x="-7" y="5.5" width="13" height="2" rx="1" fill="#cbd5e1" />
            </g>
          )}

          {/* Base deformable membrane capsule */}
          <path
            d={pathD}
            fill={
              status === "error"
                ? `url(#${errorId})`
                : hasRealPercent || isExtracting
                ? `url(#${gradTrackId})`
                : `url(#${gradId})`
            }
            stroke="rgba(255, 255, 255, 0.38)"
            strokeWidth="1.25"
          />

          {/* Real-time animated liquid progress fill inside capsule */}
          {(hasRealPercent || isExtracting) && (
            <g clipPath={`url(#${clipId})`}>
              <rect
                x="0"
                y="-44"
                width={isExtracting ? 220 : Math.max(12, (220 * shownPct) / 100).toFixed(1)}
                height="110"
                fill={`url(#${fillId})`}
              />
              {hasRealPercent && (
                <rect
                  x={Math.max(0, (220 * shownPct) / 100 - 18).toFixed(1)}
                  y="-44"
                  width="20"
                  height="110"
                  fill="rgba(255, 255, 255, 0.2)"
                />
              )}
            </g>
          )}

          {/* Emerald green liquid flood sweeping across on backend-confirmed success */}
          {geom.floodProgress > 0.005 && (
            <g clipPath={`url(#${clipId})`}>
              <rect
                x="-8"
                y="-44"
                width={(236 * geom.floodProgress).toFixed(1)}
                height="110"
                rx="24"
                fill={`url(#${emeraldId})`}
              />
            </g>
          )}

          {/* Subtle glossy top rim highlight clipped to the deformable surface */}
          <g clipPath={`url(#${clipId})`}>
            <ellipse cx="110" cy="4" rx="94" ry="15" fill={`url(#${shineId})`} />
          </g>
        </svg>

        {/* Subtle celebration particles on confirmed upload */}
        <AnimatePresence>
          {status === "success" && !reducedMotion && (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 flex items-center justify-center overflow-visible"
            >
              {PARTICLES.map((p) => (
                <m.span
                  key={p.id}
                  initial={{ x: 0, y: 0, opacity: 0.95, scale: 0.5 }}
                  animate={{ x: p.x, y: p.y, opacity: 0, scale: 1.25 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute rounded-full"
                  style={{
                    width: p.size,
                    height: p.size,
                    backgroundColor: p.color,
                  }}
                />
              ))}
            </span>
          )}
        </AnimatePresence>

        {/* Foreground Icon + Label */}
        <span className="relative z-10 inline-flex items-center gap-2 px-4 tracking-tight drop-shadow-[0_1px_1px_rgba(15,23,42,0.28)]">
          {status === "success" ? (
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              className="h-4 w-4 shrink-0"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <m.path
                d="M5 13l4 4L19 7"
                initial={reducedMotion ? { pathLength: 1 } : { pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.36, delay: 0.14, ease: [0.22, 1, 0.36, 1] }}
              />
            </svg>
          ) : status === "error" ? (
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <m.span
              aria-hidden="true"
              className="inline-flex"
              animate={
                !reducedMotion && status === "idle" && isHovered && !disabled
                  ? { y: -2.5 }
                  : { y: 0 }
              }
              transition={{ type: "spring", stiffness: 420, damping: 22 }}
            >
              <Upload className="h-4 w-4 shrink-0" />
            </m.span>
          )}
          <span className="whitespace-nowrap">{displayedLabel}</span>
        </span>
      </m.button>
    </div>
  );
}
