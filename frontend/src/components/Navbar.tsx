"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAppContext } from "@/components/ThemeProvider";
import { Lang, UI_LABELS } from "@/lib/i18n";

export function Navbar({
  lang: propLang,
  onToggleLang: propToggleLang,
}: {
  lang?: Lang;
  onToggleLang?: () => void;
}) {
  const pathname = usePathname();
  const ctx = useAppContext();
  const lang = propLang ?? ctx.lang;
  const onToggleLang = propToggleLang ?? ctx.toggleLang;
  const { theme, toggleTheme } = ctx;

  const t = UI_LABELS[lang];
  const links = [
    { href: "/", label: t.navUpload },
    { href: "/review", label: t.navReview },
    { href: "/dashboard", label: t.navDashboard },
    { href: "/query", label: t.navQuery },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md transition-colors dark:border-slate-800/80 dark:bg-slate-900/85">
      <div className="bg-amber-50/90 px-4 py-1.5 text-center text-xs font-medium text-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
        {t.disclaimer}
      </div>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link href="/" className="flex items-center gap-2.5 text-lg font-bold text-slate-900 dark:text-white">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-violet-600 text-xs font-extrabold text-white shadow-sm">
            LR
          </span>
          <span>{t.appTitle}</span>
        </Link>
        <nav className="flex flex-wrap items-center gap-1.5 text-sm">
          {links.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-lg px-3 py-1.5 font-medium transition-all ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm dark:bg-indigo-500"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle dark mode"
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            className="ml-2 flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            {theme === "dark" ? (
              <>
                <svg className="h-3.5 w-3.5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
                </svg>
                <span>Light</span>
              </>
            ) : (
              <>
                <svg className="h-3.5 w-3.5 text-indigo-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
                </svg>
                <span>Dark</span>
              </>
            )}
          </button>
          <button
            type="button"
            onClick={onToggleLang}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            {lang === "en" ? "हिंदी" : "EN"}
          </button>
        </nav>
      </div>
    </header>
  );
}
