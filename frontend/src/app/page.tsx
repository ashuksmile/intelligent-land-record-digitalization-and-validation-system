"use client";

import Link from "next/link";
import { useState } from "react";
import { Navbar } from "@/components/Navbar";
import { API_BASE, getDemoToken } from "@/lib/api";
import { Lang, UI_LABELS } from "@/lib/i18n";

export default function UploadPage() {
  const [lang, setLang] = useState<Lang>("en");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [steps, setSteps] = useState<{ agent: string; status: string }[]>([]);
  const [result, setResult] = useState<{
    job_id: string;
    status: string;
    route: string;
    doc_type: string;
    doc_confidence: number;
  } | null>(null);

  const t = UI_LABELS[lang];

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    setSteps([]);
    setResult(null);

    try {
      const token = await getDemoToken("clerk");
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${API_BASE}/api/v1/documents`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      });
      if (!res.ok) {
        throw new Error(`Upload failed (${res.status})`);
      }
      const data = await res.json();
      setResult(data);

      const sseRes = await fetch(`${API_BASE}/api/v1/jobs/${data.job_id}/stream`);
      const text = await sseRes.text();
      const parsed: { agent: string; status: string }[] = [];
      for (const line of text.split("\n")) {
        if (line.startsWith("data: ") && !line.includes('"route"')) {
          try {
            parsed.push(JSON.parse(line.slice(6)));
          } catch {
            // ignore non-step event
          }
        }
      }
      setSteps(parsed);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar lang={lang} onToggleLang={() => setLang(lang === "en" ? "hi" : "en")} />
      <main className="mx-auto max-w-4xl px-4 py-10">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">{t.uploadHeading}</h1>
          <p className="mt-2 text-sm text-slate-600">{t.uploadSub}</p>

          <form onSubmit={handleUpload} className="mt-6 flex flex-col gap-4">
            <input
              type="file"
              accept="image/*,.pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="rounded-lg border border-slate-300 p-3 text-sm"
            />
            <button
              type="submit"
              disabled={!file || loading}
              className="w-fit rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {loading ? t.processing : t.uploadBtn}
            </button>
          </form>

          {error && (
            <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              {error}
            </div>
          )}

          {steps.length > 0 && (
            <div className="mt-6">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Agent Progress (SSE)
              </h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {steps.map((s, idx) => (
                  <span
                    key={`${s.agent}-${idx}`}
                    className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800"
                  >
                    {s.agent}: {s.status}
                  </span>
                ))}
              </div>
            </div>
          )}

          {result && (
            <div className="mt-6 flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="text-sm">
                <div>
                  <strong>Job:</strong> {result.job_id}
                </div>
                <div className="text-slate-600">
                  Type: <strong>{result.doc_type}</strong> | Route:{" "}
                  <strong>{result.route}</strong> | Confidence:{" "}
                  <strong>{(result.doc_confidence * 100).toFixed(1)}%</strong>
                </div>
              </div>
              <Link
                href={`/results/${result.job_id}`}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
              >
                {t.viewResult}
              </Link>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
