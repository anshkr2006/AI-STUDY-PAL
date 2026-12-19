import { m } from "framer-motion";
import { pageTransition } from "../../lib/motion";

export function PageTransition({ children, className = "" }) {
  return (
    <m.div
      initial={pageTransition.initial}
      animate={pageTransition.animate}
      exit={pageTransition.exit}
      className={className}
    >
      {children}
    </m.div>
  );
}
