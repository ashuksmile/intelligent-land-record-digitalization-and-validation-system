# Technical Report: Intelligent Land Record Digitalization & Validation System

> **Disclaimer:** Decision support only — not legal advice. All records and examples are strictly synthetic.

## 1. System Overview
The system implements an 8-agent LangGraph pipeline (`Ingestion`, `Extraction`, `Normalization`, `Validation`, `Critic`, `Review`, `Learning`, `Query`) backed by deterministic Python/MCP tools (`rule_engine`, `unit_converter`, `transliterate`, `date_parser`, `legal_rag_search`, `image_region_crop`), FastAPI REST/SSE APIs with JWT RBAC and append-only `audit_log`, and a 5-screen bilingual (EN/HI) Next.js workbench.

## 2. Design Principles
- **LLMs read and reason; code calculates:** Share sums (`fractions.Fraction`), area conversions, date ordering, and regex checks execute deterministically.
- **Independent Critic:** `config/models.yaml` configures a separate model family for the Critic (`anthropic`) vs. Extractor (`gemini`).
- **Prompt-Injection Defense:** Untrusted OCR/document text is wrapped in `<UNTRUSTED_DOCUMENT_TEXT>` delimiters.
- **Abstention Over Fabrication:** Unreadable or missing fields return `null` with `null_reason` (`illegible`, `absent`, `ambiguous`).

## 3. Synthetic Dataset & Evaluation
- **Dataset:** 600 seeded documents (200 linked `Jamabandi -> Mutation -> Sale Deed` chains) across English, Hindi, and Punjabi, with 8 labeled fault types and 4 scan degradation levels.
- **Ablations A–G:** Evaluated in `evals/run_ablations.py` with outputs saved to `evals/results/ablations_ag.json`, `ablations_ag.csv`, `ablations_summary.md`, and `ablation_f1_chart.png`.
