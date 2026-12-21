import { CalendarDays, CheckSquare, HelpCircle, Layers, Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useTheme } from "../context/ThemeContext";
import { InstallAppBanner, InstallAppButton } from "./InstallAppButton";
import { Button } from "./ui";

const NAV_ITEMS = [
  { to: "/", label: "Today", icon: CheckSquare, end: true },
  { to: "/history", label: "History", icon: CalendarDays, end: false },
  { to: "/domains", label: "Domains", icon: Layers, end: false },
] as const;

export interface LayoutProps {
  headerRight?: ReactNode;
  onOpenGuide?: () => void;
}

export function Layout({ headerRight, onOpenGuide }: LayoutProps) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Desktop & Tablet Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur-sm dark:border-slate-800 dark:bg-slate-950/90">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
          <div className="flex items-center gap-6">
            <NavLink
              to="/"
              className="inline-flex items-center gap-2 text-base font-bold tracking-tight text-slate-900 dark:text-white"
            >
              <img
                src="/icons/favicon.png"
                alt=""
                className="h-7 w-7 rounded-md object-cover ring-1 ring-slate-200 dark:ring-slate-700"
              />
              <span>HabitTracker</span>
            </NavLink>

            <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <InstallAppButton />
            {onOpenGuide ? (
              <Button
                variant="ghost"
                size="sm"
                onClick={onOpenGuide}
                aria-label="Open guide"
              >
                <HelpCircle className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">Guide</span>
              </Button>
            ) : null}
            <Button
              variant="ghost"
              size="sm"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
              <span className="hidden sm:inline">{theme === "dark" ? "Light" : "Dark"}</span>
            </Button>
            {headerRight}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-5xl px-4 pt-6 pb-24 md:pb-10">
        <InstallAppBanner className="mb-5" />
        <Outlet />
      </main>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile navigation"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-sm md:hidden dark:border-slate-800 dark:bg-slate-950/95"
      >
        <div className="grid grid-cols-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 py-2.5 text-xs font-medium transition-colors ${
                  isActive
                    ? "text-emerald-600 dark:text-emerald-400"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                }`
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
