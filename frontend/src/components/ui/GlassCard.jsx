import { motion } from "framer-motion";
import { APPLE_SPRING } from "../../lib/motion";

export function GlassCard({
  children,
  className = "",
  elevated = false,
  hover = false,
  as = "div",
  ...props
}) {
  const base = elevated ? "glass-surface-elevated" : "glass-surface";
  if (hover) {
    return (
      <motion.div
        whileHover={{ y: -3 }}
        transition={APPLE_SPRING}
        className={`${base} rounded-2xl transition-colors duration-150 hover:border-[var(--border-strong)] ${className}`}
        {...props}
      >
        {children}
      </motion.div>
    );
  }
  const Tag = as;
  return (
    <Tag className={`${base} rounded-2xl ${className}`} {...props}>
      {children}
    </Tag>
  );
}
