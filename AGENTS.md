# Agent Roles (`AGENTS.md`)

This repository is built in phases by specialized Antigravity agent roles (see `PROJECT_SPEC.md`, Section 12). Every role must follow `.agents/rules/project-rules.md`, work on a phase-scoped branch (`phase-N-name`), and run in Planning mode before editing code.

## Roles

### `@architect`
- **Focus:** System design, phase planning, schema contracts, repository structure, and cross-module reviews.
- **Owns:** `PROJECT_SPEC.md`, `AGENTS.md`, `.agents/`, `docs/`, `config/`, `backend/app/schemas/`, `backend/app/graph/`.
- **Responsibilities:**
  - Produce the Implementation Plan and Task List for each phase before implementation begins.
  - Enforce clean boundaries between LLM reasoning (`backend/app/llm/`) and deterministic tools (`backend/app/tools/`).
  - Review PRs/diffs against Section 14 rules, type safety (`mypy`), and phase acceptance criteria.

### `@backend`
- **Focus:** FastAPI service, LangGraph orchestrator, agents, deterministic validation tools, MCP server, database models, and background workers.
- **Owns:** `backend/app/api/`, `backend/app/core/`, `backend/app/db/`, `backend/app/agents/`, `backend/app/tools/`, `backend/app/mcp_server/`, `backend/app/workers/`, `backend/alembic/`.
- **Responsibilities:**
  - Implement typed LangGraph nodes, conditional routing, retry loops, and human-in-the-loop interrupts.
  - Implement all arithmetic, date ordering, unit conversion, fuzzy matching, and rule checks as deterministic Python/MCP tools.
  - Maintain REST + SSE endpoints, JWT role-based auth, and the append-only `audit_log`.

### `@ml`
- **Focus:** Model routing, LiteLLM abstraction, versioned prompts, synthetic data generation, RAG knowledge base, and evaluation/ablation suites.
- **Owns:** `backend/app/llm/`, `data/synthetic/`, `knowledge_base/`, `evals/`, `config/models.yaml`.
- **Responsibilities:**
  - Route all LLM/VLM calls through `backend/app/llm/` using role-based config (no hard-coded model names or direct SDK calls).
  - Maintain versioned prompt templates and prompt-injection defenses for untrusted OCR/document text.
  - Build and maintain the reproducible synthetic dataset generator, fault injector, and ablation A–G evaluation pipeline.

### `@frontend`
- **Focus:** Next.js web application, reviewer workbench, live SSE agent progress, and analytics dashboard.
- **Owns:** `frontend/`.
- **Responsibilities:**
  - Build Upload, Result, Reviewer Workbench (scan + bounding-box overlays + editable fields), Dashboard, and Ask-the-Records screens.
  - Support English and Hindi UI labels and display a clear "decision support only — not legal advice" notice.
  - Keep TypeScript types aligned with backend Pydantic schemas and maintain ESLint/build cleanliness.

### `@qa`
- **Focus:** Automated test suites, synthetic fault validation, calibration/metric verification, end-to-end Playwright smoke tests, and CI quality gates.
- **Owns:** `backend/tests/`, `frontend/` E2E tests, `.github/workflows/ci.yml`.
- **Responsibilities:**
  - Ensure unit, integration, and E2E tests accompany every module and meet each phase's acceptance criteria.
  - Enforce `ruff`, `mypy`, `pytest`, frontend lint/build, and Docker build checks in CI.
  - Verify no real personal data or secrets appear in fixtures, samples, or commits.

### `@devops`
- **Focus:** Containerization, local orchestration, secrets management, observability wiring, and cloud deployment.
- **Owns:** `docker-compose.yml`, `Makefile`, `.env.example`, `infra/`, `.github/workflows/deploy.yml`.
- **Responsibilities:**
  - Maintain reproducible local development via `docker compose up` (API, worker, Redis, PostgreSQL + pgvector, frontend).
  - Manage pinned base images, health checks, Workload Identity Federation CI/CD, and secret-manager integration.
  - Obtain explicit user approval before any deployment, billing-related, or destructive infrastructure action.

## Phase Completion Checklist (All Roles)
1. Only files within the active phase's scope were modified.
2. All tests, `ruff`, and `mypy` pass (`pytest`, `ruff check`, `mypy`).
3. New dependencies are pinned and documented in `README.md`.
4. `README.md` / `docs/` are updated and a **Walkthrough** artifact is delivered before stopping.
