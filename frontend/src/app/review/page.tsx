"use client";

import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { useAppContext } from "@/components/ThemeProvider";
import { API_BASE, getDemoToken, RecordField, ValidationIssue } from "@/lib/api";
import { UI_LABELS } from "@/lib/i18n";

interface ReviewTask {
  task_id: string;
  job_id: string;
  record_id: string;
  package: {
    doc_type: string;
    doc_confidence: number;
    flagged_fields: string[];
    issues: ValidationIssue[];
    record: Record<string, RecordField | unknown>;
  };
}

export default function ReviewWorkbenchPage() {
  const { lang } = useAppContext();
  const [tasks, setTasks] = useState<ReviewTask[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [zoom, setZoom] = useState(1);
  const [showBoxes, setShowBoxes] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const t = UI_LABELS[lang];

  async function loadQueue() {
    try {
      const tok = await getDemoToken("reviewer");
      const res = await fetch(`${API_BASE}/api/v1/review/queue`, {
        headers: { Authorization: `Bearer ${tok}` },
      });
      if (res.ok) {
        setTasks((await res.json()) as ReviewTask[]);
        setSelectedIdx(0);
      }
    } catch {
      // ignore initial offline error
    }
  }

  useEffect(() => {
    void loadQueue();
  }, []);

  const active = tasks[selectedIdx] ?? tasks[0];

  async function submitDecision(decision: "accept" | "correct" | "reject") {
    if (!active) return;
    setSubmitting(true);
    try {
      const tok = await getDemoToken("reviewer");
      const res = await fetch(`${API_BASE}/api/v1/review/${active.task_id}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${tok}`,
        },
        body: JSON.stringify({
          decision,
          corrections: decision === "correct" ? edits : {},
          failure_tag: "reviewer_workbench_edit",
        }),
      });
      if (res.ok) {
        setStatusMsg(`Submitted "${decision}" for task ${active.task_id.slice(0, 8)}...`);
        setEdits({});
        await loadQueue();
      }
    } finally {
      setSubmitting(false);
    }
  }

  const editableFields = ["village", "khewat_no", "khasra_no", "total_area", "area_unit", "seller", "buyer"];

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{t.reviewHeading}</h1>
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
              Pending tasks: {tasks.length}
            </span>
            {tasks.length > 1 && (
              <select
                value={selectedIdx}
                onChange={(e) => {
                  setSelectedIdx(Number(e.target.value));
                  setEdits({});
                }}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                {tasks.map((tk, idx) => (
                  <option key={tk.task_id} value={idx}>
                    Task #{idx + 1} ({tk.package.doc_type})
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {statusMsg && (
          <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300">
            {statusMsg}
          </div>
        )}

        {!active ? (
          <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
            No pending review tasks in queue. Upload a document to populate the HITL workbench.
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            {/* Left: Scan + Interactive Zoom & Bounding-box overlays */}
            <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(0.75, +(z - 0.25).toFixed(2)))}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    -
                  </button>
                  <span className="w-12 text-center text-xs font-medium text-slate-600 dark:text-slate-400">
                    {Math.round(zoom * 100)}%
                  </span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(2.5, +(z + 0.25).toFixed(2)))}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    +
                  </button>
                  <button
                    type="button"
                    onClick={() => setZoom(1)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    Reset
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => setShowBoxes((v) => !v)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                    showBoxes
                      ? "bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {showBoxes ? "Hide Boxes" : "Show Boxes"}
                </button>
              </div>

              <div className="overflow-auto rounded-xl border border-slate-100 bg-slate-100 dark:border-slate-800 dark:bg-slate-950">
                <div
                  className="relative origin-top-left transition-transform duration-150"
                  style={{ width: `${zoom * 100}%` }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`${API_BASE}/api/v1/jobs/${active.job_id}/image`}
                    alt="Land record scan"
                    className="w-full rounded"
                  />
                  {showBoxes &&
                    active.package.issues.map(
                      (iss) =>
                        iss.bbox && (
                          <div
                            key={iss.id}
                            title={`${iss.field}: ${iss.explanation}`}
                            style={{
                              left: `${iss.bbox.x1 * 100}%`,
                              top: `${iss.bbox.y1 * 100}%`,
                              width: `${(iss.bbox.x2 - iss.bbox.x1) * 100}%`,
                              height: `${(iss.bbox.y2 - iss.bbox.y1) * 100}%`,
                            }}
                            className="pointer-events-none absolute border-2 border-rose-500 bg-rose-500/15"
                          />
                        ),
                    )}
                </div>
              </div>
            </div>

            {/* Right: Editable fields + flagged issues */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-4 flex items-center justify-between text-sm">
                <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-bold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {active.package.doc_type}
                </span>
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  Confidence: {(active.package.doc_confidence * 100).toFixed(1)}%
                </span>
              </div>

              <div className="space-y-3">
                {editableFields.map((fname) => {
                  const fld = active.package.record?.[fname] as RecordField | undefined;
                  const isFlagged = active.package.flagged_fields.includes(fname);
                  const val =
                    edits[fname] ??
                    (fld?.value !== null && fld?.value !== undefined ? String(fld.value) : "");
                  return (
                    <label key={fname} className="block text-sm">
                      <div className="flex items-center justify-between">
                        <span
                          className={`font-medium ${
                            isFlagged
                              ? "text-rose-700 dark:text-rose-400"
                              : "text-slate-700 dark:text-slate-300"
                          }`}
                        >
                          {fname}{" "}
                          {isFlagged && (
                            <span className="ml-1 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
                              flagged
                            </span>
                          )}
                        </span>
                        <span className="text-xs text-slate-400 dark:text-slate-500">
                          {fld ? `${(fld.confidence * 100).toFixed(0)}%` : ""}
                        </span>
                      </div>
                      <input
                        type="text"
                        value={val}
                        onChange={(e) => setEdits({ ...edits, [fname]: e.target.value })}
                        className={`mt-1 w-full rounded-lg border px-3 py-2 text-sm transition focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:text-white ${
                          isFlagged
                            ? "border-rose-300 bg-rose-50/40 dark:border-rose-800 dark:bg-rose-950/20"
                            : "border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-800"
                        }`}
                      />
                    </label>
                  );
                })}
              </div>

              <div className="mt-6 flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void submitDecision("accept")}
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
                >
                  {t.acceptBtn}
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void submitDecision("correct")}
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
                >
                  {t.correctBtn}
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void submitDecision("reject")}
                  className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-rose-500 disabled:opacity-50"
                >
                  {t.rejectBtn}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
