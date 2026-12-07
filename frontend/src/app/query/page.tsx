"use client";

import { useState } from "react";
import { Navbar } from "@/components/Navbar";
import { useAppContext } from "@/components/ThemeProvider";
import { API_BASE, getDemoToken } from "@/lib/api";
import { UI_LABELS } from "@/lib/i18n";

interface QueryResult {
  question: string;
  answer: string;
  record_citations: string[];
  legal_citations: { chunk_id: string; source: string; heading: string; score: number }[];
  disclaimer: string;
}

const SUGGESTED_QUESTIONS = [
  "Which records have owner share sum mismatches?",
  "What is the mutation procedure under Punjab Land Revenue rules?",
  "Show records with khasra number 502/7",
];

export default function QueryPage() {
  const { lang } = useAppContext();
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<QueryResult[]>([]);
  const [loading, setLoading] = useState(false);
  const t = UI_LABELS[lang];

  async function askQuestion(q: string) {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const tok = await getDemoToken("citizen");
      const res = await fetch(`${API_BASE}/api/v1/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${tok}`,
        },
        body: JSON.stringify({ question: q }),
      });
      if (res.ok) {
        const data = (await res.json()) as Omit<QueryResult, "question">;
        setHistory((prev) => [{ question: q, ...data }, ...prev]);
        setQuestion("");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    await askQuestion(question);
  }

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{t.queryHeading}</h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Ask natural-language questions over digitized land records and legal compliance rules.
          </p>

          <form onSubmit={handleAsk} className="mt-5 flex flex-wrap gap-3">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={t.queryPlaceholder}
              className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-700 dark:bg-slate-800 dark:text-white dark:placeholder-slate-400"
            />
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:opacity-50 dark:bg-indigo-500 dark:hover:bg-indigo-400"
            >
              {loading ? "Thinking..." : t.askBtn}
            </button>
          </form>

          <div className="mt-4 flex flex-wrap gap-2">
            {SUGGESTED_QUESTIONS.map((sq) => (
              <button
                key={sq}
                type="button"
                disabled={loading}
                onClick={() => void askQuestion(sq)}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-indigo-500 dark:hover:bg-indigo-950/40 dark:hover:text-indigo-300"
              >
                {sq}
              </button>
            ))}
          </div>

          <div className="mt-6 space-y-4">
            {history.map((item, idx) => (
              <div
                key={idx}
                className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm dark:border-slate-800 dark:bg-slate-800/50"
              >
                <div className="font-semibold text-indigo-700 dark:text-indigo-300">
                  Q: {item.question}
                </div>
                <pre className="whitespace-pre-wrap font-sans leading-relaxed text-slate-800 dark:text-slate-200">
                  {item.answer}
                </pre>
                {item.record_citations.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400">
                    <strong>Records:</strong>
                    {item.record_citations.map((rc) => (
                      <span
                        key={rc}
                        className="rounded bg-slate-200 px-2 py-0.5 font-mono text-[11px] text-slate-800 dark:bg-slate-700 dark:text-slate-200"
                      >
                        {rc}
                      </span>
                    ))}
                  </div>
                )}
                {item.legal_citations.length > 0 && (
                  <div className="rounded-lg bg-indigo-50 p-2.5 text-xs text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300">
                    <strong>Legal Sources:</strong>{" "}
                    {item.legal_citations.map((c) => `${c.source} (${c.heading})`).join("; ")}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
