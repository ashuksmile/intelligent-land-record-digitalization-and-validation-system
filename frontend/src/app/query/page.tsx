"use client";

import { useState } from "react";
import { Navbar } from "@/components/Navbar";
import { API_BASE, getDemoToken } from "@/lib/api";
import { Lang, UI_LABELS } from "@/lib/i18n";

interface QueryResult {
  answer: string;
  record_citations: string[];
  legal_citations: { chunk_id: string; source: string; heading: string; score: number }[];
  disclaimer: string;
}

export default function QueryPage() {
  const [lang, setLang] = useState<Lang>("en");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<QueryResult | null>(null);
  const [loading, setLoading] = useState(false);
  const t = UI_LABELS[lang];

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    try {
      const tok = await getDemoToken("citizen");
      const res = await fetch(`${API_BASE}/api/v1/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${tok}`,
        },
        body: JSON.stringify({ question }),
      });
      if (res.ok) {
        setAnswer((await res.json()) as QueryResult);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar lang={lang} onToggleLang={() => setLang(lang === "en" ? "hi" : "en")} />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">{t.queryHeading}</h1>
          <form onSubmit={handleAsk} className="mt-4 flex gap-3">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={t.queryPlaceholder}
              className="flex-1 rounded-lg border border-slate-300 px-4 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={loading}
              className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              {t.askBtn}
            </button>
          </form>

          {answer && (
            <div className="mt-6 space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm">
              <pre className="whitespace-pre-wrap font-sans text-slate-800">{answer.answer}</pre>
              {answer.record_citations.length > 0 && (
                <div className="text-xs text-slate-600">
                  <strong>Record Citations:</strong> {answer.record_citations.join(", ")}
                </div>
              )}
              {answer.legal_citations.length > 0 && (
                <div className="text-xs text-indigo-700">
                  <strong>Legal Sources:</strong>{" "}
                  {answer.legal_citations.map((c) => `${c.source} (${c.heading})`).join("; ")}
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
