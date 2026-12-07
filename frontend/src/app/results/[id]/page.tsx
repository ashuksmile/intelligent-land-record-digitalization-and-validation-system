"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { useAppContext } from "@/components/ThemeProvider";
import { API_BASE, getDemoToken, JobResponse, RecordField } from "@/lib/api";
import { UI_LABELS } from "@/lib/i18n";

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

interface OwnerShareItem {
  name_raw?: RecordField;
  name_en?: RecordField;
  father_or_spouse?: RecordField;
  share_num?: RecordField;
  share_den?: RecordField;
}

export default function ResultDetailPage() {
  const params = useParams<{ id: string }>();
  const { lang } = useAppContext();
  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldFilter, setFieldFilter] = useState<"all" | "present" | "missing">("all");
  const [severityFilter, setSeverityFilter] = useState<"all" | "high" | "medium" | "low">("all");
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

  const owners = Array.isArray(job?.record?.owners)
    ? (job?.record?.owners as OwnerShareItem[])
    : [];

  const filteredIssues = (job?.issues ?? []).filter(
    (iss) => severityFilter === "all" || iss.severity === severityFilter,
  );

  const routeColor =
    job?.route === "auto_accept"
      ? "bg-emerald-600 text-white"
      : job?.route === "human_review"
        ? "bg-amber-500 text-white"
        : "bg-rose-600 text-white";

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Link
              href="/"
              className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
            >
              ← Back to Upload
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
              {t.resultHeading}
            </h1>
          </div>
          {job && (
            <Link
              href="/review"
              className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              Open in Reviewer Workbench →
            </Link>
          )}
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}

        {!job && !error && (
          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <div className="h-80 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
            <div className="h-80 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
          </div>
        )}

        {job && (
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-bold uppercase tracking-wide text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {job.doc_type}
                </span>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${routeColor}`}>
                  {job.route} ({((job.doc_confidence ?? 0) * 100).toFixed(1)}%)
                </span>
              </div>

              <div className="mb-4 flex flex-wrap gap-1.5">
                {(["all", "present", "missing"] as const).map((tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setFieldFilter(tab)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                      fieldFilter === tab
                        ? "bg-indigo-600 text-white dark:bg-indigo-500"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                    }`}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              <dl className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
                {SCALAR_KEYS.map((key) => {
                  const fld = job.record?.[key] as RecordField | undefined;
                  if (!fld) return null;
                  const isMissing = fld.value === null || fld.value === undefined;
                  if (fieldFilter === "present" && isMissing) return null;
                  if (fieldFilter === "missing" && !isMissing) return null;
                  return (
                    <div key={key} className="flex items-center justify-between gap-4 py-2.5">
                      <dt className="font-medium text-slate-600 dark:text-slate-400">{key}</dt>
                      <dd className="text-right">
                        <span
                          className={`font-semibold ${
                            isMissing
                              ? "italic text-slate-400 dark:text-slate-500"
                              : "text-slate-900 dark:text-white"
                          }`}
                        >
                          {!isMissing ? String(fld.value) : `null (${fld.null_reason ?? "absent"})`}
                        </span>
                        <span className="ml-2 inline-block w-10 text-right text-xs text-slate-400 dark:text-slate-500">
                          {((fld.confidence ?? 0) * 100).toFixed(0)}%
                        </span>
                      </dd>
                    </div>
                  );
                })}
              </dl>

              {owners.length > 0 && (
                <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Owner Shares ({owners.length})
                  </h3>
                  <div className="mt-2 space-y-2">
                    {owners.map((o, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-800/50"
                      >
                        <div>
                          <div className="font-semibold text-slate-900 dark:text-white">
                            {String(o.name_en?.value ?? o.name_raw?.value ?? "Unknown")}
                          </div>
                          {o.father_or_spouse?.value && (
                            <div className="text-slate-500 dark:text-slate-400">
                              S/o or W/o: {String(o.father_or_spouse.value)}
                            </div>
                          )}
                        </div>
                        <span className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                          {o.share_num?.value ?? "?"}/{o.share_den?.value ?? "?"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                  {t.issuesHeading}
                </h2>
                <div className="flex gap-1">
                  {(["all", "high", "medium", "low"] as const).map((sev) => (
                    <button
                      key={sev}
                      type="button"
                      onClick={() => setSeverityFilter(sev)}
                      className={`rounded-lg px-2 py-1 text-xs font-medium capitalize transition ${
                        severityFilter === sev
                          ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                      }`}
                    >
                      {sev}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mt-4 space-y-3">
                {filteredIssues.length === 0 && (
                  <p className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700 dark:border-emerald-900/50 dark:bg-emerald-950/30 dark:text-emerald-300">
                    No validation issues match the current filter.
                  </p>
                )}
                {filteredIssues.map((iss) => {
                  const badge =
                    iss.severity === "high"
                      ? "bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300"
                      : iss.severity === "medium"
                        ? "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                        : "bg-sky-100 text-sky-800 dark:bg-sky-950/70 dark:text-sky-300";
                  return (
                    <div
                      key={iss.id}
                      className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 text-sm transition hover:border-slate-300 dark:border-slate-800 dark:bg-slate-800/40 dark:hover:border-slate-700"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white">
                          {iss.rule_id ?? "RULE"} — {iss.type}
                        </span>
                        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${badge}`}>
                          {iss.severity}
                        </span>
                      </div>
                      <p className="mt-1.5 text-slate-700 dark:text-slate-300">{iss.explanation}</p>
                      {iss.suggested_action && (
                        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                          Action: {iss.suggested_action}
                        </p>
                      )}
                      {iss.source_citation && (
                        <p className="mt-2 rounded-md bg-indigo-50 px-2.5 py-1 text-xs text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300">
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
