"use client";

import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { API_BASE } from "@/lib/api";
import { Lang, UI_LABELS } from "@/lib/i18n";

interface MetricsData {
  total_jobs: number;
  auto_accept_count: number;
  human_review_count: number;
  rejected_count: number;
  auto_accept_rate: number;
  pending_reviews: number;
  correction_rate: number;
  avg_doc_confidence: number;
}

export default function DashboardPage() {
  const [lang, setLang] = useState<Lang>("en");
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const t = UI_LABELS[lang];

  useEffect(() => {
    async function load() {
      try {
        const res = await fetch(`${API_BASE}/api/v1/metrics`);
        if (res.ok) setMetrics((await res.json()) as MetricsData);
      } catch {
        // ignore offline
      }
    }
    void load();
  }, []);

  const cards = [
    { label: "Total Jobs", value: metrics?.total_jobs ?? 0 },
    {
      label: "Auto-Accept Rate",
      value: `${((metrics?.auto_accept_rate ?? 0) * 100).toFixed(1)}%`,
    },
    { label: "Pending HITL Reviews", value: metrics?.pending_reviews ?? 0 },
    {
      label: "Avg Confidence",
      value: `${((metrics?.avg_doc_confidence ?? 0) * 100).toFixed(1)}%`,
    },
    {
      label: "Reviewer Correction Rate",
      value: `${((metrics?.correction_rate ?? 0) * 100).toFixed(1)}%`,
    },
    { label: "Rejected Records", value: metrics?.rejected_count ?? 0 },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar lang={lang} onToggleLang={() => setLang(lang === "en" ? "hi" : "en")} />
      <main className="mx-auto max-w-5xl px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900">{t.dashboardHeading}</h1>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {cards.map((c) => (
            <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {c.label}
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">{c.value}</div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
