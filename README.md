# Intelligent Land Record Digitalization & Validation System

> **Disclaimer:** This system is **decision support only — not legal advice**. All sample and generated records in this repository are strictly synthetic and fictional.

A multi-agent LLM system (LangGraph orchestration, VLM/LLM extraction, deterministic tool validation, legal RAG, an independent critic agent, and human-in-the-loop review) for digitizing and validating scanned land records (**Jamabandi / Fard**, **Mutation / Intkal**, and **Sale Deeds**) across **English**, **Hindi (Devanagari)**, and **Punjabi (Gurmukhi)**.

---

## Architecture

```
Next.js Web UI (Upload | Results | Reviewer Workbench | Dashboard | Query)
        │  REST + SSE
        ▼
FastAPI Backend (Auth, Jobs, Audit Log) ──▶ Redis Queue ──▶ Celery Worker
                                                                │
                                                                ▼
                                                     LangGraph Orchestrator
   [1] Ingestion -> [2] Extraction -> [3] Normalization -> [4] Validation
                          ^                                     |
                          └── targeted re-extract hint (max 2) ─┘
                                                                |
                                                                v
                                                       [5] Critic Agent
                                                                |
                                                   Confidence Router
                                          ┌─────────────────────┼─────────────────────┐
                                          ▼                     ▼                     ▼
                                     Auto-accept          Human Review             Reject
                                     (Record DB)         (HITL Workbench)
                                                                │
                                                                ▼
                                                    [7] Learning Agent (Few-shot)
```

- **LLMs read and reason; Python tools calculate.** Arithmetic, share sums (`fractions.Fraction`), area conversions, date ordering, and regex checks run deterministically in Python/MCP tools.
- **Role-based model routing:** Models are configured by role in `config/models.yaml` via environment variables (no hard-coded model names or secrets).

---

## Quickstart (Local Docker Compose)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Start all services (`postgres` with `pgvector`, `redis`, `api`, `worker`, `frontend`):
   ```bash
   docker compose up --build -d
   ```
3. Verify API health:
   ```bash
   curl http://localhost:8000/healthz
   ```
   Expected response (`200 OK`):
   ```json
   {
     "status": "ok",
     "service": "land-record-api",
     "disclaimer": "Decision support only — not legal advice."
   }
   ```
4. Open the frontend at `http://localhost:3000`.

---

## Development Commands

| Task | Make target | Direct command |
|---|---|---|
| Start Docker stack | `make up` | `docker compose up --build -d` |
| Stop Docker stack | `make down` | `docker compose down` |
| Backend lint & format | `make lint` | `cd backend && ruff check app tests && ruff format --check app tests` |
| Backend type check | `make typecheck` | `cd backend && mypy app` |
| Backend tests | `make test` | `cd backend && pytest tests` |
| Frontend lint | `make frontend-lint` | `cd frontend && npm run lint` |
| Frontend build | `make frontend-build` | `cd frontend && npm run build` |
| Generate synthetic data | `make data` | `python -m data.synthetic.generator.cli --seed 42 --chains 200 --out data/synthetic/output` |

---

## Pinned Dependencies

### Backend (`backend/pyproject.toml`)
- **API & Validation:** `fastapi==0.115.6`, `uvicorn[standard]==0.34.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `pyyaml==6.0.4`
- **Database & Queue:** `sqlalchemy==2.0.36`, `psycopg[binary]==3.2.3`, `alembic==1.14.0`, `celery==5.4.0`, `redis==5.2.1`
- **Agents, LLM, OCR & Eval (`[agents]`):** `litellm==1.112.1`, `langgraph==0.6.11`, `jiwer==3.1.0`, `rapidfuzz==3.14.7`, `pymupdf==1.28.2`, `rapidocr-onnxruntime==1.4.4`, `onnxruntime==1.32.0`, `indic-transliteration==2.3.105`, `mcp==1.30.0`, `pyjwt==2.15.1`, `python-multipart==0.0.34`, `matplotlib==3.11.2`
- **Dev & QA (`[dev]`):** `pytest==8.3.4`, `pytest-asyncio==0.25.0`, `httpx==0.28.1`, `ruff==0.8.4`, `mypy==1.14.1`, `types-pyyaml==6.0.12.20241230`, `types-redis==4.6.0.20241004`
- **Synthetic Data (`[synthetic]`):** `playwright==1.49.1`, `pillow==11.0.0`, `opencv-python-headless==4.10.0.84`, `numpy==2.2.1`, `jinja2==3.1.6`, `faker==33.1.0`

### Frontend (`frontend/package.json`)
- **Framework:** `next@15.1.6`, `react@19.0.0`, `react-dom@19.0.0`
- **Tooling:** `typescript@5.7.3`, `tailwindcss@3.4.17`, `postcss@8.4.49`, `autoprefixer@10.4.20`, `eslint@9.18.0`, `eslint-config-next@15.1.6`, `@eslint/eslintrc@3.2.0`, `@types/node@22.10.5`, `@types/react@19.0.4`, `@types/react-dom@19.0.2`

---

## Build Phases

This project follows the 12-phase build plan in [PROJECT_SPEC.md](PROJECT_SPEC.md) (Section 12) and agent roles in [AGENTS.md](AGENTS.md):
- **Phase 0:** Scaffold, Docker Compose, CI, config skeleton
- **Phase 1:** Synthetic dataset generator & fault injector (600 docs, 8 fault types)
- **Phase 2:** Baseline OCR + regex extractor (`micro_F1 = 0.241`, `macro_F1 = 0.2524` on 60 dev docs)
- **Phase 3–4:** Pydantic v2 schemas, LiteLLM role router, versioned prompts, Ingestion & Extraction agents
- **Phase 5–7:** Normalization, deterministic rules `R01`–`R09` (`recall = 1.0` on dev), Legal RAG (`R10`), FastMCP server, Critic & LangGraph HITL routing
- **Phase 8–10:** FastAPI REST/SSE/JWT/audit API, 5-screen bilingual (EN/HI) Next.js workbench, Learning & Query agents
- **Phase 11–12:** Ablations A–G (`evals/results/ablations_summary.md`), Cloud Run/WIF templates, report & demo script
