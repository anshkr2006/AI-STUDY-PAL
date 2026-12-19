import { motion } from "framer-motion";
import { APPLE_SPRING } from "../../lib/motion";
import { Badge, GlassButton, GlassCard } from "../ui";

export function SubjectCard({ subject, onView, onEdit, onDelete }) {
  return (
    <motion.article layout transition={APPLE_SPRING}>
      <GlassCard hover className="flex h-full flex-col justify-between p-5">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            {subject.subject_code && <Badge tone="accent">{subject.subject_code}</Badge>}
            {subject.semester && <Badge tone="neutral">{subject.semester}</Badge>}
          </div>

          <h3 className="mt-3 font-display text-base font-bold text-text-primary">
            {subject.name}
          </h3>

          <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-text-muted">
            {subject.description || "No description added yet."}
          </p>
        </div>

        <div className="mt-5 flex items-center justify-between gap-2 border-t border-border-token pt-3.5">
          <button
            type="button"
            onClick={() => onView(subject)}
            className="text-xs font-medium text-accent hover:text-accent-hover transition cursor-pointer"
          >
            View Details
          </button>

          <div className="flex items-center gap-2">
            <GlassButton
              variant="secondary"
              size="sm"
              onClick={() => onEdit(subject)}
              aria-label={`Edit ${subject.name}`}
            >
              Edit
            </GlassButton>
            <GlassButton
              variant="danger"
              size="sm"
              onClick={() => onDelete(subject)}
              aria-label={`Delete ${subject.name}`}
            >
              Delete
            </GlassButton>
          </div>
        </div>
      </GlassCard>
    </motion.article>
  );
}
