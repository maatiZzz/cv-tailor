# ADR 0007: Git Merge Strategy (Squash and Merge)

## Status

Accepted

## Date

2026-12-23

## Context

`cv-tailor` follows GitHub Flow with short-lived task branches (`feat/`, `fix/`, `refactor/`, `chore/`, `docs/`) and Conventional Commits (`AGENTS.md`).

While implementing an issue, feature branches naturally accumulate granular commits (work-in-progress checkpoints, lint/formatting adjustments, and review or audit fixes). At the same time, `main` serves as the release and reference history for milestone tags (`v0.1.0`, `v0.2.0`, `v0.3.0`), `git bisect`, `git revert`, and changelog generation.

Repository merge settings, an active GitHub Repository Ruleset on `main` (available because `maatiZzz/cv-tailor` is public), and clear written workflow rules in `AGENTS.md` work together to keep `main` clean and linear.

## Decision

Standardize on **Squash and merge** as the sole merge method into `main`, paired with GitHub Flow and Conventional Commits:

1. **GitHub repository settings (`maatiZzz/cv-tailor`):**
   - Allow only Squash and merge (`allow_squash_merge: true`, `allow_merge_commit: false`, `allow_rebase_merge: false`).
   - Set squash commit defaults to `squash_merge_commit_title: PR_TITLE` and `squash_merge_commit_message: PR_BODY`.
   - Enable automatic deletion of merged head branches (`delete_branch_on_merge: true`).
2. **PR titles as `main` commit subjects:**
   - Every PR title MUST follow Conventional Commits (`<type>(<scope>): <short description>`, imperative, English), since GitHub uses it as the commit subject on `main` (with `(#<n>)` appended).
3. **Concise squash commit body:**
   - Keep the squash commit body short and readable: a brief summary of what changed plus `Closes #<n>`, without raw WIP commit lists.
   - Because `PR_BODY` pre-fills the squash commit message, trim verbose PR descriptions (e.g., long checklists or raw logs) in the merge dialog before confirming.
4. **Branch cleanup and WIP history:**
   - Merged remote branches are deleted automatically (`delete_branch_on_merge: true`).
   - Granular WIP commits stay readable in the merged GitHub PR (`Commits` tab and read-only `refs/pull/<n>/head`) rather than in `git log main`.
5. **Branch protection (`Protect main` Ruleset):**
   - Protect `main` (`~DEFAULT_BRANCH`) with an active GitHub Repository Ruleset enforcing: Pull Request required before merging (`required_approving_review_count: 0` for solo maintenance, `allowed_merge_methods: ["squash"]`), linear history, blocked force pushes, restricted deletions, and an empty bypass list. Required CI status checks (`Backend (Python 3.11)`, `Backend (Python 3.13)`) are added once `.github/workflows/ci.yml` is merged to `main`.

Out of scope for this ADR: adding a CI check for PR titles (deferred unless manual review proves insufficient).

## Rationale

Three standard GitHub merge strategies were evaluated:

- **Merge commits (`--no-ff`) - rejected:** creates a non-linear commit graph with merge commits and brings raw WIP/fixup commits onto `main`. This adds noise to `git log main`, degrades changelog quality, and makes reverting a merged PR less ergonomic (`git revert -m 1`).
- **Rebase and merge - rejected:** keeps a linear history, but requires every intermediate commit on a PR branch to be individually clean, well-formatted, and green (otherwise `git bisect` can land on broken WIP commits and Conventional Commit history becomes noisy). Maintaining that bar demands frequent interactive rebases and force-pushes during review and audit iterations.
- **Squash and merge - chosen:**
  - **Clean linear `main` history:** one commit on `main` equals one reviewed, tested PR.
  - **Simple tags, changelogs, and rollbacks:** milestone tags (`v0.1.0`, `v0.2.0`, `v0.3.0`) map directly to Conventional Commit subjects, `git bisect` tests only merged green states, and rolling back a PR is a single `git revert <sha>`.
  - **Low-friction iteration on branches:** authors can commit WIP checkpoints and audit fixes freely on short-lived branches without rewriting history before merge.
  - **Explicit squash message defaults:** switching from GitHub's `COMMIT_OR_PR_TITLE` + `COMMIT_MESSAGES` defaults to `PR_TITLE` + `PR_BODY` prevents raw WIP commit lists from leaking into `main`.
  - **Traceability without clutter:** granular branch commits remain inspectable on GitHub via the merged PR's `Commits` tab and `refs/pull/<n>/head`.

## Consequences

### Positive

- `git log main` stays strictly linear, concise, and compliant with Conventional Commits, with `Closes #<n>` linking commits to issues.
- Single-commit rollbacks (`git revert <sha>`) and reliable `git bisect` across green PR boundaries.
- Automatic remote branch cleanup (`delete_branch_on_merge: true`) prevents stale branches from accumulating.

### Negative / Tradeoffs

- **Granular WIP commits are absent from `git log main`:** they remain accessible on GitHub (`Commits` tab / `refs/pull/<n>/head`, fetchable via `git fetch origin pull/<n>/head`), but are not fetched by a default `git clone` and depend on GitHub PR refs rather than core Git branch history.
- **`PR_BODY` can still pollute `main` if not reviewed at merge time:** verbose PR descriptions will be copied into the squash commit body unless kept concise, trimmed in GitHub's merge dialog, or overridden explicitly via `gh pr merge --squash --subject ... --body ...` (prefer plain text without Markdown `#` headings, which Git's default `core.commentChar=#` strips on later `commit --amend`).
- **PR titles remain convention-enforced:** while the `Protect main` Ruleset enforces PR-only Squash merges, linear history, and no direct/force pushes server-side, Conventional Commit formatting of PR titles still relies on contributor review unless a PR-title CI check is added later.
- **Local branch cleanup and stacked branches need care:** because squashing produces a new commit SHA on `main`, local cleanup requires `git branch -D <branch>` (after `git fetch --prune`) instead of `-d` - verify no unpushed local commits remain before force-deleting. For stacked branches, rebase the child with `git rebase --onto origin/main <old-parent-tip>` before deleting the local parent branch (or recover the tip via `git fetch origin pull/<n>/head`).
