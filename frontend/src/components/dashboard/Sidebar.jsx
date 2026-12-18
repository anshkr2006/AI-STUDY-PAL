import { motion } from "framer-motion";
import { useEffect } from "react";
import { DASHBOARD_NAV_ITEMS } from "../../config/navigation";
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
      if (event.key === "Escape") {
        onCloseMobile();
      }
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
                <p className="px-3 pt-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  {item.group}
                </p>
              )}
              <button
                type="button"
                onClick={() => handleNavClick(item.id)}
                title={isCollapsed ? item.label : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`relative w-full flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition cursor-pointer ${
                  isActive
                    ? "text-white"
                    : "text-[#A1A9BC] hover:bg-slate-800/70 hover:text-white"
                } ${isCollapsed ? "justify-center" : "justify-between"}`}
              >
                {isActive && (
                  <motion.span
                    layoutId={isCollapsed ? "sidebar-pill-collapsed" : "sidebar-pill"}
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                    className="absolute inset-0 rounded-xl border border-[#6366F1]/40 bg-gradient-to-r from-[#6366F1]/20 to-[#A78BFA]/10"
                    aria-hidden="true"
                  />
                )}
                <span className="relative flex items-center gap-3 min-w-0">
                  <NavIcon id={item.id} />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </span>

                {!isCollapsed && item.comingSoon && (
                  <span className="relative shrink-0 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400 border border-slate-700/80">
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
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden lg:flex lg:flex-col lg:shrink-0 border-r border-slate-800/80 bg-slate-900/70 transition-[width] duration-150 ${
          collapsed ? "w-[74px]" : "w-64"
        }`}
      >
        <div
          className={`flex h-16 items-center border-b border-slate-800/80 px-4 ${
            collapsed ? "justify-center" : "justify-between"
          }`}
        >
          {!collapsed && (
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
                <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                  <path d="M6 12v5c3 3 9 3 12 0v-5" />
                </svg>
              </div>
              <span className="truncate text-sm font-semibold text-white">
                AI Study Pal
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={onToggleCollapse}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100 transition cursor-pointer"
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              {collapsed ? (
                <polyline points="9 18 15 12 9 6" />
              ) : (
                <polyline points="15 18 9 12 15 6" />
              )}
            </svg>
          </button>
        </div>

        {renderNavList(collapsed)}
      </aside>

      {/* Mobile Slide-Over Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/75 backdrop-blur-xs"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 flex w-72 max-w-[85vw] flex-col border-r border-slate-800 bg-slate-900 shadow-2xl">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
                  <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                    <path d="M6 12v5c3 3 9 3 12 0v-5" />
                  </svg>
                </div>
                <span className="text-sm font-semibold text-white">
                  AI Study Pal V2
                </span>
              </div>
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close navigation menu"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100 cursor-pointer"
              >
                <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>

            {renderNavList(false)}
          </aside>
        </div>
      )}
    </>
  );
}
