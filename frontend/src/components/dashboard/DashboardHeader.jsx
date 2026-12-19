import { AnimatePresence, m } from "framer-motion";
import { ChevronDown, LogOut, Menu, Moon, Sun } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTheme } from "../../context/ThemeContext";
import { APPLE_SPRING } from "../../lib/motion";

function getInitials(name) {
  if (!name || typeof name !== "string") return "U";
  const parts = name.trim().split(/\s+/).slice(0, 2);
  return parts.map((part) => part[0]?.toUpperCase() || "").join("") || "U";
}

export function DashboardHeader({
  title,
  user,
  onOpenMobileMenu,
  onLogout,
  isLoggingOut,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    if (!menuOpen) return undefined;
    const handleClickOutside = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    };
    const handleKeyDown = (event) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [menuOpen]);

  const formattedDate = user?.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
      })
    : "—";

  const todayLabel = new Date().toLocaleDateString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
  });

  return (
    <header className="glass-surface sticky top-0 z-20 flex h-16 items-center justify-between rounded-none border-x-0 border-t-0 border-b border-border-token px-4 sm:px-6">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-2 text-text-muted hover:text-text-primary lg:hidden cursor-pointer transition"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-wider text-accent-text truncate">
            Academic Workspace
            <span className="hidden sm:inline text-text-muted"> &middot; {todayLabel}</span>
          </p>
          <h1 className="truncate font-display text-base sm:text-lg font-bold text-text-primary">
            {title}
          </h1>
        </div>
      </div>

      {/* Theme Toggle & User Profile Menu */}
      <div className="flex items-center gap-2.5">
        <m.button
          type="button"
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.94 }}
          transition={APPLE_SPRING}
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          className="flex h-9 w-9 items-center justify-center rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] text-text-muted hover:text-text-primary transition cursor-pointer"
        >
          {theme === "dark" ? (
            <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
          ) : (
            <Moon className="h-4 w-4 text-indigo-500" aria-hidden="true" />
          )}
        </m.button>

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="flex items-center gap-2.5 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-1.5 text-sm text-text-primary hover:border-[var(--border-strong)] transition cursor-pointer"
          >
            <span className="sr-only">Account menu for {user?.name || "user"}</span>
            <span aria-hidden="true" className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent-soft text-xs font-semibold text-accent-text border border-accent/25">
              {getInitials(user?.name)}
            </span>
            <span className="hidden sm:inline max-w-[160px] truncate font-medium">
              {user?.name}
            </span>
            <ChevronDown className="h-4 w-4 text-text-muted" aria-hidden="true" />
          </button>

          <AnimatePresence>
            {menuOpen && (
              <m.div
                role="menu"
                aria-label="User account menu"
                initial={{ opacity: 0, y: 6, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 4, scale: 0.97 }}
                transition={{ duration: 0.16 }}
                className="glass-surface-elevated absolute right-0 mt-2 w-64 rounded-2xl p-2"
              >
                <div className="border-b border-border-token px-3 py-2.5">
                  <p className="truncate text-sm font-semibold text-text-primary">
                    {user?.name}
                  </p>
                  <p className="truncate text-xs text-text-muted">{user?.email}</p>
                  <p className="mt-1 text-[11px] text-text-muted/80">
                    Member since {formattedDate}
                  </p>
                </div>

                <div className="pt-1.5">
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onLogout();
                    }}
                    disabled={isLoggingOut}
                    className="w-full flex items-center gap-2 rounded-xl px-3 py-2 text-left text-sm font-medium text-rose-500 hover:bg-rose-500/10 disabled:opacity-60 transition cursor-pointer"
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>{isLoggingOut ? "Signing out..." : "Sign out"}</span>
                  </button>
                </div>
              </m.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </header>
  );
}
