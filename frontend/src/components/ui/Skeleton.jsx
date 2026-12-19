export function Skeleton({ className = "h-20 w-full rounded-2xl" }) {
  return <div aria-hidden="true" className={`glass-skeleton ${className}`} />;
}
