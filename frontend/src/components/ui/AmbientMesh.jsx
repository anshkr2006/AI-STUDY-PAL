/** Fixed ambient gradient mesh behind the entire app with subtle noise dithering to prevent banding. */
export function AmbientMesh() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-surface"
    >
      <div
        className="ambient-mesh-orb-1 absolute -top-40 -left-32 h-[48rem] w-[48rem] rounded-full blur-[120px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-1) 0%, transparent 68%)",
        }}
      />
      <div
        className="ambient-mesh-orb-2 absolute top-1/6 -right-36 h-[46rem] w-[46rem] rounded-full blur-[125px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-2) 0%, transparent 68%)",
        }}
      />
      <div
        className="ambient-mesh-orb-3 absolute -bottom-44 left-1/4 h-[44rem] w-[50rem] rounded-full blur-[125px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-3) 0%, transparent 68%)",
        }}
      />
      {/* Subtle 3.5% noise overlay to eliminate concentric gradient banding */}
      <svg
        className="absolute inset-0 h-full w-full opacity-[0.035] mix-blend-overlay"
        xmlns="http://www.w3.org/2000/svg"
      >
        <filter id="glass-noise">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.8"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
        <rect width="100%" height="100%" filter="url(#glass-noise)" />
      </svg>
    </div>
  );
}
