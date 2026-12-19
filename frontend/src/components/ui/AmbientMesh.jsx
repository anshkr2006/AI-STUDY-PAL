/** Fixed ambient gradient mesh behind the entire app so glass surfaces have soft color to blur. */
export function AmbientMesh() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-surface"
    >
      <div
        className="ambient-mesh-orb-1 absolute -top-32 -left-24 h-[34rem] w-[34rem] rounded-full blur-[90px]"
        style={{ background: "radial-gradient(circle, var(--mesh-1) 0%, transparent 70%)" }}
      />
      <div
        className="ambient-mesh-orb-2 absolute top-1/4 -right-28 h-[32rem] w-[32rem] rounded-full blur-[95px]"
        style={{ background: "radial-gradient(circle, var(--mesh-2) 0%, transparent 70%)" }}
      />
      <div
        className="ambient-mesh-orb-3 absolute -bottom-32 left-1/3 h-[30rem] w-[36rem] rounded-full blur-[95px]"
        style={{ background: "radial-gradient(circle, var(--mesh-3) 0%, transparent 70%)" }}
      />
    </div>
  );
}
