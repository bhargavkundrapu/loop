import { useEffect } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { BookOpen, History, Home, MessageSquare, Moon, Settings, Sun } from 'lucide-react';
import { useLoopStore } from '../stores/useLoopStore';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/converse', label: 'Converse', icon: MessageSquare },
  { to: '/learn', label: 'Learn', icon: BookOpen },
  { to: '/history', label: 'History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function Layout() {
  const theme = useLoopStore((s) => s.settings.theme);
  const updateSettings = useLoopStore((s) => s.updateSettings);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
  }, [theme]);

  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-3 py-2.5 sm:px-4 sm:py-3">
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/icons/loop-icon.svg" alt="LOOP logo" className="h-8 w-8 rounded-lg" />
            <div>
              <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">LOOP</span>
              <span className="ml-2 hidden text-xs text-slate-500 sm:inline dark:text-slate-400">
                Connecting People Beyond Words
              </span>
            </div>
          </Link>

          <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-600 text-white'
                      : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          <button
            type="button"
            onClick={() => updateSettings({ theme: theme === 'dark' ? 'light' : 'dark' })}
            aria-label="Toggle color theme"
            className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </header>

      <div className="border-b border-amber-200 bg-amber-50/80 px-4 py-1.5 text-center text-xs text-amber-900 dark:border-amber-900/40 dark:bg-amber-950/30 dark:text-amber-200">
        LOOP is an assistive Indian Sign Language MVP and may mistranslate signs. It is not a replacement for a qualified interpreter in medical, legal, or emergency situations.
      </div>

      <main className="mx-auto w-full max-w-7xl flex-1 px-3 py-3 pb-24 sm:px-4 sm:py-5 md:pb-8">
        <Outlet />
      </main>

      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-slate-200 bg-white/95 py-1.5 backdrop-blur md:hidden dark:border-slate-800 dark:bg-slate-900/95"
      >
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex min-w-[56px] flex-col items-center gap-0.5 rounded-lg px-2 py-1 text-[11px] font-medium ${
                isActive ? 'text-blue-600 dark:text-blue-400' : 'text-slate-500 dark:text-slate-400'
              }`
            }
          >
            <Icon className="h-5 w-5" />
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
