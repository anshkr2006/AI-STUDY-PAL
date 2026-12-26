import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";
import { BrandLogo } from "./branding/BrandLogo";
import { DayNightToggle } from "./ui/DayNightToggle";
import { useTheme } from "../context/ThemeContext";

/**
 * Shared compact responsive layout for public legal pages (/privacy, /terms).
 */
export function LegalPageLayout({ children }) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen px-4 py-5 sm:px-6 sm:py-8">
      <div className="mx-auto max-w-3xl space-y-5">
        <header className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border-token bg-[var(--glass-bg)] px-4 py-3 backdrop-blur-md">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-medium text-text-muted hover:text-text-primary transition shrink-0"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Back to Home</span>
            </Link>
            <span className="h-4 w-px bg-border-token hidden sm:inline-block" aria-hidden="true" />
            <div className="hidden sm:flex items-center">
              <BrandLogo size={34} textClassName="text-base" />
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="sm:hidden">
              <BrandLogo size={32} showWordmark={false} />
            </div>
            <DayNightToggle theme={theme} onToggle={toggleTheme} />
          </div>
        </header>

        {children}
      </div>
    </div>
  );
}
