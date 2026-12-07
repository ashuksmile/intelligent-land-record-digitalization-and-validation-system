"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { useAppContext } from "@/components/ThemeProvider";
import { API_BASE, getDemoToken } from "@/lib/api";
import { UI_LABELS } from "@/lib/i18n";

const PIPELINE_AGENTS = [
  "ingestion",
  "extraction",
  "normalization",
  "validation",
  "critic",
  "router",
] as const;

export default function UploadPage() {
  const { lang } = useAppContext();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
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
  const inputRef = useRef<HTMLInputElement | null>(null);

  const t = UI_LABELS[lang];

  useEffect(() => {
    if (!file || !file.type.startsWith("image/")) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function selectFile(next: File | null) {
    setFile(next);
    setError(null);
    setResult(null);
    setSteps([]);
  }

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

  const routeBadge =
    result?.route === "auto_accept"
      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
      : result?.route === "human_review"
        ? "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
        : "bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300";

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar />
      <main className="mx-auto max-w-5xl px-4 py-10">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm transition-colors dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
                LangGraph Multi-Agent Pipeline
              </span>
              <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                {t.uploadHeading}
              </h1>
              <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">{t.uploadSub}</p>
            </div>
          </div>

          <form onSubmit={handleUpload} className="mt-6 space-y-5">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const dropped = e.dataTransfer.files?.[0] ?? null;
                if (dropped) selectFile(dropped);
              }}
              onClick={() => inputRef.current?.click()}
              className={`group cursor-pointer rounded-xl border-2 border-dashed p-6 transition-all ${
                dragging
                  ? "border-indigo-500 bg-indigo-50/70 dark:border-indigo-400 dark:bg-indigo-950/40"
                  : "border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-slate-100/70 dark:border-slate-700 dark:bg-slate-800/40 dark:hover:border-indigo-500 dark:hover:bg-slate-800/70"
              }`}
            >
              <input
                ref={inputRef}
                type="file"
                accept="image/*,.pdf"
                onChange={(e) => selectFile(e.target.files?.[0] ?? null)}
                className="hidden"
              />
              {!file ? (
                <div className="flex flex-col items-center justify-center py-4 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-100 text-indigo-600 transition group-hover:scale-105 dark:bg-indigo-950 dark:text-indigo-400">
                    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                    </svg>
                  </div>
                  <p className="mt-3 text-sm font-semibold text-slate-800 dark:text-slate-200">
                    Drop a scanned Jamabandi, Mutation, or Sale Deed here, or click to browse
                  </p>
                  <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                    Supports PNG, JPG, and PDF files
                  </p>
                </div>
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div className="flex items-center gap-4">
                    {previewUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={previewUrl}
                        alt="Selected scan preview"
                        className="h-20 w-28 rounded-lg border border-slate-200 object-cover shadow-sm dark:border-slate-700"
                      />
                    ) : (
                      <div className="flex h-20 w-20 items-center justify-center rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        PDF
                      </div>
                    )}
                    <div>
                      <p className="text-sm font-semibold text-slate-900 dark:text-white">{file.name}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        {(file.size / 1024).toFixed(1)} KB
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      selectFile(null);
                    }}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700"
                  >
                    Clear
                  </button>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="submit"
                disabled={!file || loading}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-indigo-500 dark:hover:bg-indigo-400"
              >
                {loading && (
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                )}
                {loading ? t.processing : t.uploadBtn}
              </button>
            </div>
          </form>

          {error && (
            <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
              {error}
            </div>
          )}

          {(loading || steps.length > 0) && (
            <div className="mt-8">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Agent Pipeline Progress (SSE)
              </h2>
              <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
                {PIPELINE_AGENTS.map((agent) => {
                  const found = steps.find((s) => s.agent === agent);
                  return (
                    <div
                      key={agent}
                      className={`rounded-xl border px-3 py-2.5 text-xs transition-all ${
                        found
                          ? "border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-200"
                          : loading
                            ? "animate-pulse border-indigo-200 bg-indigo-50/50 text-indigo-700 dark:border-indigo-900/50 dark:bg-indigo-950/30 dark:text-indigo-300"
                            : "border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-400"
                      }`}
                    >
                      <div className="font-semibold capitalize">{agent}</div>
                      <div className="mt-0.5 text-[11px] opacity-80">
                        {found ? found.status : loading ? "running..." : "pending"}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {result && (
            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-slate-50 p-5 dark:border-slate-800 dark:bg-slate-800/60">
              <div className="space-y-1.5 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-900 dark:text-white">
                    Job: {result.job_id.slice(0, 8)}...
                  </span>
                  <span className="rounded-md bg-slate-200 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                    {result.doc_type}
                  </span>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${routeBadge}`}>
                    {result.route}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-slate-600 dark:text-slate-300">
                  <span>Confidence: {(result.doc_confidence * 100).toFixed(1)}%</span>
                  <div className="h-1.5 w-28 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                    <div
                      className="h-full rounded-full bg-indigo-600 dark:bg-indigo-400"
                      style={{ width: `${Math.min(100, Math.max(0, result.doc_confidence * 100))}%` }}
                    />
                  </div>
                </div>
              </div>
              <Link
                href={`/results/${result.job_id}`}
                className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 dark:bg-indigo-500 dark:hover:bg-indigo-400"
              >
                {t.viewResult} →
              </Link>
            </div>
          )}
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Multilingual Extraction</div>
            <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              Extracts structured fields across English, Hindi (Devanagari), and Punjabi (Gurmukhi) with null-on-uncertain abstention.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Deterministic Rules R01–R10</div>
            <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              Exact fraction arithmetic, unit conversions, date ordering, chain-of-title checks, and Legal RAG citations.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Critic & HITL Workbench</div>
            <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              Cross-family Critic verification routes uncertain records to human reviewers with bounding-box overlays.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
