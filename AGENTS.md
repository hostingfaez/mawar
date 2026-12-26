# AGENTS.md — Mawar Project Agent & Contributor Workflow

This file defines the **mandatory workflow** for every feature, fix and
session on this repository — human contributors and AI agents alike.

## Project context

- Blok Mawar 3D floor plan (ITT550): static site, vanilla ES modules,
  vendored three.js r160 (`vendor/`), no build step, no npm.
- `js/walk.js` must stay free of three.js imports.
- Serve locally: `py -3.11 -m http.server 8177 --bind 127.0.0.1` from the
  repo root (`file://` does not work). Probe: `window.__mawar`.
- Regression suite: `py -3.11 tests\run_all.py` from the repo root
  (starts its own server; requires Python 3.11 + playwright + a Chrome
  channel).
- Design identity: flat white/blue — extend it, never re-theme.

## Before starting a feature

1. Read the latest project checkpoint (see `docs/PROJECT_CHECKPOINT.md`).
2. Check the current branch and working tree (`git status`).
3. Fetch the latest remote state (`git fetch origin`).
4. Identify the feature scope and acceptance criteria.
5. Preserve unrelated changes — never mix scopes in one commit.

## After completing a feature

1. Review the implementation.
2. Run the relevant automated tests (full suite for cross-cutting work).
3. Review `git status` and `git diff`.
4. Update the corresponding project records
   (`docs/PROJECT_CHECKPOINT.md` and any external tracking notes).
5. Create a descriptive Git commit.
6. Push the verified change to its designated feature branch.
7. Verify that the pushed commit exists on the remote
   (`git ls-remote origin <branch>`).
8. Record the commit hash and verification results in the project
   checkpoint.

Do not wait until the end of an entire session to commit and push
multiple independently completed features. Use logical feature-based
checkpoints rather than arbitrary time-based commits.

## Commit conventions

- `feat(scope): add new functionality`
- `fix(scope): resolve a specific issue`
- `refactor(scope): improve existing implementation`
- `test(scope): add or improve regression coverage`
- `docs(scope): update project documentation`
- `perf(scope): improve performance`

## Never

- Push knowingly broken implementations.
- Force-push or rewrite shared history.
- Commit secrets, credentials or unrelated files.
- Merge into `main` without owner approval.
- Deploy without owner approval.
- Create unnecessary branches or commits.
- Override existing branch protection rules.

If a push fails, report the actual error and preserve the local commit.
Do not claim that the remote is updated.

## Status vocabulary

When recording progress, distinguish between: **implemented**, **automated
tests passed**, **pending manual acceptance**, **manually accepted**,
**committed**, **pushed**, **merged**, **deployed**. These are not
interchangeable — a commit is not verification, and a green suite is not
owner acceptance.
