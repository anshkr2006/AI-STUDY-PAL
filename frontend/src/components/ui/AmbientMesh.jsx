/** Fixed calm Blueprint dotted drafting backdrop behind the entire app. */
export function AmbientMesh() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
      style={{
        backgroundColor: "var(--surface)",
        backgroundImage:
          "radial-gradient(var(--bp-dot-color) 1.05px, transparent 1.05px)",
        backgroundSize: "24px 24px",
      }}
    >
      <div
        className="absolute inset-x-0 top-0 h-[36vh]"
        style={{
          background:
            "linear-gradient(180deg, var(--mesh-1) 0%, transparent 100%)",
          opacity: 0.45,
        }}
      />
    </div>
  );
}
