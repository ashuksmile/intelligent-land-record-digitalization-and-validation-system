"use client";

import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { useAppContext } from "@/components/ThemeProvider";
import { API_BASE } from "@/lib/api";
import { UI_LABELS } from "@/lib/i18n";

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
  const { lang } = useAppContext();
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const t = UI_LABELS[lang];

  async function load() {
    setRefreshing(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/metrics`);
      if (res.ok) setMetrics((await res.json()) as MetricsData);
    } catch {
      // ignore offline
    } finally {
      setRefreshing(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  const cards = [
    { label: "Total Jobs", value: metrics?.total_jobs ?? 0, pct: null, color: "bg-indigo-500" },
    {
      label: "Auto-Accept Rate",
      value: `${((metrics?.auto_accept_rate ?? 0) * 100).toFixed(1)}%`,
      pct: (metrics?.auto_accept_rate ?? 0) * 100,
      color: "bg-emerald-500",
    },
    { label: "Pending HITL Reviews", value: metrics?.pending_reviews ?? 0, pct: null, color: "bg-amber-500" },
    {
      label: "Avg Confidence",
      value: `${((metrics?.avg_doc_confidence ?? 0) * 100).toFixed(1)}%`,
      pct: (metrics?.avg_doc_confidence ?? 0) * 100,
      color: "bg-sky-500",
    },
    {
      label: "Reviewer Correction Rate",
      value: `${((metrics?.correction_rate ?? 0) * 100).toFixed(1)}%`,
      pct: (metrics?.correction_rate ?? 0) * 100,
      color: "bg-violet-500",
    },
    { label: "Rejected Records", value: metrics?.rejected_count ?? 0, pct: null, color: "bg-rose-500" },
  ];

  const total = Math.max(metrics?.total_jobs ?? 0, 1);
  const autoPct = ((metrics?.auto_accept_count ?? 0) / total) * 100;
  const reviewPct = ((metrics?.human_review_count ?? 0) / total) * 100;
  const rejectPct = ((metrics?.rejected_count ?? 0) / total) * 100;

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar />
      <main className="mx-auto max-w-5xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{t.dashboardHeading}</h1>
          <button
            type="button"
            onClick={() => void load()}
            disabled={refreshing}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            {refreshing ? "Refreshing..." : "Refresh Metrics"}
          </button>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {cards.map((c) => (
            <div
              key={c.label}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                {c.label}
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">{c.value}</div>
              {c.pct !== null && (
                <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className={`h-full rounded-full ${c.color}`}
                    style={{ width: `${Math.min(100, Math.max(0, c.pct))}%` }}
                  />
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Routing Distribution
          </h2>
          <div className="mt-3 flex h-3 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            <div className="bg-emerald-500 transition-all" style={{ width: `${autoPct}%` }} />
            <div className="bg-amber-500 transition-all" style={{ width: `${reviewPct}%` }} />
            <div className="bg-rose-500 transition-all" style={{ width: `${rejectPct}%` }} />
          </div>
          <div className="mt-3 flex flex-wrap gap-5 text-xs text-slate-600 dark:text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
              Auto-Accept: {metrics?.auto_accept_count ?? 0}
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
              Human Review: {metrics?.human_review_count ?? 0}
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-500" />
              Rejected: {metrics?.rejected_count ?? 0}
            </span>
          </div>
        </div>
      </main>
    </div>
  );
}
