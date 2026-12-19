import { animate, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { APPLE_EASE } from "../../lib/motion";

export function AnimatedNumber({ value, suffix = "", decimals = 0 }) {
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
      duration: 0.5,
      ease: APPLE_EASE,
      onUpdate: (latest) => setDisplay(latest),
      onComplete: () => {
        prevRef.current = numeric;
      },
    });
    return () => controls.stop();
  }, [numeric, isValid, shouldReduceMotion]);

  if (!isValid) return <span>—</span>;
  return (
    <span>
      {decimals > 0 ? display.toFixed(decimals) : Math.round(display)}
      {suffix}
    </span>
  );
}
