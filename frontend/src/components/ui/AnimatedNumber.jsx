import { animate, useInView, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { APPLE_EASE } from "../../lib/motion";

export function AnimatedNumber({ value, suffix = "", decimals = 0 }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, amount: 0.2 });
  const shouldReduceMotion = useReducedMotion();
  const numeric = Number(value);
  const isValid = value !== null && value !== undefined && !Number.isNaN(numeric);
  const [display, setDisplay] = useState(isValid && shouldReduceMotion ? numeric : 0);
  const prevRef = useRef(0);

  useEffect(() => {
    if (!isValid || !inView) return undefined;
    if (shouldReduceMotion || prevRef.current === numeric) {
      setDisplay(numeric);
      prevRef.current = numeric;
      return undefined;
    }
    const controls = animate(prevRef.current, numeric, {
      duration: 0.65,
      ease: APPLE_EASE,
      onUpdate: (latest) => setDisplay(latest),
      onComplete: () => {
        prevRef.current = numeric;
      },
    });
    return () => controls.stop();
  }, [numeric, isValid, inView, shouldReduceMotion]);

  if (!isValid) return <span ref={ref}>—</span>;
  return (
    <span ref={ref}>
      {decimals > 0 ? display.toFixed(decimals) : Math.round(display)}
      {suffix}
    </span>
  );
}
