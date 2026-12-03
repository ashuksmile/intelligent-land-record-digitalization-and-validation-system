"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { API_BASE, getDemoToken, JobResponse, RecordField } from "@/lib/api";
import { Lang, UI_LABELS } from "@/lib/i18n";

const SCALAR_KEYS = [
  "state",
  "district",
  "tehsil",
  "village",
  "khewat_no",
  "khasra_no",
  "total_area",
  "area_unit",
  "area_sqm",
  "mutation_no",
  "mutation_date",
  "seller",
  "buyer",
  "deed_date",
];

export default function ResultDetailPage() {
  const params = useParams<{ id: string }>();
  const [lang, setLang] = useState<Lang>("en");
  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const t = UI_LABELS[lang];

  useEffect(() => {
    async function load() {
      try {
        const tok = await getDemoToken("reviewer");
        const res = await fetch(`${API_BASE}/api/v1/jobs/${params.id}`, {
          headers: { Authorization: `Bearer ${tok}` },
        });
        if (!res.ok) throw new Error("Failed to load job result");
        setJob((await res.json()) as JobResponse);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Load error");
      }
    }
    if (params.id) void load();
  }, [params.id]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar lang={lang} onToggleLang={() => setLang(lang === "en" ? "hi" : "en")} />
      <main className="mx-auto max-w-5xl px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900">{t.resultHeading}</h1>
        {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
        {job && (
          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="mb-4 flex items-center justify-between">
                <span className="text-sm font-semibold uppercase text-slate-500">
                  {job.doc_type}
                </span>
                <span className="rounded-full bg-slate-900 px-3 py-1 text-xs font-medium text-white">
                  {job.route} ({((job.doc_confidence ?? 0) * 100).toFixed(1)}%)
                </span>
              </div>
              <dl className="divide-y divide-slate-100 text-sm">
                {SCALAR_KEYS.map((key) => {
                  const fld = job.record?.[key] as RecordField | undefined;
                  if (!fld) return null;
                  return (
                    <div key={key} className="flex items-center justify-between py-2">
                      <dt className="font-medium text-slate-600">{key}</dt>
                      <dd className="text-right">
                        <span className="font-semibold text-slate-900">
                          {fld.value !== null ? String(fld.value) : `null (${fld.null_reason})`}
                        </span>
                        <span className="ml-2 text-xs text-slate-400">
                          {(fld.confidence * 100).toFixed(0)}%
                        </span>
                      </dd>
                    </div>
                  );
                })}
              </dl>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6">
              <h2 className="text-lg font-semibold text-slate-900">{t.issuesHeading}</h2>
              <div className="mt-4 space-y-3">
                {job.issues.length === 0 && (
                  <p className="text-sm text-emerald-700">No validation issues flagged.</p>
                )}
                {job.issues.map((iss) => {
                  const badge =
                    iss.severity === "high"
                      ? "bg-red-100 text-red-800"
                      : iss.severity === "medium"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-sky-100 text-sky-800";
                  return (
                    <div key={iss.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900">
                          {iss.rule_id ?? "RULE"} — {iss.type}
                        </span>
                        <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${badge}`}>
                          {iss.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-700">{iss.explanation}</p>
                      {iss.source_citation && (
                        <p className="mt-1 text-xs text-indigo-700">
                          Citation: {iss.source_citation}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
