# Repository hygiene review — December 2026

## Scope

This cleanup branch is intentionally separate from `main`. It focuses on tracked configuration hygiene, usable project documentation and one broken manual browser smoke-test script. It does not refactor application architecture or delete historical project records.

## Changes in this branch

- Removed tracked `development.env` and `production.env` from the current tree.
- Expanded `.gitignore` to exclude `.env` variants, development/production env files, virtual environments, runtime databases, logs, screenshots, Python caches, pytest/mypy/ruff caches, Node build artifacts and IDE folders.
- Completed `.env.example` with documented placeholders for Groq, API auth, app URLs, database path and provider selection.
- Rewrote the root README to describe the repository as an experimental prototype, link to the current numbered audit and state the CI limitations.
- Added this documentation index at `docs/README.md`.
- Replaced the generic create-next-app frontend README with project-specific run instructions.
- Repaired `backend/test_browser.py`: it previously imported the non-existent `browser_navigate` and called `browser_start()` without its required URL.
- Corrected setup-document defaults for Node.js, SQLite path and STT/TTS provider names.
- Removed a destructive recursive screenshot-deletion command from the developer briefing.

## Security note: Git history

The repository is public. Removing environment files from the current branch does **not** remove their contents from earlier Git commits, clones, forks or cached copies.

A tracked development env file contained a non-placeholder value for an API-key field. Treat that value as exposed if it was ever used as a real credential. Rotate any real API keys or secrets that were present, including credentials in local deployment environments. Do not try to rewrite public Git history until credentials are rotated and a deliberate history-rewrite plan is approved.

## CI findings confirmed from GitHub Actions

Main-branch run `48946181879` failed during pytest collection. The workflow installs `backend/requirements.txt`, which currently contains only three packages. The log reports collection failures for missing imports including:

- `dotenv`
- `pyautogui`
- `pyperclip`
- `groq`
- `speech_recognition`

Twelve test modules failed during collection; the tests did not run. The Docker build and deploy-readiness steps were skipped after the test failure.

The main workflow also executes `docker-compose build` from the repository root, but the compose file is stored at `infrastructure/deployment/docker-compose.yml`. That compose file references Dockerfiles and mounts whose paths need to be reconciled with the actual `infrastructure/docker/` and `infrastructure/monitoring/` locations. Treat the Docker stage as unverified and likely misconfigured until a corrected build command and context are tested.

The original documentation PR's Black check reported 32 backend files would be reformatted. In this cleanup branch, the repaired browser smoke-test file is formatted, while the latest PR check reports 31 other backend files would still be reformatted (2 files unchanged). This remains pre-existing formatting debt outside the scope of this cleanup. isort and flake8 also require separate baseline/cleanup work.

## Files deliberately retained

These are not automatically "junk":

- `docs/reports/`: historic RC1, stability, security, quality and cleanup records. They preserve project history and should be labelled as historical rather than deleted.
- `docs/01_*` through `docs/11_*`: the December 2026 technical reconstruction.
- `data/calendar.json` and `data/notes.txt`: sample/local app data. Their ownership and current usefulness are not sufficiently clear to delete.
- `tests/`: test coverage is valuable even while CI is broken.
- `Alchemist.spec`, Dockerfiles, compose and monitoring config: retain until their current build/deployment purpose is tested.
- `frontend/public/*.svg`: some are starter assets, but remove only after confirming whether the UI references them.

## Follow-up work (not performed here)

1. Create a platform-aware test dependency set and repair CI installation.
2. Fix Black/isort/flake8 baselines without mixing mass formatting into feature work.
3. Correct Compose paths, Docker build contexts and Dockerfile dependency installation; use a supported Node base image for Next.js 16.
4. Run backend tests, frontend typecheck/build and safe local end-to-end smoke tests.
5. Review unused UI assets and legacy docs with source/reference checks before removing or archiving them.
6. Consider Git-history secret removal only after credential rotation and a coordinated force-push plan.

## Validation status

This branch was edited through GitHub's file API. No local application runtime, pytest suite, frontend build or Docker build was executed as part of this cleanup. The repaired smoke-test script has been statically checked against the current browser-tool function names, but still needs a Windows environment, valid configuration and Playwright browser binaries for runtime verification.
