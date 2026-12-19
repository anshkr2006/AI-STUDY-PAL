export function GlassInput({ className = "", ...props }) {
  return (
    <input
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    />
  );
}

export function GlassTextarea({ className = "", ...props }) {
  return (
    <textarea
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    />
  );
}

export function GlassSelect({ className = "", children, ...props }) {
  return (
    <select
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    >
      {children}
    </select>
  );
}
