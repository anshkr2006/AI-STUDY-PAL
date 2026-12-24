import { useEffect, useRef } from "react";

const MAX_OFFSET_X = 4;
const MAX_OFFSET_Y = 4.5;
const LERP = 0.16;

function clampOffset(dx, dy) {
  const dist = Math.hypot(dx, dy);
  if (dist < 0.001) return { x: 0, y: 0 };
  const norm = Math.min(1, dist / 140);
  const ux = dx / dist;
  const uy = dy / dist;
  return {
    x: ux * MAX_OFFSET_X * norm,
    y: uy * MAX_OFFSET_Y * norm,
  };
}

const EYE_DIMENSIONS = {
  sm: { eye: "h-[18px] w-[15px]", pupil: "h-[7px] w-[7px]", glint: "h-[2px] w-[2px]" },
  md: { eye: "h-[21px] w-[18px]", pupil: "h-[8px] w-[8px]", glint: "h-[2.4px] w-[2.4px]" },
  lg: { eye: "h-[23px] w-[20px]", pupil: "h-[9px] w-[9px]", glint: "h-[2.6px] w-[2.6px]" },
};

export function EyeFollow({
  className = "",
  size = "md",
  eyesClosed = false,
}) {
  const containerRef = useRef(null);
  const leftEyeRef = useRef(null);
  const rightEyeRef = useRef(null);
  const leftPupilRef = useRef(null);
  const rightPupilRef = useRef(null);
  const closedRef = useRef(eyesClosed);

  useEffect(() => {
    closedRef.current = eyesClosed;
    const scaleY = eyesClosed ? "scaleY(0.08)" : "scaleY(1)";
    [leftEyeRef.current, rightEyeRef.current].forEach((el) => {
      if (el) el.style.transform = scaleY;
    });
  }, [eyesClosed]);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return undefined;

    const isTouchOnly =
      typeof window !== "undefined" &&
      window.matchMedia?.("(pointer: coarse)").matches &&
      !window.matchMedia?.("(pointer: fine)").matches;

    let rafId = 0;
    let blinkTimerId = 0;
    let unblinkTimerId = 0;
    let destroyed = false;

    const pointer = { x: 0, y: 0, active: false };
    const current = {
      left: { x: 0, y: 0 },
      right: { x: 0, y: 0 },
    };

    const setPupilTransform = (el, pos) => {
      if (!el) return;
      el.style.transform = `translate3d(${pos.x.toFixed(2)}px, ${pos.y.toFixed(2)}px, 0)`;
    };

    const animate = () => {
      rafId = 0;
      if (destroyed || document.hidden || closedRef.current) return;

      const updateEye = (eyeEl, pupilEl, cur) => {
        if (!eyeEl || !pupilEl) return false;
        let target = { x: 0, y: 0 };
        if (pointer.active && !isTouchOnly) {
          const rect = eyeEl.getBoundingClientRect();
          const cx = rect.left + rect.width / 2;
          const cy = rect.top + rect.height / 2;
          target = clampOffset(pointer.x - cx, pointer.y - cy);
        }
        cur.x += (target.x - cur.x) * LERP;
        cur.y += (target.y - cur.y) * LERP;

        const done =
          Math.abs(target.x - cur.x) < 0.04 && Math.abs(target.y - cur.y) < 0.04;
        if (done) {
          cur.x = target.x;
          cur.y = target.y;
        }
        setPupilTransform(pupilEl, cur);
        return !done;
      };

      const leftMoving = updateEye(leftEyeRef.current, leftPupilRef.current, current.left);
      const rightMoving = updateEye(rightEyeRef.current, rightPupilRef.current, current.right);

      if (leftMoving || rightMoving) {
        rafId = window.requestAnimationFrame(animate);
      }
    };

    const scheduleTick = () => {
      if (!rafId && !destroyed && !document.hidden && !closedRef.current) {
        rafId = window.requestAnimationFrame(animate);
      }
    };

    const handlePointerMove = (event) => {
      if (isTouchOnly || event.pointerType === "touch" || closedRef.current) return;
      pointer.x = event.clientX;
      pointer.y = event.clientY;
      pointer.active = true;
      scheduleTick();
    };

    const handlePointerLeave = () => {
      pointer.active = false;
      scheduleTick();
    };

    const setBlinking = (blinking) => {
      const scaleY = closedRef.current || blinking ? "scaleY(0.08)" : "scaleY(1)";
      [leftEyeRef.current, rightEyeRef.current].forEach((el) => {
        if (!el) return;
        el.style.transform = scaleY;
      });
    };

    const scheduleNextBlink = () => {
      if (destroyed) return;
      const delay = 4000 + Math.random() * 4000;
      blinkTimerId = window.setTimeout(() => {
        if (destroyed || document.hidden || closedRef.current) {
          scheduleNextBlink();
          return;
        }
        setBlinking(true);
        unblinkTimerId = window.setTimeout(() => {
          setBlinking(false);
          scheduleNextBlink();
        }, 130);
      }, delay);
    };

    const handleVisibilityChange = () => {
      if (document.hidden) {
        if (rafId) {
          window.cancelAnimationFrame(rafId);
          rafId = 0;
        }
      } else {
        scheduleTick();
      }
    };

    if (!isTouchOnly) {
      window.addEventListener("pointermove", handlePointerMove, { passive: true });
      document.documentElement.addEventListener("pointerleave", handlePointerLeave);
      window.addEventListener("blur", handlePointerLeave);
    }
    document.addEventListener("visibilitychange", handleVisibilityChange);
    scheduleNextBlink();

    return () => {
      destroyed = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      if (blinkTimerId) window.clearTimeout(blinkTimerId);
      if (unblinkTimerId) window.clearTimeout(unblinkTimerId);
      window.removeEventListener("pointermove", handlePointerMove);
      document.documentElement.removeEventListener("pointerleave", handlePointerLeave);
      window.removeEventListener("blur", handlePointerLeave);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, []);

  const dims = EYE_DIMENSIONS[size] || EYE_DIMENSIONS.md;

  return (
    <span
      ref={containerRef}
      aria-hidden="true"
      data-testid="eye-follow"
      data-eyes-closed={eyesClosed ? "true" : "false"}
      className={`eye-follow-pair inline-flex shrink-0 items-center gap-[3px] select-none pointer-events-none ${className}`}
    >
      {[
        { eyeRef: leftEyeRef, pupilRef: leftPupilRef, key: "left" },
        { eyeRef: rightEyeRef, pupilRef: rightPupilRef, key: "right" },
      ].map(({ eyeRef, pupilRef, key }) => (
        <span
          key={key}
          ref={eyeRef}
          className={`relative flex ${dims.eye} items-center justify-center overflow-hidden rounded-full bg-white border border-slate-900/30 dark:border-white/30 ring-1 ring-slate-900/10 dark:ring-white/10 shadow-[0_2px_7px_-1px_rgba(15,23,42,0.22),0_0_0_1px_rgba(15,23,42,0.06),inset_0_1px_2px_rgba(15,23,42,0.08)] transition-transform duration-130 ease-in-out origin-center`}
        >
          <span
            ref={pupilRef}
            className={`relative block ${dims.pupil} rounded-full`}
            style={{ willChange: "transform", backgroundColor: "#0f172a" }}
          >
            <span className={`absolute top-[1.2px] left-[1.4px] ${dims.glint} rounded-full bg-white/95`} />
          </span>
        </span>
      ))}
    </span>
  );
}
