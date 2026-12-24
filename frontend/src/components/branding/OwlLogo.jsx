import { useRef } from "react";
import { useOwlEyes } from "./useOwlEyes";

const OWL_BODY_PATH =
  "M14.5 13.5 L21.2 19.6 C25.8 16.4 29.8 18.6 32 24.4 C34.2 18.6 38.2 16.4 42.8 19.6 L49.5 13.5 L49.5 44.2 C43.2 42.4 37.2 44.8 32 50.8 C26.8 44.8 20.8 42.4 14.5 44.2 Z";

/**
 * Official AI Study Pal Brand Mark — Concept 02: Minimal Owl.
 * Exact geometric silhouette with symmetrical pointed ears, circular eyes,
 * triangular beak, and open-book-shaped bottom.
 */
export function OwlLogo({
  size = 36,
  variant = "rounded",
  interactive = true,
  eyesClosed = false,
  decorative = false,
  label = "AI Study Pal logo",
  className = "",
}) {
  const svgRef = useRef(null);
  const leftEyeRef = useRef(null);
  const rightEyeRef = useRef(null);
  const leftPupilRef = useRef(null);
  const rightPupilRef = useRef(null);

  const allowInteractive = interactive && size >= 24;

  useOwlEyes({
    svgRef,
    leftEyeRef,
    rightEyeRef,
    leftPupilRef,
    rightPupilRef,
    interactive: allowInteractive,
    eyesClosed,
    maxOffset: 1.5,
  });

  const isRounded = variant === "rounded";
  const bodyFill = isRounded ? "#FFFFFF" : "#073DF3";
  const featureFill = isRounded ? "#080D1C" : "#FFFFFF";
  const spineStroke = isRounded ? "#073DF3" : "#FFFFFF";

  return (
    <svg
      ref={svgRef}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 select-none ${className}`}
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : label}
      aria-hidden={decorative ? "true" : undefined}
      data-testid="owl-logo"
      data-eyes-closed={eyesClosed ? "true" : "false"}
    >
      {isRounded && <rect x="2" y="2" width="60" height="60" rx="16" fill="#073DF3" />}

      <path d={OWL_BODY_PATH} fill={bodyFill} />

      {/* Center book spine line */}
      <line
        x1="32"
        y1="38.2"
        x2="32"
        y2="50.6"
        stroke={spineStroke}
        strokeWidth="1.2"
        strokeLinecap="round"
      />

      {/* Left circular eye */}
      <g
        ref={leftEyeRef}
        style={{
          transformOrigin: "23.6px 28.4px",
          transition: "transform 120ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        <g ref={leftPupilRef}>
          <circle cx="23.6" cy="28.4" r="4.4" fill={featureFill} />
        </g>
      </g>

      {/* Right circular eye */}
      <g
        ref={rightEyeRef}
        style={{
          transformOrigin: "40.4px 28.4px",
          transition: "transform 120ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        <g ref={rightPupilRef}>
          <circle cx="40.4" cy="28.4" r="4.4" fill={featureFill} />
        </g>
      </g>

      {/* Small triangular beak */}
      <path
        d="M28.8 32.2 Q32 31.4 35.2 32.2 L32 38.4 Z"
        fill={featureFill}
      />
    </svg>
  );
}
