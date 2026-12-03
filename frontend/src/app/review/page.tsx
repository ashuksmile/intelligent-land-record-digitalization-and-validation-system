"use client";

import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { API_BASE, getDemoToken, RecordField, ValidationIssue } from "@/lib/api";
import { Lang, UI_LABELS } from "@/lib/i18n";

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
  const [lang, setLang] = useState<Lang>("en");
  const [tasks, setTasks] = useState<ReviewTask[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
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
      }
    } catch {
      // ignore initial offline error
    }
  }

  useEffect(() => {
    void loadQueue();
  }, []);

  const active = tasks[0];

  async function submitDecision(decision: "accept" | "correct" | "reject") {
    if (!active) return;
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
      setStatusMsg(`Submitted ${decision} for task ${active.task_id}`);
      setEdits({});
      await loadQueue();
    }
  }

  const editableFields = ["village", "khewat_no", "khasra_no", "total_area", "area_unit", "seller", "buyer"];

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar lang={lang} onToggleLang={() => setLang(lang === "en" ? "hi" : "en")} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-slate-900">{t.reviewHeading}</h1>
          <span className="text-sm text-slate-600">Pending tasks: {tasks.length}</span>
        </div>

        {statusMsg && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            {statusMsg}
          </div>
        )}

        {!active ? (
          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
            No pending review tasks in queue. Upload a document to populate the HITL workbench.
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            {/* Left: Scan + Bounding-box overlays */}
            <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-white p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`${API_BASE}/api/v1/jobs/${active.job_id}/image`}
                alt="Land record scan"
                className="w-full rounded"
              />
              {active.package.issues.map(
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
                      className="pointer-events-none absolute border-2 border-red-500 bg-red-500/15"
                    />
                  ),
              )}
            </div>

            {/* Right: Editable fields + flagged issues */}
            <div className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="mb-4 flex items-center justify-between text-sm">
                <span className="font-semibold text-slate-700">
                  Doc Type: {active.package.doc_type}
                </span>
                <span className="text-slate-500">
                  Confidence: {(active.package.doc_confidence * 100).toFixed(1)}%
                </span>
              </div>

              <div className="space-y-3">
                {editableFields.map((fname) => {
                  const fld = active.package.record?.[fname] as RecordField | undefined;
                  const isFlagged = active.package.flagged_fields.includes(fname);
                  const val = edits[fname] ?? (fld?.value !== null && fld?.value !== undefined ? String(fld.value) : "");
                  return (
                    <label key={fname} className="block text-sm">
                      <span className={`font-medium ${isFlagged ? "text-red-700" : "text-slate-700"}`}>
                        {fname} {isFlagged ? "(flagged)" : ""}
                      </span>
                      <input
                        type="text"
                        value={val}
                        onChange={(e) => setEdits({ ...edits, [fname]: e.target.value })}
                        className={`mt-1 w-full rounded-lg border px-3 py-1.5 ${
                          isFlagged ? "border-red-300 bg-red-50/40" : "border-slate-300"
                        }`}
                      />
                    </label>
                  );
                })}
              </div>

              <div className="mt-6 flex gap-3">
                <button
                  type="button"
                  onClick={() => void submitDecision("accept")}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
                >
                  {t.acceptBtn}
                </button>
                <button
                  type="button"
                  onClick={() => void submitDecision("correct")}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
                >
                  {t.correctBtn}
                </button>
                <button
                  type="button"
                  onClick={() => void submitDecision("reject")}
                  className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-500"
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
