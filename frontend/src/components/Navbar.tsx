"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Lang, UI_LABELS } from "@/lib/i18n";

export function Navbar({
  lang,
  onToggleLang,
}: {
  lang: Lang;
  onToggleLang: () => void;
}) {
  const pathname = usePathname();
  const t = UI_LABELS[lang];
  const links = [
    { href: "/", label: t.navUpload },
    { href: "/review", label: t.navReview },
    { href: "/dashboard", label: t.navDashboard },
    { href: "/query", label: t.navQuery },
  ];

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="bg-amber-50 px-4 py-1.5 text-center text-xs font-medium text-amber-900">
        {t.disclaimer}
      </div>
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <Link href="/" className="text-lg font-bold text-slate-900">
          {t.appTitle}
        </Link>
        <nav className="flex items-center gap-2 text-sm">
          {links.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-lg px-3 py-1.5 font-medium transition ${
                  active
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
          <button
            type="button"
            onClick={onToggleLang}
            className="ml-2 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {lang === "en" ? "हिंदी" : "EN"}
          </button>
        </nav>
      </div>
    </header>
  );
}
