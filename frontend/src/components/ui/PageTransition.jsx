import { motion } from "framer-motion";
import { pageTransition } from "../../lib/motion";

export function PageTransition({ children, className = "" }) {
  return (
    <motion.div
      initial={pageTransition.initial}
      animate={pageTransition.animate}
      exit={pageTransition.exit}
      className={className}
    >
      {children}
    </motion.div>
  );
}
