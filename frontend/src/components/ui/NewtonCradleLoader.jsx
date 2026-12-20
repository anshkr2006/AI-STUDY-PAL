const BALLS = [
  {
    id: "blue",
    gradient: "radial-gradient(circle at 34% 30%, #93c5fd 0%, #3b82f6 45%, #1d4ed8 100%)",
    shadow: "0 4px 10px -2px rgba(59, 130, 246, 0.45)",
    armClass: "newton-arm-left",
  },
  {
    id: "purple",
    gradient: "radial-gradient(circle at 34% 30%, #c4b5fd 0%, #8b5cf6 45%, #6d28d9 100%)",
    shadow: "0 4px 10px -2px rgba(139, 92, 246, 0.42)",
    armClass: "",
  },
  {
    id: "pink",
    gradient: "radial-gradient(circle at 34% 30%, #fda4af 0%, #f43f5e 45%, #e11d48 100%)",
    shadow: "0 4px 10px -2px rgba(244, 63, 94, 0.42)",
    armClass: "",
  },
  {
    id: "orange",
    gradient: "radial-gradient(circle at 34% 30%, #fdba74 0%, #f97316 45%, #ea580c 100%)",
    shadow: "0 4px 10px -2px rgba(249, 115, 22, 0.42)",
    armClass: "",
  },
  {
    id: "lime",
    gradient: "radial-gradient(circle at 34% 30%, #d9f99d 0%, #a3e635 45%, #65a30d 100%)",
    shadow: "0 4px 10px -2px rgba(132, 204, 22, 0.42)",
    armClass: "newton-arm-right",
  },
];

const SIZES = {
  sm: { ball: 14, string: 34, barPad: 14 },
  md: { ball: 18, string: 44, barPad: 18 },
  lg: { ball: 22, string: 54, barPad: 22 },
};

export function NewtonCradleLoader({
  label = "Loading...",
  description,
  size = "md",
  className = "",
}) {
  const { ball, string, barPad } = SIZES[size] || SIZES.md;
  const barWidth = ball * BALLS.length + barPad * 2;
  const totalHeight = string + ball + 10;

  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className={`flex flex-col items-center justify-center gap-3 select-none ${className}`}
    >
      <div
        aria-hidden="true"
        className="relative flex flex-col items-center"
        style={{ width: barWidth + 40, height: totalHeight + 6 }}
      >
        {/* Minimal theme-aware horizontal support bar */}
        <div
          className="relative z-10 h-[3px] rounded-full bg-slate-800 dark:bg-slate-200/90 shadow-sm"
          style={{ width: barWidth }}
        />

        {/* Pendulum arms attached to fixed points under the bar */}
        <div
          className="relative flex items-start justify-center"
          style={{ width: ball * BALLS.length, height: totalHeight }}
        >
          {BALLS.map((item) => (
            <div
              key={item.id}
              className={`relative flex shrink-0 flex-col items-center origin-top motion-reduce:animate-none ${item.armClass}`}
              style={{
                width: ball,
                height: string + ball,
                willChange: item.armClass ? "transform" : undefined,
              }}
            >
              {/* Thin vertical string */}
              <div
                className="w-[1.5px] shrink-0 bg-slate-500/75 dark:bg-slate-400/70"
                style={{ height: string }}
              />
              {/* Glossy circular ball */}
              <div
                className="shrink-0 rounded-full"
                style={{
                  width: ball,
                  height: ball,
                  background: item.gradient,
                  boxShadow: item.shadow,
                }}
              />
            </div>
          ))}
        </div>
      </div>

      {label ? (
        <div className="text-center space-y-0.5">
          <p className="text-sm font-medium text-text-primary">{label}</p>
          {description ? (
            <p className="text-xs text-text-muted">{description}</p>
          ) : null}
        </div>
      ) : (
        <span className="sr-only">Loading</span>
      )}
    </div>
  );
}
