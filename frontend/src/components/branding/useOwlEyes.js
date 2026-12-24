import { useEffect, useRef } from "react";

/**
 * Lightweight, React-state-free pointer tracking & natural blinking for OwlLogo.
 * Updates SVG DOM transforms directly inside requestAnimationFrame.
 */
export function useOwlEyes({
  svgRef,
  leftEyeRef,
  rightEyeRef,
  leftPupilRef,
  rightPupilRef,
  interactive = true,
  eyesClosed = false,
  maxOffset = 1.65,
}) {
  const closedRef = useRef(eyesClosed);

  useEffect(() => {
    closedRef.current = eyesClosed;
    const scaleY = eyesClosed ? "0.14" : "1";
    if (leftEyeRef.current) {
      leftEyeRef.current.style.transform = `scaleY(${scaleY})`;
    }
    if (rightEyeRef.current) {
      rightEyeRef.current.style.transform = `scaleY(${scaleY})`;
    }
  }, [eyesClosed, leftEyeRef, rightEyeRef]);

  useEffect(() => {
    if (!interactive || typeof window === "undefined") return undefined;

    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const touchOnly =
      window.matchMedia?.("(hover: none) and (pointer: coarse)")?.matches &&
      !window.matchMedia?.("(any-pointer: fine)")?.matches;

    if (reducedMotion || touchOnly) {
      return undefined;
    }

    let rafId = null;
    let blinkTimer = null;
    let unblinkTimer = null;
    let targetX = 0;
    let targetY = 0;
    let currentX = 0;
    let currentY = 0;
    let isBlinking = false;
    let isActive = true;

    const applyPupilTransform = (x, y) => {
      const tx = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px)`;
      if (leftPupilRef.current) leftPupilRef.current.style.transform = tx;
      if (rightPupilRef.current) rightPupilRef.current.style.transform = tx;
    };

    const tick = () => {
      rafId = null;
      if (!isActive || document.hidden) return;

      currentX += (targetX - currentX) * 0.16;
      currentY += (targetY - currentY) * 0.16;
      applyPupilTransform(currentX, currentY);

      if (Math.abs(targetX - currentX) > 0.02 || Math.abs(targetY - currentY) > 0.02) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        currentX = targetX;
        currentY = targetY;
        applyPupilTransform(currentX, currentY);
      }
    };

    const scheduleFrame = () => {
      if (rafId === null && isActive && !document.hidden) {
        rafId = window.requestAnimationFrame(tick);
      }
    };

    const onPointerMove = (event) => {
      if (closedRef.current || document.hidden) return;
      const svg = svgRef.current;
      if (!svg) return;
      const rect = svg.getBoundingClientRect();
      if (!rect.width || !rect.height) return;

      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = event.clientX - cx;
      const dy = event.clientY - cy;
      const dist = Math.hypot(dx, dy);

      if (dist < 1) {
        targetX = 0;
        targetY = 0;
      } else {
        const clamped = Math.min(1, dist / 220);
        targetX = (dx / dist) * maxOffset * clamped;
        targetY = (dy / dist) * maxOffset * clamped;
      }
      scheduleFrame();
    };

    const resetNeutral = () => {
      targetX = 0;
      targetY = 0;
      scheduleFrame();
    };

    const setEyeScale = (val) => {
      const s = closedRef.current ? "0.14" : val;
      if (leftEyeRef.current) leftEyeRef.current.style.transform = `scaleY(${s})`;
      if (rightEyeRef.current) rightEyeRef.current.style.transform = `scaleY(${s})`;
    };

    const scheduleBlink = () => {
      const delay = 4000 + Math.random() * 4000; // 4-8 seconds
      blinkTimer = window.setTimeout(() => {
        if (!isActive) return;
        if (!document.hidden && !closedRef.current) {
          isBlinking = true;
          setEyeScale("0.12");
          unblinkTimer = window.setTimeout(() => {
            isBlinking = false;
            setEyeScale("1");
            scheduleBlink();
          }, 130);
        } else {
          scheduleBlink();
        }
      }, delay);
    };

    const onVisibilityChange = () => {
      if (document.hidden) {
        if (rafId !== null) {
          window.cancelAnimationFrame(rafId);
          rafId = null;
        }
      } else if (isBlinking) {
        setEyeScale("1");
        isBlinking = false;
      }
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    document.addEventListener("mouseleave", resetNeutral);
    window.addEventListener("blur", resetNeutral);
    document.addEventListener("visibilitychange", onVisibilityChange);
    scheduleBlink();

    return () => {
      isActive = false;
      window.removeEventListener("pointermove", onPointerMove);
      document.removeEventListener("mouseleave", resetNeutral);
      window.removeEventListener("blur", resetNeutral);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      if (blinkTimer !== null) window.clearTimeout(blinkTimer);
      if (unblinkTimer !== null) window.clearTimeout(unblinkTimer);
    };
  }, [interactive, maxOffset, svgRef, leftEyeRef, rightEyeRef, leftPupilRef, rightPupilRef]);
}
