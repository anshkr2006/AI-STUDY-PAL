import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useCallback, useEffect, useRef, useState } from "react";
import { INTRO_SCENES } from "./introConfig";

gsap.registerPlugin(useGSAP);

export function useIntroTimeline({ containerRef, onComplete }) {
  const tlRef = useRef(null);
  const finishedRef = useRef(false);
  const [sceneIndex, setSceneIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);

  const finish = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    if (tlRef.current) {
      tlRef.current.kill();
      tlRef.current = null;
    }
    if (typeof onComplete === "function") {
      onComplete();
    }
  }, [onComplete]);

  const togglePause = useCallback(() => {
    const tl = tlRef.current;
    if (!tl || finishedRef.current) return;
    const nextPaused = !tl.paused();
    tl.paused(nextPaused);
    setIsPaused(nextPaused);
  }, []);

  // Initialization / runaway failsafe (35s ceiling, paused state clears only if not paused)
  useEffect(() => {
    if (isPaused) return undefined;
    const timer = window.setTimeout(() => {
      finish();
    }, 32000);
    return () => window.clearTimeout(timer);
  }, [finish, isPaused]);

  useGSAP(
    () => {
      const root = containerRef.current;
      if (!root) {
        finish();
        return undefined;
      }

      const prefersReduced =
        typeof window !== "undefined" &&
        window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      if (prefersReduced) {
        finish();
        return undefined;
      }

      const mm = gsap.matchMedia();

      try {
        mm.add("(prefers-reduced-motion: reduce)", () => {
          finish();
        });

        const getScene = (name) => root.querySelector(`[data-scene="${name}"]`);
        const grid = root.querySelector(".ci-grid-layer");

        const tl = gsap.timeline({
          defaults: { ease: "power3.out" },
          onComplete: () => finish(),
        });
        tlRef.current = tl;

        const showScene = (el, at) => {
          if (!el) return;
          tl.set(el, { visibility: "visible", pointerEvents: "auto" }, at);
          tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power2.out" }, at);
        };

        const hideScene = (el, at) => {
          if (!el) return;
          tl.to(el, { opacity: 0, y: -14, duration: 0.38, ease: "power2.in" }, at);
          tl.set(el, { visibility: "hidden", pointerEvents: "none", y: 0 }, at + 0.39);
        };

        // Subtle continuous blueprint grid drift
        if (grid) {
          tl.to(grid, { x: -24, y: -18, duration: 22.4, ease: "none" }, 0);
        }

        // SCENE 1 — WELCOME (0.0s - 2.5s)
        const s1 = getScene("welcome");
        tl.call(() => setSceneIndex(0), null, 0);
        showScene(s1, 0);
        tl.fromTo(
          root.querySelector(".ci-welcome-logo"),
          { opacity: 0, scale: 0.82, y: 12 },
          { opacity: 1, scale: 1, y: 0, duration: 0.55, ease: "power3.out" },
          0.12
        );
        tl.fromTo(
          root.querySelectorAll(".ci-welcome-line"),
          { yPercent: 110, opacity: 0 },
          { yPercent: 0, opacity: 1, duration: 0.65, stagger: 0.14, ease: "power3.out" },
          0.25
        );
        tl.fromTo(
          root.querySelector(".ci-welcome-sub"),
          { opacity: 0, y: 10 },
          { opacity: 1, y: 0, duration: 0.5, ease: "power2.out" },
          0.75
        );
        hideScene(s1, 2.15);

        // SCENE 2 — THE STUDENT PROBLEM (2.5s - 5.5s)
        const s2 = getScene("problem");
        tl.call(() => setSceneIndex(1), null, 2.5);
        showScene(s2, 2.5);
        tl.fromTo(
          root.querySelectorAll(".ci-problem-line"),
          { opacity: 0, y: 14 },
          { opacity: 1, y: 0, duration: 0.42, stagger: 0.36, ease: "power2.out" },
          2.65
        );

        const docs = root.querySelectorAll(".ci-problem-doc");
        docs.forEach((doc) => {
          const sx = Number(doc.dataset.scatterX || 0);
          const sy = Number(doc.dataset.scatterY || 0);
          const sr = Number(doc.dataset.scatterR || 0);
          const tx = Number(doc.dataset.stackX || 0);
          const ty = Number(doc.dataset.stackY || 0);
          const tr = Number(doc.dataset.stackR || 0);

          tl.fromTo(
            doc,
            { opacity: 0, x: sx * 1.15, y: sy * 1.15, rotation: sr * 1.2, scale: 0.92 },
            { opacity: 1, x: sx * 0.55, y: sy * 0.55, rotation: sr, scale: 1, duration: 0.55, ease: "power2.out" },
            2.68
          );
          tl.to(
            doc,
            { x: tx, y: ty, rotation: tr, duration: 0.72, ease: "power3.inOut" },
            4.05
          );
        });

        tl.fromTo(
          root.querySelector(".ci-problem-resolve"),
          { opacity: 0, y: 10 },
          { opacity: 1, y: 0, duration: 0.48, ease: "power2.out" },
          4.25
        );
        hideScene(s2, 5.15);

        // SCENE 3 — WHAT MAKES US DIFFERENT (5.5s - 7.5s)
        const s3 = getScene("difference");
        tl.call(() => setSceneIndex(2), null, 5.5);
        showScene(s3, 5.5);
        tl.fromTo(
          root.querySelector(".ci-diff-badge"),
          { opacity: 0, y: 8 },
          { opacity: 1, y: 0, duration: 0.4 },
          5.6
        );
        tl.fromTo(
          root.querySelectorAll(".ci-diff-line"),
          { opacity: 0, y: 18, scale: 0.97 },
          { opacity: 1, y: 0, scale: 1, duration: 0.55, stagger: 0.14 },
          5.72
        );
        tl.fromTo(
          root.querySelector(".ci-diff-sub"),
          { opacity: 0, y: 10 },
          { opacity: 1, y: 0, duration: 0.45 },
          6.15
        );
        hideScene(s3, 7.15);

        // SCENE 4 — ANIMATED PRODUCT DIFFERENTIATION (7.5s - 13.6s)
        const s4 = getScene("comparison");
        tl.call(() => setSceneIndex(3), null, 7.5);
        showScene(s4, 7.5);
        tl.fromTo(
          root.querySelectorAll(".ci-comp-row"),
          { opacity: 0, y: 16 },
          { opacity: 1, y: 0, duration: 0.5, stagger: 0.95, ease: "power2.out" },
          7.7
        );
        tl.fromTo(
          root.querySelectorAll(".ci-comp-arrow"),
          { opacity: 0, x: -6 },
          { opacity: 1, x: 0, duration: 0.35, stagger: 0.95, ease: "power2.out" },
          7.85
        );
        hideScene(s4, 13.2);

        // SCENE 5 — INTERACTIVE-STYLE PRODUCT SHOWCASE (13.6s - 19.6s)
        const s5 = getScene("showcase");
        tl.call(() => setSceneIndex(4), null, 13.6);
        showScene(s5, 13.6);

        const showcaseGroups = root.querySelectorAll(".ci-showcase-group");
        const isMobileShowcase =
          typeof window !== "undefined" &&
          window.matchMedia?.("(max-width: 767px)").matches;

        if (isMobileShowcase && showcaseGroups.length === 3) {
          // Sequential one-card-at-a-time presentation on mobile so nothing clips
          tl.set(showcaseGroups, { opacity: 0, visibility: "hidden" }, 13.6);

          // Group A (13.7s - 15.5s)
          tl.set(showcaseGroups[0], { visibility: "visible" }, 13.7);
          tl.fromTo(showcaseGroups[0], { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.42 }, 13.7);
          tl.to(root.querySelector(".ci-showcase-cov-bar"), { scaleX: 1, duration: 0.75, ease: "power2.out" }, 13.95);
          tl.to(showcaseGroups[0], { opacity: 0, y: -10, duration: 0.32 }, 15.3);
          tl.set(showcaseGroups[0], { visibility: "hidden" }, 15.63);

          // Group B (15.65s - 17.4s)
          tl.set(showcaseGroups[1], { visibility: "visible" }, 15.65);
          tl.fromTo(showcaseGroups[1], { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.42 }, 15.65);
          tl.to(showcaseGroups[1], { opacity: 0, y: -10, duration: 0.32 }, 17.15);
          tl.set(showcaseGroups[1], { visibility: "hidden" }, 17.48);

          // Group C (17.5s - 19.25s)
          tl.set(showcaseGroups[2], { visibility: "visible" }, 17.5);
          tl.fromTo(showcaseGroups[2], { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.42 }, 17.5);
          tl.to(root.querySelector(".ci-showcase-ring"), { strokeDashoffset: 54.4, duration: 0.85, ease: "power2.out" }, 17.8);
        } else {
          tl.fromTo(
            showcaseGroups,
            { opacity: 0, y: 18, scale: 0.97 },
            { opacity: 1, y: 0, scale: 1, duration: 0.55, stagger: 1.05, ease: "power3.out" },
            13.8
          );
          tl.to(
            root.querySelector(".ci-showcase-cov-bar"),
            { scaleX: 1, duration: 0.85, ease: "power2.out" },
            14.2
          );
          tl.to(
            root.querySelector(".ci-showcase-ring"),
            { strokeDashoffset: 54.4, duration: 0.95, ease: "power2.out" },
            16.15
          );
        }
        hideScene(s5, 19.25);

        // SCENE 6 — FINAL BRAND STATEMENT (19.6s - 21.4s)
        const s6 = getScene("statement");
        tl.call(() => setSceneIndex(5), null, 19.6);
        showScene(s6, 19.6);
        tl.fromTo(
          root.querySelectorAll(".ci-final-pre-line"),
          { opacity: 0, y: 12 },
          { opacity: 1, y: 0, duration: 0.42, stagger: 0.25 },
          19.72
        );
        tl.fromTo(
          root.querySelector(".ci-final-hero"),
          { opacity: 0, y: 18, scale: 0.96 },
          { opacity: 1, y: 0, scale: 1, duration: 0.58, ease: "power3.out" },
          20.25
        );

        // SCENE 7 — ORIGINAL HOMEPAGE REVEAL (21.4s - 22.4s)
        tl.call(() => setSceneIndex(6), null, 21.4);
        tl.to(
          root,
          { opacity: 0, scale: 1.015, duration: 0.72, ease: "power2.inOut" },
          21.55
        );
      } catch {
        finish();
      }

      return () => {
        mm.revert();
        if (tlRef.current) {
          tlRef.current.kill();
          tlRef.current = null;
        }
      };
    },
    { scope: containerRef, dependencies: [finish] }
  );

  return {
    sceneIndex,
    totalScenes: INTRO_SCENES.length,
    isPaused,
    togglePause,
    skip: finish,
  };
}
