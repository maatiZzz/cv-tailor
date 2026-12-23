# Repository Guidelines (`AGENTS.md`)

Rules and conventions for contributors and AI agents working in `cv-tailor`.

## 1. Architecture & Stack
- **Mode:** Self-host first (`docker compose up`), single-user schema in v0.1 (multi-user is a future migration, no premature `user_id` columns).
- **Backend:** Python 3.11+, async SQLAlchemy 2.0 + Alembic (**PostgreSQL**), async `httpx`, Pydantic v2, `WeasyPrint` (HTML/CSS -> PDF), own `LLMClient` port (`Fake`, `OpenAICompat`, optional sandboxed `AgyCli`), Typer CLI (FastAPI added in v0.2).
- **Frontend (v0.3):** Vite + React (TypeScript SPA), React Router, Tailwind CSS, shadcn/ui, TanStack Query, `i18next` (**PL / EN**).
- **Decisions:** Record significant architectural choices as short ADRs in `docs/adr/` (added in `v0.0 Hygiene`).

## 2. Hard Boundaries
- **Privacy & Secrets:** Never commit `.env`, API keys, personal CVs, photos, or anything under `workspace/`. Use `.env.example` for config templates.
- **Compliance & Scraping:** Only fetch user-provided URLs (and public ATS APIs in v0.2) with SSRF protection and `robots.txt` respect. Never scrape ToS-restricted portals or bypass CAPTCHA/anti-bot challenges.
- **Zero Fabrication:** Tailored CV generation may only reframe, prioritize, and translate verified facts from the user's canonical profile and skill inventory.
- **1-Page A4 Guard:** Generated CVs must validate single-page A4 bounds deterministically before marking an application ready.

## 3. Language Conventions
- **English:** Code, identifiers, filenames, git branches, commit messages, PR descriptions, `README.md`, `AGENTS.md`, and `docs/adr/`.
- **PL / EN:** User-facing web UI (`i18next`) and generated CV documents match the user's locale / job posting language.

## 4. Git Workflow (GitHub Flow + Conventional Commits)
- Keep `main` always green (all tests passing).
- Create short-lived branches per logical task:
  - `feat/<short-slug>` - new capability
  - `fix/<short-slug>` - bug fix
  - `refactor/<short-slug>` - restructuring without behavior change
  - `chore/<short-slug>` - tooling, deps, repo hygiene
  - `docs/<short-slug>` - documentation and ADRs
- **Merge strategy:** Merge into `main` exclusively via **Squash and merge** (GitHub repository settings: `allow_squash_merge: true`, `allow_merge_commit: false`, `allow_rebase_merge: false`; squash defaults: `PR_TITLE` + `PR_BODY`; see `docs/adr/0007-git-merge-strategy.md`).
- **PR title and commit format:** PR titles MUST follow Conventional Commits (imperative, English): `<type>(<scope>): <short description>` (e.g., `feat(filters): add min_score and title exclusions`), because the PR title becomes the squash commit subject on `main`. Short-lived branches may keep granular WIP commits, though Conventional Commits are still recommended.
- **Squash commit body:** Keep the squash commit body concise - a short summary of the change plus `Closes #<n>` (without raw WIP commit lists). Because GitHub defaults the squash body to `PR_BODY`, trim verbose PR descriptions in the merge dialog before confirming the merge.
- **Branch cleanup and WIP history:** Remote head branches are deleted automatically on merge (`delete_branch_on_merge: true`). `main` keeps a clean linear history (one commit per PR), while granular WIP commits remain readable in the merged GitHub PR (`Commits` tab / `refs/pull/<n>/head`).
- **Branch protection:** `main` is protected by an active GitHub Repository Ruleset (`Protect main`: PR required, Squash-only, linear history, no force-pushes or deletions, empty bypass list; required CI checks added once `.github/workflows/ci.yml` is on `main`).
- Tag major milestones (`v0.1.0` after v0.1 CLI, `v0.2.0` after v0.2 API/collection, `v0.3.0` after v0.3 web UI).

## 5. Verification Before Commit
- All automated tests must run **offline** using saved fixtures (zero live network calls).
- Run `pytest -v` (and `ruff check .` once `backend/app/` is in place) before committing; never claim success without verified command output.
