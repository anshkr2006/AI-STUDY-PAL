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

export function EyeFollow({ className = "" }) {
  const containerRef = useRef(null);
  const leftEyeRef = useRef(null);
  const rightEyeRef = useRef(null);
  const leftPupilRef = useRef(null);
  const rightPupilRef = useRef(null);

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
      if (destroyed || document.hidden) return;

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
      if (!rafId && !destroyed && !document.hidden) {
        rafId = window.requestAnimationFrame(animate);
      }
    };

    const handlePointerMove = (event) => {
      if (isTouchOnly || event.pointerType === "touch") return;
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
      [leftEyeRef.current, rightEyeRef.current].forEach((el) => {
        if (!el) return;
        el.style.transform = blinking ? "scaleY(0.08)" : "scaleY(1)";
      });
    };

    const scheduleNextBlink = () => {
      if (destroyed) return;
      const delay = 2800 + Math.random() * 3600;
      blinkTimerId = window.setTimeout(() => {
        if (destroyed || document.hidden) {
          scheduleNextBlink();
          return;
        }
        setBlinking(true);
        unblinkTimerId = window.setTimeout(() => {
          setBlinking(false);
          scheduleNextBlink();
        }, 145);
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

  return (
    <span
      ref={containerRef}
      aria-hidden="true"
      className={`eye-follow-pair inline-flex shrink-0 items-center gap-[3px] select-none pointer-events-none ${className}`}
    >
      {[
        { eyeRef: leftEyeRef, pupilRef: leftPupilRef, key: "left" },
        { eyeRef: rightEyeRef, pupilRef: rightPupilRef, key: "right" },
      ].map(({ eyeRef, pupilRef, key }) => (
        <span
          key={key}
          ref={eyeRef}
          className="relative flex h-[21px] w-[18px] items-center justify-center overflow-hidden rounded-full bg-white border border-slate-900/30 dark:border-white/30 ring-1 ring-slate-900/10 dark:ring-white/10 shadow-[0_2px_7px_-1px_rgba(15,23,42,0.22),0_0_0_1px_rgba(15,23,42,0.06),inset_0_1px_2px_rgba(15,23,42,0.08)] transition-transform duration-150 ease-in-out origin-center"
        >
          <span
            ref={pupilRef}
            className="relative block h-[8px] w-[8px] rounded-full"
            style={{ willChange: "transform", backgroundColor: "#0f172a" }}
          >
            <span className="absolute top-[1.2px] left-[1.4px] h-[2.4px] w-[2.4px] rounded-full bg-white/95" />
          </span>
        </span>
      ))}
    </span>
  );
}
