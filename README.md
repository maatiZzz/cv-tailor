# cv-tailor

Self-hosted CLI-first (later web app) tool (**PL / EN**) that takes a user-supplied job posting URL and generates a tailored, zero-fabrication, 1-page A4 ATS CV PDF with an audit report of changes.

## Core Guarantees

- **Zero-Fabrication Guard (2-tier + HITL):** deterministic blocking checks (identity, dates, organizations, skill inventory, bullet `source_entry_id`) plus heuristic warnings requiring explicit user approval.
- **1-Page A4 Guard:** WeasyPrint HTML/CSS rendering (`ats_classic` first) with deterministic fitting before any manual overflow handling.
- **Security-First Fetching & Isolation:** SSRF-safe HTTP fetching (`robots.txt` respected, manual redirect validation), sandboxed WeasyPrint `url_fetcher`, prompt-injection boundaries, and local private data strictly isolated in gitignored `workspace/`.

## Planned Stack (v0.1)

- Python 3.11+, PostgreSQL (async SQLAlchemy 2.0 + Alembic), async `httpx`, Pydantic v2, WeasyPrint (Jinja2 HTML/CSS), Typer CLI, and a lightweight `LLMClient` port (`Fake`, `OpenAICompat` for Ollama/Gemini/OpenAI, optional sandboxed `AgyCli`).

## Roadmap

- **v0.0 - Hygiene:** `uv.lock` packaging, least-privilege CI, MIT/OFL licenses, and Architecture Decision Records (`docs/adr/`).
- **v0.1 - CLI `URL -> CV PDF`:** domain models, two-tier `ZeroFabricationGuard`, async PostgreSQL + YAML profile import, `LLMClient` port, SSRF-safe fetcher + JSON-LD/HTML extraction, `ats_classic` 1-page PDF renderer, and end-to-end `cv-tailor tailor <url>`.
- **v0.2 - Job Collection & API:** async public ATS collectors, offer filters, Inbox triage, application tracking, and FastAPI `/api/v1`.
- **v0.3 - Web UI:** Vite + React (TypeScript, Tailwind, shadcn/ui, `i18next` PL/EN).

## Current Status & Running Offline Tests

The repository holds the clean v0.1 baseline (`backend/app/offers/`: URL normalization, JSON-LD `JobPosting` extraction, deterministic freshness verification, plus Montserrat font assets) covered by offline fixture tests:

```bash
cd backend
uv sync --locked
uv run --locked pytest
```

Repository rules and conventions are documented in [AGENTS.md](AGENTS.md).
