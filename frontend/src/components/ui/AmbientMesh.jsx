/** Fixed ambient gradient mesh behind the entire app (z-0 over html --surface, under z-10 app shell). */
export function AmbientMesh() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
    >
      <div
        className="ambient-mesh-orb-1 absolute -top-24 -left-20 h-[46vw] w-[46vw] min-h-[26rem] min-w-[26rem] rounded-full blur-[100px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-1) 0%, rgba(99, 102, 241, 0.14) 42%, transparent 74%)",
        }}
      />
      <div
        className="ambient-mesh-orb-2 absolute top-1/5 -right-24 h-[52vw] w-[52vw] min-h-[28rem] min-w-[28rem] rounded-full blur-[100px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-2) 0%, rgba(139, 92, 246, 0.12) 44%, transparent 74%)",
        }}
      />
      <div
        className="ambient-mesh-orb-3 absolute -bottom-32 left-1/4 h-[44vw] w-[56vw] min-h-[24rem] min-w-[28rem] rounded-full blur-[105px]"
        style={{
          background:
            "radial-gradient(circle, var(--mesh-3) 0%, rgba(34, 211, 238, 0.1) 44%, transparent 74%)",
        }}
      />
      {/* Subtle 3.5% noise overlay to eliminate concentric gradient banding */}
      <svg
        className="absolute inset-0 h-full w-full opacity-[0.035] mix-blend-overlay ambient-noise"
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
