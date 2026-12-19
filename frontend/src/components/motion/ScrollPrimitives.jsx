import {
  animate,
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "framer-motion";
import { useEffect, useRef, useState } from "react";

/** Fixed top scroll-progress bar driven by viewport scroll position. */
export function ScrollProgressBar() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 220,
    damping: 32,
    restDelta: 0.001,
  });

  return (
    <motion.div
      aria-hidden="true"
      className="fixed top-0 left-0 right-0 z-50 h-0.5 origin-left bg-gradient-to-r from-[#6366F1] via-[#A78BFA] to-[#34D399]"
      style={{ scaleX }}
    />
  );
}

/** Word-by-word heading reveal (inspired by Split Text), plays once on initial entry. */
export function SplitTextReveal({
  text,
  className = "",
  highlightWords = [],
  highlightClassName = "bg-gradient-to-r from-[#6366F1] via-[#A78BFA] to-[#34D399] bg-clip-text text-transparent",
  delay = 0.05,
}) {
  const shouldReduceMotion = useReducedMotion();
  const words = text.split(" ");
  const highlightSet = new Set(highlightWords.map((w) => w.toLowerCase()));

  if (shouldReduceMotion) {
    return (
      <span className={className}>
        {words.map((word, idx) => (
          <span
            key={`${word}-${idx}`}
            className={highlightSet.has(word.toLowerCase().replace(/[.,]/g, "")) ? highlightClassName : undefined}
          >
            {word}
            {idx < words.length - 1 ? " " : ""}
          </span>
        ))}
      </span>
    );
  }

  return (
    <span className={className}>
      {words.map((word, idx) => {
        const isHighlighted = highlightSet.has(word.toLowerCase().replace(/[.,]/g, ""));
        return (
          <motion.span
            key={`${word}-${idx}`}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: 0.42,
              delay: delay + idx * 0.055,
              ease: [0.22, 1, 0.36, 1],
            }}
            className={`inline-block ${isHighlighted ? highlightClassName : ""}`}
          >
            {word}
            {idx < words.length - 1 ? "\u00A0" : ""}
          </motion.span>
        );
      })}
    </span>
  );
}

/** Scroll-linked perspective reveal (inspired by Container Scroll Animation). */
export function ContainerScrollReveal({ children, className = "" }) {
  const containerRef = useRef(null);
  const shouldReduceMotion = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start end", "center center"],
  });

  const rotateX = useTransform(scrollYProgress, [0, 1], [10, 0]);
  const scale = useTransform(scrollYProgress, [0, 1], [0.95, 1]);
  const opacity = useTransform(scrollYProgress, [0, 0.35, 1], [0.75, 0.96, 1]);

  if (shouldReduceMotion) {
    return <div className={className}>{children}</div>;
  }

  return (
    <div ref={containerRef} className={`[perspective:1200px] ${className}`}>
      <motion.div
        style={{ rotateX, scale, opacity }}
        className="will-change-transform hidden md:block"
      >
        {children}
      </motion.div>
      <div className="md:hidden">{children}</div>
    </div>
  );
}

/** Viewport-triggered reveal using compositor-friendly transform and opacity only. */
export function RevealOnScroll({
  children,
  className = "",
  delay = 0,
  direction = "up",
  distance = 20,
}) {
  const initialOffset =
    direction === "up"
      ? { y: distance, x: 0 }
      : direction === "down"
      ? { y: -distance, x: 0 }
      : direction === "left"
      ? { x: distance, y: 0 }
      : direction === "right"
      ? { x: -distance, y: 0 }
      : { x: 0, y: 0 };

  return (
    <motion.div
      initial={{ opacity: 0, ...initialOffset }}
      whileInView={{ opacity: 1, x: 0, y: 0 }}
      viewport={{ once: true, amount: 0.16 }}
      transition={{ duration: 0.48, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/** Staggered children reveal container (40–70ms stagger). */
export function StaggerGroup({ children, className = "", stagger = 0.055 }) {
  return (
    <motion.div
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, amount: 0.12 }}
      variants={{
        hidden: {},
        visible: {
          transition: { staggerChildren: stagger },
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({ children, className = "" }) {
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 16 },
        visible: {
          opacity: 1,
          y: 0,
          transition: { duration: 0.44, ease: [0.22, 1, 0.36, 1] },
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/** Subtle scroll-linked parallax wrapper using transform translateY. */
export function ParallaxLayer({ children, className = "", offset = 32 }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const y = useTransform(scrollYProgress, [0, 1], [-offset, offset]);

  return (
    <div ref={ref} className={className}>
      <motion.div style={{ y }}>{children}</motion.div>
    </div>
  );
}

/** Compositor-friendly animated progress bar (scaleX from 0 to pct/100). */
export function AnimatedProgressBar({
  percent = 0,
  label = "Progress",
  className = "h-2 w-full overflow-hidden rounded-full bg-slate-800",
  barClassName = "h-full w-full origin-left rounded-full bg-gradient-to-r from-[#6366F1] to-[#A78BFA]",
}) {
  const clamped = Math.max(0, Math.min(100, Number(percent) || 0)) / 100;
  return (
    <div
      className={className}
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(clamped * 100)}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <motion.div
        initial={{ scaleX: 0 }}
        whileInView={{ scaleX: clamped }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
        className={barClassName}
      />
    </div>
  );
}

/** Subtle number ticker that animates only when numeric value meaningfully changes. */
export function NumberTicker({ value, suffix = "", decimals = 0 }) {
  const shouldReduceMotion = useReducedMotion();
  const numeric = Number(value);
  const isValid = value !== null && value !== undefined && !Number.isNaN(numeric);
  const [display, setDisplay] = useState(isValid ? numeric : 0);
  const prevRef = useRef(isValid ? numeric : 0);

  useEffect(() => {
    if (!isValid) return undefined;
    if (shouldReduceMotion || prevRef.current === numeric) {
      setDisplay(numeric);
      prevRef.current = numeric;
      return undefined;
    }
    const controls = animate(prevRef.current, numeric, {
      duration: 0.45,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (latest) => setDisplay(latest),
      onComplete: () => {
        prevRef.current = numeric;
      },
    });
    return () => controls.stop();
  }, [numeric, isValid, shouldReduceMotion]);

  if (!isValid) return <span>—</span>;
  const formatted = decimals > 0 ? display.toFixed(decimals) : Math.round(display);
  return (
    <span>
      {formatted}
      {suffix}
    </span>
  );
}
