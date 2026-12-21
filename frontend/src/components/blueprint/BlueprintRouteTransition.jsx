import { useLocation } from "react-router-dom";

/**
 * Lightweight Blueprint reveal transition for public routes (/, /login, /signup).
 * Uses a single keyed CSS enter animation (340ms) so there are zero duplicated
 * forms, zero focus traps, zero white flashes, and native Back/Forward support.
 */
export function BlueprintRouteTransition({ children }) {
  const { pathname } = useLocation();
  return (
    <div key={pathname} className="bp-route-transition">
      {children}
    </div>
  );
}
