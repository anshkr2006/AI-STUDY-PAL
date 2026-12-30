import { AnimatePresence, m } from "framer-motion";
import { ChevronLeft, ChevronRight, LogOut, MessageSquare, X } from "lucide-react";
import { useEffect } from "react";
import { FEEDBACK_FORM_URL } from "../../config/feedback";
import { DASHBOARD_NAV_ITEMS } from "../../config/navigation";
import { APPLE_SPRING, fadeIn } from "../../lib/motion";
import { Avatar } from "../auth/Avatar";
import { BrandLogo } from "../branding/BrandLogo";
import { NavIcon } from "./NavIcon";

export function Sidebar({
  activeId,
  onSelect,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  user,
  onOpenSettings,
  onLogout,
  isLoggingOut,
}) {
  useEffect(() => {
    if (!mobileOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event) => {
      if (event.key === "Escape") onCloseMobile();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [mobileOpen, onCloseMobile]);

  const handleNavClick = (id) => {
    onSelect(id);
    onCloseMobile();
  };

  const renderNavList = (isCollapsed) => {
    let lastGroup = "";
    return (
      <nav aria-label="Dashboard navigation" className="flex-1 space-y-0.5 px-3 py-3 overflow-y-auto">
        {DASHBOARD_NAV_ITEMS.map((item) => {
          const isActive = activeId === item.id;
          const showGroupHeader = !isCollapsed && item.group && item.group !== lastGroup;
          lastGroup = item.group || lastGroup;
          return (
            <div key={item.id}>
              {showGroupHeader && (
                <p className="px-3 pt-3.5 pb-1 text-[10px] font-bold uppercase tracking-[0.16em] text-text-muted/80">
                  {item.group}
                </p>
              )}
              <button
                type="button"
                onClick={() => handleNavClick(item.id)}
                title={isCollapsed ? item.label : undefined}
                aria-label={isCollapsed ? item.label : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`relative w-full flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors duration-150 cursor-pointer ${
                  isActive
                    ? "text-accent-text font-semibold"
                    : "text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary"
                } ${isCollapsed ? "justify-center" : "justify-between"}`}
              >
                {isActive && (
                  <m.span
                    layoutId={isCollapsed ? "sidebar-pill-collapsed" : "sidebar-pill"}
                    transition={APPLE_SPRING}
                    className="absolute inset-0 rounded-xl border border-accent/25 bg-accent-soft"
                    aria-hidden="true"
                  />
                )}
                {isActive && !isCollapsed && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent"
                  />
                )}
                <span className="relative flex items-center gap-3 min-w-0">
                  <NavIcon
                    id={item.id}
                    className={isActive ? "h-4 w-4 shrink-0 text-accent-text" : "h-4 w-4 shrink-0"}
                  />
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

  const renderFooter = (isCollapsed) => (
    <div className="border-t border-border-token p-3">
      <a
        href={FEEDBACK_FORM_URL}
        target="_blank"
        rel="noopener noreferrer"
        title="Give Feedback"
        aria-label="Give Feedback"
        className={`mb-2 flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition ${
          isCollapsed ? "justify-center px-0" : ""
        }`}
      >
        <MessageSquare className="h-4 w-4 shrink-0" aria-hidden="true" />
        {!isCollapsed && <span>Give Feedback</span>}
      </a>
      <div className={`flex items-center gap-2.5 ${isCollapsed ? "flex-col" : "justify-between"}`}>
        {onOpenSettings ? (
          <button
            type="button"
            onClick={() => {
              onOpenSettings?.();
              onCloseMobile?.();
            }}
            title="Profile & Settings"
            aria-label="Open Profile & Settings"
            className="flex items-center gap-2.5 min-w-0 rounded-lg p-1 text-left hover:bg-[var(--glass-bg-subtle)] transition cursor-pointer"
          >
            <Avatar user={user} size="sm" roundedClass="rounded-lg" />
            {!isCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-text-primary">
                  {user?.name || "Student"}
                </p>
                <p className="truncate text-[11px] text-text-muted">
                  {user?.email || ""}
                </p>
              </div>
            )}
          </button>
        ) : (
          <div className="flex items-center gap-2.5 min-w-0 rounded-lg p-1 text-left">
            <Avatar user={user} size="sm" roundedClass="rounded-lg" />
            {!isCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-text-primary">
                  {user?.name || "Guest Explorer"}
                </p>
                <p className="truncate text-[11px] text-text-muted">
                  {user?.is_guest ? "Temporary Guest Demo" : user?.email || ""}
                </p>
              </div>
            )}
          </div>
        )}
        {onLogout && (
          <button
            type="button"
            onClick={onLogout}
            disabled={isLoggingOut}
            title="Sign out"
            aria-label="Sign out"
            className="shrink-0 rounded-lg p-1.5 text-text-muted hover:bg-rose-500/10 hover:text-rose-600 dark:hover:text-rose-300 disabled:opacity-50 transition cursor-pointer"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Blueprint Collapsible Sidebar */}
      <m.aside
        initial={false}
        animate={{ width: collapsed ? 72 : 244 }}
        transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
        className="bp-workspace-sidebar hidden lg:flex lg:flex-col lg:shrink-0 lg:sticky lg:top-0 lg:h-screen"
      >
        <div
          className={`flex h-16 items-center border-b border-border-token px-4 ${
            collapsed ? "justify-center" : "justify-between"
          }`}
        >
          {!collapsed && (
            <BrandLogo size={36} variant="standalone" showEyes={false} textClassName="text-base text-text-primary" />
          )}

          <button
            type="button"
            onClick={onToggleCollapse}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-lg border border-border-token p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>

        {renderNavList(collapsed)}
        {renderFooter(collapsed)}
      </m.aside>

      {/* Mobile Spring Slide-Over Blueprint Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Workspace navigation">
            <m.div
              variants={fadeIn}
              initial="hidden"
              animate="visible"
              exit="exit"
              className="fixed inset-0 bg-black/50 backdrop-blur-xs"
              onClick={onCloseMobile}
              aria-hidden="true"
            />
            <m.aside
              initial={{ x: -300, opacity: 0.7 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -300, opacity: 0.7 }}
              transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
              className="bp-workspace-sidebar relative z-50 flex w-72 max-w-[85vw] flex-col border-r border-border-token shadow-2xl"
            >
              <div className="flex h-16 items-center justify-between border-b border-border-token px-4">
                <BrandLogo size={36} variant="standalone" showEyes={false} textClassName="text-base text-text-primary" />
                <button
                  type="button"
                  onClick={onCloseMobile}
                  aria-label="Close navigation menu"
                  className="rounded-lg border border-border-token p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary cursor-pointer"
                >
                  <X className="h-5 w-5" aria-hidden="true" />
                </button>
              </div>

              {renderNavList(false)}
              {renderFooter(false)}
            </m.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
