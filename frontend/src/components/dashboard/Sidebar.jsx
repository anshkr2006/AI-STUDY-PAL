import { AnimatePresence, motion } from "framer-motion";
import { ChevronLeft, ChevronRight, GraduationCap, X } from "lucide-react";
import { useEffect } from "react";
import { DASHBOARD_NAV_ITEMS } from "../../config/navigation";
import { APPLE_SPRING, fadeIn } from "../../lib/motion";
import { NavIcon } from "./NavIcon";

export function Sidebar({
  activeId,
  onSelect,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  useEffect(() => {
    if (!mobileOpen) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") onCloseMobile();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileOpen, onCloseMobile]);

  const handleNavClick = (id) => {
    onSelect(id);
    onCloseMobile();
  };

  const renderNavList = (isCollapsed) => {
    let lastGroup = "";
    return (
      <nav aria-label="Dashboard navigation" className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
        {DASHBOARD_NAV_ITEMS.map((item) => {
          const isActive = activeId === item.id;
          const showGroupHeader = !isCollapsed && item.group && item.group !== lastGroup;
          lastGroup = item.group || lastGroup;
          return (
            <div key={item.id}>
              {showGroupHeader && (
                <p className="px-3 pt-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-text-muted/70">
                  {item.group}
                </p>
              )}
              <button
                type="button"
                onClick={() => handleNavClick(item.id)}
                title={isCollapsed ? item.label : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`relative w-full flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors duration-150 cursor-pointer ${
                  isActive
                    ? "text-text-primary"
                    : "text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary"
                } ${isCollapsed ? "justify-center" : "justify-between"}`}
              >
                {isActive && (
                  <motion.span
                    layoutId={isCollapsed ? "sidebar-pill-collapsed" : "sidebar-pill"}
                    transition={APPLE_SPRING}
                    className="absolute inset-0 rounded-xl border border-accent/35 bg-accent-soft shadow-sm"
                    aria-hidden="true"
                  />
                )}
                <span className="relative flex items-center gap-3 min-w-0">
                  <NavIcon id={item.id} className={isActive ? "h-4 w-4 shrink-0 text-accent" : "h-4 w-4 shrink-0"} />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </span>

                {!isCollapsed && item.comingSoon && (
                  <span className="relative shrink-0 rounded-full bg-[var(--glass-bg-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-text-muted border border-border-token">
                    Soon
                  </span>
                )}
              </button>
            </div>
          );
        })}
      </nav>
    );
  };

  return (
    <>
      {/* Desktop Glass Collapsible Sidebar */}
      <motion.aside
        animate={{ width: collapsed ? 76 : 256 }}
        transition={APPLE_SPRING}
        className="glass-surface hidden lg:flex lg:flex-col lg:shrink-0 border-y-0 border-l-0 border-r border-border-token rounded-none"
      >
        <div
          className={`flex h-16 items-center border-b border-border-token px-4 ${
            collapsed ? "justify-center" : "justify-between"
          }`}
        >
          {!collapsed && (
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-accent text-white shadow-[0_6px_18px_-6px_var(--accent-glow)]">
                <GraduationCap className="h-4 w-4" aria-hidden="true" />
              </div>
              <span className="truncate font-display text-sm font-bold text-text-primary">
                AI Study Pal
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={onToggleCollapse}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-lg p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>

        {renderNavList(collapsed)}
      </motion.aside>

      {/* Mobile Spring Slide-Over Glass Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <motion.div
              variants={fadeIn}
              initial="hidden"
              animate="visible"
              exit="exit"
              className="fixed inset-0 bg-black/55 backdrop-blur-xs"
              onClick={onCloseMobile}
              aria-hidden="true"
            />
            <motion.aside
              initial={{ x: -300, opacity: 0.6 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -300, opacity: 0.6 }}
              transition={APPLE_SPRING}
              className="glass-surface-elevated relative z-50 flex w-72 max-w-[85vw] flex-col rounded-r-3xl border-y-0 border-l-0"
            >
              <div className="flex h-16 items-center justify-between border-b border-border-token px-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-accent text-white">
                    <GraduationCap className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <span className="font-display text-sm font-bold text-text-primary">
                    AI Study Pal V2
                  </span>
                </div>
                <button
                  type="button"
                  onClick={onCloseMobile}
                  aria-label="Close navigation menu"
                  className="rounded-lg p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary cursor-pointer"
                >
                  <X className="h-5 w-5" aria-hidden="true" />
                </button>
              </div>

              {renderNavList(false)}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
